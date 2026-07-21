#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def slug(value: str) -> str:
    result = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return result or "case"


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a focused reverse-engineering case")
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--target", required=True, help="project-relative target file")
    parser.add_argument("--question", required=True)
    args = parser.parse_args()

    root = args.project_root.resolve()
    project = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
    analysis = root / project["paths"]["analysis"] / "cases" / slug(args.name)
    analysis.mkdir(parents=True, exist_ok=True)
    case = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target": args.target,
        "question": args.question,
        "status": "static",
        "static_passes": [],
        "dynamic_trigger": None,
        "dynamic_artifacts": [],
        "conclusion": None,
    }
    path = analysis / "case.json"
    if path.exists():
        parser.error(f"case already exists: {path}")
    path.write_text(json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
