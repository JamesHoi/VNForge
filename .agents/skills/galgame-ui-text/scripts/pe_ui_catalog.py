#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable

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
    "messageboxw", "loadmenua", "loadmenuw", "createmenua", "createmenuw",
    "appendmenua", "appendmenuw", "insertmenuitema", "insertmenuitemw",
}
COMMON_UI_TERMS = (
    "ゲーム", "終了", "設定", "保存", "読込", "確認", "画面", "音量",
    "開始", "戻る", "はい", "いいえ", "全画面", "果てしなく",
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
            yield offset, text.strip("\x00 \t\r\n")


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
        candidate = "".join(characters).strip()
        boundary = start == 0 or (start >= 2 and data[start - 2:start] == b"\x00\x00")
        if terminated and (boundary or not require_boundary) and len(candidate) >= minimum and is_useful(candidate, require_japanese):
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
            break
        length = int.from_bytes(blob[cursor:cursor + 2], "little")
        cursor += 2
        byte_length = length * 2
        raw = blob[cursor:cursor + byte_length]
        if len(raw) != byte_length:
            break
        if length:
            yield first_id + index, cursor, raw.decode("utf-16le", errors="replace")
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


def extract_resources(pe: Any) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    root = getattr(pe, "DIRECTORY_ENTRY_RESOURCE", None)
    if not root:
        return entries
    for type_entry in root.entries:
        type_name = resource_label(type_entry)
        if type_name not in {"menu", "dialog", "string", "version"}:
            continue
        for name_entry in type_entry.directory.entries:
            resource_id: int | str = str(name_entry.name) if name_entry.name else name_entry.id
            for language_entry in name_entry.directory.entries:
                data_entry = language_entry.data.struct
                blob = pe.get_data(data_entry.OffsetToData, data_entry.Size)
                base_offset = pe.get_offset_from_rva(data_entry.OffsetToData)
                language = language_entry.id
                if type_name == "string" and isinstance(resource_id, int):
                    for string_id, relative, text in string_table_entries(blob, resource_id):
                        if is_useful(text):
                            entries.append(make_entry(
                                f"pe:string/{language}/{string_id}", "pe-resource", text,
                                "utf-16le", base_offset + relative, type_name, resource_id, language,
                            ))
                    continue
                seen: set[tuple[int, str]] = set()
                for relative, text in utf16_runs(blob, minimum=2):
                    identity = (relative, text)
                    if identity in seen:
                        continue
                    seen.add(identity)
                    entries.append(make_entry(
                        f"pe:{type_name}/{language}/{resource_id}/{relative:04X}",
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


def load_translations(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        existing = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {entry["key"]: entry.get("translation", "") for entry in existing.get("entries", [])}


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract PE and executable UI strings")
    parser.add_argument("exe", type=Path)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--text", type=Path, required=True)
    args = parser.parse_args()

    exe = args.exe.resolve()
    pe = pefile.PE(str(exe), fast_load=False)
    raw = exe.read_bytes()
    translations = load_translations(args.catalog)
    imports = extract_imports(pe)
    entries = extract_resources(pe) + extract_static_strings(pe, raw, imports)
    unique: dict[str, dict[str, Any]] = {}
    for entry in entries:
        entry["translation"] = translations.get(entry["key"], "")
        unique.setdefault(entry["key"], entry)
    ordered = [unique[key] for key in sorted(unique)]
    catalog = {
        "schema_version": 1, "source_exe": exe.name,
        "imports": imports, "entries": ordered,
    }
    args.catalog.parent.mkdir(parents=True, exist_ok=True)
    args.text.parent.mkdir(parents=True, exist_ok=True)
    args.catalog.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Generated UI catalog. Fill only the translation lines; keep keys unchanged.", ""]
    for entry in ordered:
        lines.append(f"★★{entry['key']}★★ {entry['source']}")
        lines.append(f"☆☆{entry['key']}☆☆ {entry['translation']}")
        lines.append("")
    args.text.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(ordered)} entries -> {args.catalog}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
