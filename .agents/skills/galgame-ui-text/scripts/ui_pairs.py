"""Strict, escaped star-pair UI handoff; only target lines are editable."""
from __future__ import annotations

import re
from typing import Any

PAIR = re.compile(r"^(★★|☆☆)(.+?)\1 (.*)$")


def escape_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")


def unescape_text(value: str) -> str:
    result = []
    index = 0
    escapes = {"\\": "\\", "r": "\r", "n": "\n", "t": "\t"}
    while index < len(value):
        char = value[index]
        if char == "\\":
            index += 1
            if index >= len(value) or value[index] not in escapes:
                raise ValueError("unknown or trailing TXT escape; use \\\\ for a literal backslash")
            char = escapes[value[index]]
        result.append(char)
        index += 1
    return "".join(result)


def index_entries(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed = {}
    for entry in entries:
        key = entry.get("key")
        if not isinstance(key, str) or not key or key in indexed:
            raise ValueError(f"invalid or duplicate catalog key: {key!r}")
        if not isinstance(entry.get("source"), str) or not isinstance(entry.get("translation", ""), str):
            raise ValueError(f"non-string source/translation: {key}")
        indexed[key] = entry
    return indexed


def render_pairs(entries: list[dict[str, Any]]) -> str:
    index_entries(entries)
    lines = ["# UI star-pair v2. Edit only targets; escapes: \\\\, \\n, \\r, \\t.", ""]
    for entry in entries:
        if not entry.get("translatable", True):
            continue
        lines += [f"★★{entry['key']}★★ {escape_text(entry['source'])}",
                  f"☆☆{entry['key']}☆☆ {escape_text(entry.get('translation', ''))}", ""]
    return "\n".join(lines)


def import_pairs(content: str, entries: list[dict[str, Any]], *, allow_legacy: bool = False) -> dict[str, str]:
    indexed = {key: value for key, value in index_entries(entries).items() if value.get("translatable", True)}
    seen: dict[str, dict[str, str]] = {}
    escaped = content.startswith("# UI star-pair v2.")
    if not escaped and not (allow_legacy and content.startswith("# Generated UI catalog.")):
        raise ValueError("missing or unsupported UI TXT header; v2 requires its escape-format header, and legacy TXT requires an explicit v1 catalog")
    pending: str | None = None
    for number, line in enumerate(content.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        match = PAIR.fullmatch(line)
        if not match:
            raise ValueError(f"invalid UI TXT line {number}; source/target text must be on one escaped line")
        marker, key, value = match.groups()
        if key not in indexed:
            raise ValueError(f"unknown or non-translatable key at line {number}: {key}")
        if escaped:
            value = unescape_text(value)
        pair = seen.setdefault(key, {})
        if marker in pair:
            raise ValueError(f"duplicate {marker} key at line {number}: {key}")
        if marker == "★★":
            if pending is not None:
                raise ValueError(f"missing target for {pending}")
            if value != indexed[key]["source"]:
                raise ValueError(f"immutable source drift at line {number}: {key}")
            pending = key
        else:
            if pending != key:
                raise ValueError(f"target without matching source at line {number}: {key}")
            pending = None
        pair[marker] = value
    missing = [key for key in indexed if set(seen.get(key, {})) != {"★★", "☆☆"}]
    if missing:
        raise ValueError(f"missing source/target pairs: {missing[:5]}")
    return {key: pair["☆☆"] for key, pair in seen.items()}


def merge_entries(previous: list[dict[str, Any]], extracted: list[dict[str, Any]]) -> list[dict[str, Any]]:
    old = index_entries(previous)
    new = index_entries(extracted)
    for key, entry in old.items():
        if entry.get("source_type") == "runtime-api" and key not in new:
            new[key] = dict(entry)
            continue
        if key not in new:
            raise ValueError(f"catalog key disappeared: {key}; write new outputs and review a migration instead of overwriting")
        if new[key]["source"] != entry["source"]:
            raise ValueError(f"catalog source drift: {key}")
        for field in ("resource_type", "resource_id", "language"):
            if field in entry and entry[field] != new[key].get(field):
                raise ValueError(f"catalog resource identity drift ({field}): {key}; review a migration instead of overwriting")
        # Preserve reviewed per-entry metadata as well as its target.
        new[key] = {**entry, **new[key], "translation": entry.get("translation", "")}
    return [new[key] for key in sorted(new)]
