---
name: runtime-smoke-route
description: Build a reusable galgame smoke-test route by letting the human record one path from launch to the first dialogue line, then replaying that route later for screenshot and optional OCR verification. Use when an agent must verify real in-game text without rediscovering menu clicks every run.
---

# Runtime Smoke Route

## Overview

Use this after the project already has a runnable sandbox build.

The default pattern is:
1. human starts the recorder first
2. the recorder launches or waits for the game window
3. human clicks to the first dialogue line once
4. the tool records those clicks and keys into a project-local JSON file
5. later test runs replay that same route
6. the tool captures one screenshot and optionally OCR-checks one expected probe line

Use the bundled script:
- `<GALGAME_ROOT>/.agents/skills/runtime-smoke-route/scripts/windows_route_smoke.py`

Preferred project-facing entrypoint:
- `<GALGAME_ROOT>/.agents/skills/runtime-smoke-route/scripts/project_route_cli.py`

Project config example:
- `<GALGAME_ROOT>/.agents/skills/runtime-smoke-route/references/project_route_config.example.json`

Keep reusable instructions path-portable with `<GALGAME_ROOT>` and `<PROJECT_ROOT>`.
Keep generic logic in the shared skill. Keep only per-project config/data under the project.

## When to use it

Use this skill when:
- text rebuild and runtime deployment already work at least once
- the first dialogue line is not trivial to reach by hand every run
- the user is willing to record the path once
- the agent needs a repeatable runtime verification path

Do not waste tokens making the agent guess menu clicks by trial and error if the user can record once.
Before asking the user to record, say clearly: this is a one-time manual step; after it is saved, replay and smoke can run automatically.

## Recording workflow

Recommended record command:

```powershell
python <GALGAME_ROOT>/.agents/skills/runtime-smoke-route/scripts/project_route_cli.py record --project-root <PROJECT_ROOT>
```

Default project files:
- `<PROJECT_ROOT>/04_Workspace/ocr_state/route_config.json`
- `<PROJECT_ROOT>/04_Workspace/ocr_state/entry_recording.json`
- `<PROJECT_ROOT>/04_Workspace/ocr_state/output/`

When `--exe` is available, treat it as the primary attach key. `--window-title` should be optional refinement, not a hard requirement.
Use the low-level `windows_route_smoke.py` directly only when a project needs custom flags not covered by the shared project wrapper.

Workflow:
1. run the record command first
2. let the recorder launch the EXE or wait for the target window
3. confirm the tool prints the attached game window title
4. manually click from launch/menu to the first dialogue line
5. press `F8` to stop recording
6. by default the recorder force-closes the game process after saving the route

If recording saves `0 events`, the usual cause is not title mojibake; it is that the game window resized or moved after attach and the old click bounds were stale. Prefer enabling the same window-ready waiting for record that you use for replay.

Rules:
- record relative clicks and keys only once per stable route
- record against the game client area, not terminal or launcher windows
- keep the route short: launch/menu to first dialogue line
- save the recording under the active project, not in shared repository documentation
- save config and output artifacts under the active project, not in shared skills
- if the menu flow changes materially, record again instead of patching by guesswork
- if replay precision is poor with an old route file, re-record after tool updates instead of trying to salvage stale coordinates

## Replay and smoke commands

Replay a saved route:

```powershell
python <GALGAME_ROOT>/.agents/skills/runtime-smoke-route/scripts/project_route_cli.py replay --project-root <PROJECT_ROOT>
```

Run the smoke check:

```powershell
python <GALGAME_ROOT>/.agents/skills/runtime-smoke-route/scripts/project_route_cli.py smoke --project-root <PROJECT_ROOT>
```

Optional:
- `--config <PROJECT_ROOT>/04_Workspace/ocr_state/route_config.json`
- `--dry-run`
- `--keep-open` for smoke only when the user explicitly wants the launched game left running after screenshot/OCR

Useful options:
- `--desktop-name`: launch and search the game on a separate hidden Windows desktop so the smoke run does not appear on the user's current desktop
- `--startup-delay`: wait after the window appears before replay starts
- `--ready-timeout`: extra time budget to wait for the game window to finish resizing/loading
- `--ready-stable-seconds`: require the client size/rect to stay unchanged for this long before replay
- `--min-client-width` / `--min-client-height`: ignore tiny pre-init windows and wait for the real game client size
- `--min-event-delay-ms`: clamp every replayed event to at least this delay
- `--min-click-delay-ms`: clamp replayed click events to at least this delay, useful when the game misses rapid menu clicks
- `--settle-seconds`: wait after replay before screenshot/OCR
- `--window-timeout`: wait longer for slow starts
- `--no-replay`: skip route playback and just capture/OCR the current window
- `--output-dir`: choose where screenshots and OCR JSON are written
- `--click-burst`: replay each recorded click multiple times
- `--click-hold-ms`: hold mouse-down longer before release
- `--click-interval-ms`: gap between repeated replay clicks

If a game tends to miss menu clicks, prefer:
- simpler human recording
- window-ready waiting via `--ready-timeout` and `--ready-stable-seconds`
- a replay delay floor via `--min-click-delay-ms`
- stronger replay via `--click-burst 2` or `3`
- a slightly longer `--click-hold-ms`

Exact replay rule:
- default to `click_burst = 1`, `min_event_delay_ms = 0`, and `min_click_delay_ms = 0`
- only raise those values when a specific game proves it drops inputs
- if replay "clicks too many times", check `click_burst` first

During recording, the tool now prints each captured click/key immediately. If you do not see a `Captured click:` line, that input was not recorded and you should pause briefly before clicking again.

Recording schema version 2 stores both the recorder countdown as `timeline.pre_roll_seconds` and the time from the last captured event to F8 as `timeline.tail_wait_seconds`. Replay waits for the same pre-roll, dispatches events against one cumulative `perf_counter` timeline, and restores the recorded tail wait before returning. This prevents three forms of drift: a replay starting earlier than the recording after window attach, click-hold/window-refresh overhead being added to every recorded inter-event delay, and screenshots being taken before a final transition that the human waited through before pressing F8. Older recordings remain readable; re-record them to gain exact saved pre-roll/tail timing, or add independently documented timing metadata.

## Background testing

The bundled script supports two replay modes:
- `foreground`: focuses the window and replays real mouse/keyboard input; this is the default reliable path
- `postmessage`: best-effort background replay for standard Win32 windows

For a truly non-intrusive smoke run:
- launch the game on a hidden desktop via `--desktop-name CodexSmokeDesktop`
- use `postmessage`
- capture the screenshot from that hidden desktop window
- do not promise success for every engine; some custom render windows still ignore background messages

Rules:
- first make the route work with `foreground`
- `foreground` must reacquire and verify the target window immediately before every click or key; a one-time `SetForegroundWindow` call is not sufficient because Windows may reject it or another app may steal focus during recorded delays
- if foreground verification fails, stop the replay instead of sending real input to whichever application is active
- only then try `postmessage` if the user wants later tests in the background
- do not promise that `postmessage` works for every engine; many games ignore it

## Verification strategy

The most useful smoke verification path is:
1. inject one obvious early probe line
2. replay the saved route
3. capture one screenshot
4. OCR only that screenshot
5. compare OCR text with the expected probe string
6. close the launched game automatically unless the user explicitly asked to keep it open

Good probe strings are:
- unique
- short
- high-contrast on screen
- unlikely to collide with nearby UI text

Examples:
- `probe-text-01`
- `cn-probe-123`

## What to leave behind in the project

After the route works, document:
- sandbox EXE path
- route config path
- route recording path
- record command
- replay command
- smoke command
- expected probe text
- screenshot output directory
- what success, failure, and inconclusive mean for the project

Also add a short human-readable note to the project `QUICKSTART.md`.

## Scope limits

This skill is for runtime smoke verification only.

It does not imply:
- full game automation
- full OCR QA over all assets
- replacing script extraction or text rebuild work
- forcing AI to discover the route by blind clicking
