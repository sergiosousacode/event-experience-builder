#!/usr/bin/env python3
"""Converte a planilha comercial em briefing JSON interno."""
import argparse
from collections import defaultdict
from datetime import date, datetime, time
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit, urlunsplit
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from briefing_fields import FIELDS
from briefing_validation import get, relationship_issues, schema_messages
from jsonschema import Draft202012Validator
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException


SCHEMA = Path(__file__).resolve().parents[1] / "references" / "briefing-schema.json"
SECTIONS = {
    "about": ("Sobre", "Pilares"),
    "speakers": ("Palestrantes", "Perfis", "Links_Perfis"),
    "schedule": ("Programacao", "Dias", "Atividades"),
    "location": ("Localizacao", "Detalhes_Local"),
    "registration": ("Inscricoes", "Ingressos"),
    "footer": ("Rodape", "Navegacao_Rodape", "Redes_Sociais", "Parceiros"),
}
# Estes campos, sozinhos, são rótulos e não constituem conteúdo editorial.
LABELS = {
    "about": {"label": ("Sobre o evento",)},
    "speakers": {"title": ("Palestrantes",)},
    "schedule": {
        "title": ("Programação",),
        "dayPickerLabel": ("Dias da programação",),
        "activityLabels.talk": ("Palestra",),
        "activityLabels.workshop": ("Oficina",),
        "activityLabels.break": ("Intervalo",),
    },
    "location": {"title": ("Localização",), "directions.label": ("Como chegar",)},
    "registration": {
        "title": ("Inscrições",),
        "ticketHeading": ("Categorias de ingresso", "Ingressos"),
        "freeLabel": ("Gratuito",),
        "statusLabels.open": ("Inscrições abertas", "Abertas"),
        "statusLabels.soon": ("Em breve",),
        "statusLabels.closed": ("Encerradas",),
        "statusLabels.sold-out": ("Esgotadas",),
        "ctaLabel": ("Fazer inscrição",),
    },
    "footer": {
        "contact.heading": ("Contato",),
        "social.heading": ("Acompanhe o evento",),
        "partners.heading": ("Patrocínio e apoio",),
        "backToTopLabel": ("Voltar ao topo",),
        "developmentCredit.prefix": ("Desenvolvido por",),
    },
}
SHEET_SECTION = {sheet: section for section, sheets in SECTIONS.items() for sheet in sheets}
JOINS = {
    "Links_Perfis": "content.speakers.profiles",
    "Atividades": "content.schedule.days",
    "Variantes_Imagem": "private.assets",
}
BOOLEAN_FIELDS = {"allowIndexing", "confirmedEventDetails", "enabled"}
INTEGER_FIELDS = {"starterSchemaVersion", "copyrightYear", "width", "height", "amountInCents"}
URL_FIELDS = {"href", "url", "site", "officialOrigin", "redirectUrl", "destination"}
ENUM_FIELDS = {
    "mode", "kind", "status", "primaryAction", "endAction", "heroVariant",
    "dateStyle", "hourCycle", "format", "sections", "section", "category",
    "use", "authorization", "resource",
}


def put(data, path, value):
    for part in path[:-1]:
        data = data.setdefault(part, {})
    data[path[-1]] = value


def normalize(path, value):
    key = path[-1].removesuffix("[]")
    text = str(value).strip()
    if key in BOOLEAN_FIELDS or path[:2] == ["private", "sectionActivation"]:
        boolean = {"sim": True, "não": False, "nao": False, "true": True, "false": False}
        if text.casefold() not in boolean:
            raise ValueError("informe Sim ou Não")
        return boolean[text.casefold()]
    if key in {"date", "deliveryDate"}:
        if isinstance(value, datetime) and value.time() == time():
            return value.date().isoformat()
        if isinstance(value, date) and not isinstance(value, datetime):
            return value.isoformat()
        for pattern, template in (
            (r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "%Y-%m-%d"),
            (r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", "%d/%m/%Y"),
        ):
            if re.fullmatch(pattern, text):
                try:
                    return datetime.strptime(text, template).date().isoformat()
                except ValueError:
                    break
        raise ValueError("informe uma data de calendário válida em AAAA-MM-DD ou DD/MM/AAAA")
    if key == "time":
        if isinstance(value, time) and not (value.second or value.microsecond or value.tzinfo):
            return value.strftime("%H:%M")
        if re.fullmatch(r"(?:[01]?[0-9]|2[0-3]):[0-5][0-9]", text):
            return text.zfill(5)
        raise ValueError("informe um horário válido em HH:mm, sem segundos")
    if key in {"startsAt", "endsAt"}:
        if re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt ][0-9]{2}:[0-9]{2}"
            r"(?::[0-9]{2}(?:\.[0-9]{1,3})?)?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
            text,
        ):
            try:
                parsed = datetime.fromisoformat(text.upper())
                timespec = "milliseconds" if parsed.microsecond else "seconds"
                return parsed.isoformat(timespec=timespec).replace("+00:00", "Z")
            except ValueError:
                pass
        raise ValueError("informe um instante válido em texto ISO com offset explícito ou Z")
    if key == "budgetInCents":
        if re.fullmatch(r"[0-9]{1,9}(?:[.,][0-9]{1,2})?", text):
            return int(Decimal(text.replace(",", ".")) * 100)
        raise ValueError("informe um valor decimal não negativo, sem milhar ou símbolo e com até duas casas")
    if key in INTEGER_FIELDS:
        if type(value) is float and value.is_integer():
            text = str(int(value))
        if re.fullmatch(r"[0-9]{1,15}", text):
            return int(text)
        unit = " em centésimos" if key == "amountInCents" else ""
        raise ValueError(f"informe um número inteiro{unit}")
    if key in {"id", "projectId"} or key.endswith("Id"):
        return text.lower()
    if key in {"budgetCurrency", "currency"}:
        return text.upper()
    if key in ENUM_FIELDS:
        return text.lower()
    if key == "period":
        return "Permanente" if text.casefold() == "permanente" else text.lower()
    if key in {"projectType", "visualDirection"}:
        # O contrato preserva a grafia dos seletores da planilha.
        return text.capitalize() if key == "projectType" else text.title()
    if key in URL_FIELDS or (key == "source" and "://" in text):
        if re.search(r"[\s\\\x00-\x1f\x7f]", text):
            raise ValueError("informe uma URL HTTPS sem espaços ou caracteres de controle")
        try:
            url = urlsplit(text)
            if (url.scheme != "https" or not url.hostname or url.username is not None
                    or url.password is not None or url.netloc.endswith(":") or url.port == 0):
                raise ValueError
            host = url.hostname.encode("idna").decode("ascii").lower()
            netloc = f"{host}:{url.port}" if url.port is not None else host
        except (ValueError, UnicodeError):
            raise ValueError("informe uma URL HTTPS válida, sem credenciais e com porta válida") from None
        if key == "officialOrigin":
            if url.path not in ("", "/") or "?" in text or "#" in text:
                raise ValueError("informe somente a origem HTTPS, sem caminho, consulta ou fragmento")
            return urlunsplit(("https", netloc, "", "", ""))
        return urlunsplit(("https", netloc, url.path, url.query, url.fragment))
    return text


class Conversion:
    def __init__(self):
        self.data = {
            "schemaVersion": 1,
            "private": {"administrative": {}, "commercial": {"availability": {}}},
            "technical": {"starterSchemaVersion": 1},
            "content": {"event": {}, "hero": {}, "seo": {}},
        }
        self.errors = []
        self.warnings = []
        self.locations = {}
        self.parents = defaultdict(dict)

    def location(self, path):
        if path in self.locations:
            return self.locations[path]
        for candidate, address in self.locations.items():
            if candidate[:len(path)] == path:
                return address
        for depth in range(len(path) - 1, 0, -1):
            if path[:depth] in self.locations:
                return self.locations[path[:depth]]
        pattern = ""
        for part in path:
            pattern += "[]" if isinstance(part, int) else ("." if pattern else "") + part
        for sheet, fields in FIELDS.items():
            for field, mapped in fields.items():
                if mapped == pattern or mapped.startswith((pattern + ".", pattern + "[]")):
                    return f"{sheet} ({field})"
        return ".".join(map(str, path)) or "Briefing"

    def read_value(self, field, path, cell, address):
        if cell.data_type in {"f", "e"}:
            self.errors.append(f"{address} ({field}): use um valor literal válido, sem fórmulas.")
            return None
        if cell.value is None or isinstance(cell.value, str) and not cell.value.strip():
            return None
        try:
            return normalize(path.removeprefix("@").split("."), cell.value)
        except ValueError as error:
            self.errors.append(f"{address} ({field}): {error}.")
            return None

    def read_form(self, sheet, fields):
        cells = {}
        for row, (label, cell) in enumerate(
            sheet.iter_rows(min_row=2, max_col=2), start=2
        ):
            field = label.value
            if not isinstance(field, str) or field not in fields:
                if cell.value is not None:
                    self.errors.append(f"{sheet.title}!B{row}: campo fora do modelo.")
                continue
            address = f"{sheet.title}!B{row}"
            if field in cells:
                self.errors.append(f"{address} ({field}): campo repetido na ficha.")
                continue
            cells[field] = cell, address
        section = SHEET_SECTION.get(sheet.title)
        control = ("private", "sectionActivation", section)
        for field, mapped in sorted(fields.items(), key=lambda item: not item[1].startswith("private.sectionActivation.")):
            is_control = mapped.startswith("private.sectionActivation.")
            if field not in cells:
                if not is_control:
                    self.errors.append(f"{sheet.title} ({field}): campo do modelo ausente na ficha.")
                continue
            cell, address = cells[field]
            path = tuple(mapped.split("."))
            self.locations[path] = f"{address} ({field})"
            disabled = get(self.data, control) is False
            diagnostics = len(self.errors)
            value = self.read_value(field, mapped, cell, address)
            if disabled and len(self.errors) > diagnostics:
                del self.errors[diagnostics:]
                self.warnings.append(f"{address} ({field}): preenchimento omitido pelo seletor Não.")
            if value is not None:
                put(self.data, path, value)

    def list_columns(self, sheet, fields, header):
        columns = {}
        for index, cell in enumerate(header):
            field = cell.value
            if not isinstance(field, str) or field not in fields:
                if cell.value is not None:
                    self.errors.append(f"{sheet.title}!{get_column_letter(index + 1)}1: cabeçalho fora do modelo.")
                continue
            if field in columns:
                self.errors.append(f"{sheet.title}!{get_column_letter(index + 1)}1 ({field}): cabeçalho duplicado.")
            columns[field] = index
        for field in fields.keys() - columns.keys():
            self.errors.append(f"{sheet.title} ({field}): coluna do modelo ausente.")
        return columns

    def read_list(self, sheet, fields):
        header = next(sheet.iter_rows(max_row=1), ())
        columns = self.list_columns(sheet, fields, header)
        rows = sheet.iter_rows(min_row=2, max_col=len(header))
        if not columns:
            return
        section = SHEET_SECTION.get(sheet.title)
        disabled = get(self.data, ("private", "sectionActivation", section)) is False
        mapped_item = next(mapped for mapped in fields.values() if not mapped.startswith("@"))
        prefix = mapped_item.rsplit("[]", 1)[0]
        for row_number, row in enumerate(rows, start=2):
            if not any(cell.value is not None and str(cell.value).strip() for cell in row):
                continue
            if disabled:
                first = min(columns.values())
                self.warnings.append(
                    f"{sheet.title}!{get_column_letter(first + 1)}{row_number}: linha omitida pelo seletor Não."
                )
                continue
            record = {}
            locations = {}
            parent = None
            for field, column in columns.items():
                mapped = fields[field]
                address = f"{sheet.title}!{get_column_letter(column + 1)}{row_number}"
                value = self.read_value(field, mapped, row[column], address)
                if mapped.startswith("@"):
                    parent = self.parents[JOINS[sheet.title]].get(value)
                    if parent is None:
                        self.errors.append(f"{address} ({field}): informe um ID existente na aba de origem.")
                    continue
                suffix = mapped.rsplit("[]", 1)[1].lstrip(".")
                key = tuple(suffix.split(".")) if suffix else ()
                locations[key] = f"{address} ({field})"
                if value is not None:
                    if key:
                        put(record, key, value)
                    else:
                        record = value
            if sheet.title in JOINS:
                if parent is None:
                    continue
                list_path = parent + tuple(prefix.rsplit("[].", 1)[1].split("."))
            else:
                list_path = tuple(prefix.split("."))
            items = get(self.data, list_path)
            if items is None:
                # A porção anterior ao pai pode conter índices de listas existentes.
                owner = get(self.data, parent) if parent is not None else self.data
                items = []
                put(owner, list_path[len(parent):] if parent is not None else list_path, items)
            item_path = list_path + (len(items),)
            items.append(record)
            self.locations[item_path] = next(iter(locations.values()))
            for key, address in locations.items():
                self.locations[item_path + key] = address
            if sheet.title in {"Perfis", "Dias", "Arquivos"} and "id" in record:
                self.parents[prefix].setdefault(record["id"], item_path)

    def apply_activation(self):
        content = self.data["content"]
        for section in SECTIONS:
            path = ("content", section)
            control = ("private", "sectionActivation", section)
            explicit = get(self.data, control)
            block = content.get(section, {})
            label_paths = set()
            custom = []
            for label_path, defaults in LABELS[section].items():
                key = tuple(label_path.split("."))
                label_paths.add(key)
                value = get(block, key)
                if value is not None and value.casefold() not in {item.casefold() for item in defaults}:
                    custom.append(path + key)
            if section == "footer":
                label_paths.add(("copyrightYear",))
                # Uma decisão negativa isolada sobre o crédito não é conteúdo público.
                if block.get("developmentCredit") == {"enabled": False}:
                    block.pop("developmentCredit")
            substantive = any(key not in label_paths for key in leaf_paths(block))
            if explicit is False:
                if substantive or custom:
                    self.warnings.append(f"{self.location(control)}: conteúdo omitido pelo seletor Não.")
                content.pop(section, None)
            elif explicit is True and not block:
                self.errors.append(f"{self.location(control)}: seção ativa sem campos preenchidos.")
            elif explicit is None and not substantive:
                for key in custom:
                    self.warnings.append(f"{self.location(key)}: rótulo isolado sem conteúdo. Seção omitida.")
                content.pop(section, None)

        for index, section in enumerate(self.data["technical"].get("sections", [])):
            if isinstance(section, str) and section in SECTIONS and section not in content:
                address = self.location(("technical", "sections", index))
                self.warnings.append(f"{address}: seção Express solicitada sem bloco de conteúdo utilizável.")

    def check_relationships(self):
        for path, message in relationship_issues(self.data):
            self.errors.append(f"{self.location(path)}: {message}")

    def validate(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        for error in validator.iter_errors(self.data):
            for path, message in schema_messages(error):
                self.errors.append(f"{self.location(path)}: {message}")


def leaf_paths(block, prefix=()):
    for key, value in block.items():
        path = prefix + (key,)
        if isinstance(value, dict):
            yield from leaf_paths(value, path)
        else:
            yield path


def convert(source):
    workbook = load_workbook(source, read_only=True, data_only=False, keep_links=False)
    result = Conversion()
    try:
        for name, fields in FIELDS.items():
            if name not in workbook.sheetnames:
                result.errors.append(f"{name}: aba obrigatória do modelo ausente.")
                continue
            sheet = workbook[name]
            sheet.reset_dimensions()
            if sheet["A1"].value == "Campo":
                if sheet["B1"].value != "Preencher":
                    result.errors.append(f"{name}!B1: cabeçalho Preencher ausente.")
                else:
                    result.read_form(sheet, fields)
            else:
                result.read_list(sheet, fields)
    finally:
        workbook.close()

    for day in get(result.data, ("content", "schedule", "days"), []):
        day.setdefault("activities", [])
    if get(result.data, ("private", "commercial", "mode")) == "express":
        result.data["technical"].setdefault("sections", [])
    result.apply_activation()
    result.check_relationships()
    result.validate()
    return result


def write_output(target, data, overwrite):
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=target.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(data, temporary, ensure_ascii=False, indent=2, allow_nan=False)
            temporary.write("\n")
        if overwrite:
            os.replace(temporary_path, target)
        else:
            # Publica o arquivo completo com criação exclusiva, inclusive sob concorrência.
            os.link(temporary_path, target)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="planilha de entrada .xlsx")
    parser.add_argument("--output", type=Path, required=True, help="arquivo JSON interno de saída")
    parser.add_argument("--overwrite", action="store_true", help="autoriza substituir o JSON existente")
    args = parser.parse_args()
    try:
        if args.input.suffix.lower() != ".xlsx" or args.output.suffix.lower() != ".json":
            raise ValueError("use entrada .xlsx e saída .json")
        if args.input.resolve() == args.output.resolve():
            raise ValueError("a saída deve ser diferente da planilha de entrada")
        if "public" in args.output.absolute().parts[:-1] or "public" in args.output.resolve().parts[:-1]:
            raise ValueError("o briefing interno deve ficar fora de pastas public")
        if not args.input.is_file():
            raise ValueError("arquivo de entrada inexistente ou inacessível")
        if not args.overwrite and os.path.lexists(args.output):
            raise FileExistsError
        try:
            result = convert(args.input)
        except (BadZipFile, InvalidFileException, ParseError, ValueError, KeyError, TypeError, EOFError):
            print("Erro: não foi possível ler a estrutura da planilha XLSX.", file=sys.stderr)
            return 1
        for warning in dict.fromkeys(result.warnings):
            print(f"Aviso: {warning}", file=sys.stderr)
        if result.errors:
            for error in dict.fromkeys(result.errors):
                print(f"Erro: {error}", file=sys.stderr)
            return 1
        write_output(args.output, result.data, args.overwrite)
    except FileExistsError:
        print("Erro: a saída já existe. Use --overwrite para autorizar a substituição.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("Erro: não foi possível ler a entrada ou gravar no diretório de saída.", file=sys.stderr)
        return 1
    print("Briefing JSON interno gerado e validado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
