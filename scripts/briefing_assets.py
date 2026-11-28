"""Verificação local de arquivos e registros declarados de autorização."""
from contextlib import ExitStack, contextmanager
from datetime import date
import errno
import os
from pathlib import PurePosixPath
import re
import stat
import warnings

from PIL import Image, UnidentifiedImageError

from client_files import directory, open_root


IMAGE_USES = {"retrato", "imagem_social", "logo_parceiro", "logo_evento", "hero", "galeria"}
RASTER_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"}, "PNG": {".png"}, "WEBP": {".webp"},
    "GIF": {".gif"}, "AVIF": {".avif"}, "ICO": {".ico"},
}
NATIVE_DECODERS = {suffix: decoder for decoder, suffixes in RASTER_EXTENSIONS.items() for suffix in suffixes}
MATERIAL_DECODERS = {**NATIVE_DECODERS, ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF"}
IMAGE_SUFFIXES = MATERIAL_DECODERS.keys() | {".svg", ".xbm"}
VALIDITY_LABEL = re.compile(r"\b(?:validade\s*[:=]|válid[oa] até)\s*([^\s;,]*)", re.IGNORECASE)


class UnsafePath(ValueError):
    pass


class ImageFormatError(ValueError):
    pass


@contextmanager
def material_file(root_fd, relative):
    parts = relative.split("/")
    if any(part in {"", ".", ".."} or "\\" in part or "\x00" in part for part in parts):
        raise UnsafePath
    with directory(root_fd, parts[:-1]) as parent:
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise UnsafePath
            yield stream


@contextmanager
def publication_file(root_fd, destination, source=None):
    """Abre o derivado do fluxo anterior ou, quando ausente, a origem local."""
    if not destination.startswith("/"):
        raise UnsafePath
    with ExitStack() as stack:
        try:
            stream = stack.enter_context(material_file(root_fd, destination[1:]))
        except FileNotFoundError:
            if source is None or "://" in source or source == destination[1:]:
                raise
            stream = stack.enter_context(material_file(root_fd, source))
        yield stream


def image_size(stream, path, *, native=False):
    suffix = PurePosixPath(path).suffix.lower()
    decoders = NATIVE_DECODERS if native else MATERIAL_DECODERS
    decoder = decoders.get(suffix)
    if decoder is None and (native or suffix in {".svg", ".xbm"}):
        raise ImageFormatError
    formats = (decoder,) if decoder else tuple(dict.fromkeys(decoders.values()))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(stream, formats=formats) as image:
                size = image.size
                image.verify()
        except UnidentifiedImageError as error:
            if native:
                raise ImageFormatError from error
            raise
    return size


def inspect_file(opener, path, image, report, *, filename, native=False):
    try:
        with opener as stream:
            if image:
                return image_size(stream, filename, native=native)
    except (UnsafePath, NotADirectoryError):
        report.error("ARQUIVO_CAMINHO", path, "caminho fora do formato autorizado ou com componente inseguro.")
    except FileNotFoundError:
        report.error("ARQUIVO_AUSENTE", path, "arquivo local inexistente em materiais; confira a origem ou o derivado registrado.")
    except ImageFormatError:
        report.error("ATIVO", path, "use um formato raster suportado e compatível com a extensão. Ajuste o destino ou prepare um derivado.")
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, UnidentifiedImageError,
            SyntaxError, ValueError, EOFError):
        report.error("IMAGEM", path, "imagem inválida, não reconhecida ou acima do limite seguro.")
    except OSError as error:
        if error.errno == errno.ELOOP:
            report.error("ARQUIVO_CAMINHO", path, "links simbólicos são proibidos na pasta de materiais.")
        else:
            report.error("ARQUIVO", path, "arquivo inacessível ou imagem corrompida.")


def is_image_asset(asset):
    publication = asset.get("publication", {})
    paths = (asset["source"], publication.get("path", ""))
    return (asset["use"] in IMAGE_USES or bool({"width", "height"} & publication.keys())
            or any("://" not in path and PurePosixPath(path).suffix.lower() in IMAGE_SUFFIXES for path in paths))


def inspect_dimensions(root_fd, asset, path, report, selected):
    publication = asset.get("publication", {})
    source = asset["source"]
    is_image = asset["use"] in IMAGE_USES or bool({"width", "height"} & publication.keys())
    if "://" not in source:
        source_is_image = is_image or PurePosixPath(source).suffix.lower() in IMAGE_SUFFIXES
        inspect_file(material_file(root_fd, source), path + ("source",), source_is_image, report, filename=source)

    published = publication.get("path")
    if not published:
        return
    publication_path = path + ("publication", "path")
    # O fluxo de raster nativo aplica também a lista de extensões permitidas.
    native = selected and asset["use"] in {"retrato", "imagem_social"}
    published_image = is_image or PurePosixPath(published).suffix.lower() in IMAGE_SUFFIXES
    original_size = inspect_file(publication_file(root_fd, published, source), publication_path,
                                 published_image, report, filename=published, native=native)
    declared = (publication.get("width"), publication.get("height"))
    if original_size and declared[0] is not None and original_size != declared:
        report.error("DIMENSOES", publication_path, "dimensões da imagem publicada divergem do registro.")
    for index, variant in enumerate(publication.get("variants", [])):
        variant_path = path + ("publication", "variants", index)
        size = inspect_file(publication_file(root_fd, variant["path"]), variant_path + ("path",),
                            True, report, filename=variant["path"], native=native)
        if not size:
            continue
        if size[0] != variant["width"]:
            report.error("DIMENSOES", variant_path + ("width",), "largura da variante diverge do registro.")
        if original_size:
            expected_height = size[0] * original_size[1] / original_size[0]
            if abs(size[1] - expected_height) > 1:
                report.error("PROPORCAO", variant_path + ("path",), "a variante altera a proporção da imagem publicada.")


def inspect_authorization(asset, path, selected, as_of, report):
    finding = report.error if report.publication and selected else report.warn
    authorization = asset["authorization"]
    evidence = asset.get("authorizationEvidence")
    if authorization == "pendente":
        finding("AUTORIZACAO", path + ("authorization",), "autorização de uso pendente.")
    elif authorization == "restrito":
        finding("AUTORIZACAO", path + ("authorization",), "uso restrito exige confirmação de escopo e atualização do registro.")
    if authorization == "autorizado" and not evidence:
        finding("AUTORIZACAO", path + ("authorizationEvidence",), "registre a evidência da autorização de uso.")
    for match in VALIDITY_LABEL.finditer(evidence or ""):
        try:
            value = match[1]
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[.!]?", value):
                raise ValueError
            deadline = date.fromisoformat(value.rstrip(".!"))
        except ValueError:
            finding("AUTORIZACAO_VALIDADE", path + ("authorizationEvidence",),
                    "informe a validade em AAAA-MM-DD na evidência.")
            continue
        if deadline < as_of:
            finding("AUTORIZACAO_EXPIRADA", path + ("authorizationEvidence",),
                    "a validade declarada da autorização já terminou.")
    if selected and "path" not in asset.get("publication", {}):
        finding("PUBLICACAO_ARQUIVO", path + ("publication", "path"),
                "o ativo selecionado precisa de um caminho público local.")


def inspect_destinations(assets, report):
    destinations = {}
    directories = {}
    for index, asset in enumerate(assets):
        publication = asset.get("publication")
        if not publication:
            continue
        path = ("private", "assets", index, "publication")
        entries = [(publication["path"], path + ("path",))]
        entries.extend((variant["path"], path + ("variants", i, "path"))
                       for i, variant in enumerate(publication.get("variants", [])))
        for destination, field in entries:
            parts = tuple(destination[1:].split("/"))
            key = tuple(part.casefold() for part in parts)
            for length in range(1, len(key)):
                prefix = parts[:length]
                previous, previous_field = directories.setdefault(key[:length], (prefix, field))
                if prefix != previous:
                    first = ".".join(map(str, previous_field))
                    report.error("DESTINO_CONFLITO", field,
                                 f"diretório público difere apenas em maiúsculas e minúsculas de {first}. "
                                 "Padronize a grafia do diretório.")
                    break
            if key in destinations:
                first = ".".join(map(str, destinations[key]))
                report.error("DESTINO_DUPLICADO", field,
                             f"destino público já reservado em {first}. Defina caminhos públicos distintos.")
            else:
                destinations[key] = field

    for key, field in destinations.items():
        for length in range(1, len(key)):
            if key[:length] in destinations:
                first = ".".join(map(str, destinations[key[:length]]))
                report.error("DESTINO_CONFLITO", field,
                             f"um diretório do destino já é arquivo em {first}. Ajuste o caminho público.")
                break


def image_inventory(assets, root_fd):
    images = [asset for asset in assets if is_image_asset(asset)]
    found = 0
    if root_fd is not None:
        for asset in images:
            source = asset["source"]
            published = asset.get("publication", {}).get("path")
            try:
                if published:
                    opener = publication_file(root_fd, published, source)
                elif "://" not in source:
                    opener = material_file(root_fd, source)
                else:
                    continue
                with opener:
                    found += 1
            except (OSError, UnsafePath):
                continue
    return len(images), found


def inspect_assets(assets, selected, native, materials, as_of, report):
    inspect_destinations(assets, report)
    if materials is None and assets:
        if selected and report.publication:
            report.error("MATERIAIS", (), "informe --materials-dir para conferir os ativos selecionados.")
        else:
            report.info("MATERIAIS", (), "sem diretório de materiais, apenas os registros de ativos foram avaliados.")

    with ExitStack() as stack:
        root_fd = None
        if materials is not None:
            try:
                root_fd = stack.enter_context(open_root(materials))
            except (OSError, ValueError):
                report.error("MATERIAIS", (), "diretório de materiais inexistente, inacessível ou inseguro.")

        for index, asset in enumerate(assets):
            path = ("private", "assets", index)
            inspect_authorization(asset, path, asset["id"] in selected, as_of, report)
            if root_fd is not None:
                inspect_dimensions(root_fd, asset, path, report, asset["id"] in native)
