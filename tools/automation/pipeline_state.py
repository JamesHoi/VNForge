#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


STAGES = (
    "project_bootstrap",
    "engine_identification",
    "tool_resolution",
    "text_probe",
    "ui_text_roundtrip",
    "image_inventory",
    "image_roundtrip",
    "patch_build",
    "sandbox_smoke",
)
STATUSES = ("pending", "in_progress", "complete", "not_applicable", "blocked")
TERMINAL_TARGET = "waiting-for-human-translation-and-art"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def project_and_state(project_arg: Path) -> tuple[Path, Path, dict[str, Any]]:
    project_file = project_arg if project_arg.is_file() else project_arg / "project.json"
    project_file = project_file.resolve()
    project = load_json(project_file)
    state_rel = project.get("pipeline", {}).get("state_file")
    if not isinstance(state_rel, str) or not state_rel:
        raise ValueError("project.json has no pipeline.state_file")
    state_path = project_file.parent / state_rel
    return project_file, state_path, project


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def initial_state(project: dict[str, Any]) -> dict[str, Any]:
    stages = {name: {"status": "pending", "evidence": []} for name in STAGES}
    stages["project_bootstrap"] = {"status": "complete", "evidence": ["project.json"]}
    return {
        "$schema": "../../schemas/pipeline_state.schema.json",
        "schema_version": 1,
        "project_id": project["project"]["id"],
        "current_stage": "engine_identification",
        "terminal_target": TERMINAL_TARGET,
        "stages": stages,
        "human_inputs": {"translation": "not-requested", "art": "not-requested"},
        "blockers": [],
        "next_action": "Identify the engine and record local evidence.",
        "updated_at": now(),
    }


def recompute(state: dict[str, Any]) -> None:
    statuses = state["stages"]
    if all(statuses[name]["status"] in ("complete", "not_applicable") for name in STAGES):
        state["current_stage"] = TERMINAL_TARGET
        state["human_inputs"]["translation"] = "waiting"
        if state["human_inputs"]["art"] != "not-applicable":
            state["human_inputs"]["art"] = "waiting"
        state["next_action"] = "Wait for human translation and artwork; then rebuild from the reviewed inputs."
        return
    for name in STAGES:
        if statuses[name]["status"] not in ("complete", "not_applicable"):
            state["current_stage"] = name
            return


def validate_state(state: dict[str, Any], project: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if state.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if state.get("project_id") != project.get("project", {}).get("id"):
        errors.append("project_id does not match project.json")
    stage_data = state.get("stages", {})
    for name in STAGES:
        item = stage_data.get(name)
        if not isinstance(item, dict):
            errors.append(f"missing stage: {name}")
        elif item.get("status") not in STATUSES:
            errors.append(f"invalid status for {name}: {item.get('status')}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize and update a galgame technical pipeline state")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("project", type=Path)
    init.add_argument("--force", action="store_true")

    set_stage = sub.add_parser("set-stage")
    set_stage.add_argument("project", type=Path)
    set_stage.add_argument("stage", choices=STAGES)
    set_stage.add_argument("status", choices=STATUSES)
    set_stage.add_argument("--evidence", action="append", default=[])
    set_stage.add_argument("--next-action", default=None)

    validate = sub.add_parser("validate")
    validate.add_argument("project", type=Path)

    args = parser.parse_args()
    _, state_path, project = project_and_state(args.project)
    if args.command == "init":
        if state_path.exists() and not args.force:
            parser.error(f"refusing to overwrite {state_path}; use --force explicitly")
        state_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(state_path, initial_state(project))
        print(state_path)
        return 0

    if not state_path.is_file():
        parser.error(f"pipeline state does not exist: {state_path}; run init first")
    state = load_json(state_path)
    if args.command == "set-stage":
        state["stages"][args.stage]["status"] = args.status
        for evidence in args.evidence:
            if evidence not in state["stages"][args.stage]["evidence"]:
                state["stages"][args.stage]["evidence"].append(evidence)
        if args.next_action is not None:
            state["next_action"] = args.next_action
        state["updated_at"] = now()
        recompute(state)
        write_json(state_path, state)
        print(state_path)
        return 0

    errors = validate_state(state, project)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 2
    print(f"OK: {state_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
