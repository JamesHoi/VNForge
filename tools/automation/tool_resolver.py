#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


ABSOLUTE_PATH = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/]{2}|/)")
CANDIDATE_SUFFIXES = {
    ".bat", ".cmd", ".exe", ".jar", ".ps1", ".py", ".sln", ".vcxproj", ".zip",
}
SKIP_SCAN_DIRS = {
    ".git", ".sources", ".venvs", ".vs", "__pycache__", "debug", "node_modules", "obj", "x64",
}
SEARCH_STOPWORDS = {
    "additional", "analysis", "archive", "asset", "assets", "batch", "data", "debug", "dynamic",
    "engine", "extract", "game", "main", "pack", "python", "reverse", "runtime", "script", "static",
    "text", "title", "tool", "unpack",
}
GENERIC_ARCHIVE_SUFFIXES = {".arc", ".bin", ".dat", ".dll", ".exe", ".pak"}


def find_repo_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "global_config.json").is_file() and (candidate / "tools").is_dir():
            return candidate
    raise FileNotFoundError("could not find galgame root containing global_config.json")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def validate_global_config(config: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if config.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    for tool_id, spec in config.get("tools", {}).items():
        for value in spec.get("repo_candidates", []):
            normalized = value.replace("\\", "/")
            if ABSOLUTE_PATH.match(value) or not normalized.startswith("tools/"):
                errors.append(
                    f"tools.{tool_id}.repo_candidates must stay under tools: {value}"
                )
    return errors


def load_source_registry(repo_root: Path) -> list[dict[str, Any]]:
    path = repo_root / "tools" / "tools.sources.json"
    if not path.is_file():
        return []
    return load_json(path).get("tools", [])


def source_for_path(path: str, sources: list[dict[str, Any]]) -> dict[str, Any] | None:
    normalized = path.replace("\\", "/").casefold()
    matches = []
    for item in sources:
        prefix = str(item.get("path", "")).replace("\\", "/").strip("/").casefold()
        if prefix and (normalized == prefix or normalized.startswith(prefix + "/")):
            matches.append((len(prefix), item))
    return max(matches, default=(0, None), key=lambda pair: pair[0])[1]


def normalize_search_terms(values: list[str]) -> list[str]:
    result: set[str] = set()
    for value in values:
        compact = re.sub(r"[^a-z0-9]+", "", value.casefold())
        if len(compact) >= 3 and compact not in SEARCH_STOPWORDS:
            result.add(compact)
        for token in re.findall(r"[a-z0-9]+", value.casefold()):
            if len(token) >= 3 and token not in SEARCH_STOPWORDS:
                result.add(token)
    return sorted(result)


def project_search_terms(project: dict[str, Any]) -> list[str]:
    values: list[str] = []
    engine = project.get("engine", {})
    values.extend(str(engine.get(key, "")) for key in ("name", "variant"))
    for archive in project.get("archives", []):
        values.append(str(archive.get("format", "")))
        suffix = Path(str(archive.get("path", ""))).suffix.casefold()
        if suffix and suffix not in GENERIC_ARCHIVE_SUFFIXES:
            values.append(suffix)
        values.extend(str(value) for value in archive.get("tool_ids", []))
    return normalize_search_terms(values)


def scan_global_tools(
    repo_root: Path,
    search_terms: list[str] | None = None,
    max_depth: int = 4,
    examples_per_root: int = 12,
) -> dict[str, Any]:
    tools_root = repo_root / "tools"
    sources = load_source_registry(repo_root)
    terms = normalize_search_terms(search_terms or [])
    roots: list[dict[str, Any]] = []
    matches: list[dict[str, Any]] = []

    for child in sorted(tools_root.iterdir(), key=lambda path: path.name.casefold()):
        if not child.is_dir() or child.name.casefold() in SKIP_SCAN_DIRS or child.name.startswith("."):
            continue
        count = 0
        examples: list[str] = []
        for current, dirnames, filenames in os.walk(child):
            current_path = Path(current)
            depth = len(current_path.relative_to(child).parts)
            dirnames[:] = [
                name for name in dirnames
                if name.casefold() not in SKIP_SCAN_DIRS and not name.startswith(".") and depth < max_depth
            ]
            for filename in sorted(filenames, key=str.casefold):
                candidate = current_path / filename
                if candidate.suffix.casefold() not in CANDIDATE_SUFFIXES:
                    continue
                relative = candidate.relative_to(tools_root).as_posix()
                count += 1
                if len(examples) < examples_per_root:
                    examples.append(relative)
                compact_path = re.sub(r"[^a-z0-9]+", "", relative.casefold())
                if terms and any(term in compact_path for term in terms) and len(matches) < 100:
                    source = source_for_path(relative, sources)
                    matches.append({
                        "path": relative,
                        "kind": candidate.suffix.casefold().lstrip("."),
                        "source_url": source.get("upstream") if source else None,
                    })
        source = source_for_path(child.name, sources)
        roots.append({
            "path": child.name,
            "candidate_count": count,
            "examples": examples,
            "source_url": source.get("upstream") if source else None,
        })
    return {"schema_version": 1, "search_terms": terms, "roots": roots, "matches": matches}


def normalize_candidate(value: str, base: Path) -> Path:
    path = Path(os.path.expandvars(os.path.expanduser(value)))
    return path if path.is_absolute() else base / path


def existing_file(value: str | Path, base: Path) -> Path | None:
    candidate = normalize_candidate(str(value), base)
    try:
        resolved = candidate.resolve(strict=True)
    except (FileNotFoundError, OSError):
        return None
    return resolved if resolved.is_file() else None


def resolve_vswhere_msbuild() -> Path | None:
    roots = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")]
    vswhere_candidates = [
        Path(root) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
        for root in roots
        if root
    ]
    for vswhere in vswhere_candidates:
        if not vswhere.is_file():
            continue
        command = [
            str(vswhere), "-latest", "-products", "*", "-requires",
            "Microsoft.Component.MSBuild", "-find", "MSBuild\\**\\Bin\\MSBuild.exe",
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        for line in result.stdout.splitlines():
            candidate = Path(line.strip())
            if candidate.is_file():
                return candidate.resolve()
    return None


def parse_cli_overrides(values: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"invalid --tool override {value!r}; expected TOOL_ID=PATH")
        tool_id, path = value.split("=", 1)
        result[tool_id.strip()] = path.strip()
    return result


def resolve_tools(
    repo_root: Path,
    project_root: Path | None = None,
    cli_overrides: dict[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    config = load_json(repo_root / "global_config.json")
    errors = validate_global_config(config)
    if errors:
        raise ValueError("; ".join(errors))
    registry = config.get("tools", {})
    local_config: dict[str, Any] = {}
    local_name = config.get("local_override", "global_config.local.json")
    local_path = repo_root / local_name
    if local_path.is_file():
        local_config = load_json(local_path)

    project_config: dict[str, Any] = {}
    if project_root and (project_root / "project.json").is_file():
        project_config = load_json(project_root / "project.json")

    cli_overrides = cli_overrides or {}
    project_overrides = project_config.get("tools", {}).get("overrides", {})
    local_tools = local_config.get("tools", {})
    output: dict[str, dict[str, Any]] = {}

    for tool_id, spec in registry.items():
        attempts: list[dict[str, str]] = []
        found: Path | None = None
        source: str | None = None

        ordered_overrides = [
            ("command-line", cli_overrides.get(tool_id), repo_root),
            ("project", project_overrides.get(tool_id), project_root or repo_root),
        ]
        for label, value, base in ordered_overrides:
            if not value:
                continue
            candidate = existing_file(value, base)
            attempts.append({"source": label, "candidate": str(normalize_candidate(value, base))})
            if candidate:
                found, source = candidate, label
                break

        if not found:
            for env_spec in spec.get("environment", []):
                env_name = env_spec.get("name")
                value = os.environ.get(env_name, "")
                if not value:
                    continue
                append = env_spec.get("append", "")
                candidate_value = str(Path(value) / append) if append else value
                candidate = existing_file(candidate_value, repo_root)
                attempts.append({"source": f"environment:{env_name}", "candidate": candidate_value})
                if candidate:
                    found, source = candidate, f"environment:{env_name}"
                    break

        if not found:
            value = local_tools.get(tool_id, {}).get("path")
            if value:
                candidate = existing_file(value, repo_root)
                attempts.append({"source": "local-config", "candidate": str(normalize_candidate(value, repo_root))})
                if candidate:
                    found, source = candidate, "local-config"

        if not found:
            for value in spec.get("repo_candidates", []):
                candidate = existing_file(value, repo_root)
                attempts.append({"source": "repository", "candidate": str(repo_root / value)})
                if candidate:
                    found, source = candidate, "repository"
                    break

        if not found:
            for command in spec.get("commands", []):
                value = shutil.which(command)
                attempts.append({"source": "PATH", "candidate": command})
                if value:
                    found, source = Path(value).resolve(), "PATH"
                    break

        if not found and spec.get("resolver") == "vswhere-msbuild":
            candidate = resolve_vswhere_msbuild()
            attempts.append({"source": "vswhere", "candidate": "latest Visual Studio MSBuild"})
            if candidate:
                found, source = candidate, "vswhere"

        output[tool_id] = {
            "status": "available" if found else "missing",
            "path": str(found) if found else None,
            "source": source,
            "capabilities": spec.get("capabilities", []),
            "attempts": attempts,
        }
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve portable galgame tool IDs")
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--tool", action="append", default=[], metavar="ID=PATH")
    parser.add_argument("--require", action="append", default=[])
    parser.add_argument("--inventory", action="store_true", help="scan tools for additional artifacts")
    parser.add_argument("--find", action="append", default=[], help="inventory search term such as tcd3 or bgi")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    repo_root = (args.repo_root or find_repo_root(Path.cwd())).resolve()
    project_root = args.project_root.resolve() if args.project_root else None
    overrides = parse_cli_overrides(args.tool)
    try:
        result = resolve_tools(repo_root, project_root, overrides)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    required = list(args.require)
    if project_root and not required:
        project = load_json(project_root / "project.json")
        required = project.get("tools", {}).get("required", [])
    missing = [tool_id for tool_id in required if result.get(tool_id, {}).get("status") != "available"]

    project = load_json(project_root / "project.json") if project_root else {}
    terms = list(args.find)
    if project_root:
        terms.extend(project_search_terms(project))
    inventory = scan_global_tools(repo_root, terms) if (args.inventory or project_root or terms) else None

    payload = {
        "schema_version": 1,
        "repo_root": str(repo_root),
        "project_root": str(project_root) if project_root else None,
        "tools": result,
        "required": required,
        "missing_required": missing,
    }
    if inventory is not None:
        payload["global_inventory"] = inventory
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.report:
        report = args.report if args.report.is_absolute() else (project_root or repo_root) / args.report
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(rendered + "\n", encoding="utf-8")
    if args.json:
        print(rendered)
    else:
        for tool_id, info in result.items():
            marker = "OK" if info["status"] == "available" else "MISSING"
            suffix = f" -> {info['path']} ({info['source']})" if info["path"] else ""
            print(f"[{marker}] {tool_id}{suffix}")
        if missing:
            print("Missing required tools: " + ", ".join(missing), file=sys.stderr)
        if inventory is not None:
            print(
                f"[INVENTORY] scanned {len(inventory['roots'])} roots; "
                f"matched {len(inventory['matches'])} artifacts"
            )
            for match in inventory["matches"][:20]:
                print(f"  {match['kind']}: {match['path']}")
    return 2 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
