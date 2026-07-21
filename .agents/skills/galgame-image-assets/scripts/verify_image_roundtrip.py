#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def image_facts(path: Path) -> dict[str, Any]:
    try:
        from PIL import Image  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Pillow is required; install it in the selected Python environment") from exc
    with Image.open(path) as image:
        original_mode = image.mode
        rgba = image.convert("RGBA")
        pixels = rgba.tobytes()
        return {
            "width": image.width,
            "height": image.height,
            "source_mode": original_mode,
            "rgba_sha256": hashlib.sha256(pixels).hexdigest(),
        }


def collect(path: Path) -> dict[str, Path]:
    if path.is_file():
        return {path.name: path}
    if path.is_dir():
        return {
            item.relative_to(path).as_posix(): item
            for item in sorted(path.rglob("*"))
            if item.is_file()
        }
    raise FileNotFoundError(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare decoded image pixels after an unchanged rebuild")
    parser.add_argument("original_decoded", type=Path)
    parser.add_argument("rebuilt_decoded", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    original_root = args.original_decoded.resolve()
    rebuilt_root = args.rebuilt_decoded.resolve()
    originals = collect(original_root)
    rebuilt = collect(rebuilt_root)
    names = sorted(set(originals) | set(rebuilt), key=str.casefold)
    items: list[dict[str, Any]] = []
    passed = True
    for name in names:
        if name not in originals:
            items.append({"path": name, "status": "unexpected-rebuilt"})
            passed = False
            continue
        if name not in rebuilt:
            items.append({"path": name, "status": "missing-rebuilt"})
            passed = False
            continue
        try:
            before = image_facts(originals[name])
            after = image_facts(rebuilt[name])
        except Exception as exc:
            items.append({"path": name, "status": "decode-error", "error": str(exc)})
            passed = False
            continue
        equal = (
            before["width"] == after["width"]
            and before["height"] == after["height"]
            and before["rgba_sha256"] == after["rgba_sha256"]
        )
        items.append({"path": name, "status": "passed" if equal else "pixel-mismatch", "original": before, "rebuilt": after})
        passed = passed and equal

    report = {
        "schema_version": 1,
        "verification": "decoded-pixel-equivalence",
        "status": "passed" if passed else "failed",
        "original_decoded": args.original_decoded.as_posix(),
        "rebuilt_decoded": args.rebuilt_decoded.as_posix(),
        "items": items,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{report['status']}: {args.report}")
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
