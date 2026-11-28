"""Operações locais ancoradas em um diretório explícito, sem links simbólicos."""
from contextlib import contextmanager
import errno
import os
from pathlib import Path
from secrets import token_hex
import stat


PUBLIC_DIRECTORIES = {"public", "out", ".next", "dist", "build", ".git"}
SITE_CONFIGS = ("next.config.js", "next.config.mjs", "next.config.cjs", "next.config.ts")


class PrivateDestinationError(ValueError):
    """O caminho não é adequado para artefatos privados."""


def entry_mode(root_fd, name):
    try:
        return os.stat(name, dir_fd=root_fd, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return 0


@contextmanager
def private_directory(path, *, site=None, create=False):
    """Abre uma área privada por descritores, sem atravessar links."""
    absolute = Path(path).absolute()
    parts = absolute.parts[1:]
    if any(part.casefold() in PUBLIC_DIRECTORIES for part in parts):
        raise PrivateDestinationError("destino privado em saída pública. Escolha uma pasta privada como documentos/")
    site_info = Path(site).stat() if site is not None else None
    site_error = "destino privado dentro do site. Escolha uma pasta irmã como documentos/"

    with open_root(Path(absolute.anchor)) as anchor:
        if site_info is not None and os.path.samestat(site_info, os.fstat(anchor)):
            raise PrivateDestinationError(site_error)
        current = os.dup(anchor)
        try:
            for index, part in enumerate(parts):
                if (part.casefold() == "site"
                        and stat.S_ISREG(entry_mode(current, "briefing.xlsx"))
                        and stat.S_ISDIR(entry_mode(current, "documentos"))
                        and stat.S_ISDIR(entry_mode(current, "materiais"))):
                    raise PrivateDestinationError("destino privado dentro do site do cliente. Use documentos/")
                try:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
                except FileNotFoundError:
                    if not create:
                        raise
                    remaining = parts[index:]
                    if ".." in remaining:
                        raise PrivateDestinationError("normalize o caminho antes de criar a pasta privada")
                    with directory(current, remaining, create=True) as created:
                        yield created
                    return
                except OSError as error:
                    if error.errno in (errno.ELOOP, errno.ENOTDIR):
                        raise PrivateDestinationError("use um caminho de diretório privado sem links simbólicos") from error
                    raise
                os.close(current)
                current = child
                if site_info is not None and os.path.samestat(site_info, os.fstat(current)):
                    raise PrivateDestinationError(site_error)
                if any(entry_mode(current, name) for name in SITE_CONFIGS):
                    raise PrivateDestinationError("destino privado dentro de um projeto Next.js. Use uma pasta fora do site")
            yield current
        finally:
            os.close(current)


@contextmanager
def directory(root_fd, parts=(), create=False, *, check_case=False, allow_parent=False):
    current = os.dup(root_fd)
    try:
        for part in parts:
            if part in {"", "."} or (part == ".." and not allow_parent) or "/" in part or "\\" in part:
                raise ValueError("componente de caminho inválido")
            if check_case:
                ensure_name_case(current, part)
            if create:
                try:
                    os.mkdir(part, dir_fd=current)
                except FileExistsError:
                    pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
            os.close(current)
            current = child
        yield current
    finally:
        os.close(current)


@contextmanager
def open_root(path):
    if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
        raise ValueError("a plataforma não permite abertura segura por diretório")
    absolute = Path(path).absolute()
    anchor = os.open(absolute.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with directory(anchor, absolute.parts[1:], allow_parent=True) as fd:
            yield fd
    finally:
        os.close(anchor)



def ensure_name_case(root_fd, name):
    if any(existing != name and existing.casefold() == name.casefold()
           for existing in os.listdir(root_fd)):
        raise ValueError("nome já usado com outra capitalização")


def existing_file(root_fd, name):
    try:
        mode = os.stat(name, dir_fd=root_fd, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise ValueError("o destino existente precisa ser um arquivo regular sem link simbólico")
    return True


def read_file(root_fd, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root_fd)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("o arquivo precisa ser regular")
        return stream.read()


def write_file(root_fd, name, data, overwrite=False, *, mode=0o644, durable=False, expected=None):
    temporary = f".eeb-{token_hex(12)}"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode, dir_fd=root_fd)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            if durable:
                stream.flush()
                os.fsync(stream.fileno())
        if overwrite:
            existing_file(root_fd, name)
            if expected is not None and read_file(root_fd, name) != expected:
                raise ValueError("o arquivo mudou durante a operação")
            os.replace(temporary, name, src_dir_fd=root_fd, dst_dir_fd=root_fd)
        else:
            os.link(temporary, name, src_dir_fd=root_fd, dst_dir_fd=root_fd, follow_symlinks=False)
    finally:
        try:
            os.unlink(temporary, dir_fd=root_fd)
        except FileNotFoundError:
            pass


def inside(path, parent):
    return Path(path).resolve().is_relative_to(Path(parent).resolve())
