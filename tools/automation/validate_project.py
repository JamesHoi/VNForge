#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ABSOLUTE_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/]{2}|/)")
REQUIRED_TOP_LEVEL = {
    "schema_version", "project", "engine", "runtime", "paths", "archives",
    "text", "probe", "ui", "images", "patch", "smoke", "research", "tools", "pipeline",
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def find_repo_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "global_config.json").is_file():
            return candidate
    raise FileNotFoundError("could not find global_config.json")


def collect_project_paths(data: dict[str, Any]) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []

    def add(label: str, value: Any) -> None:
        if isinstance(value, str):
            fields.append((label, value))

    add("runtime.exe", data.get("runtime", {}).get("exe"))
    for key, value in data.get("paths", {}).items():
        add(f"paths.{key}", value)
    for index, archive in enumerate(data.get("archives", [])):
        add(f"archives[{index}].path", archive.get("path"))
    for key in ("source", "runtime_output"):
        add(f"text.{key}", data.get("text", {}).get(key))
    add("probe.workspace", data.get("probe", {}).get("workspace"))
    for key in ("catalog", "translator_file", "runtime_log"):
        add(f"ui.{key}", data.get("ui", {}).get(key))
    for key in ("catalog", "originals", "handoff", "editable", "rebuilt"):
        add(f"images.{key}", data.get("images", {}).get(key))
    add("images.roundtrip.report", data.get("images", {}).get("roundtrip", {}).get("report"))
    for key in ("project", "output_dll", "generated_config"):
        add(f"patch.{key}", data.get("patch", {}).get(key))
    for key in ("config", "recording", "output"):
        add(f"smoke.{key}", data.get("smoke", {}).get(key))
    for key in ("engine_report", "tool_report"):
        add(f"research.{key}", data.get("research", {}).get(key))
    add("pipeline.state_file", data.get("pipeline", {}).get("state_file"))
    for key, value in data.get("tools", {}).get("overrides", {}).items():
        add(f"tools.overrides.{key}", value)
    return fields


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a v2 galgame project.json")
    parser.add_argument("project", type=Path, help="project root or project.json")
    args = parser.parse_args()

    project_file = args.project if args.project.is_file() else args.project / "project.json"
    project_file = project_file.resolve()
    errors: list[str] = []
    try:
        data = load_json(project_file)
    except Exception as exc:
        print(f"ERROR: cannot load {project_file}: {exc}", file=sys.stderr)
        return 2

    if data.get("schema_version") != 2:
        errors.append("schema_version must be 2")
    missing = sorted(REQUIRED_TOP_LEVEL - set(data))
    if missing:
        errors.append("missing top-level fields: " + ", ".join(missing))
    if data.get("text", {}).get("automatic_translation") is not False:
        errors.append("text.automatic_translation must be false")

    for label, value in collect_project_paths(data):
        if not value:
            errors.append(f"{label} must be a non-empty relative path")
        elif ABSOLUTE_PATH.match(value):
            errors.append(f"{label} must not be absolute: {value}")

    repo_root = find_repo_root(project_file.parent)
    registry = load_json(repo_root / "global_config.json").get("tools", {})
    referenced: set[str] = set(data.get("tools", {}).get("required", []))
    referenced.update(data.get("tools", {}).get("overrides", {}).keys())
    for archive in data.get("archives", []):
        referenced.update(archive.get("tool_ids", []))
    referenced.update(data.get("images", {}).get("tool_ids", []))
    unknown = sorted(referenced - set(registry))
    if unknown:
        errors.append("unknown tool IDs: " + ", ".join(unknown))

    archive_ids = {archive.get("id") for archive in data.get("archives", []) if archive.get("id")}
    image_archive_ids = set(data.get("images", {}).get("source_archive_ids", []))
    unknown_archives = sorted(image_archive_ids - archive_ids)
    if unknown_archives:
        errors.append("images.source_archive_ids contains unknown archive IDs: " + ", ".join(unknown_archives))

    schema_path = repo_root / "schemas" / "project.schema.json"
    try:
        import jsonschema  # type: ignore
    except ImportError:
        pass
    else:
        validator = jsonschema.Draft202012Validator(load_json(schema_path))
        for issue in sorted(validator.iter_errors(data), key=lambda item: list(item.path)):
            location = ".".join(str(part) for part in issue.path) or "<root>"
            message = f"schema {location}: {issue.message}"
            if message not in errors:
                errors.append(message)

    state_rel = data.get("pipeline", {}).get("state_file")
    if isinstance(state_rel, str) and state_rel and not ABSOLUTE_PATH.match(state_rel):
        state_path = project_file.parent / state_rel
        if not state_path.is_file():
            errors.append(f"pipeline state file is missing: {state_rel}")
        else:
            try:
                state = load_json(state_path)
            except Exception as exc:
                errors.append(f"cannot load pipeline state file {state_rel}: {exc}")
            else:
                expected_id = data.get("project", {}).get("id")
                if state.get("project_id") != expected_id:
                    errors.append("pipeline state project_id does not match project.id")
                try:
                    import jsonschema  # type: ignore
                except ImportError:
                    pass
                else:
                    state_schema = load_json(repo_root / "schemas" / "pipeline_state.schema.json")
                    state_validator = jsonschema.Draft202012Validator(state_schema)
                    for issue in sorted(state_validator.iter_errors(state), key=lambda item: list(item.path)):
                        location = ".".join(str(part) for part in issue.path) or "<root>"
                        errors.append(f"pipeline schema {location}: {issue.message}")

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(f"OK: {project_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
