---
name: runtime-smoke-route
description: Run muted visual-novel tests, discover a screenshot-guided route and verify real in-game rendering. Use for launches, first-dialogue probes, replay, recording, capture, smoke checks and retests.
---

# Runtime Smoke Route

## Before any launch

Use [silent tests](references/silent-tests.md) for every test, including an original build, a packaging check, a retry, a movie and an audio test. Arm the per-process guard before launching. Confirm mute and wait for the owned process to exit before verifying restoration. A hidden desktop alone does not silence audio. Never mute the device, another app, a user-owned process or the released game. With no working guard, continue offline work and repair the test path before launching.

## Overview

Use this after the project already has a runnable sandbox build.

The default pattern is:
1. reuse a verified project-local route if one already exists
2. otherwise let the agent launch the sandbox, inspect screenshots, and navigate to the first dialogue line
3. save the observed clicks, keys, and timing as a project-local route
4. replay from a fresh launch and verify the same dialogue screenshot before accepting the route
5. use the retained human `record` command when the user prefers it or automatic discovery encounters a concrete input, capture, or navigation blocker

Do not stop solely because a human has not recorded a route. Automatic discovery is an agent workflow using the available UI tools and the helpers below; the bundled CLI does not have an `auto` or `discover` subcommand.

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
- the first dialogue line needs a reproducible launch/menu path
- the agent needs a repeatable runtime verification path

Use screenshots to select actions; do not invent coordinates or repeatedly click without observing the result. First resolve startup errors and distinguish a blank capture from a game that has not rendered. An installer, crash, or missing runtime is a startup blocker, not merely a missing route.

Route startup crashes, silent exits, hangs, or obsolete media/license dependencies through `galgame-legacy-startup` before continuing route verification.

## Agent route discovery

1. Launch only the configured sandbox EXE and identify its process and window. Keep that same launched process while observing and acting; do not launch a new copy for each screenshot. If a launcher or movie changes the visible window or child control, reacquire the input target within that same process instead of continuing to click a hidden or obsolete game window.
2. Inspect a fresh screenshot or supported accessibility state. Choose the visible start/new-game control, wait for transitions, and inspect again after each action. A blank scene after New Game can be a normal click-to-continue wait, independently of any earlier OP skip. Before classifying it as a rendering failure, try one client click or plausible advance key when the visible state contains no dialogue or blocking modal, then inspect again. Save that extra input if it reveals text; do not keep clicking once the first line appears. Stop at the first actual dialogue line; save that screenshot and its original text before selecting a bounded translation probe.
3. Use available computer-use tools or a project-local adapter to the shared window, capture, and input helpers. Reuse a working adapter instead of creating a second automation framework. If the user wants unobtrusive operation, try a hidden desktop with `postmessage`; verify that both capture and input work for this game. Foreground interaction remains available when permitted, with target focus verified before each input.
4. Record the actions that actually succeeded, using client-relative coordinates and measured timing. Match the existing recording schema version 2: `window_title`, `window_rect`, `client_size`, `timeline`, and `events` containing `kind`, `delay`, and `payload`. Click payloads use `button`, `client_x`, `client_y`, `x_ratio`, and `y_ratio`; key payloads use `key`. Preserve inter-event delay semantics, startup pre-roll, and the final wait needed to display dialogue. Do not claim the human pressed F8 for an agent-created route.
5. Save the candidate at the configured recording path, retaining any existing verified route until replacement succeeds. Replay it from a fresh sandbox launch with the shared `replay`/`smoke` commands and compare the resulting scene and dialogue. Adjust waits only from observed failures; route JSON existing on disk alone is not verification.
6. Record discovery mode, screenshots, input mode, and replay outcome in project evidence and `pipeline_state.json`. Once the route is verified, continue the text/glyph/image checks automatically within the task scope. A baseline route does not itself prove Chinese rendering or image roundtrip completion.

### Skippable startup sequences

When a fresh screenshot shows a startup logo or opening movie rather than a menu or dialogue, prefer testing one click in the game client and inspecting another screenshot after a short wait instead of automatically waiting for the entire sequence. If it has no effect, consider one plausible skip key supported by the observed game, then inspect again; do not send blind click/key bursts. Once a title, selection, or dialogue appears, stop skipping and choose the next action from that new state. Never advance past the first dialogue to make a route faster.

Keep a working slow route as a fallback while testing a shorter candidate. Save the successful skip input and observed transition timing, then verify from a fresh launch that the shorter route reaches the same first dialogue. Do not replace long waits with guessed short sleeps, remove movie files, or rewrite scenario flow to avoid playback. If skipping is ineffective, retain a bounded wait and the evidence rather than repeatedly trying the same input.

If two observed attempts at the same necessary interaction make no progress, inspect the input mode/window state once, then use the manual fallback if it remains blocked. Stop earlier when no usable screenshot or supported input mechanism is available. State the specific blocker and retain the latest screenshot; do not spend the turn guessing menus.

Before asking the user to record, explain what prevented automatic discovery and that recording is a one-time step after which replay and smoke can run automatically. Honor an explicit request for manual recording without requiring an automatic attempt first.

## Manual recording workflow (retained)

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
- if the menu flow changes materially, rediscover or record again instead of patching by guesswork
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
- `--keep-open` only on an explicit request. The guard stays active and the CLI waits for the owned game to exit. The default CLI releases the test process after its command.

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
- a shorter observed route, whether agent-discovered or manually recorded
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

Read [background capture](references/background-capture.md) first. Prefer `scripts/probe_capture.py` on a fresh disposable copy for unknown engines, then `scripts/project_route_cli.py smoke --project-root <PROJECT_ROOT> --background` for the confirmed route. A usable frame must show the expected client area, not a launcher, startup error or transition. Save per-attempt results, including any blocked frame. Internal engine previews are separate diagnostics. Never fall back to a full-desktop grab. For a self-relaunch, verify the new window and audio PID against the same executable and private test job. Keep the guard active until the job is empty. Record the last observed scene separately from the usable frame count.

The bundled script supports two replay modes:
- `foreground`: uses real mouse/keyboard input only when a visible interactive run is appropriate
- `postmessage`: best-effort background replay for standard Win32 windows

For a truly non-intrusive smoke run:
- launch the game on a hidden desktop via `--desktop-name CodexSmokeDesktop`
- use `postmessage`
- capture the screenshot from that hidden desktop window
- do not promise success for every engine; some custom render windows still ignore background messages

Rules:
- select the input mode from observed support and the user's foreground/background preference; a working hidden-desktop route does not require a separate foreground run
- if a requested hidden desktop cannot be created, opened, or used for launch/attachment, stop and report the error; never silently fall back to the Default desktop
- keep a caller-owned desktop handle open through the entire launch/attach, ready, input, capture, and cleanup scope. The CLI does this with `desktop_scope`; project adapters importing the helpers must use the same context around their whole route (`create=True` only when launching, otherwise open an existing desktop). Closing the last caller handle can make a still-live remote HWND unusable; reopening requires enumerating and reacquiring its window again. Never switch the user's input desktop to work around this.
- `foreground` must reacquire and verify the target window immediately before every click or key; a one-time `SetForegroundWindow` call is not sufficient because Windows may reject it or another app may steal focus during recorded delays
- if foreground verification fails, stop the replay instead of sending real input to whichever application is active
- a successful foreground route does not prove background support; verify a `postmessage` replay separately before using it for unattended tests
- do not promise that `postmessage` works for every engine; many games ignore it

## Verification strategy

A first-line probe confirms navigation only. For a localized build use galgame-render-regression before reporting success. Compare original-size screenshots, not just OCR. Check terminal punctuation, font consistency, LOG and the original title design proactively. Save the session evidence with each test result.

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
- whether the route was agent-discovered or manually recorded, and the fresh-launch replay evidence

Also add a short human-readable note to the project `QUICKSTART.md`.

## Scope limits

This skill is for runtime smoke verification only.

It does not imply:
- full game automation
- full OCR QA over all assets
- replacing script extraction or text rebuild work
- blind clicking without inspecting the current game state
