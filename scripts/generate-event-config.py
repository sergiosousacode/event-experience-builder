#!/usr/bin/env python3
"""Gera EventConfig e publica localmente apenas as imagens raster selecionadas."""
import argparse
from contextlib import ExitStack
from datetime import UTC, date, datetime
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import warnings

from PIL import Image

from briefing_assets import inspect_authorization, material_file
from briefing_publication import PUBLIC_FIELDS
from briefing_review import Report, SCHEMA_PATH, reject_constant, strict_object, validate
from client_files import directory, existing_file, inside, open_root, write_file


class GenerationError(ValueError):
    pass


MISSING = object()
PUBLIC_PATHS = [tuple(field.split(".")) for field in PUBLIC_FIELDS]
PUBLIC_BRANCHES = {path[:index] for path in PUBLIC_PATHS for index in range(len(path) + 1)}
RASTER_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"}, "PNG": {".png"}, "WEBP": {".webp"},
    "GIF": {".gif"}, "AVIF": {".avif"}, "ICO": {".ico"},
}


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


def image_bytes(root, path, expected=None):
    with material_file(root, path[1:]) as stream:
        data = stream.read()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(BytesIO(data)) as image:
            if Path(path).suffix.lower() not in RASTER_EXTENSIONS.get(image.format, set()):
                raise GenerationError("o formato do ativo e a extensão raster precisam corresponder")
            if expected is not None and image.size != expected:
                raise GenerationError("dimensões da imagem divergem dos dados declarados")
            width, height = image.size
            image.verify()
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
    blob, width, height = image_bytes(root, path, expected)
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
    copied = {}

    def assign(target, field, asset_id, portrait, path):
        try:
            attributes, payload = resolve_image(assets[asset_id], root, schema, as_of, portrait)
        except (OSError, ValueError, SyntaxError, EOFError,
                Image.DecompressionBombError, Image.DecompressionBombWarning):
            finding = report.error if publication else report.warn
            finding("ATIVO", path, "imagem omitida. Confira autorização, material local e formato raster.")
            return
        target[field] = attributes
        copied.update(payload)

    if "speakers" in sections and (mode == "premium" or "speakers" in experience["sections"]):
        for index, profile in enumerate(data["content"]["speakers"]["profiles"]):
            asset_id = profile.get("photoAssetId")
            if asset_id:
                assign(sections["speakers"]["profiles"][index], "photo", asset_id, True,
                       ("content", "speakers", "profiles", index, "photoAssetId"))
    asset_id = data["content"]["seo"].get("socialImageAssetId")
    if publication and status == "published" and asset_id:
        assign(config["seo"], "socialImage", asset_id, False, ("content", "seo", "socialImageAssetId"))
    return config, copied


def serialize(config):
    payload = json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False)
    for character in "<>&\u2028\u2029":
        payload = payload.replace(character, f"\\u{ord(character):04x}")
    return ('import type { EventConfig } from "@/core/event-config";\n\n'
            f'export const event: EventConfig = {payload};\n').encode("utf-8")


def install(site, config, images, overwrite):
    with open_root(site) as root, ExitStack() as stack:
        content = stack.enter_context(directory(root, ("src", "content"), create=True))
        if existing_file(content, "event.ts") and not overwrite:
            raise GenerationError("event.ts já existe. Use --overwrite para substituir a configuração")
        destinations = []
        for path, data in images.items():
            parts = path[1:].split("/")
            parent = stack.enter_context(directory(root, ("public", *parts[:-1]), create=True))
            name = parts[-1]
            if existing_file(parent, name):
                with material_file(parent, name) as stream:
                    if stream.read() != data:
                        raise GenerationError("já existe um ativo diferente no destino público")
            else:
                destinations.append((parent, name, data))

        created = []
        try:
            for parent, name, data in destinations:
                write_file(parent, name, data)
                created.append((parent, name))
            write_file(content, "event.ts", serialize(config), overwrite)
        except (OSError, ValueError):
            for parent, name in reversed(created):
                os.unlink(name, dir_fd=parent)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="briefing JSON privado")
    parser.add_argument("--site-dir", required=True, type=Path, help="diretório site existente")
    parser.add_argument("--materials-dir", type=Path, help="raiz privada de materiais")
    parser.add_argument("--mode", choices=("desenvolvimento", "publicacao"), default="desenvolvimento")
    parser.add_argument("--as-of", type=date.fromisoformat, help="data de avaliação das autorizações, igual ou posterior a hoje em UTC")
    parser.add_argument("--overwrite", action="store_true", help="substitui apenas event.ts")
    args = parser.parse_args()
    publication = args.mode == "publicacao"
    today = datetime.now(UTC).date()
    as_of = args.as_of or today
    try:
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
            install(args.site_dir, config, images, args.overwrite)
        print(f"EventConfig gerado com {len(images)} arquivo(s) de imagem. Direção visual para Theme: "
              f"{data['technical']['visualDirection']}.")
        return 0
    except GenerationError as error:
        print(f"ERRO: {error}.", file=sys.stderr)
    except (OSError, ValueError, RuntimeError):
        print("ERRO: entrada inválida ou acesso local inseguro ou indisponível.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
