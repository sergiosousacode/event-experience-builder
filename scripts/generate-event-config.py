#!/usr/bin/env python3
"""Gera EventConfig e publica localmente apenas as imagens raster selecionadas."""
import argparse
from contextlib import ExitStack
from datetime import UTC, date, datetime
from fcntl import LOCK_EX, flock
from io import BytesIO
import json
import os
from pathlib import Path
import sys

from PIL import Image

from briefing_assets import (
    image_inventory, image_size, inspect_authorization, is_image_asset, material_file, publication_file,
)
from briefing_publication import PUBLIC_FIELDS, asset_selection
from briefing_review import Report, SCHEMA_PATH, reject_constant, strict_object, validate
from client_files import directory, ensure_name_case, inside, open_root, read_file, write_file
from event_config_update import (
    PREFIX, SUFFIX, GenerationError, backup, make_plan, optional_content, print_plan,
    private_state, remember, restore, save_plan, state_name, status_of,
)


MISSING = object()
PUBLIC_PATHS = [tuple(field.split(".")) for field in PUBLIC_FIELDS]
PUBLIC_BRANCHES = {path[:index] for path in PUBLIC_PATHS for index in range(len(path) + 1)}


def project(value, path=()):
    if path not in PUBLIC_BRANCHES:
        return MISSING
    if isinstance(value, dict):
        fields = ((key, project(item, path + (key,))) for key, item in value.items())
        return {key: item for key, item in fields if item is not MISSING}
    if isinstance(value, list):
        items = (project(item, path + ("*",)) for item in value)
        return [item for item in items if item is not MISSING]
    return value


def image_bytes(root, destination, expected=None, source=None):
    with publication_file(root, destination, source) as stream:
        data = stream.read()
    width, height = image_size(BytesIO(data), destination, native=True)
    if expected is not None and (width, height) != expected:
        raise GenerationError("dimensões da imagem divergem dos dados declarados")
    return data, width, height


def resolve_image(asset, root, schema, as_of, portrait):
    if root is None:
        raise GenerationError("diretório de materiais indisponível")
    authorization = Report(True, schema)
    inspect_authorization(asset, (), True, as_of, authorization)
    if authorization.findings:
        raise GenerationError("ativo sem registro válido de autorização ou caminho publicado")
    publication = project(asset["publication"], ("private", "assets", "*", "publication"))
    path = publication["path"]
    expected = ((publication["width"], publication["height"])
                if "width" in publication else None)
    blob, width, height = image_bytes(root, path, expected, source=asset["source"])
    payload = {path: blob}
    if not portrait:
        return {"path": path, "alt": publication["alt"]}, payload

    photo = {"src": path, "alt": publication["alt"], "width": width, "height": height}
    variants = []
    for variant in publication.get("variants", []):
        variant_path = variant["path"]
        blob, variant_width, variant_height = image_bytes(root, variant_path)
        if variant_width != variant["width"] or abs(variant_height - variant_width * height / width) > 1:
            raise GenerationError("largura ou proporção incorreta em variante")
        payload[variant_path] = blob
        variants.append({"src": variant_path, "width": variant_width})
    if variants:
        photo["variants"] = variants
    return photo, payload


def build_config(data, schema, root, publication, as_of, report):
    filtered = project(data)
    technical = filtered["technical"]
    sections = filtered["content"]
    event = sections.pop("event")
    event.update(event.pop("timing"))
    kind = technical["kind"]
    status = technical.get("status")
    if kind == "demo":
        event.setdefault("window", None)
        for day in sections.get("schedule", {}).get("days", []):
            day.setdefault("date", None)
    mode = filtered["private"]["commercial"]["mode"]
    experience = {"mode": mode}
    if mode == "express":
        experience.update(hero=technical["heroVariant"], sections=technical["sections"])
        if "theme" in technical:
            experience["theme"] = technical["theme"]
        visible = set(technical["sections"])
        profiles = sections.get("speakers")
        for section in ("about", "speakers", "schedule", "location", "registration", "footer"):
            if section not in visible:
                sections.pop(section, None)
        if profiles is not None and "speakers" not in visible and "schedule" in sections:
            speaker_ids = {activity["speakerId"]
                           for day in sections["schedule"]["days"] for activity in day["activities"]
                           if "speakerId" in activity}
            if speaker_ids:
                profiles["profiles"] = [profile for profile in profiles["profiles"] if profile["id"] in speaker_ids]
                sections["speakers"] = profiles

    config = {"schemaVersion": technical["starterSchemaVersion"], "kind": kind,
              "experience": experience, "details": event, "content": sections}
    if kind == "official":
        config["status"] = status if publication else "draft"
    if "formatting" in technical:
        config["formatting"] = technical["formatting"]
    seo = sections.pop("seo")
    config["seo"] = seo if publication and status == "published" else {"allowIndexing": False}
    if not config["seo"].get("confirmedEventDetails"):
        config["seo"].pop("confirmedEventDetails", None)
    if "about" in sections:
        sections["about"].setdefault("pillars", [])
    if "footer" in sections:
        footer = sections["footer"]
        footer.setdefault("navigation", [])
        if "partners" in footer:
            partners = footer["partners"]
            partners["names"] = [entry["name"] for entry in partners.pop("entries")]
    if "registration" in sections:
        registration = sections["registration"]
        destination = registration.pop("destination", None)
        if not publication or status == "archived":
            if registration["status"] == "open":
                registration["status"] = "closed"
        elif destination and registration["status"] == "open" and (
            mode == "premium" or "registration" in experience["sections"]
        ):
            config["registrationDestination"] = destination

    assets = {asset["id"]: asset for asset in data["private"].get("assets", [])}
    visible = experience["sections"] if mode == "express" else sections
    native, extensions = asset_selection(data["content"], data.get("extraResources", []),
                                         visible, publication and status == "published")
    published_assets = set()
    images = {}
    registered, found = image_inventory(assets.values(), root)

    for index, asset in enumerate(assets.values()):
        if asset["id"] in native:
            continue
        if asset["id"] in extensions or asset["use"] in {"hero", "logo_evento", "logo_parceiro", "galeria"}:
            report.info("ATIVO_EXTENSAO", ("private", "assets", index),
                        "imagem fora da projeção nativa. Use somente em uma extensão aprovada.")
        elif is_image_asset(asset):
            report.info("ATIVO_FORA_ESCOPO", ("private", "assets", index),
                        "imagem sem referência nativa ativa neste modo de geração.")

    def assign(target, field, asset_id, portrait, path):
        try:
            attributes, payload = resolve_image(assets[asset_id], root, schema, as_of, portrait)
        except (OSError, ValueError, SyntaxError, EOFError,
                Image.DecompressionBombError, Image.DecompressionBombWarning):
            finding = report.error if publication else report.warn
            finding("ATIVO", path, "imagem omitida. Confira autorização, material local e formato raster.")
            return
        target[field] = attributes
        images.update(payload)
        published_assets.add(asset_id)

    if "speakers" in sections and "speakers" in visible:
        for index, profile in enumerate(data["content"]["speakers"]["profiles"]):
            asset_id = profile.get("photoAssetId")
            if asset_id:
                assign(sections["speakers"]["profiles"][index], "photo", asset_id, True,
                       ("content", "speakers", "profiles", index, "photoAssetId"))
    asset_id = data["content"]["seo"].get("socialImageAssetId")
    if asset_id in native:
        assign(config["seo"], "socialImage", asset_id, False, ("content", "seo", "socialImageAssetId"))
    extension_images = sum(asset_id in extensions and asset_id not in native
                           and is_image_asset(asset) for asset_id, asset in assets.items())
    report.info("IMAGENS", (), f"{registered} registro(s), {found} encontrado(s) em materiais, "
                f"{len(native)} selecionado(s) para o EventConfig, "
                f"{registered - len(published_assets)} ignorado(s) pelo gerador "
                f"({extension_images} com referência explícita em extensão).")
    return config, images


def serialize(config):
    payload = json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False)
    for character in "<>&\u2028\u2029":
        payload = payload.replace(character, f"\\u{ord(character):04x}")
    return PREFIX + payload.encode("utf-8") + SUFFIX


def image_destinations(root, images):
    pending = {}
    for path, data in images.items():
        *folders, name = path[1:].split("/")
        try:
            with directory(root, ("public", *folders), check_case=True) as parent:
                ensure_name_case(parent, name)
                if read_file(parent, name) != data:
                    raise GenerationError(f"já existe um ativo diferente no destino público {path}")
        except FileNotFoundError:
            pending[path] = data
        except GenerationError:
            raise
        except (ValueError, NotADirectoryError) as error:
            raise GenerationError(f"destino público {path} conflita com um nome, tipo ou link existente") from error
    return pending, len(images) - len(pending)


def install(root, current, candidate, pending):
    with ExitStack() as stack:
        content = stack.enter_context(directory(root, ("src", "content"), create=True, check_case=True))
        ensure_name_case(content, "event.ts")
        created = []
        try:
            for path, data in pending.items():
                *folders, name = path[1:].split("/")
                parent = stack.enter_context(directory(root, ("public", *folders), create=True, check_case=True))
                ensure_name_case(parent, name)
                write_file(parent, name, data, durable=True)
                created.append((parent, name))
            if candidate != current:
                write_file(content, "event.ts", candidate, overwrite=current is not None,
                           durable=True, expected=current)
        except (OSError, ValueError, KeyboardInterrupt):
            # Uma interrupção após a troca não deve remover imagens da configuração instalada.
            if candidate == current or optional_content(root) != candidate:
                for parent, name in reversed(created):
                    os.unlink(name, dir_fd=parent)
            raise
    return len(created)


def regenerate(args, state_parent, config, images):
    preview = args.dry_run or args.prepare
    candidate = serialize(config)
    with open_root(args.site_dir) as root:
        if not preview:
            flock(root, LOCK_EX)
        current = optional_content(root)
        with private_state(state_parent, args.site_dir) as state:
            status = status_of(state, current)
        plan = make_plan(args.site_dir, current, candidate, config, images, status)
        if preview or current is not None:
            print_plan(plan)
        if preview:
            conflict = None
            try:
                pending, reused = image_destinations(root, images)
                print(f"Imagens previstas: {len(pending)} nova(s), {reused} reutilizada(s).")
            except (GenerationError, OSError) as error:
                conflict = str(error) if isinstance(error, GenerationError) else "acesso inseguro aos destinos públicos"
                plan["conflito_imagens"] = conflict
            if args.prepare:
                with private_state(state_parent, args.site_dir, create=True) as state:
                    name = save_plan(state, candidate, plan)
                print(f"Candidata e comparação privadas: {state_parent / state_name(args.site_dir) / name}")
            if conflict:
                raise GenerationError(conflict)
            if status == "revisao-humana":
                print("Configuração fora do histórico. Revise manualmente antes de integrar a candidata.")
            elif status == "starter-v1":
                print("Demonstração original do Starter v1.0.0. Confira a candidata antes de substituir.")
            return None

        if args.adopt:
            if current != candidate:
                raise GenerationError("a configuração atual difere da geração deste briefing. Adoção indisponível")
            with private_state(state_parent, args.site_dir, create=True) as state:
                remember(state, current)
            print("Configuração idêntica registrada no histórico privado.")
            return None

        if status == "revisao-humana":
            raise GenerationError("event.ts fora do histórico ou com personalizações. Use --prepare e revise manualmente")
        if args.apply is not None and args.apply != plan["token"]:
            raise GenerationError("a configuração atual, a candidata ou os materiais mudaram. Revise um novo plano")
        pending, reused = image_destinations(root, images)
        if current is not None and args.apply is None:
            if args.overwrite and current == candidate and not pending:
                return 0, reused
            raise GenerationError("event.ts já existe. Revise com --prepare e autorize com --apply TOKEN")
        with private_state(state_parent, args.site_dir, create=True) as state:
            if current is not None and current != candidate:
                backup_id = backup(state, current, candidate)
                print(f"Backup privado: {backup_id}", flush=True)
            remember(state, candidate)
            copied = install(root, current, candidate, pending)
        return copied, reused


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="briefing JSON privado")
    parser.add_argument("--site-dir", required=True, type=Path, help="diretório site existente")
    parser.add_argument("--materials-dir", type=Path, help="raiz privada de materiais")
    parser.add_argument("--mode", choices=("desenvolvimento", "publicacao"), default="desenvolvimento")
    parser.add_argument("--as-of", type=date.fromisoformat, help="data de avaliação das autorizações, igual ou posterior a hoje em UTC")
    parser.add_argument("--state-dir", type=Path, help="pasta privada existente para histórico e relatórios")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--dry-run", action="store_true", help="compara sem gravar arquivos")
    actions.add_argument("--prepare", action="store_true", help="salva candidata e comparação na área privada")
    actions.add_argument("--apply", metavar="TOKEN", help="aplica a candidata revisada para o estado atual")
    actions.add_argument("--adopt", action="store_true", help="registra uma geração anterior idêntica, sem gravar no site")
    actions.add_argument("--rollback", metavar="ID", help="restaura o backup indicado se o site continua na versão esperada")
    actions.add_argument("--overwrite", action="store_true", help="opção legada aceita em geração inicial ou reuso idêntico")
    args = parser.parse_args()
    if not args.input and not (args.rollback and args.state_dir):
        parser.error("informe --input ou use --rollback com --state-dir")
    state_parent = args.state_dir or args.input.parent
    publication = args.mode == "publicacao"
    today = datetime.now(UTC).date()
    as_of = args.as_of or today
    try:
        if args.rollback:
            with open_root(args.site_dir) as root:
                flock(root, LOCK_EX)
                with private_state(state_parent, args.site_dir) as state:
                    undo = restore(state, root, optional_content(root), args.rollback)
            print(f"EventConfig restaurado. Backup da versão substituída: {undo}")
            return 0
        if as_of < today:
            raise GenerationError("a geração exige avaliar as autorizações em data atual ou futura")
        if inside(args.input, args.site_dir):
            raise GenerationError("mantenha o briefing JSON fora do diretório site")
        if args.materials_dir and (
            inside(args.materials_dir, args.site_dir) or inside(args.site_dir, args.materials_dir)
        ):
            raise GenerationError("materiais e site precisam de diretórios separados")
        with args.input.open(encoding="utf-8") as stream:
            data = json.load(stream, object_pairs_hook=strict_object, parse_constant=reject_constant)
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        report = validate(data, schema, "publicacao" if publication else "briefing",
                          args.materials_dir if publication else None, as_of)
        if not any(item[0] == "ERRO" for item in report.findings):
            if "timing" not in data["content"]["event"]:
                report.error("ADAPTACAO", ("content", "event", "timing"),
                             "EventConfig v1 exige data e fuso. Planeje detalhes, SEO e navegação sem fases de evento.")
            partners = data["content"].get("footer", {}).get("partners", {}).get("entries", [])
            unsupported = any({"category", "site", "logoAssetId"} & entry.keys() for entry in partners)
            if publication and (data.get("extraResources") or unsupported):
                report.error("ADAPTACAO", (),
                             "a configuração final exige resolver recursos adicionais fora do EventConfig v1.")
        if any(item[0] == "ERRO" for item in report.findings):
            return report.print_summary()

        with ExitStack() as stack:
            root = None
            if args.materials_dir:
                try:
                    root = stack.enter_context(open_root(args.materials_dir))
                except (OSError, ValueError):
                    if publication:
                        raise
                    report.warn("MATERIAIS", (), "pasta de materiais inacessível. Imagens locais serão omitidas.")
            config, images = build_config(data, schema, root, publication, as_of, report)
            if report.print_summary():
                return 1
            result = regenerate(args, state_parent, config, images)
        if result is None:
            return 0
        copied, reused = result
        print(f"EventConfig gerado com {len(images)} arquivo(s) de imagem "
              f"({copied} copiado(s), {reused} reutilizado(s)). Direção visual para Theme: "
              f"{data['technical']['visualDirection']}.")
        return 0
    except GenerationError as error:
        print(f"ERRO: {error}.", file=sys.stderr)
    except KeyboardInterrupt:
        print("ERRO: operação interrompida.", file=sys.stderr)
    except (OSError, ValueError, RuntimeError):
        print("ERRO: entrada inválida ou acesso local inseguro ou indisponível.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
