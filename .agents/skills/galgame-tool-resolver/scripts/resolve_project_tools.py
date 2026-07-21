#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def find_repo_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "global_config.json").is_file():
            return candidate
    raise FileNotFoundError("could not find galgame repository root")


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve tools required by a galgame project")
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--tool", action="append", default=[], metavar="ID=PATH")
    parser.add_argument("--allow-missing", action="store_true")
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    project = json.loads((project_root / "project.json").read_text(encoding="utf-8-sig"))
    repo_root = find_repo_root(project_root)
    report = project_root / project["research"]["tool_report"]
    command = [
        sys.executable, str(repo_root / "tools" / "automation" / "tool_resolver.py"),
        "--repo-root", str(repo_root), "--project-root", str(project_root),
        "--report", str(report),
    ]
    for value in args.tool:
        command.extend(["--tool", value])
    result = subprocess.run(command, check=False)
    if result.returncode and args.allow_missing:
        return 0
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
