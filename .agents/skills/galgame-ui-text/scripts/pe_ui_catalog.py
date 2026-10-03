#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote

from resource_ui import ResourceFormatError, dialog_entries, menu_entries
from ui_pairs import import_pairs, merge_entries, render_pairs

try:
    import pefile  # type: ignore
except ImportError:
    print("pefile is required; run tools/automation/setup_reverse_env.ps1", file=sys.stderr)
    raise SystemExit(2)


RESOURCE_NAMES = {4: "menu", 5: "dialog", 6: "string", 16: "version"}
TARGET_IMPORTS = {
    "loadstringa", "loadstringw", "dialogboxparama", "dialogboxparamw",
    "createdialogindirectparama", "createdialogindirectparamw", "createwindowexa",
    "createwindowexw", "setwindowtexta", "setwindowtextw", "messageboxa",
    "messageboxw", "loadmenua", "loadmenuw", "createmenu", "createpopupmenu",
    "loadmenuindirecta", "loadmenuindirectw", "setmenu", "getmenu",
    "appendmenua", "appendmenuw", "insertmenua", "insertmenuw",
    "modifymenua", "modifymenuw", "insertmenuitema", "insertmenuitemw",
    "setmenuiteminfoa", "setmenuiteminfow", "getmenuiteminfoa", "getmenuiteminfow",
    "setdlgitemtexta", "setdlgitemtextw", "sendmessagea", "sendmessagew",
}
COMMON_UI_TERMS = (
    "ゲーム", "終了", "設定", "保存", "読込", "確認", "画面", "音量",
    "開始", "戻る", "はい", "いいえ", "全画面",
)


def is_allowed_character(char: str) -> bool:
    code = ord(char)
    return (
        char in "\t\r\n" or 0x20 <= code <= 0x7E or 0x2000 <= code <= 0x206F or
        0x3000 <= code <= 0x30FF or 0x3400 <= code <= 0x9FFF or
        0xFF00 <= code <= 0xFFEF
    )


def is_useful(text: str, require_japanese: bool = False) -> bool:
    text = text.strip("\x00 \t\r\n")
    if len(text) < 2 or len(text) > 512 or any(not is_allowed_character(char) for char in text):
        return False
    if any(unicodedata.category(char) in {"Cc", "Cs", "Co"} for char in text):
        return False
    japanese_count = sum(
        "\u3040" <= char <= "\u30ff" or "\u3400" <= char <= "\u9fff" for char in text
    )
    if require_japanese:
        has_kana = any("\u3040" <= char <= "\u30ff" for char in text)
        has_ui_term = any(term in text for term in COMMON_UI_TERMS)
        return japanese_count > 0 and japanese_count / len(text) >= 0.1 and (has_kana or has_ui_term)
    return japanese_count > 0 or any(char.isalpha() for char in text)


def cp932_runs(data: bytes, minimum: int = 2, require_japanese: bool = False, require_boundary: bool = False) -> Iterable[tuple[int, str]]:
    start = 0
    while start < len(data):
        end = data.find(b"\x00", start)
        if end < 0:
            break
        raw = data[start:end]
        offset = start
        start = end + 1
        if len(raw) < minimum or len(raw) > 1024:
            continue
        try:
            text = raw.decode("cp932")
        except UnicodeDecodeError:
            continue
        if len(text.strip()) >= minimum and is_useful(text, require_japanese):
            yield offset, text


def utf16_runs(data: bytes, minimum: int = 2, require_japanese: bool = False, require_boundary: bool = False) -> Iterable[tuple[int, str]]:
    cursor = 0
    limit = len(data) - (len(data) % 2)
    while cursor + 2 <= limit:
        start = cursor
        characters: list[str] = []
        while cursor + 2 <= limit:
            code = int.from_bytes(data[cursor:cursor + 2], "little")
            if code == 0:
                break
            char = chr(code)
            if not is_allowed_character(char):
                break
            characters.append(char)
            cursor += 2
        terminated = cursor + 2 <= limit and data[cursor:cursor + 2] == b"\x00\x00"
        candidate = "".join(characters)
        boundary = start == 0 or (start >= 2 and data[start - 2:start] == b"\x00\x00")
        if terminated and (boundary or not require_boundary) and len(candidate.strip()) >= minimum and is_useful(candidate, require_japanese):
            yield start, candidate
            cursor += 2
        else:
            cursor = start + 2


def resource_label(entry: Any) -> str:
    if getattr(entry, "name", None):
        return str(entry.name)
    return RESOURCE_NAMES.get(entry.id, str(entry.id))


def string_table_entries(blob: bytes, block_id: int) -> Iterable[tuple[int, int, str]]:
    cursor = 0
    first_id = (block_id - 1) * 16
    for index in range(16):
        if cursor + 2 > len(blob):
            raise ResourceFormatError(f"truncated RT_STRING length at 0x{cursor:X}")
        length = int.from_bytes(blob[cursor:cursor + 2], "little")
        cursor += 2
        byte_length = length * 2
        raw = blob[cursor:cursor + byte_length]
        if len(raw) != byte_length:
            raise ResourceFormatError(f"truncated RT_STRING payload at 0x{cursor:X}")
        if length:
            try:
                text = raw.decode("utf-16le")
            except UnicodeDecodeError as error:
                raise ResourceFormatError(f"invalid RT_STRING UTF-16 at 0x{cursor:X}") from error
            yield first_id + index, cursor, text
        cursor += byte_length


def make_entry(
    key: str, source_type: str, source: str, encoding: str,
    file_offset: int | None, resource_type: str | None = None,
    resource_id: int | str | None = None, language: int | None = None,
    control_id: int | None = None,
) -> dict[str, Any]:
    return {
        "key": key, "source_type": source_type, "resource_type": resource_type,
        "resource_id": resource_id, "language": language, "control_id": control_id,
        "file_offset": file_offset, "encoding": encoding, "source": source,
        "translation": "", "caller_rva": None,
    }


def extract_resources(pe: Any, errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    root = getattr(pe, "DIRECTORY_ENTRY_RESOURCE", None)
    if not root:
        return entries
    for type_entry in root.entries:
        type_name = resource_label(type_entry)
        if type_name not in {"menu", "dialog", "string", "version"}:
            continue
        for name_entry in type_entry.directory.entries:
            resource_id: int | str = str(name_entry.name) if name_entry.name is not None else name_entry.id
            # Preserve numeric keys, but never confuse a named resource with an ordinal.
            resource_key = str(resource_id) if isinstance(resource_id, int) else "name/" + quote(resource_id, safe="")
            for language_entry in name_entry.directory.entries:
                data_entry = language_entry.data.struct
                blob = pe.get_data(data_entry.OffsetToData, data_entry.Size)
                base_offset = pe.get_offset_from_rva(data_entry.OffsetToData)
                language = language_entry.id
                if type_name == "string" and isinstance(resource_id, int):
                    try:
                        strings = list(string_table_entries(blob, resource_id))
                    except ResourceFormatError as error:
                        errors.append({"resource_type": type_name, "resource_id": resource_id,
                                       "language": language, "error": str(error)})
                        continue
                    for string_id, relative, text in strings:
                        if text:
                            entries.append(make_entry(
                                f"pe:string/{language}/{string_id}", "pe-resource", text,
                                "utf-16le", base_offset + relative, type_name, resource_id, language,
                            ))
                    continue
                if type_name in {"menu", "dialog"}:
                    try:
                        parsed = (menu_entries if type_name == "menu" else dialog_entries)(blob)
                    except (ResourceFormatError, RecursionError) as error:
                        errors.append({"resource_type": type_name, "resource_id": resource_id,
                                       "language": language, "error": str(error)})
                        continue
                    for item in parsed:
                        entry = make_entry(
                            f"pe:{type_name}/{language}/{resource_key}/{item['identity']}",
                            "pe-resource", item["source"], "utf-16le", base_offset + item["relative"],
                            type_name, resource_id, language, item.get("control_id"),
                        )
                        entry.update({key: value for key, value in item.items()
                                      if key not in {"identity", "relative", "source"}})
                        entries.append(entry)
                    continue
                seen: set[tuple[int, str]] = set()
                for relative, text in utf16_runs(blob, minimum=2):
                    identity = (relative, text)
                    if identity in seen:
                        continue
                    seen.add(identity)
                    entries.append(make_entry(
                        f"pe:{type_name}/{language}/{resource_key}/{relative:04X}",
                        "pe-resource", text, "utf-16le", base_offset + relative,
                        type_name, resource_id, language,
                    ))
    return entries


def extract_static_strings(pe: Any, raw: bytes, imports: list[dict[str, str]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    occupied: set[tuple[int, str]] = set()
    scan_utf16 = any(item["name"].endswith("W") for item in imports)
    for section in pe.sections:
        if section.Characteristics & 0x20000000:
            continue
        base = section.PointerToRawData
        size = min(section.SizeOfRawData, max(0, len(raw) - base))
        if size <= 0:
            continue
        blob = raw[base:base + size]
        if scan_utf16:
            for relative, text in utf16_runs(blob, minimum=4, require_japanese=True, require_boundary=True):
                offset = base + relative
                occupied.add((offset, text))
                entries.append(make_entry(f"scan:utf16le/{offset:08X}", "static-string", text, "utf-16le", offset))
        for relative, text in cp932_runs(blob, minimum=4, require_japanese=True, require_boundary=True):
            offset = base + relative
            if (offset, text) in occupied:
                continue
            entries.append(make_entry(f"scan:cp932/{offset:08X}", "static-string", text, "cp932", offset))
    return entries


def extract_imports(pe: Any) -> list[dict[str, str]]:
    imports: list[dict[str, str]] = []
    for module in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        module_name = module.dll.decode("ascii", errors="replace")
        for item in module.imports:
            if not item.name:
                continue
            name = item.name.decode("ascii", errors="replace")
            if name.lower() in TARGET_IMPORTS:
                imports.append({"module": module_name, "name": name, "iat_rva": f"0x{item.address - pe.OPTIONAL_HEADER.ImageBase:X}"})
    return imports


def load_catalog(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    existing = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(existing, dict) or not isinstance(existing.get("entries"), list):
        raise ValueError("existing catalog must be an object containing an entries list")
    if type(existing.get("schema_version")) is not int or existing["schema_version"] not in (1, 2):
        raise ValueError("existing catalog requires explicit schema_version 1 or 2; review an unversioned catalog before migration")
    text_version = existing.get("text_format_version", existing["schema_version"])
    if type(text_version) is not int or text_version not in (1, 2) or (existing["schema_version"] == 2 and text_version != 2):
        raise ValueError("unsupported or inconsistent text_format_version")
    return existing


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract PE and executable UI strings")
    parser.add_argument("exe", type=Path, nargs="?")
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--text", type=Path, required=True)
    parser.add_argument("--import-text", action="store_true", help="validate and import only target lines into an existing catalog")
    args = parser.parse_args()

    try:
        existing = load_catalog(args.catalog)
        if args.text.exists():
            if existing is None:
                raise ValueError("existing UI TXT has no matching source catalog; refusing to overwrite")
            targets = import_pairs(args.text.read_text(encoding="utf-8-sig"), existing["entries"],
                                   allow_legacy=existing.get("text_format_version", existing["schema_version"]) == 1)
            for entry in existing["entries"]:
                if entry["key"] in targets:
                    entry["translation"] = targets[entry["key"]]
        if args.import_text:
            if existing is None or not args.text.is_file():
                raise ValueError("--import-text needs an existing catalog and UI TXT")
            catalog = existing
            ordered = merge_entries([], existing["entries"])
            catalog["entries"] = ordered
        else:
            if args.exe is None:
                parser.error("exe is required for extraction")
            exe = args.exe.resolve()
            raw = exe.read_bytes()
            source_hash = hashlib.sha256(raw).hexdigest()
            if existing and existing.get("source_sha256") not in (None, source_hash):
                raise ValueError("source EXE hash changed; extract to new outputs and review a version migration")
            with pefile.PE(str(exe), fast_load=False) as pe:
                imports = extract_imports(pe)
                resource_errors: list[dict[str, Any]] = []
                entries = extract_resources(pe, resource_errors) + extract_static_strings(pe, raw, imports)
            ordered = merge_entries(existing["entries"] if existing else [], entries)
            catalog = {**(existing or {}),
                "schema_version": 2, "source_exe": exe.name, "source_sha256": source_hash,
                "imports": imports, "entries": ordered, "resource_errors": resource_errors,
            }
        catalog["text_format_version"] = 2
        rendered = render_pairs(ordered)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    args.catalog.parent.mkdir(parents=True, exist_ok=True)
    args.text.parent.mkdir(parents=True, exist_ok=True)
    args.catalog.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.text.write_text(rendered, encoding="utf-8")
    print(f"{len(ordered)} entries -> {args.catalog}")
    if catalog.get("resource_errors"):
        print(f"{len(catalog['resource_errors'])} resource parse errors; inspect catalog before claiming coverage", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
