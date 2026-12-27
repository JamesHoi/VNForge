#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


DEFAULT_CONFIG_REL = Path("04_Workspace") / "ocr_state" / "route_config.json"


def find_repo_root(start: Path) -> Path:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / "tools").exists() and (candidate / ".agents" / "skills").exists():
            return candidate
    raise FileNotFoundError("Cannot infer <GALGAME_ROOT>; expected tools/ and .agents/skills/")


def load_config(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_project_path(project_root: Path, value: str | None, default_rel: Path | None = None) -> Path | None:
    if value:
        return (project_root / value).resolve()
    if default_rel is None:
        return None
    return (project_root / default_rel).resolve()


def add_option(command: list[str], flag: str, value) -> None:
    if value is None:
        return
    command.extend([flag, str(value)])


def build_command(mode: str, project_root: Path, config: dict) -> list[str]:
    repo_root = find_repo_root(project_root)
    tool = repo_root / ".agents" / "skills" / "runtime-smoke-route" / "scripts" / "windows_route_smoke.py"
    recording = resolve_project_path(project_root, config.get("recording"), Path("04_Workspace") / "ocr_state" / "entry_recording.json")
    output_dir = resolve_project_path(project_root, config.get("output_dir"), Path("04_Workspace") / "ocr_state" / "output")
    exe = resolve_project_path(project_root, config.get("exe"))
    window_title = config.get("window_title")
    expected = config.get("expected")

    record_cfg = config.get("record", {})
    replay_cfg = config.get("replay", {})
    smoke_cfg = config.get("smoke", {})

    command = [sys.executable, str(tool), mode]

    if mode == "record":
        add_option(command, "--recording", recording)
        add_option(command, "--exe", exe)
        add_option(command, "--window-title", window_title)
        add_option(command, "--desktop-name", record_cfg.get("desktop_name"))
        add_option(command, "--window-timeout", record_cfg.get("window_timeout", 60))
        add_option(command, "--countdown", record_cfg.get("countdown", 3))
        add_option(command, "--ready-timeout", record_cfg.get("ready_timeout", 0.0))
        add_option(command, "--ready-stable-seconds", record_cfg.get("ready_stable_seconds", 0.0))
        add_option(command, "--min-client-width", record_cfg.get("min_client_width", 320))
        add_option(command, "--min-client-height", record_cfg.get("min_client_height", 240))
        if record_cfg.get("keep_open", False):
            command.append("--keep-open")
        return command

    if mode == "replay":
        add_option(command, "--recording", recording)
        add_option(command, "--exe", exe)
        add_option(command, "--window-title", window_title)
        add_option(command, "--desktop-name", replay_cfg.get("desktop_name"))
        add_option(command, "--window-timeout", replay_cfg.get("window_timeout", 60))
        add_option(command, "--startup-delay", replay_cfg.get("startup_delay", 1.0))
        add_option(command, "--ready-timeout", replay_cfg.get("ready_timeout", 0.0))
        add_option(command, "--ready-stable-seconds", replay_cfg.get("ready_stable_seconds", 0.0))
        add_option(command, "--min-client-width", replay_cfg.get("min_client_width", 320))
        add_option(command, "--min-client-height", replay_cfg.get("min_client_height", 240))
        add_option(command, "--min-event-delay-ms", replay_cfg.get("min_event_delay_ms", 0))
        add_option(command, "--min-click-delay-ms", replay_cfg.get("min_click_delay_ms", 0))
        add_option(command, "--input-mode", replay_cfg.get("input_mode", "foreground"))
        add_option(command, "--click-burst", replay_cfg.get("click_burst", 1))
        add_option(command, "--click-hold-ms", replay_cfg.get("click_hold_ms", 30))
        add_option(command, "--click-interval-ms", replay_cfg.get("click_interval_ms", 60))
        return command

    if mode == "smoke":
        add_option(command, "--recording", recording)
        add_option(command, "--exe", exe)
        add_option(command, "--window-title", window_title)
        add_option(command, "--desktop-name", smoke_cfg.get("desktop_name"))
        add_option(command, "--expected", expected)
        add_option(command, "--window-timeout", smoke_cfg.get("window_timeout", 60))
        add_option(command, "--startup-delay", smoke_cfg.get("startup_delay", 1.0))
        add_option(command, "--settle-seconds", smoke_cfg.get("settle_seconds", 1.0))
        add_option(command, "--ready-timeout", smoke_cfg.get("ready_timeout", 0.0))
        add_option(command, "--ready-stable-seconds", smoke_cfg.get("ready_stable_seconds", 0.0))
        add_option(command, "--min-client-width", smoke_cfg.get("min_client_width", 320))
        add_option(command, "--min-client-height", smoke_cfg.get("min_client_height", 240))
        add_option(command, "--min-event-delay-ms", smoke_cfg.get("min_event_delay_ms", 0))
        add_option(command, "--min-click-delay-ms", smoke_cfg.get("min_click_delay_ms", 0))
        add_option(command, "--output-dir", output_dir)
        add_option(command, "--input-mode", smoke_cfg.get("input_mode", "foreground"))
        add_option(command, "--min-confidence", smoke_cfg.get("min_confidence", 0.0))
        add_option(command, "--click-burst", smoke_cfg.get("click_burst", 1))
        add_option(command, "--click-hold-ms", smoke_cfg.get("click_hold_ms", 30))
        add_option(command, "--click-interval-ms", smoke_cfg.get("click_interval_ms", 60))
        add_option(command, "--capture-method", smoke_cfg.get("capture_method"))
        for key in ("capture_report", "changed_from"):
            if smoke_cfg.get(key):
                add_option(command, "--" + key.replace("_", "-"), resolve_project_path(project_root, smoke_cfg[key]))
        if smoke_cfg.get("no_replay", False):
            command.append("--no-replay")
        return command

    raise ValueError(f"Unsupported mode: {mode}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Project-aware wrapper for the reusable runtime-smoke-route skill")
    parser.add_argument("mode", choices=("record", "replay", "smoke"))
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--config", type=Path, default=None, help="Project-local config JSON; defaults to 04_Workspace/ocr_state/route_config.json")
    parser.add_argument("--dry-run", action="store_true", help="Print the resolved command instead of running it")
    parser.add_argument("--background", action="store_true",
                        help="Run replay/smoke on a private desktop using postmessage")
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    config_path = args.config.resolve() if args.config else (project_root / DEFAULT_CONFIG_REL).resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Missing route config: {config_path}")

    config = load_config(config_path)
    if args.background:
        if args.mode == "record":
            parser.error("interactive recording needs manual input on the visible desktop")
        import uuid
        settings = config.setdefault(args.mode, {})
        settings.update(input_mode="postmessage", desktop_name="Route_" + uuid.uuid4().hex)
    command = build_command(args.mode, project_root, config)

    if args.dry_run:
        print(" ".join(f'"{part}"' if " " in part else part for part in command))
        return 0

    if args.mode == "record":
        print("[runtime-smoke-route] One-time manual step: click from launch to the first dialogue line, then press F8.")
        print("[runtime-smoke-route] After this recording is saved, replay and smoke can run automatically.")

    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(main())
