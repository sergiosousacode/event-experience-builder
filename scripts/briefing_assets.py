"""Verificação local de arquivos e registros declarados de autorização."""
from contextlib import contextmanager
from datetime import date
import errno
import os
from pathlib import PurePosixPath
import re
import stat
import warnings

from PIL import Image, UnidentifiedImageError


IMAGE_USES = {"retrato", "imagem_social", "logo_parceiro", "logo_evento", "hero", "galeria"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".webp", ".png", ".gif", ".avif", ".svg", ".tiff", ".bmp", ".ico"}
VALIDITY_LABEL = re.compile(r"\b(?:validade\s*[:=]|válid[oa] até)\s*([^\s;,]*)", re.IGNORECASE)


class UnsafePath(ValueError):
    pass


@contextmanager
def material_file(root_fd, relative):
    parts = relative.split("/")
    if any(part in {"", ".", ".."} or "\\" in part or "\x00" in part for part in parts):
        raise UnsafePath
    directory = os.dup(root_fd)
    try:
        for component in parts[:-1]:
            next_directory = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_directory
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise UnsafePath
            yield stream
    finally:
        os.close(directory)


def inspect_file(root_fd, relative, path, image, report):
    try:
        with material_file(root_fd, relative) as stream:
            if image:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    with Image.open(stream) as loaded:
                        size = loaded.size
                        loaded.verify()
                        return size
    except (UnsafePath, NotADirectoryError):
        report.error("ARQUIVO_CAMINHO", path, "caminho fora do formato autorizado ou com componente inseguro.")
    except FileNotFoundError:
        report.error("ARQUIVO_AUSENTE", path, "arquivo local inexistente no diretório de materiais.")
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, UnidentifiedImageError,
            SyntaxError, ValueError, EOFError):
        report.error("IMAGEM", path, "imagem inválida, não reconhecida ou acima do limite seguro.")
    except OSError as error:
        if error.errno == errno.ELOOP:
            report.error("ARQUIVO_CAMINHO", path, "links simbólicos são proibidos na pasta de materiais.")
        else:
            report.error("ARQUIVO", path, "arquivo inacessível ou imagem corrompida.")


def inspect_dimensions(root_fd, asset, path, report):
    publication = asset.get("publication", {})
    source = asset["source"]
    is_image = asset["use"] in IMAGE_USES or bool({"width", "height"} & publication.keys())
    if "://" not in source:
        source_is_image = is_image or PurePosixPath(source).suffix.lower() in IMAGE_SUFFIXES
        inspect_file(root_fd, source, path + ("source",), source_is_image, report)

    published = publication.get("path")
    if not published:
        return
    publication_path = path + ("publication", "path")
    published_image = is_image or PurePosixPath(published).suffix.lower() in IMAGE_SUFFIXES
    original_size = inspect_file(root_fd, published[1:], publication_path, published_image, report)
    declared = (publication.get("width"), publication.get("height"))
    if original_size and declared[0] is not None and original_size != declared:
        report.error("DIMENSOES", publication_path, "dimensões da imagem publicada divergem do registro.")
    for index, variant in enumerate(publication.get("variants", [])):
        variant_path = path + ("publication", "variants", index)
        size = inspect_file(root_fd, variant["path"][1:], variant_path + ("path",), True, report)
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


def inspect_assets(assets, selected, materials, as_of, report):
    root_fd = None
    if materials is not None:
        if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
            report.error("MATERIAIS", (), "a plataforma não oferece abertura local segura por diretório.")
        else:
            try:
                root_fd = os.open(materials, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            except OSError:
                report.error("MATERIAIS", (), "diretório de materiais inexistente, inacessível ou simbólico.")
    elif assets:
        if selected and report.publication:
            report.error("MATERIAIS", (), "informe --materials-dir para conferir os ativos selecionados.")
        else:
            report.info("MATERIAIS", (), "sem diretório de materiais, apenas os registros de ativos foram avaliados.")

    try:
        for index, asset in enumerate(assets):
            path = ("private", "assets", index)
            inspect_authorization(asset, path, asset["id"] in selected, as_of, report)
            if root_fd is not None:
                inspect_dimensions(root_fd, asset, path, report)
    finally:
        if root_fd is not None:
            os.close(root_fd)
