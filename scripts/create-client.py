#!/usr/bin/env python3
"""Cria a área privada do cliente e reserva o diretório site."""
import argparse
import os
from pathlib import Path
import re
import sys

from client_files import directory, open_root, write_file


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "briefing-template.xlsx"


def create_client(base, project_id, slug):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", project_id) or len(project_id) > 48:
        raise ValueError("ID inválido. Use letras ASCII minúsculas, números e hífens internos.")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 64:
        raise ValueError("slug inválido. Use letras ASCII minúsculas, números e hífens internos.")
    name = f"{project_id}-{slug}"
    resolved = base.resolve()
    for parent in (resolved, *resolved.parents):
        marker = parent / ".git"
        if marker.is_file() or marker.is_symlink() or os.path.lexists(marker / "HEAD"):
            raise ValueError("a área privada do cliente precisa ficar fora de um repositório Git.")
    template = TEMPLATE.read_bytes()
    base.mkdir(parents=True, exist_ok=True)
    with open_root(base) as root:
        os.mkdir(name, mode=0o700, dir_fd=root)
        with directory(root, (name,)) as client:
            created = []
            try:
                for child in ("materiais", "documentos", "site"):
                    os.mkdir(child, dir_fd=client)
                    created.append(child)
                write_file(client, "briefing.xlsx", template)
            except (OSError, ValueError):
                for child in reversed(created):
                    os.rmdir(child, dir_fd=client)
                os.rmdir(name, dir_fd=root)
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--base-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        create_client(args.base_dir.expanduser(), args.id, args.slug)
    except FileExistsError:
        print("ERRO: cliente já existe ou o diretório base está ocupado.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"ERRO: {error}", file=sys.stderr)
        return 1
    except (OSError, RuntimeError):
        print("ERRO: não foi possível criar a estrutura local.", file=sys.stderr)
        return 1
    print("Área privada criada com briefing.xlsx, materiais/, documentos/ e site/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
