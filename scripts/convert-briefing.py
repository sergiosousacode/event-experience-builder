#!/usr/bin/env python3
"""Converte a planilha comercial em briefing JSON interno."""
import argparse
from collections import defaultdict
from datetime import date, datetime, time
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit, urlunsplit
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile
from zoneinfo import available_timezones

from briefing_fields import FIELDS
from briefing_validation import get, relationship_issues, schema_messages
from client_files import PrivateDestinationError, existing_file, private_directory, write_file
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
REFERENCE_SHEETS = {
    "speakerId": "Perfis",
    "photoAssetId": "Arquivos",
    "logoAssetId": "Arquivos",
    "socialImageAssetId": "Arquivos",
    "assetId": "Arquivos",
}
PARENT_SHEETS = {
    "content.speakers.profiles": "Perfis",
    "content.schedule.days": "Dias",
    "private.assets": "Arquivos",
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
        raise ValueError("data de calendário inválida; use AAAA-MM-DD ou DD/MM/AAAA, por exemplo 2027-06-12")
    if key == "time":
        if isinstance(value, time) and not (value.second or value.microsecond or value.tzinfo):
            return value.strftime("%H:%M")
        if re.fullmatch(r"(?:[01]?[0-9]|2[0-3]):[0-5][0-9]", text):
            return text.zfill(5)
        raise ValueError("horário inválido; use HH:mm de 00:00 a 23:59, sem segundos, por exemplo 09:00")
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
        raise ValueError("instante inválido; digite como texto ISO com offset ou Z, por exemplo 2027-06-12T09:00:00-03:00")
    if key == "timeZone" and text not in available_timezones():
        raise ValueError("fuso horário desconhecido; use um identificador IANA como America/Fortaleza ou UTC")
    if key == "budgetInCents":
        if re.fullmatch(r"[0-9]{1,9}(?:[.,][0-9]{1,2})?", text):
            return int(Decimal(text.replace(",", ".")) * 100)
        raise ValueError("orçamento inválido; use a unidade da moeda, sem símbolo ou separador de milhar, com até duas casas, por exemplo 4500,00")
    if key in INTEGER_FIELDS:
        if type(value) is float and value.is_integer():
            text = str(int(value))
        if re.fullmatch(r"[0-9]{1,15}", text):
            return int(text)
        if key == "amountInCents":
            raise ValueError("valor do ingresso inválido; use um inteiro em centésimos, por exemplo 8900 para R$ 89,00")
        raise ValueError("valor inválido; informe um número inteiro sem separadores ou símbolos")
    if key in {"id", "projectId"} or key.endswith("Id"):
        if not re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", text.lower()) or len(text) > 64:
            raise ValueError("ID inválido; use até 64 letras ASCII ou dígitos, com hífen ou sublinhado entre grupos")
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
            raise ValueError("URL contém espaços ou caracteres proibidos; use um endereço como https://evento.example/inscricao")
        try:
            url = urlsplit(text)
            if (url.scheme != "https" or not url.hostname or url.username is not None
                    or url.password is not None or url.netloc.endswith(":") or url.port == 0):
                raise ValueError
            host = url.hostname.encode("idna").decode("ascii").lower()
            netloc = f"{host}:{url.port}" if url.port is not None else host
        except (ValueError, UnicodeError):
            raise ValueError("URL inválida; use HTTPS com domínio e, se necessário, porta válida, sem usuário ou senha") from None
        if key == "officialOrigin":
            if url.path not in ("", "/") or "?" in text or "#" in text:
                raise ValueError("informe somente a origem HTTPS, sem caminho, consulta ou fragmento")
            return urlunsplit(("https", netloc, "", "", ""))
        return urlunsplit(("https", netloc, url.path, url.query, url.fragment))
    return text


def path_pattern(path):
    pattern = ""
    for part in path:
        pattern += "[]" if isinstance(part, int) else ("." if pattern else "") + part
    return pattern


def within(path, prefix):
    return path == prefix or path.startswith((prefix + ".", prefix + "[]"))


class CommandError(Exception):
    """Erro de uso com mensagem fixa, própria para exibição."""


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
        self.parents = defaultdict(lambda: defaultdict(list))
        self.unread = set()
        self.invalid = set()

    def location(self, path):
        if path in self.locations:
            return self.locations[path]
        for candidate, address in self.locations.items():
            if candidate[:len(path)] == path:
                return address
        pattern = path_pattern(path)
        for sheet, fields in FIELDS.items():
            for index, (field, mapped) in enumerate(fields.items(), start=1):
                if mapped == pattern or within(mapped, pattern):
                    if "[]" in mapped:
                        return f"{sheet}!{get_column_letter(index)}1 ({field})"
                    return f"{sheet} ({field})"
        return "Briefing"

    def read_value(self, field, path, cell, address, errors):
        if cell.data_type in {"f", "e"}:
            errors.append(f"{address} ({field}): substitua a fórmula ou o erro do Excel por um valor literal válido, sem fórmulas.")
            return None
        if cell.value is None or isinstance(cell.value, str) and not cell.value.strip():
            return None
        try:
            return normalize(path.removeprefix("@").split("."), cell.value)
        except ValueError as error:
            errors.append(f"{address} ({field}): {error}.")
            return None

    def read_labels(self, sheet, fields, labels, *, form):
        positions = {}
        explained = set()
        expected_fields = tuple(fields)
        observed = {value for value, _, _ in labels if isinstance(value, str)}
        optional = {field for field, mapped in fields.items()
                    if mapped.startswith("private.sectionActivation.")}
        for index, (value, address, has_input) in enumerate(labels):
            expected = expected_fields[index] if index < len(fields) else None
            if isinstance(value, str) and value in fields:
                if value not in positions:
                    positions[value] = index
                    continue
                first = labels[positions[value]][1]
                correction = f"Mantenha uma única ocorrência; a primeira está em {first}."
                if expected and expected not in observed:
                    explained.add(expected)
                    correction += f' Restaure "{expected}" nesta posição.'
                self.errors.append(f"{address} ({value}): {'rótulo' if form else 'cabeçalho'} duplicado. {correction}")
                continue
            if value is None and (form and not has_input or not form and expected is None):
                continue
            label = "rótulo" if form else "cabeçalho"
            state = "ausente" if value is None else "fora do modelo"
            if expected and expected not in observed:
                explained.add(expected)
                correction = f'Restaure "{expected}" conforme o modelo.'
            else:
                correction = "Compare com o modelo e remova a entrada extra ou restaure o nome original."
            self.errors.append(f"{address}: {label} {state}. {correction}")

        for index, field in enumerate(fields):
            if field in positions or field in optional:
                continue
            self.unread.add(fields[field])
            if field not in explained:
                coordinate = f"A{index + 2}" if form else f"{get_column_letter(index + 1)}1"
                self.errors.append(f'{sheet.title}!{coordinate} ({field}): '
                                   f'{"rótulo" if form else "cabeçalho"} ausente. '
                                   f'Restaure "{field}" conforme o modelo.')
        return positions

    def read_form(self, sheet, fields, header):
        for column, expected in enumerate(("Campo", "Preencher"), start=1):
            if column > len(header) or header[column - 1].value != expected:
                actual = header[column - 1].value if column <= len(header) else None
                state = "ausente" if actual is None else "alterado"
                if actual in ("Campo", "Preencher") and sum(cell.value == actual for cell in header[:2]) > 1:
                    state = "duplicado"
                self.errors.append(f'{sheet.title}!{get_column_letter(column)}1 ({expected}): '
                                   f'cabeçalho {state}. Restaure "{expected}" conforme o modelo.')
        rows = list(sheet.iter_rows(min_row=2, max_col=2))
        labels = [(label.value, f"{sheet.title}!A{row}", cell.value is not None)
                  for row, (label, cell) in enumerate(rows, start=2)]
        positions = self.read_labels(sheet, fields, labels, form=True)
        section = SHEET_SECTION.get(sheet.title)
        control = ("private", "sectionActivation", section)
        for field, mapped in sorted(fields.items(), key=lambda item: not item[1].startswith("private.sectionActivation.")):
            if field not in positions:
                continue
            index = positions[field]
            cell = rows[index][1]
            address = f"{sheet.title}!B{index + 2}"
            path = tuple(mapped.split("."))
            self.locations[path] = f"{address} ({field})"
            failures = []
            value = self.read_value(field, mapped, cell, address, failures)
            if failures:
                if get(self.data, control) is False:
                    self.warnings.append(f"{address} ({field}): preenchimento omitido pelo seletor Não. "
                                         "Apague o valor se a seção continuar desativada.")
                else:
                    self.errors.extend(failures)
                    self.invalid.add(path)
            if value is not None:
                put(self.data, path, value)

    def read_list(self, sheet, fields, header):
        labels = [(cell.value, f"{sheet.title}!{get_column_letter(index)}1", False)
                  for index, cell in enumerate(header, start=1)]
        columns = self.read_labels(sheet, fields, labels, form=False)
        if not columns:
            return
        section = SHEET_SECTION.get(sheet.title)
        disabled = get(self.data, ("private", "sectionActivation", section)) is False
        mapped_item = next(mapped for mapped in fields.values() if not mapped.startswith("@"))
        prefix = mapped_item.rsplit("[]", 1)[0]
        for row_number, row in enumerate(sheet.iter_rows(min_row=2, max_col=len(header)), start=2):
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
            invalid = []
            parent = None
            for field, column in columns.items():
                mapped = fields[field]
                address = f"{sheet.title}!{get_column_letter(column + 1)}{row_number}"
                failures = []
                value = self.read_value(field, mapped, row[column], address, failures)
                self.errors.extend(failures)
                if mapped.startswith("@"):
                    source = JOINS[sheet.title]
                    source_sheet = PARENT_SHEETS[source]
                    matches = self.parents[source].get(value, [])
                    if len(matches) == 1:
                        parent = matches[0]
                    elif len(matches) > 1:
                        first, second = (self.location(item + ("id",)) for item in matches[:2])
                        self.errors.append(f"{address} ({field}): referência ambígua; ID duplicado em "
                                           f"{first} e {second}. Torne os IDs únicos e selecione o registro correto.")
                    elif not failures:
                        label = "campo obrigatório ausente" if value is None else "ID inexistente"
                        if value is None or source + "[].id" not in self.unread:
                            self.errors.append(f"{address} ({field}): {label}. "
                                               f"Selecione um ID existente na aba {source_sheet}.")
                    continue
                suffix = mapped.rsplit("[]", 1)[1].lstrip(".")
                key = tuple(suffix.split(".")) if suffix else ()
                locations[key] = f"{address} ({field})"
                if failures:
                    invalid.append(key)
                if value is not None:
                    if key:
                        put(record, key, value)
                    else:
                        record = value
                elif not key:
                    record = None
            if sheet.title in JOINS:
                if parent is None:
                    continue
                list_path = parent + tuple(prefix.rsplit("[].", 1)[1].split("."))
            else:
                list_path = tuple(prefix.split("."))
            if record is None:
                continue
            items = get(self.data, list_path)
            if items is None:
                owner = get(self.data, parent) if parent is not None else self.data
                items = []
                put(owner, list_path[len(parent):] if parent is not None else list_path, items)
            item_path = list_path + (len(items),)
            items.append(record)
            self.locations[item_path] = next(iter(locations.values()))
            for key, address in locations.items():
                self.locations[item_path + key] = address
            self.invalid.update(item_path + key for key in invalid)
            if prefix in PARENT_SHEETS and "id" in record:
                self.parents[prefix][record["id"]].append(item_path)

    def blocked(self, path, *, missing=False):
        pattern = path_pattern(path)
        return any(within(pattern, item) or (
            missing and within(item, pattern)) for item in self.unread) or any(
                path == item or (missing and item[:len(path)] == path) for item in self.invalid
            )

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
            elif explicit is True and not block and not self.blocked(path, missing=True):
                self.errors.append(f"{self.location(control)}: seção ativa sem campos preenchidos. "
                                   "Preencha os campos da seção e suas listas ou selecione Não.")
                self.invalid.add(path)
            elif explicit is None and not substantive:
                for key in custom:
                    self.warnings.append(f"{self.location(key)}: rótulo isolado sem conteúdo. Seção omitida.")
                content.pop(section, None)

        for index, section in enumerate(self.data["technical"].get("sections", [])):
            if (isinstance(section, str) and section in SECTIONS and section not in content
                    and not self.blocked(("content", section), missing=True)):
                address = self.location(("technical", "sections", index))
                self.warnings.append(f"{address}: seção Express solicitada sem bloco de conteúdo utilizável.")

    def check_relationships(self):
        for path, message in relationship_issues(self.data):
            source = REFERENCE_SHEETS.get(path[-1])
            if source and next(iter(FIELDS[source].values())) in self.unread:
                continue
            if "duplicado nesta lista" in message:
                index = path[-2]
                siblings = get(self.data, path[:-2])
                first = next(i for i in range(index)
                             if siblings[i].get(path[-1]) == siblings[index].get(path[-1]))
                message += f" Primeira ocorrência: {self.location(path[:-2] + (first, path[-1]))}."
            self.errors.append(f"{self.location(path)}: {message}")

    def validate(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
        for error in validator.iter_errors(self.data):
            if self.conditional_input_unread(schema, error):
                continue
            for path, message in schema_messages(error):
                if self.blocked(path, missing=error.validator in {"required", "dependentRequired"}):
                    continue
                self.errors.append(f"{self.location(path)}: {message}")

    def conditional_input_unread(self, schema_root, error):
        # O jsonschema informa o ramo avaliado. Se um seletor não pôde ser
        # lido, o ramo escolhido com os dados parciais pode ser enganoso.
        if not (self.unread or self.invalid) or not {"then", "else"}.intersection(error.absolute_schema_path):
            return False
        schema = schema_root
        instance_parts = iter(error.absolute_path)
        path = ()
        steps = iter(error.absolute_schema_path)
        for step in steps:
            while "$ref" in schema:
                schema = schema_root["$defs"][schema["$ref"].rsplit("/", 1)[-1]]
            if step in ("then", "else") and any(
                self.blocked(path + term, missing=True) for term in condition_fields(schema["if"])
            ):
                return True
            if step == "properties":
                field = next(steps)
                path += (next(instance_parts),)
                schema = schema[step][field]
            elif step == "items":
                path += (next(instance_parts),)
                schema = schema[step]
            else:
                schema = schema[step]
        return False


def condition_fields(schema, path=()):
    for field in schema.get("required", ()):
        # A presença de um objeto com propriedades já pode ser conhecida.
        if field not in schema.get("properties", {}):
            yield path + (field,)
    for field, child in schema.get("properties", {}).items():
        yield from condition_fields(child, path + (field,))
    for operator in ("allOf", "anyOf", "oneOf"):
        for child in schema.get(operator, ()):
            yield from condition_fields(child, path)
    if "not" in schema:
        yield from condition_fields(schema["not"], path)
    if path and ("const" in schema or "enum" in schema or "contains" in schema):
        yield path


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
                result.errors.append(f"{name}: aba obrigatória do modelo ausente. "
                                     "Restaure o nome original ou copie a aba do modelo oficial.")
                result.unread.update(fields.values())
                continue
            sheet = workbook[name]
            sheet.reset_dimensions()
            header = next(sheet.iter_rows(max_row=1), ())
            if any("[]" in mapped for mapped in fields.values()):
                result.read_list(sheet, fields, header)
            else:
                result.read_form(sheet, fields, header)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="planilha de entrada .xlsx")
    parser.add_argument("--output", type=Path, required=True, help="arquivo JSON interno de saída")
    parser.add_argument("--overwrite", action="store_true", help="autoriza substituir o JSON existente")
    args = parser.parse_args()
    result = Conversion()
    try:
        if args.input.suffix.lower() != ".xlsx" or args.output.suffix.lower() != ".json":
            raise CommandError("use entrada .xlsx e saída .json")
        if not args.input.is_file():
            raise CommandError("arquivo de entrada inexistente ou inacessível; confira o caminho informado em --input")
        with private_directory(args.output.parent) as output:
            try:
                exists = existing_file(output, args.output.name)
            except ValueError as error:
                raise CommandError("a saída precisa ser um arquivo regular em uma pasta privada, sem link simbólico") from error
            if exists and args.input.samefile(args.output):
                raise CommandError("a saída deve ser diferente da planilha de entrada")
            if exists and not args.overwrite:
                raise FileExistsError
            try:
                result = convert(args.input)
            except (BadZipFile, InvalidFileException, ParseError, ValueError, KeyError, TypeError, EOFError):
                result.errors.append("não foi possível ler a estrutura da planilha XLSX. Abra o arquivo no Excel ou use uma cópia do modelo oficial.")
            if not result.errors:
                payload = json.dumps(result.data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                write_file(output, args.output.name, payload.encode("utf-8"), args.overwrite, mode=0o600)
    except FileExistsError:
        result.errors.append("a saída já existe. Use --overwrite para autorizar a substituição.")
    except (CommandError, PrivateDestinationError) as error:
        result.errors.append(str(error))
    except (OSError, ValueError):
        result.errors.append("não foi possível ler a entrada ou gravar a saída. Confira os caminhos e as permissões.")

    errors = list(dict.fromkeys(result.errors))
    warnings = list(dict.fromkeys(result.warnings))
    for error in errors:
        print(f"ERRO: {error}", file=sys.stderr)
    for warning in warnings:
        print(f"AVISO: {warning}", file=sys.stderr)
    if not errors:
        print("INFO: Briefing JSON interno gerado e validado.")
    print(f"Resumo: {len(errors)} erro(s), {len(warnings)} aviso(s).",
          file=sys.stderr if errors else sys.stdout)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
