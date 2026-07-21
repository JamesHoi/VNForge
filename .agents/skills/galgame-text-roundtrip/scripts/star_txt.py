#!/usr/bin/env python3
"""Write and validate translator-facing galgame star-pair TXT files."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


STAR_RE = re.compile(r"^(?P<mark>★★|☆☆)(?P<key>.+?)(?P=mark) (?P<text>.*)$")


class StarTxtError(ValueError):
    pass


@dataclass(frozen=True)
class StarRecord:
    key: str
    source: str
    target: str | None = None


def _check_field(name: str, value: str) -> None:
    if "\r" in value or "\n" in value:
        raise StarTxtError(f"{name} contains an embedded newline")


def write_star_file(
    records: Iterable[StarRecord],
    output: Path,
    *,
    header: str | None = None,
) -> dict[str, object]:
    """Write stable pairs and initialize a missing target from its source."""
    rows: list[str] = []
    if header:
        for line in header.splitlines():
            rows.append(f"# {line}")
        rows.append("")

    seen: set[str] = set()
    count = 0
    for record in records:
        key = str(record.key)
        source = str(record.source)
        target = source if record.target is None else str(record.target)
        if not key:
            raise StarTxtError("stable key is empty")
        if "★★" in key or "☆☆" in key:
            raise StarTxtError(f"stable key contains a star delimiter: {key!r}")
        _check_field("stable key", key)
        _check_field(f"source for {key}", source)
        _check_field(f"target for {key}", target)
        if key in seen:
            raise StarTxtError(f"duplicate stable key: {key}")
        seen.add(key)
        rows.extend((f"★★{key}★★ {source}", f"☆☆{key}☆☆ {target}", ""))
        count += 1

    if count == 0:
        raise StarTxtError("refusing to write an empty star TXT")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(rows), encoding="utf-8", newline="\n")
    return {"output": str(output), "record_count": count}


def validate_star_file(path: Path, *, require_initialized: bool = False) -> int:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise StarTxtError(f"{path}: UTF-8 BOM is not allowed")
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise StarTxtError(f"{path}: not valid UTF-8: {exc}") from exc

    pending: tuple[str, str, int] | None = None
    seen: set[str] = set()
    count = 0
    for number, line in enumerate(lines, 1):
        if not line or line.startswith("#"):
            continue
        match = STAR_RE.fullmatch(line)
        if not match:
            raise StarTxtError(f"{path}:{number}: invalid star row")
        mark = match.group("mark")
        key = match.group("key")
        text = match.group("text")
        if mark == "★★":
            if pending is not None:
                raise StarTxtError(
                    f"{path}:{number}: source row appears before target for {pending[0]!r}"
                )
            if key in seen:
                raise StarTxtError(f"{path}:{number}: duplicate stable key {key!r}")
            pending = (key, text, number)
            continue

        if pending is None:
            raise StarTxtError(f"{path}:{number}: target row has no preceding source row")
        source_key, source_text, source_line = pending
        if key != source_key:
            raise StarTxtError(
                f"{path}:{number}: target key {key!r} does not match "
                f"source key {source_key!r} at line {source_line}"
            )
        if require_initialized and text != source_text:
            raise StarTxtError(
                f"{path}:{number}: target for {key!r} is not initialized from source"
            )
        seen.add(key)
        pending = None
        count += 1

    if pending is not None:
        raise StarTxtError(f"{path}: missing target row for {pending[0]!r}")
    if count == 0:
        raise StarTxtError(f"{path}: contains no star pairs")
    return count


def validate_path(path: Path, *, require_initialized: bool = False) -> dict[str, object]:
    if path.is_file():
        files = [path]
    elif path.is_dir():
        files = sorted(candidate for candidate in path.rglob("*.txt") if candidate.is_file())
    else:
        raise StarTxtError(f"path does not exist: {path}")
    if not files:
        raise StarTxtError(f"no TXT files found under {path}")

    record_count = sum(
        validate_star_file(candidate, require_initialized=require_initialized)
        for candidate in files
    )
    return {
        "status": "passed",
        "path": str(path),
        "file_count": len(files),
        "record_count": record_count,
        "require_initialized": require_initialized,
        "format": "utf-8-star-pair",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate translator-facing UTF-8 star-pair TXT before runtime testing"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate = subparsers.add_parser("validate")
    validate.add_argument("path", type=Path)
    validate.add_argument("--require-initialized", action="store_true")
    args = parser.parse_args(argv)

    try:
        result = validate_path(args.path, require_initialized=args.require_initialized)
    except (OSError, StarTxtError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
