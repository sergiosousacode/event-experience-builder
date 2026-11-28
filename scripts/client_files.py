"""Operações locais ancoradas em um diretório explícito, sem links simbólicos."""
from contextlib import contextmanager
import os
from pathlib import Path
from secrets import token_hex
import stat


@contextmanager
def directory(root_fd, parts=(), create=False):
    current = os.dup(root_fd)
    try:
        for part in parts:
            if part in {"", ".", ".."} or "/" in part or "\\" in part:
                raise ValueError("componente de caminho inválido")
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
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield fd
    finally:
        os.close(fd)


def existing_file(root_fd, name):
    try:
        mode = os.stat(name, dir_fd=root_fd, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise ValueError("o destino existente precisa ser um arquivo regular sem link simbólico")
    return True


def write_file(root_fd, name, data, overwrite=False):
    temporary = f".eeb-{token_hex(12)}"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644, dir_fd=root_fd)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        if overwrite:
            existing_file(root_fd, name)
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
