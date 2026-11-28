"""Comparação de dados e histórico privado da regeneração do EventConfig."""

import base64
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
import re
from secrets import token_hex
import stat

from briefing_review import reject_constant, strict_object
from client_files import PrivateDestinationError, directory, ensure_name_case, private_directory, read_file, write_file


class GenerationError(ValueError):
    pass


PREFIX = b'import type { EventConfig } from "@/core/event-config";\n\nexport const event: EventConfig = '
SUFFIX = b";\n"
# Arquivo de demonstração intacto da tag v1.0.0 do Starter.
STARTER_V1 = "bde0ecd6e46fa9586b2d4c0934d5247e966e9262feb76955f888fdaa3688cacd"
MISSING = object()


def digest(data):
    return sha256(data).hexdigest()


def json_bytes(data):
    return json.dumps(data, ensure_ascii=True, allow_nan=False, indent=2).encode("ascii") + b"\n"


def literal(data):
    if data is None or not data.startswith(PREFIX) or not data.endswith(SUFFIX):
        return None
    try:
        value = json.loads(data[len(PREFIX):-len(SUFFIX)].decode("utf-8"),
                           object_pairs_hook=strict_object, parse_constant=reject_constant)
        if isinstance(value, dict) and type(value.get("schemaVersion")) is int and value["schemaVersion"] == 1:
            json_bytes(value)
            return value
    except (ValueError, RecursionError):
        pass
    return None


def optional_read(root, name):
    if root is not None:
        try:
            return read_file(root, name)
        except FileNotFoundError:
            pass
    return None


def state_name(site):
    return ".eeb-event-config-" + digest(os.fsencode(site.resolve()))


@contextmanager
def private_state(parent, site, *, create=False):
    with ExitStack() as stack:
        try:
            root = stack.enter_context(private_directory(parent, site=site))
        except (PrivateDestinationError, FileNotFoundError) as error:
            message = "informe --state-dir em uma pasta privada existente fora do site e das saídas públicas"
            if isinstance(error, PrivateDestinationError):
                message += f". {error}"
            raise GenerationError(message) from error
        name = state_name(site)
        if create:
            try:
                os.mkdir(name, mode=0o700, dir_fd=root)
                os.fsync(root)
            except FileExistsError:
                pass
        try:
            state = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
        except FileNotFoundError:
            if create:
                raise
            yield None
            return
        try:
            info = os.fstat(state)
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                raise GenerationError("a pasta de histórico exige acesso exclusivo do usuário atual")
            yield state
        finally:
            os.close(state)


def write_private(state, name, data):
    write_file(state, name, data, mode=0o600, durable=True)
    os.fsync(state)


def optional_content(root):
    try:
        return read_current(root)
    except FileNotFoundError:
        return None


def read_current(root):
    with directory(root, ("src", "content"), check_case=True) as content:
        ensure_name_case(content, "event.ts")
        return read_file(content, "event.ts")


def status_of(state, current):
    if current is None:
        return "inicial"
    fingerprint = digest(current)
    if fingerprint == STARTER_V1:
        return "starter-v1"
    if optional_read(state, f"gerado-{fingerprint}.ts") == current:
        return "gerenciado"
    return "revisao-humana"


def remember(state, candidate):
    name = f"gerado-{digest(candidate)}.ts"
    saved = optional_read(state, name)
    if saved is None:
        write_private(state, name, candidate)
    elif saved != candidate:
        raise GenerationError("o histórico da configuração candidata está inconsistente")


def change(kind, path, before=MISSING, after=MISSING):
    entry = {"tipo": kind, "caminho": path}
    if before is not MISSING:
        entry["anterior"] = before
    if after is not MISSING:
        entry["candidato"] = after
    return entry


def indexed(items):
    by_id = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in by_id:
            return None
        by_id[item["id"]] = item
    return by_id


def differences(before, after, path=()):
    if before is MISSING:
        yield change("INCLUSAO", path, after=after)
    elif after is MISSING:
        yield change("REMOCAO", path, before=before)
    elif isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            yield from differences(before.get(key, MISSING), after.get(key, MISSING), (*path, key))
    elif isinstance(before, list) and isinstance(after, list):
        old, new = indexed(before), indexed(after)
        if old is None or new is None:
            if before != after:
                yield change("ALTERACAO", path, before, after)
            return
        if [key for key in old if key in new] != [key for key in new if key in old]:
            yield change("REORDENACAO", path, list(old), list(new))
        for key in sorted(old.keys() | new.keys()):
            yield from differences(old.get(key, MISSING), new.get(key, MISSING), (*path, "id=" + key))
    elif type(before) is not type(after) or before != after:
        yield change("ALTERACAO", path, before, after)


def make_plan(site, current, candidate, config, images, status):
    before = literal(current)
    current_hash = digest(current) if current is not None else None
    image_hashes = {path: digest(data) for path, data in sorted(images.items())}
    token = digest(json_bytes([str(site.resolve()), current_hash, digest(candidate), image_hashes]))
    changes = list(differences(before, config)) if before is not None else (
        [change("INCLUSAO", (), after=config)] if current is None else None
    )
    return {"estado": status, "sha256_atual": current_hash, "sha256_candidato": digest(candidate),
            "token": token, "alteracoes": changes, "imagens": image_hashes}


def print_plan(plan):
    print(f"EventConfig atual: {plan['estado']}.")
    if plan["alteracoes"] is None:
        print("Comparação semântica indisponível. Compare os arquivos localmente em revisão humana.")
    elif not plan["alteracoes"]:
        print("Sem diferenças semânticas no EventConfig.")
    else:
        for entry in plan["alteracoes"]:
            path = json.dumps(entry["caminho"], ensure_ascii=True)
            print(f"{entry['tipo']} {path}")
    print(f"Token da candidata: {plan['token']}")


def save_plan(state, candidate, plan):
    name = "revisao-" + token_hex(16)
    os.mkdir(name, mode=0o700, dir_fd=state)
    with directory(state, (name,)) as folder:
        write_private(folder, "event.candidato.ts", candidate)
        write_private(folder, "comparacao.json", json_bytes(plan))
    os.fsync(state)
    return name


def backup(state, before, after):
    backup_id = token_hex(16)
    record = {"anterior": base64.b64encode(before).decode("ascii"),
              "sha256_anterior": digest(before), "sha256_instalado": digest(after)}
    write_private(state, f"backup-{backup_id}.json", json_bytes(record))
    return backup_id


def restore(state, root, current, backup_id):
    if not re.fullmatch(r"[0-9a-f]{32}", backup_id):
        raise GenerationError("identificador de backup inválido")
    raw = optional_read(state, f"backup-{backup_id}.json")
    if raw is None:
        raise GenerationError("backup indisponível no histórico deste site")
    try:
        record = json.loads(raw)
        before = base64.b64decode(record["anterior"], validate=True)
        if digest(before) != record["sha256_anterior"]:
            raise ValueError
    except (ValueError, KeyError, TypeError) as error:
        raise GenerationError("backup inválido ou corrompido") from error
    if current is None or digest(current) != record.get("sha256_instalado"):
        raise GenerationError("event.ts atual diverge da versão instalada pelo backup. Revise a recuperação manualmente")
    undo = backup(state, current, before)
    with directory(root, ("src", "content"), check_case=True) as content:
        write_file(content, "event.ts", before, overwrite=True, durable=True, expected=current)
    return undo
