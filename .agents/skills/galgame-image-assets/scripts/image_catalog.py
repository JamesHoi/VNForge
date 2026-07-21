#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def stable_id(relative: str) -> str:
    normalized = relative.replace("\\", "/").casefold().encode("utf-8")
    return "img-" + hashlib.sha256(normalized).hexdigest()[:16]


def inspect_image(path: Path) -> dict[str, Any]:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return {"decode_status": "uninspected", "width": None, "height": None, "mode": None, "has_alpha": None}
    try:
        with Image.open(path) as image:
            image.load()
            has_alpha = "A" in image.getbands() or "transparency" in image.info
            return {
                "decode_status": "readable",
                "width": image.width,
                "height": image.height,
                "mode": image.mode,
                "has_alpha": has_alpha,
            }
    except Exception:
        return {"decode_status": "needs-converter", "width": None, "height": None, "mode": None, "has_alpha": None}


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a deterministic image catalog from project.json")
    parser.add_argument("project", type=Path, help="project root or project.json")
    parser.add_argument("--output", type=Path, help="override the catalog output path")
    args = parser.parse_args()

    project_file = args.project if args.project.is_file() else args.project / "project.json"
    project_file = project_file.resolve()
    project_root = project_file.parent
    project = load_json(project_file)
    images = project.get("images")
    if not isinstance(images, dict):
        parser.error("project.json has no images section")

    originals = project_root / images["originals"]
    if not originals.is_dir():
        parser.error(f"image originals directory does not exist: {originals}")
    output = args.output.resolve() if args.output else project_root / images["catalog"]

    items: list[dict[str, Any]] = []
    for source in sorted((item for item in originals.rglob("*") if item.is_file()), key=lambda item: item.relative_to(originals).as_posix().casefold()):
        relative = source.relative_to(originals).as_posix()
        item_id = stable_id(relative)
        metadata = inspect_image(source)
        items.append({
            "id": item_id,
            "source_path": relative,
            "handoff_path": relative + ".png",
            "editable_path": relative + ".png",
            "rebuilt_path": relative,
            "source_format": source.suffix.lower().lstrip(".") or "unknown",
            "byte_size": source.stat().st_size,
            "sha256": digest(source),
            **metadata,
        })

    catalog = {
        "schema_version": 1,
        "project_id": project["project"]["id"],
        "originals_root": images["originals"],
        "handoff_root": images["handoff"],
        "editable_root": images["editable"],
        "rebuilt_root": images["rebuilt"],
        "items": items,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"cataloged {len(items)} files: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
