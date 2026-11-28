"""Verificações compartilhadas pelo conversor e pelo validador."""
from collections import Counter


def get(data, path, default=None):
    try:
        for part in path:
            data = data[part]
        return data
    except (KeyError, IndexError, TypeError):
        return default


def relationship_issues(data):
    def unique(path, key):
        seen = set()
        for index, item in enumerate(get(data, path, [])):
            value = item.get(key)
            if value is not None and value in seen:
                yield path + (index, key), "valor duplicado nesta lista. Use um valor único neste grupo."
            seen.add(value)

    profiles = ("content", "speakers", "profiles")
    days = ("content", "schedule", "days")
    assets_path = ("private", "assets")
    partners = ("content", "footer", "partners", "entries")
    for path, key in (
        (profiles, "id"), (days, "id"), (assets_path, "id"),
        (("content", "registration", "tickets"), "id"),
        (("content", "footer", "navigation"), "section"),
    ):
        yield from unique(path, key)
    speaker_ids = Counter(item["id"] for item in get(data, profiles, []) if "id" in item)
    for index, day in enumerate(get(data, days, [])):
        activities = days + (index, "activities")
        yield from unique(activities, "id")
        for activity_index, activity in enumerate(day.get("activities", [])):
            if "speakerId" not in activity:
                continue
            count = speaker_ids[activity["speakerId"]]
            path = activities + (activity_index, "speakerId")
            if not count:
                yield path, "ID inexistente em Perfis. Selecione um ID cadastrado nessa aba."
            elif count > 1:
                yield path, "referência ambígua por ID duplicado em Perfis. Torne os IDs únicos e selecione o perfil correto."

    assets = {item["id"]: item for item in get(data, assets_path, []) if "id" in item}
    asset_ids = Counter(item["id"] for item in get(data, assets_path, []) if "id" in item)
    for index, _ in enumerate(get(data, assets_path, [])):
        yield from unique(assets_path + (index, "publication", "variants"), "width")
    references = [(("content", "seo", "socialImageAssetId"), "imagem_social")]
    references.extend((profiles + (i, "photoAssetId"), "retrato")
                      for i, _ in enumerate(get(data, profiles, [])))
    references.extend((partners + (i, "logoAssetId"), "logo_parceiro")
                      for i, _ in enumerate(get(data, partners, [])))
    references.extend((("extraResources", i, "publicContent", "assetId"), None)
                      for i, _ in enumerate(data.get("extraResources", [])))
    for path, use in references:
        asset_id = get(data, path)
        if asset_id is None:
            continue
        asset = assets.get(asset_id)
        if asset is None:
            yield path, "ID inexistente em Arquivos. Selecione um ID cadastrado nessa aba."
        elif asset_ids[asset_id] > 1:
            yield path, "referência ambígua por ID duplicado em Arquivos. Torne os IDs únicos e selecione o arquivo correto."
        elif use is not None and asset.get("use") != use:
            yield path, f"uso do arquivo incompatível. Selecione em Arquivos um ID com uso {use}."


def schema_messages(error):
    path = tuple(error.absolute_path)
    rule = error.validator
    if rule == "required":
        for field in error.validator_value:
            if field not in error.instance:
                yield path + (field,), "campo obrigatório ausente. Preencha conforme o tipo e o exemplo do modelo."
        return
    if rule == "dependentRequired":
        for field, dependencies in error.validator_value.items():
            if field in error.instance:
                for dependency in dependencies:
                    if dependency not in error.instance:
                        yield path + (dependency,), "campo obrigatório devido ao preenchimento de outro campo. Complete os dados relacionados."
        return
    if rule == "not" and isinstance(error.instance, dict):
        forbidden = [
            field for option in error.validator_value.get("anyOf", [])
            for field in option.get("required", []) if field in error.instance
        ]
        if forbidden:
            for field in forbidden:
                yield path + (field,), "campo incompatível com as outras escolhas do briefing. Deixe-o vazio ou revise a opção que o condiciona."
            return
    if rule == "oneOf" and path[-1:] == ("price",) and isinstance(error.instance, dict):
        kind = error.instance.get("kind")
        if kind == "free" and "amountInCents" in error.instance:
            yield path + ("amountInCents",), "deixe o valor em branco para ingresso gratuito."
            return
        if kind == "paid":
            for child in error.context:
                if child.schema_path[0] == 1:
                    yield from schema_messages(child)
            return
        yield path + ("kind",), "informe o tipo de preço free ou paid."
        return
    if rule == "format":
        advice = {
            "email": "Digite um endereço como nome@example.org.",
            "uri": "Use uma URL HTTPS com domínio, sem espaços nem credenciais.",
            "date": "Use uma data de calendário válida em AAAA-MM-DD.",
            "date-time": "Use data e hora ISO com segundos e offset ou Z.",
        }
        yield path, f"formato inválido ({error.validator_value}). " + advice.get(error.validator_value, "Revise o exemplo do modelo.")
        return
    if rule == "pattern":
        key = path[-1] if path else None
        if key in {"briefingEmail", "email"}:
            yield path, "formato inválido (email). Digite um endereço como nome@example.org."
            return
        if key in {"href", "url", "site", "destination", "redirectUrl", "officialOrigin"}:
            advice = ("Use somente a origem HTTPS, como https://evento.example, sem caminho, consulta ou fragmento."
                      if key == "officialOrigin" else "Use uma URL HTTPS com domínio, sem espaços nem credenciais.")
            yield path, f"URL fora do formato aceito. {advice}"
            return
        if key in {"currency", "budgetCurrency"}:
            yield path, "código de moeda inválido. Use três letras, como BRL."
            return
    messages = {
        "type": "tipo de dado inválido.",
        "additionalProperties": "objeto contém propriedades fora do contrato.",
        "pattern": "valor fora do formato aceito pelo contrato. Siga o tipo e o exemplo do modelo.",
        "enum": "escolha um valor da lista aprovada.",
        "const": "valor incompatível com a configuração selecionada.",
        "uniqueItems": "a lista contém valores duplicados.",
        "minItems": f"informe pelo menos {error.validator_value} item(ns).",
        "maxItems": f"limite de {error.validator_value} itens excedido.",
        "minLength": "o texto está vazio ou é curto demais.",
        "maxLength": f"limite de {error.validator_value} caracteres excedido.",
        "minimum": f"informe um valor maior ou igual a {error.validator_value}.",
        "maximum": f"informe um valor menor ou igual a {error.validator_value}.",
    }
    # Não use error.message ou error.instance nos logs. Podem conter dados internos.
    yield path, messages.get(rule, "preenchimento incompatível com o contrato do briefing.")
