#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


DIRECTORIES = [
    "00_Raw", "01_Game", "02_SandBox", "03_Patch", "04_Workspace",
    "05_RE_Analysis", "06_Translation", "07_Release", "08_Asset",
    "04_Workspace/build/images", "04_Workspace/probe", "06_Translation/images",
    "08_Asset/extract_txt", "08_Asset/mapping", "08_Asset/extract_img", "08_Asset/images/original",
]


def find_repo_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "global_config.json").is_file() and (candidate / "tools").is_dir():
            return candidate
    raise FileNotFoundError("could not find galgame repository root")


def stable_id(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9_-]+", "-", value.lower()).strip("-")
    if not normalized:
        raise ValueError("project ID must contain an ASCII letter or digit")
    return normalized


def project_template(args: argparse.Namespace) -> dict:
    return {
        "$schema": "../../schemas/project.schema.json",
        "schema_version": 2,
        "project": {
            "id": stable_id(args.id),
            "titles": {"original": args.original_title, "localized": args.localized_title, "aliases": []},
            "developer": args.developer,
            "release": args.release,
            "links": {},
        },
        "engine": {"name": None, "variant": None, "confidence": "unknown", "evidence": []},
        "runtime": {
            "exe": f"01_Game/{args.exe}",
            "architecture": args.architecture,
            "source_code_page": 932,
            "target_code_page": 936,
            "window": {
                "title": {"original": args.original_title, "localized": args.localized_title},
                "selector": {
                    "class_name": None,
                    "top_level_only": True,
                    "module_instance_only": True,
                    "require_caption": True,
                },
            },
        },
        "paths": {
            "raw": "00_Raw", "game": "01_Game", "sandbox": "02_SandBox",
            "patch": "03_Patch", "workspace": "04_Workspace", "analysis": "05_RE_Analysis",
            "translation": "06_Translation", "release": "07_Release", "assets": "08_Asset",
        },
        "archives": [],
        "text": {
            "mode": "manual", "automatic_translation": False,
            "source": "08_Asset/extract_txt", "runtime_output": "04_Workspace/build/text",
            "encoding": "UTF-8", "constraints": [
                "Use pure paired stars and persistent project-wide numeric IDs.",
                "Keep native controls and the registry outside the translator TXT.",
                "Restore from validated target rows only and prove an unchanged roundtrip.",
            ], "commands": {},
        },
        "probe": {
            "policy": "technical-only", "max_dialogue_lines": 1,
            "max_ui_strings": 1, "workspace": "04_Workspace/probe",
        },
        "ui": {
            "catalog": "05_RE_Analysis/ui_catalog.json",
            "translator_file": "06_Translation/ui.txt",
            "runtime_log": "04_Workspace/logs/ui_trace.jsonl",
            "sources": ["pe-resource", "static-string", "runtime-api"],
            "apply_mode": "none",
        },
        "images": {
            "required": None,
            "catalog": "05_RE_Analysis/image_catalog.json",
            "originals": "08_Asset/images/original",
            "handoff": "08_Asset/extract_img",
            "editable": "06_Translation/images",
            "rebuilt": "04_Workspace/build/images",
            "source_archive_ids": [],
            "formats": [],
            "deployment": "unknown",
            "tool_ids": [],
            "commands": {},
            "roundtrip": {
                "status": "pending",
                "verification": "decoded-pixel-equivalence",
                "report": "05_RE_Analysis/image_roundtrip.json",
            },
        },
        "patch": {
            "project": "03_Patch/Patch.vcxproj", "output_dll": "02_SandBox/Patch.dll",
            "generated_config": "03_Patch/game_config_autogen.h",
            "deployment": "setdll" if args.with_patch else "none",
        },
        "smoke": {
            "config": "04_Workspace/ocr_state/route_config.json",
            "recording": "04_Workspace/ocr_state/entry_recording.json",
            "output": "04_Workspace/ocr_state/output", "expected": [],
        },
        "research": {
            "engine_report": "05_RE_Analysis/engine_detection.json",
            "tool_report": "05_RE_Analysis/tool_resolution.json", "sources": [],
        },
        "tools": {
            "required": ["python-reverse", "msbuild", "setdll", "patch-project-generator"]
            if args.with_patch else ["python-reverse"],
            "overrides": {},
        },
        "pipeline": {
            "state_file": "pipeline_state.json",
            "terminal_target": "waiting-for-human-translation-and-art",
        },
    }


def pipeline_state_template(args: argparse.Namespace) -> dict:
    stage_names = (
        "project_bootstrap", "engine_identification", "tool_resolution", "text_probe",
        "ui_text_roundtrip", "image_inventory", "image_roundtrip", "patch_build", "sandbox_smoke",
    )
    stages = {name: {"status": "pending", "evidence": []} for name in stage_names}
    stages["project_bootstrap"] = {"status": "complete", "evidence": ["project.json"]}
    return {
        "$schema": "../../schemas/pipeline_state.schema.json",
        "schema_version": 1,
        "project_id": stable_id(args.id),
        "current_stage": "engine_identification",
        "terminal_target": "waiting-for-human-translation-and-art",
        "stages": stages,
        "human_inputs": {"translation": "not-requested", "art": "not-requested"},
        "blockers": [],
        "next_action": "Identify the engine and record local evidence.",
        "updated_at": None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a v2 galgame project scaffold")
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--id", required=True)
    parser.add_argument("--original-title", required=True)
    parser.add_argument("--localized-title", required=True)
    parser.add_argument("--exe", required=True)
    parser.add_argument("--developer", default="")
    parser.add_argument("--release", default="")
    parser.add_argument("--architecture", choices=("unknown", "x86", "x64"), default="unknown")
    parser.add_argument("--with-patch", action="store_true", help="generate a Patch.dll MSVC project")
    parser.add_argument("--no-git", action="store_true", help="skip git init for this new project")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    root = args.project_root.resolve()
    project_file = root / "project.json"
    if project_file.exists() and not args.force:
        parser.error(f"refusing to overwrite existing {project_file}; use --force explicitly")
    root.mkdir(parents=True, exist_ok=True)
    for directory in DIRECTORIES:
        (root / directory).mkdir(parents=True, exist_ok=True)

    project_file.write_text(json.dumps(project_template(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    state_file = root / "pipeline_state.json"
    state_file.write_text(json.dumps(pipeline_state_template(args), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    agents = root / "AGENTS.md"
    if not agents.exists():
        agents.write_text(
            "# Project instructions\n\nRead `project.json` and `pipeline_state.json` first. Keep originals read-only "
            "and mutate runtime files only in `02_SandBox/`. Do not perform bulk or deliverable translation. "
            "The `probe` budget permits at most one early dialogue line and the configured small UI sample solely "
            "to prove the technical roundtrip. Use clean star pairs with project-wide IDs and a private mapping. "
            "Keep each game test muted with the per-process guard. Keep title-specific skills under `.agents/skills/`.\n",
            encoding="utf-8",
        )
    ignore = root / ".gitignore"
    if not ignore.exists():
        ignore.write_text(
            "00_Raw/\n01_Game/\n02_SandBox/\n07_Release/\n"
            "08_Asset/\n04_Workspace/build/\n04_Workspace/logs/\n04_Workspace/ocr_state/output/\n"
            "04_Workspace/ocr_state/**/screenshots/\n04_Workspace/ocr_state/**/frames/\n"
            "03_Patch/Debug/\n03_Patch/Release/\n03_Patch/x64/\n"
            "*.exe\n*.dll\n*.pdb\n*.obj\n*.ilk\n*.tlog\n*.exp\n*.lib\n*.i64\n*.id0\n*.id1\n*.nam\n*.til\n",
            encoding="utf-8",
        )
    if args.with_patch:
        repo_root = find_repo_root(Path(__file__).resolve())
        generator = repo_root / "tools" / "PatchTemplate" / "scripts" / "new_patch_project.py"
        result = subprocess.run(
            [
                sys.executable, str(generator), str(root), "--project-name", "Patch",
                "--target-exe", args.exe, "--display-name", args.localized_title,
                "--window-name", args.original_title,
            ],
            check=False,
        )
        if result.returncode:
            raise RuntimeError("patch project generation failed")
    if not args.no_git and not (root / ".git").exists():
        result = subprocess.run(["git", "init", str(root)], check=False)
        if result.returncode:
            raise RuntimeError("git init failed")
    print(project_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
