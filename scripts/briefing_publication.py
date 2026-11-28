"""Política de elegibilidade e inspeção de privacidade do briefing v1."""
import re
from urllib.parse import parse_qsl, unquote, urlsplit

from briefing_validation import get


# Caminhos de folhas. "*" representa somente índices de listas. A presença
# aqui indica elegibilidade técnica, sujeita à autorização e revisão editorial.
PUBLIC_FIELDS = frozenset("""
private.commercial.mode
technical.starterSchemaVersion technical.kind technical.status
technical.heroVariant technical.sections.* technical.theme.background
technical.theme.surface technical.theme.text technical.theme.muted
technical.theme.accent technical.theme.onAccent technical.theme.line
technical.theme.displayFont technical.theme.sectionSpace
technical.formatting.locale technical.formatting.currency
technical.formatting.dateStyle technical.formatting.hourCycle
content.event.title content.event.edition content.event.description
content.event.format content.event.city.name content.event.city.region
content.event.city.country content.event.onlineLabel content.event.timing.date
content.event.timing.timeZone content.event.timing.window.startsAt
content.event.timing.window.endsAt
content.hero.exploreLabel content.hero.scheduleLabel
content.about.label content.about.title content.about.titleAccent
content.about.demoNotice content.about.introduction content.about.purpose
content.about.pillars.*.title content.about.pillars.*.description
content.speakers.title content.speakers.intro content.speakers.demoNotice
content.speakers.profiles.*.id content.speakers.profiles.*.name
content.speakers.profiles.*.specialty content.speakers.profiles.*.bio
content.speakers.profiles.*.initials content.speakers.profiles.*.links.*.label
content.speakers.profiles.*.links.*.href
content.schedule.title content.schedule.dayPickerLabel content.schedule.demoNotice
content.schedule.activityLabels.talk content.schedule.activityLabels.workshop
content.schedule.activityLabels.break content.schedule.days.*.id
content.schedule.days.*.date content.schedule.days.*.label
content.schedule.days.*.activities.*.id content.schedule.days.*.activities.*.time
content.schedule.days.*.activities.*.kind content.schedule.days.*.activities.*.title
content.schedule.days.*.activities.*.description content.schedule.days.*.activities.*.speakerId
content.location.title content.location.demoNotice content.location.venue
content.location.address content.location.access content.location.mapCaption
content.location.directions.label content.location.directions.note
content.location.details.*.title content.location.details.*.description
content.registration.title content.registration.headline content.registration.description
content.registration.ticketHeading content.registration.freeLabel content.registration.status
content.registration.statusLabels.open content.registration.statusLabels.soon
content.registration.statusLabels.closed content.registration.statusLabels.sold-out
content.registration.ctaLabel content.registration.demoNotice content.registration.destination
content.registration.tickets.*.id content.registration.tickets.*.name
content.registration.tickets.*.description content.registration.tickets.*.price.kind
content.registration.tickets.*.price.amountInCents
content.footer.contact.heading content.footer.contact.organization
content.footer.contact.email content.footer.contact.phone.label
content.footer.contact.phone.number content.footer.contact.note
content.footer.backToTopLabel content.footer.copyrightYear
content.footer.navigation.*.section content.footer.navigation.*.label
content.footer.social.heading content.footer.social.links.*.label content.footer.social.links.*.href
content.footer.partners.heading content.footer.partners.entries.*.name
content.footer.developmentCredit.enabled content.footer.developmentCredit.prefix
content.footer.developmentCredit.link.label content.footer.developmentCredit.link.href
content.seo.allowIndexing content.seo.officialOrigin content.seo.confirmedEventDetails
private.assets.*.publication.path private.assets.*.publication.alt
private.assets.*.publication.width private.assets.*.publication.height
private.assets.*.publication.variants.*.path private.assets.*.publication.variants.*.width
""".split())

EXTENSION_FIELDS = frozenset("""
extraResources.*.publicContent.title extraResources.*.publicContent.text
extraResources.*.publicContent.url content.footer.partners.entries.*.category
content.footer.partners.entries.*.site private.assets.*.publication.credit
""".split())

INTERNAL_REFERENCES = frozenset("""
content.speakers.profiles.*.photoAssetId content.seo.socialImageAssetId
content.footer.partners.entries.*.logoAssetId extraResources.*.publicContent.assetId
""".split())

SECRET = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|"
    r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\b(?:gh[pousr]_|github_pat_|sk_(?:live|test)_|"
    r"xox[baprs]-|sk-proj-|AIza)[A-Za-z0-9_-]{12,}|\bsk-[A-Za-z0-9]{20,}|"
    r"\beyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{8,}\b|"
    r"\b(?:authorization\s*[:=]\s*)?(?:bearer|basic)\s+[A-Za-z0-9+/_=.~-]{10,}|"
    r'''\b(?:senha|password|passwd|pwd|token|api[_ -]?key|secret|client[_ -]?secret|'''
    r'''chave[_ -]?(?:privada|secreta|de api))\s*["']?\s*[:=]\s*["']?[^\s"'<>,]{3,}''',
    re.IGNORECASE,
)
SECRET_KEY = re.compile(
    r"^(?:password|passwd|pwd|senha|token|accessToken|api[-_]?key|private[-_]?key|secret|client[-_]?secret)$",
    re.IGNORECASE,
)
URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s<>\"']+")
SENSITIVE_QUERY = re.compile(
    r"^(?:x-amz-.+|x-goog-.+|awsaccesskeyid|googleaccessid|key-pair-id|signature|sig|"
    r"policy|pass(?:word|wd)?|pwd|senha|[\w-]*token|api[-_]?key|client[-_]?secret|"
    r"access[-_]?key|credential|authorization|code)$",
    re.IGNORECASE,
)
PUBLIC_BRANCH_FIELDS = PUBLIC_FIELDS | EXTENSION_FIELDS | INTERNAL_REFERENCES
PRIVATE_KEYS = {
    "private", "administrative", "commercial", "clientName", "projectId", "briefingOwner",
    "briefingEmail", "briefingPhone", "publicationApprover", "updatesOwner", "internalNotes",
    "budgetInCents", "budgetCurrency", "availability", "outOfScope", "deliveryDate", "scope",
    "deploymentEnvironment", "deploymentOwner", "brandRestrictions", "sectionActivation",
    "assets", "authorization", "authorizationEvidence", "source", "internalRequirement",
}
URL_FIELDS = {"href", "url", "site", "officialOrigin", "redirectUrl", "destination", "source"}


def walk(data, path=()):
    yield path, data
    if isinstance(data, dict):
        for key, value in data.items():
            yield from walk(value, path + (key,))
    elif isinstance(data, list):
        for index, value in enumerate(data):
            yield from walk(value, path + (index,))


def path_pattern(path):
    return ".".join("*" if isinstance(part, int) else part for part in path)


def public_branch(path):
    return path[0] == "content" or (
        path[0] == "extraResources" and path[2:3] == ("publicContent",)
    )


def secret_present(text):
    decoded = unquote(text)
    if SECRET.search(decoded):
        return True
    for match in URL.finditer(text):
        try:
            url = urlsplit(match.group())
        except ValueError:
            continue
        if url.username is not None or url.password is not None:
            return True
        for parameters in (url.query, url.fragment):
            for key, value in parse_qsl(parameters, keep_blank_values=True):
                if value and SENSITIVE_QUERY.fullmatch(key):
                    return True
    return False


def inspect_privacy(data, report):
    admin = get(data, ("private", "administrative"), {})
    commerce = get(data, ("private", "commercial"), {})
    admin = admin if isinstance(admin, dict) else {}
    commerce = commerce if isinstance(commerce, dict) else {}
    sensitive = [admin.get("internalNotes"), commerce.get("outOfScope"), commerce.get("postEventPlan")]
    sensitive += [get(data, ("private", field)) for field in ("brandRestrictions", "deploymentEnvironment")]
    for path, value in walk(data):
        if path and isinstance(value, str):
            pattern = path_pattern(path)
            if pattern in {"private.assets.*.authorizationEvidence", "extraResources.*.internalRequirement"}:
                sensitive.append(value)
            if pattern == "private.assets.*.source" and len(value) >= 8:
                sensitive.append(value)
    private_texts = {value.strip().casefold() for value in sensitive
                     if isinstance(value, str) and len(value.strip()) >= 8}
    contacts = {
        public_path: admin[key].strip().casefold()
        for public_path, key in (
            ("content.footer.contact.email", "briefingEmail"),
            ("content.footer.contact.phone.number", "briefingPhone"),
        )
        if isinstance(admin.get(key), str) and len(admin[key].strip()) >= 8
    }

    for path, value in walk(data):
        if not path:
            continue
        pattern = path_pattern(path)
        key = path[-1]
        if isinstance(key, str) and (secret_present(key) or SECRET_KEY.fullmatch(key)):
            report.error("SEGREDO", path[:-1], "possível credencial em uma propriedade.")
        if public_branch(path):
            forbidden_key = isinstance(key, str) and key in PRIVATE_KEYS
            unknown_leaf = not isinstance(value, (dict, list)) and pattern not in PUBLIC_BRANCH_FIELDS
            if forbidden_key or unknown_leaf:
                report.error("PRIVACIDADE", path, "propriedade fora da lista de elegibilidade do bloco público.")
        if not isinstance(value, str):
            continue
        if secret_present(value):
            report.error("SEGREDO", path, "possível credencial, chave privada ou URL assinada.")
        if public_branch(path):
            normalized = value.strip().casefold()
            if any(text in normalized for text in private_texts):
                report.error("PRIVACIDADE", path, "texto público contém informação identificada em campo interno.")
            for public_path, contact in contacts.items():
                if normalized == contact and pattern == public_path:
                    report.warn("PRIVACIDADE", path, "confirme a autorização para publicar o contato administrativo.")
                elif contact in normalized:
                    report.error("PRIVACIDADE", path, "contato administrativo encontrado fora do campo público de contato.")


def inspect_urls(data, report):
    for path, value in walk(data):
        if not path or path[-1] not in URL_FIELDS or not isinstance(value, str):
            continue
        if path[-1] == "source" and "://" not in value:
            continue
        try:
            url = urlsplit(value)
            valid = (url.scheme == "https" and bool(url.hostname) and url.username is None
                     and url.password is None and url.port != 0 and not url.netloc.endswith(":"))
        except ValueError:
            valid = False
        if not valid:
            report.error("URL", path, "use uma URL HTTPS válida, sem credenciais e com porta válida.")


def asset_selection(content, resources, visible, published):
    """Distingue os vínculos nativos das referências para extensões."""
    native = set()
    if "speakers" in visible:
        native.update(profile.get("photoAssetId")
                      for profile in get(content, ("speakers", "profiles"), []))
    if published:
        native.add(content["seo"].get("socialImageAssetId"))
    extensions = {get(resource, ("publicContent", "assetId")) for resource in resources}
    if "footer" in visible:
        extensions.update(entry.get("logoAssetId")
                          for entry in get(content, ("footer", "partners", "entries"), []))
    return native - {None}, extensions - {None}
