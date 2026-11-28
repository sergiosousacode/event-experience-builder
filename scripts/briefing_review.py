#!/usr/bin/env python3
"""Valida um briefing JSON interno para desenvolvimento ou publicação."""
import argparse
from datetime import UTC, date, datetime, time, timedelta
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from jsonschema import Draft202012Validator

from briefing_assets import inspect_assets
from briefing_publication import inspect_privacy, inspect_urls, walk
from briefing_validation import get, relationship_issues, schema_messages


SCHEMA_PATH = Path(__file__).resolve().parents[1] / "references" / "briefing-schema.json"
ORDER = ("hero", "about", "speakers", "schedule", "location", "registration", "footer")
PERIOD_DAYS = {"30 dias": 30, "60 dias": 60, "90 dias": 90}
ADAPTATION = {
    "faq", "galeria", "hospedagem_visitantes", "politica", "materiais_pos_evento",
    "depoimento", "contagem_regressiva",
}
INTL_CHECK = """
const { locale, dateStyle, hourCycle, currencies } = JSON.parse(
  require('node:fs').readFileSync(0, 'utf8')
);
let localeValid = false;
try {
  localeValid = Intl.DateTimeFormat.supportedLocalesOf([locale]).length > 0;
  new Intl.DateTimeFormat(locale, {dateStyle, timeZone: "UTC"}).format();
  new Intl.DateTimeFormat(locale, {hour: "2-digit", minute: "2-digit", hourCycle}).format();
  new Intl.Locale(locale).maximize();
} catch { localeValid = false; }
const catalog = new Set(Intl.supportedValuesOf("currency"));
const digits = currencies.map(currency => catalog.has(currency)
  ? new Intl.NumberFormat("pt-BR", {style: "currency", currency}).resolvedOptions().maximumFractionDigits
  : null);
process.stdout.write(JSON.stringify({localeValid, digits}));
"""


class Report:
    def __init__(self, publication, schema):
        self.publication = publication
        self.findings = dict()
        self.keys = {
            key for path, node in walk(schema)
            if path and path[-1] == "properties" and isinstance(node, dict)
            for key in node
        }

    def add(self, level, code, path, message):
        # Os caminhos de entrada podem ter chaves arbitrárias antes da validação.
        safe_path = ".".join(
            str(part) if isinstance(part, int) or part in self.keys else "<campo>"
            for part in path
        ) or "briefing"
        self.findings[(level, code, safe_path, message)] = None

    def error(self, code, path, message):
        self.add("ERRO", code, path, message)

    def warn(self, code, path, message):
        self.add("AVISO", code, path, message)

    def info(self, code, path, message):
        self.add("INFO", code, path, message)

    def readiness(self, code, path, message):
        (self.error if self.publication else self.warn)(code, path, message)

    def print_summary(self):
        counts = {level: 0 for level in ("ERRO", "AVISO", "INFO")}
        for level, code, path, message in self.findings:
            counts[level] += 1
            print(f"{level} [{code}] {path}: {message}")
        print(f"{counts['ERRO']} erro(s), {counts['AVISO']} aviso(s), {counts['INFO']} informação(ões).")
        return 1 if counts["ERRO"] else 0


def local_instants(day, local_time, zone):
    """Encontra os instantes válidos mesmo em transições de horário civil."""
    wall = datetime.combine(day, local_time)
    instants = set()
    for fold in (0, 1):
        instant = wall.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None) == wall:
            instants.add(instant)
    return instants


def validate_time(content, report):
    location = ("content", "event", "timing")
    timing = content["event"].get("timing")
    if not timing:
        if "schedule" in content:
            report.readiness("AGENDA_SEM_FUSO", ("content", "schedule"),
                             "programação sem data e fuso de referência exige adaptação.")
        return
    try:
        name = timing["timeZone"]
        if name not in available_timezones():
            raise ZoneInfoNotFoundError
        zone = ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        report.error("FUSO", location + ("timeZone",), "informe um fuso da base IANA.")
        return
    reference = date.fromisoformat(timing["date"])
    window = timing.get("window")
    start = end = None
    last_date = None
    if window:
        start, end = (datetime.fromisoformat(window[key]) for key in ("startsAt", "endsAt"))
        for key, instant in (("startsAt", start), ("endsAt", end)):
            if not window[key].endswith("Z") and instant.utcoffset() != instant.astimezone(zone).utcoffset():
                report.error("OFFSET", location + ("window", key), "offset incompatível com o fuso do evento.")
        if start >= end:
            report.error("CRONOLOGIA", location + ("window", "endsAt"), "o término deve ocorrer depois do início.")
        if start.astimezone(zone).date() != reference:
            report.error("CRONOLOGIA", location + ("date",), "a data deve coincidir com o início no fuso do evento.")
        last_date = end.astimezone(zone).date()

    activity_path = ("content", "schedule", "days")
    previous_day = None
    for day_index, day in enumerate(content.get("schedule", {}).get("days", [])):
        if "date" not in day:
            continue
        day_path = activity_path + (day_index,)
        day_date = date.fromisoformat(day["date"])
        if day_date < reference or last_date is not None and day_date > last_date:
            report.error("AGENDA_PERIODO", day_path + ("date",), "dia fora do período do evento.")
        if previous_day is not None and day_date < previous_day:
            report.warn("AGENDA_ORDEM", day_path + ("date",), "dia em ordem diferente da cronologia.")
        previous_day = day_date
        previous_time = None
        for index, activity in enumerate(day["activities"]):
            path = day_path + ("activities", index, "time")
            local = time.fromisoformat(activity["time"])
            instants = local_instants(day_date, local, zone)
            if not instants:
                report.error("AGENDA_HORARIO", path, "horário local inexistente na transição de fuso.")
            elif start is not None and start < end and not any(start <= item < end for item in instants):
                report.error("AGENDA_PERIODO", path, "atividade fora da janela do evento.")
            elif len(instants) > 1:
                report.warn("AGENDA_HORARIO", path, "horário ambíguo em transição de fuso. Confirme o instante pretendido.")
            if previous_time is not None and local < previous_time:
                report.warn("AGENDA_ORDEM", path, "atividade em ordem diferente da cronologia.")
            previous_time = local


def validate_formatting(commercial, technical, content, report):
    formatting = technical.get("formatting", {})
    currencies = [(("technical", "formatting", "currency"), formatting.get("currency", "BRL"))]
    if "budgetCurrency" in commercial:
        currencies.append((("private", "commercial", "budgetCurrency"), commercial["budgetCurrency"]))
    payload = {
        "locale": formatting.get("locale", "pt-BR"),
        "dateStyle": formatting.get("dateStyle"),
        "hourCycle": formatting.get("hourCycle"),
        "currencies": [value for _, value in currencies],
    }
    payload = {key: value for key, value in payload.items() if value is not None}
    try:
        run = subprocess.run(["node", "-e", INTL_CHECK], input=json.dumps(payload), text=True,
                             capture_output=True, timeout=10, check=True)
        result = json.loads(run.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        report.error("INTL", ("technical", "formatting"), "a verificação de locale e moeda exige Node.js com Intl.")
        return
    if not result["localeValid"]:
        report.error("LOCALE", ("technical", "formatting", "locale"), "locale inválido ou indisponível no Intl local.")
    for (path, _), digits in zip(currencies, result["digits"], strict=True):
        if digits is None:
            report.error("MOEDA", path, "código ausente no catálogo monetário do Intl local.")
    tickets = content.get("registration", {}).get("tickets", [])
    if result["digits"][0] not in (None, 2) and any(ticket["price"]["kind"] == "paid" for ticket in tickets):
        report.warn("MOEDA_CENTESIMOS", currencies[0][0],
                    "o Starter divide por 100 antes de formatar. Revise a precisão exibida para essa moeda.")


def redirect_target(url):
    parsed = urlsplit(url)
    try:
        port = parsed.port or 443
    except ValueError:
        return None
    return parsed.hostname, port, parsed.path or "/", parsed.query


def validate_commerce(private, technical, content, report):
    commercial = private["commercial"]
    availability = commercial["availability"]
    path = ("private", "commercial", "availability")
    start = availability.get("startsAt")
    period = availability["period"]
    if period in PERIOD_DAYS:
        if start:
            try:
                datetime.fromisoformat(start) + timedelta(days=PERIOD_DAYS[period])
            except OverflowError:
                report.error("DISPONIBILIDADE", path + ("startsAt",), "o fim contratual está fora do calendário suportado.")
            else:
                report.info("DISPONIBILIDADE", path, "janela em dias corridos a partir do início contratual.")
        else:
            report.readiness("DISPONIBILIDADE", path + ("startsAt",), "confirme o início da disponibilidade temporária.")
        action = availability["endAction"]
        if action == "arquivar":
            report.info("ENCERRAMENTO", path + ("endAction",), "prever a publicação arquivada e desativação dos CTAs.")
        elif action == "redirecionar":
            official = content["seo"].get("officialOrigin")
            if official and redirect_target(official) == redirect_target(availability["redirectUrl"]):
                report.error("ENCERRAMENTO", path + ("redirectUrl",), "o destino repete a página inicial de origem.")
    if not private["administrative"].get("updatesOwner") and (
        period == "Permanente" or availability.get("endAction") == "arquivar"
    ):
        report.readiness("RESPONSAVEL", ("private", "administrative", "updatesOwner"),
                         "indique quem responde pela manutenção ou pelo arquivamento.")
    if report.publication and not private.get("deploymentOwner"):
        report.error("RESPONSAVEL", ("private", "deploymentOwner"), "indique o responsável pela publicação.")
    if commercial["primaryAction"] == "outra":
        report.info("ADAPTACAO", ("private", "commercial", "primaryAction"),
                    "a ação editorial alternativa exige confirmação de como será implementada.")
    validate_formatting(commercial, technical, content, report)


def validate_starter(private, technical, content, resources, report):
    mode = private["commercial"]["mode"]
    requested = technical["sections"] if mode == "express" else ORDER
    visible = [section for section in requested if section != "footer" and section in content]
    if "footer" in requested and "footer" in content:
        visible.append("footer")
    report.info("ORDEM", ("technical", "sections"),
                f"ordem efetiva do Starter: {', '.join(visible) or 'nenhuma seção'}.")
    if mode == "express":
        for index, section in enumerate(requested):
            if section not in content:
                report.warn("SECAO_OCULTA", ("technical", "sections", index),
                            "seção Express solicitada sem bloco disponível.")
        if "footer" in requested and requested[-1] != "footer":
            report.warn("ORDEM", ("technical", "sections"), "o Starter renderiza o rodapé ao final.")
    if not visible:
        report.readiness("SECAO_OBRIGATORIA", ("technical", "sections"), "disponibilize ao menos uma seção.")
    for section in visible:
        report.info("NATIVO", ("content", section), "seção suportada nativamente.")
    if "timing" not in content["event"]:
        report.readiness("ADAPTACAO", ("content", "event", "timing"),
                         "projeto sem evento datado exige adaptação para o Starter.")
    for index, entry in enumerate(content.get("footer", {}).get("navigation", [])):
        if "footer" in visible and entry["section"] not in visible:
            report.warn("NAVEGACAO", ("content", "footer", "navigation", index, "section"),
                        "a seção de destino está oculta. O Starter omitirá o link.")

    kind, status = technical["kind"], technical.get("status")
    published = kind == "official" and status == "published"
    if report.publication and (kind != "official" or status not in {"published", "archived"}):
        report.error("ESTADO", ("technical", "status"), "a publicação requer conteúdo oficial publicado ou arquivado.")
    if content["seo"]["allowIndexing"] and not published:
        report.readiness("SEO", ("content", "seo", "allowIndexing"), "o Starter só indexa conteúdo oficial publicado.")
    if content["seo"].get("confirmedEventDetails") and "location" not in visible:
        finding = report.readiness if published else report.warn
        finding("SEO", ("content", "seo", "confirmedEventDetails"),
                "dados estruturados de Event exigem uma seção de localização visível.")
    if "registration" in visible and content["registration"]["status"] == "open":
        path = ("content", "registration", "status")
        if kind == "demo":
            report.info("INSCRICAO", path, "demonstração exibe um CTA interno para os ingressos.")
        elif status == "draft":
            report.info("INSCRICAO", path, "rascunho oficial mantém o CTA externo indisponível.")
        elif status == "archived":
            report.warn("INSCRICAO", path, "o Starter exibe inscrições encerradas em conteúdo arquivado.")
    primary = private["commercial"]["primaryAction"]
    target = {"inscrever": "registration", "consultar_programacao": "schedule"}.get(primary)
    if target and target not in visible and status != "archived":
        report.readiness("CTA", ("private", "commercial", "primaryAction"),
                         "a seção da ação principal está oculta. Confirme o fluxo alternativo.")
    if published:
        for section in visible:
            if content[section].get("demoNotice"):
                report.warn("CONTEUDO_DEMO", ("content", section, "demoNotice"),
                            "há um aviso de demonstração em conteúdo oficial publicado.")

    for index, resource in enumerate(resources):
        path = ("extraResources", index, "resource")
        if resource["resource"] in ADAPTATION:
            report.warn("ADAPTACAO", path, "recurso depende de adaptação de conteúdo ou layout do Starter.")
        else:
            report.warn("DESENVOLVIMENTO", path, "recurso depende de desenvolvimento ou integração adicional.")
    partners = get(content, ("footer", "partners", "entries"), [])
    if any({"category", "site", "logoAssetId"} & partner.keys() for partner in partners):
        report.warn("ADAPTACAO", ("content", "footer", "partners"),
                    "categoria, site e logotipo individuais requerem extensão. Nomes são nativos.")
    return visible, published


def selected_assets(content, resources, visible, published):
    selected = set()
    speakers = content.get("speakers", {}).get("profiles", [])
    if "speakers" in visible:
        selected.update(profile.get("photoAssetId") for profile in speakers)
    if "footer" in visible:
        selected.update(entry.get("logoAssetId")
                        for entry in get(content, ("footer", "partners", "entries"), []))
    selected.update(get(resource, ("publicContent", "assetId")) for resource in resources)
    if published:
        selected.add(content["seo"].get("socialImageAssetId"))
    selected.discard(None)
    return selected


def validate(data, schema, level, materials, as_of):
    report = Report(level == "publicacao", schema)
    inspect_privacy(data, report)
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    errors = list(validator.iter_errors(data))
    if errors:
        for error in errors:
            for path, message in schema_messages(error):
                report.error("SCHEMA", path, message)
        return report
    inspect_urls(data, report)
    for path, message in relationship_issues(data):
        report.error("VINCULO", path, message)
    private, technical, content = (data[key] for key in ("private", "technical", "content"))
    try:
        validate_time(content, report)
    except OverflowError:
        report.error("CRONOLOGIA", ("content", "event", "timing"), "conversão de fuso fora do calendário suportado.")
    validate_commerce(private, technical, content, report)
    resources = data.get("extraResources", [])
    visible, published = validate_starter(private, technical, content, resources, report)
    inspect_assets(private.get("assets", []), selected_assets(content, resources, visible, published),
                   materials, as_of, report)
    return report


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="briefing interno em JSON")
    parser.add_argument("--level", choices=("briefing", "publicacao"), default="briefing",
                        help="nível de validação (padrão: briefing)")
    parser.add_argument("--materials-dir", type=Path, help="diretório autorizado para conferência dos arquivos")
    parser.add_argument("--as-of", help="data AAAA-MM-DD para verificar validade de autorizações (padrão: UTC)")
    args = parser.parse_args()
    try:
        as_of = date.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC).date()
        if args.as_of and args.as_of != as_of.isoformat():
            raise ValueError
    except ValueError:
        print("ERRO [DATA] informe --as-of em AAAA-MM-DD.", file=sys.stderr)
        return 2
    try:
        with args.input.open(encoding="utf-8") as stream:
            data = json.load(stream, object_pairs_hook=strict_object, parse_constant=reject_constant)
    except (OSError, ValueError, RecursionError):
        print("ERRO [ENTRADA] arquivo JSON ilegível, inválido ou com propriedades duplicadas.", file=sys.stderr)
        return 2
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        return validate(data, schema, args.level, args.materials_dir, as_of).print_summary()
    except RecursionError:
        print("ERRO [ENTRADA] o JSON excede a profundidade suportada.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
