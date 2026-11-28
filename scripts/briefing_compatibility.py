"""Compatibilidade com o Starter v1 e encaminhamento de decisões de escopo."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from briefing_validation import get


PERIOD_DAYS = {"30 dias": 30, "60 dias": 60, "90 dias": 90}
COMMERCIAL = ("private", "commercial")
AVAILABILITY = COMMERCIAL + ("availability",)

# Cada entrada informa a classificação em Express, a classificação em
# Premium e o trabalho necessário. Os códigos descrevem capacidade técnica.
RESOURCE_MATRIX = {
    "faq": ("EXTENSAO_VISUAL", "EXTENSAO_VISUAL", "Componha a seção de perguntas e respostas em Theme e Content"),
    "galeria": ("EXTENSAO_VISUAL", "EXTENSAO_VISUAL", "Implemente a galeria e valide imagens, navegação e acessibilidade"),
    "depoimento": ("EXTENSAO_VISUAL", "EXTENSAO_VISUAL", "Componha um bloco editorial com conteúdo e permissões aprovados"),
    "hospedagem_visitantes": ("EXTENSAO_VISUAL", "EXTENSAO_VISUAL", "Componha o guia de hospedagem. Confirme separadamente qualquer integração de reservas"),
    "materiais_pos_evento": ("EXTENSAO_VISUAL", "EXTENSAO_VISUAL", "Componha a área de materiais e confirme datas de acesso, retenção e permissões"),
    "politica": ("ADAPTACAO_ESTRUTURAL", "ADAPTACAO_ESTRUTURAL", "Defina onde publicar a política e ajuste rotas e navegação se for preciso uma página dedicada"),
    "contagem_regressiva": ("EXTENSAO_VISUAL", "EXTENSAO_VISUAL", "Implemente o contador e seu estado final. Confirme o instante-alvo e o fuso"),
    "transmissao": ("ADAPTACAO_ESTRUTURAL", "ADAPTACAO_ESTRUTURAL", "Se houver player incorporado, defina provedor, fallback, acessibilidade e requisitos de privacidade"),
    "analytics": ("INFRAESTRUTURA_ADICIONAL", "INFRAESTRUTURA_ADICIONAL", "Avalie provedor, coleta, consentimento e configuração de implantação"),
    "pagamento": ("INFRAESTRUTURA_ADICIONAL", "INFRAESTRUTURA_ADICIONAL", "Para pagamento integrado, defina provedor, backend, confirmação e registro das transações"),
    "formulario": ("INFRAESTRUTURA_ADICIONAL", "INFRAESTRUTURA_ADICIONAL", "Para formulário persistente, defina serviço ou backend com validação e banco de dados ou armazenamento gerenciado"),
    "painel": ("INFRAESTRUTURA_ADICIONAL", "INFRAESTRUTURA_ADICIONAL", "Defina backend ou CMS gerenciado, autenticação, autorização e armazenamento dos dados"),
    "outro": ("REVISAO_COMERCIAL", "REVISAO_COMERCIAL", "Confirme a entrega e classifique a implementação em revisão humana"),
}

LINK_CANDIDATES = {"pagamento", "formulario", "transmissao"}


def inspect_sections(data, report):
    """Explica conflitos de ativação inclusive quando o Schema os rejeita."""
    activation = get(data, ("private", "sectionActivation"))
    content = get(data, ("content",))
    if not isinstance(activation, dict) or not isinstance(content, dict):
        return
    for section in ("about", "speakers", "schedule", "location", "registration", "footer"):
        if activation.get(section) is False and section in content:
            report.error("SECAO_DESATIVADA", ("content", section),
                         "bloco preenchido com seletor desativado. Ative a seção ou retire o bloco da versão de trabalho.")
        elif activation.get(section) is True and section not in content:
            report.error("SECAO_SEM_CONTEUDO", ("content", section),
                         "seção ativada sem bloco. Complete os dados ou desative o seletor.")


def inspect_compatibility(private, technical, content, resources, visible, report):
    commercial = private["commercial"]
    mode = commercial["mode"]
    mode_index = 0 if mode == "express" else 1
    if mode == "express":
        report.info("CONFIGURAVEL", ("technical", "sections"),
                    "ordem das seções, variante do hero e tokens previstos são configuráveis em Express.")
        for section in ("hero", "about", "speakers", "schedule", "location", "registration", "footer"):
            if section in content and section not in visible:
                report.warn("SECAO_DESATIVADA", ("content", section),
                            "bloco preenchido fora da seleção Express. Inclua a seção ou confirme a omissão no site.")
    else:
        report.info("CONFIGURAVEL", ("private", "commercial", "mode"),
                    "Premium usa as seções disponíveis na ordem do Starter e personalização por Theme.")

    if "timing" not in content["event"]:
        report.warn("ADAPTACAO_ESTRUTURAL", ("content", "event", "timing"),
                    "defina uma estrutura sem fases de evento e ajuste navegação e SEO com revisão humana.")
    if "footer" in visible and any(
        {"category", "site", "logoAssetId"} & partner.keys()
        for partner in get(content, ("footer", "partners", "entries"), [])
    ):
        path = ("content", "footer", "partners")
        report.warn("EXTENSAO_VISUAL", path, "implemente a apresentação dos dados individuais dos parceiros.")
        report.warn("REVISAO_COMERCIAL", path, "confirme a extensão de parceiros e os critérios de aceite.")

    registration = content.get("registration", {})
    if "registration" in visible and registration.get("destination"):
        report.info("CONFIGURAVEL", ("content", "registration", "destination"),
                    "destino HTTPS configurado como link externo de inscrição. A operação e os dados ficam no destino.")

    review = f"Confirme inclusão, entregáveis e aceite no modelo {mode.title()} com o responsável comercial. "
    if mode == "express":
        review += "Avalie manter os recursos do template ou aprovar um complemento."
    else:
        review += "Verifique se a personalização solicitada consta no escopo negociado."
    if commercial["primaryAction"] == "outra":
        report.warn("REVISAO_COMERCIAL", COMMERCIAL + ("primaryAction",),
                    "defina a jornada da ação principal e valide a entrega com o responsável.")
    for index, resource in enumerate(resources):
        name = resource["resource"]
        path = ("extraResources", index, "resource")
        rule = RESOURCE_MATRIX[name]
        category, guidance = rule[mode_index], rule[2]
        has_url = bool(get(resource, ("publicContent", "url")))
        if has_url:
            report.info("CONFIGURAVEL", ("extraResources", index, "publicContent", "url"),
                        "URL declarada como referência ou destino externo. Confirme a apresentação no site.")
        if name in LINK_CANDIDATES and has_url and not resource.get("internalRequirement"):
            category = "CONFIGURAVEL"
            guidance = "Avalie um link externo para este recurso. Confirme a posição do CTA e se a entrega se limita ao encaminhamento"
        if name == "formulario" and commercial["projectType"] == "Casamento":
            guidance += ". Para RSVP, confirme convite, acompanhantes, acesso às respostas e retenção"
        if name == "contagem_regressiva" and not get(content, ("event", "timing", "window", "startsAt")):
            guidance += ". Confirme um instante de início antes de implementar a contagem"
        guidance += "."
        if category != "REVISAO_COMERCIAL":
            finding = report.info if category == "CONFIGURAVEL" else report.warn
            finding(category, path, guidance)
            report.warn("REVISAO_COMERCIAL", path, review)
            # Mantém os códigos anteriores para consumidores do diagnóstico.
            if category == "EXTENSAO_VISUAL" or name == "politica":
                report.warn("ADAPTACAO", path, "recurso depende de adaptação de conteúdo ou layout do Starter.")
            elif category != "CONFIGURAVEL":
                report.warn("DESENVOLVIMENTO", path, "recurso depende de desenvolvimento ou integração adicional.")
        else:
            report.warn(category, path, f"{guidance} {review}")

    inspect_lifecycle(commercial, technical, content, resources, visible, report)


def inspect_lifecycle(commercial, technical, content, resources, visible, report):
    availability = commercial["availability"]
    period, start = availability["period"], availability.get("startsAt")
    action = availability.get("endAction")
    timing = content["event"].get("timing")
    if period == "Permanente":
        report.info("CONFIGURAVEL", AVAILABILITY + ("period",),
                    "disponibilidade permanente requer manutenção contínua. Para evento datado, revise CTAs e conteúdo após o término.")
    elif action == "arquivar":
        report.info("CONFIGURAVEL", AVAILABILITY + ("endAction",),
                    "planeje exportar a versão arquivada, encerrar CTAs e confirmar quais materiais ficam acessíveis.")
    else:
        report.info("INFRAESTRUTURA_ADICIONAL", AVAILABILITY + ("endAction",),
                    "configure a desativação ou o redirecionamento na hospedagem e defina quem executará a transição.")
    if (period == "Permanente" and timing and "registration" in visible
            and get(content, ("registration", "status")) == "open" and technical.get("status") != "archived"):
        report.warn("REVISAO_COMERCIAL", AVAILABILITY,
                    "evento datado com inscrição aberta em site permanente. Agende a revisão e o fechamento do CTA.")
    if action in {"desativar", "redirecionar"} and any(
        resource["resource"] == "materiais_pos_evento" for resource in resources
    ):
        report.warn("REVISAO_COMERCIAL", AVAILABILITY + ("endAction",),
                    "há materiais pós-evento previstos. Confirme o prazo de acesso e um destino após o encerramento.")
    if commercial.get("postEventPlan"):
        report.info("REVISAO_COMERCIAL", COMMERCIAL + ("postEventPlan",),
                    "concilie o plano registrado com a ação de encerramento, o acesso e o responsável pela transição.")

    if not start or not timing:
        return
    window = timing.get("window", {})
    try:
        contracted_start = datetime.fromisoformat(start)
        if window:
            event_start = datetime.fromisoformat(window["startsAt"])
            event_end = datetime.fromisoformat(window["endsAt"])
        else:
            zone = ZoneInfo(timing["timeZone"])
            event_date = date.fromisoformat(timing["date"])
            event_start = datetime.combine(event_date, time.min, zone)
            event_end = datetime.combine(event_date + timedelta(days=1), time.min, zone)
        contracted_end = (contracted_start + timedelta(days=PERIOD_DAYS[period])
                          if period in PERIOD_DAYS else None)
        # Compare instantes também quando ambos os horários têm offsets diferentes.
        if contracted_start.astimezone(UTC) > event_start.astimezone(UTC):
            report.readiness("REVISAO_COMERCIAL", AVAILABILITY + ("startsAt",),
                             "disponibilidade começa após o início do evento. Antecipe a abertura ou confirme uma entrega pós-evento.")
        if contracted_end and contracted_end.astimezone(UTC) < event_end.astimezone(UTC):
            report.readiness("REVISAO_COMERCIAL", AVAILABILITY,
                             "janela contratual termina antes do fim do evento. Reveja o prazo e o acionamento do encerramento.")
        if contracted_end and contracted_end.astimezone(UTC) <= event_end.astimezone(UTC) and action == "arquivar":
            report.warn("REVISAO_COMERCIAL", AVAILABILITY + ("endAction",),
                        "o arquivamento está previsto até o término do evento. Confirme quando publicar a versão pós-evento.")
    except (OverflowError, ZoneInfoNotFoundError, ValueError):
        # O validador de calendário já informa os valores inviáveis.
        return
