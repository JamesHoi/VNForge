#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


REVERSE_SKILLS = [
    "rev-dex-dumper", "rev-frida", "rev-idapython", "rev-ios-dump",
    "rev-struct", "rev-symbol", "rev-u3d-dump", "rev-unicorn-debug",
]


def check_modules(python_exe: str | None, names: tuple[str, ...]) -> dict[str, bool]:
    if not python_exe:
        return {name: False for name in names}
    code = (
        "import importlib.util,json; "
        f"print(json.dumps({{name: importlib.util.find_spec(name) is not None for name in {names!r}}}))"
    )
    process = subprocess.run(
        [python_exe, "-c", code], capture_output=True, text=True, check=False,
    )
    if process.returncode or not process.stdout.strip():
        return {name: False for name in names}
    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError:
        return {name: False for name in names}
    return {name: bool(result.get(name)) for name in names}


def main() -> int:
    parser = argparse.ArgumentParser(description="Check galgame reverse-engineering prerequisites")
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    repo_root = (args.repo_root or Path(__file__).resolve().parents[2]).resolve()
    resolver = repo_root / "tools" / "automation" / "tool_resolver.py"
    process = subprocess.run(
        [sys.executable, str(resolver), "--repo-root", str(repo_root), "--json"],
        capture_output=True, text=True, check=False,
    )
    tools = json.loads(process.stdout).get("tools", {}) if process.stdout.strip() else {}

    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    skill_root = codex_home / "skills"
    skill_status = {
        name: (skill_root / name / "SKILL.md").is_file() for name in REVERSE_SKILLS
    }
    reverse_python = tools.get("python-reverse", {}).get("path")
    module_status = check_modules(reverse_python, ("frida", "pefile", "PIL"))
    payload = {
        "schema_version": 1,
        "python": reverse_python,
        "tools": {key: value.get("status") for key, value in tools.items()},
        "reverse_skills": skill_status,
        "python_modules": module_status,
    }
    failures = [name for name, present in skill_status.items() if not present]
    failures += [name for name in ("ida64", "idat64", "ida-no-mcp", "frida", "python-reverse") if tools.get(name, {}).get("status") != "available"]
    failures += [name for name, present in module_status.items() if not present]
    payload["missing"] = failures

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Python: {reverse_python or 'MISSING'}")
        for name, present in skill_status.items():
            print(f"[{'OK' if present else 'MISSING'}] skill {name}")
        for name, status in payload["tools"].items():
            print(f"[{'OK' if status == 'available' else 'MISSING'}] tool {name}")
        for name, present in module_status.items():
            print(f"[{'OK' if present else 'MISSING'}] module {name}")
    return 2 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
