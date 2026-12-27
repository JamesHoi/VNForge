# Muted background capture on Windows

Start from a validated technical handoff. Read [silent tests](silent-tests.md). Use a new sandbox copy with isolated saves and known startup behavior. Avoid launchers that hand audio to an unowned process. Confirm the window belongs to the launched process or a verified same-image child in the private job and that all routes keep the caller desktop handle open. Do not activate the foreground or switch desktops to repair a failed test.

## Discover compatibility

Run from the skill directory with Python 3.11+, Pillow, pywin32, comtypes, pywinauto, pynput and rapidocr_onnxruntime. Check dependencies locally before launching. A zero-only audio test can verify session monitoring.

```text
python -B scripts/test_route_audio.py --silent-check
python -B scripts/probe_capture.py --exe <TEST_COPY>/<ENTRY_EXE> --output <NEW_REPORT> --at 3 7 12 --all-methods
python -B scripts/project_route_cli.py smoke --project-root <PROJECT_ROOT> --background --dry-run
python -B scripts/project_route_cli.py smoke --project-root <PROJECT_ROOT> --background
```

The standalone probe runs without input and uses a fresh private desktop. Times are offsets after finding a window. `--startup-timeout` bounds that search. `--all-methods` tests the available backends once at each offset. The normal path retries failures and stops at the first usable client frame. `--require-change` requires a material change at each later sample. Use this only when the route predicts movement. A static title can be valid. A cursor blink cannot prove advancement.

Read `capture.json` and check `blocking_reasons` for incomplete frames, missing motion, process mismatch or unverified audio. Exit 0 means all requested samples passed pixel and mute checks. Inspect the frames yourself before accepting the route. An unverified sample or mute yields a blocked result. Keep the nonzero status and all failed attempts. Inspect `window_pid`, `window_audio_verified`, and the job's `owned_pids` and `remaining_pids` for a self-relaunching game. A dialog is retained for diagnosis and excluded from the usable sample count. Never equate a static launcher or splash with a verified title or dialogue. No observed session does not prove silence. Log ownership, device scope, each mute check, errors and exit restoration. Preserve the session record even when graphics initialization fails.

## Choose evidence

- Capture only a known client, adjusting for its DPI. Try PrintWindow client, cropped full or basic, WM_PRINTCLIENT, and a unique same-size child. The optional per-HWND Windows Graphics Capture helper is built with `msvc-patch-workflow` from `scripts/capture_hwnd.vcxproj`, Release x64. Build in a private copy of the scripts and retain `Release/capture_hwnd.exe` next to that copy. It can be unavailable on a hidden desktop. The final window-DC path is restricted to an isolated private desktop and checked for occlusion. Never grab the caller's full screen.
- Reject stale or wrong owners, hung calls, damaged buffers, wrong dimensions, incomplete client area, near-solid black or white and nearly featureless images. A legitimate fade can fail this test. Wait for a known stable point and record a new sample. Inspect same-PID dialogs for the actual startup blocker. A launcher, modal, splash or another route is not the requested scene.
- `project_route_cli.py --background` creates a unique desktop and requests `postmessage` for replay/smoke. Verify an expected state change before saving a route. Interactive recording requires the visible desktop. For direct smoke/capture calls, `--capture-report <new.json>` preserves attempts, `--capture-method <method>` pins a backend after discovery, and `--changed-from <client.png>` checks change against a valid same-size client frame. Programmatic callers can use `capture_window_image(info, desktop_name)` within the retained desktop and mute scopes.
- Store the comparison at original resolution. Check actual dialogue, glyph shape, punctuation, font fallback, nameplates, menu states, LOG and save/load with `galgame-render-regression`. A passing bitmap heuristic alone does not establish correctness.

## Optional engine diagnostic

For a compatible KAG test copy with a known readable startup script, check the local project's layer, timer and save APIs first. If supported, append the text of `scripts/kag_preview.tjs` after KAG initialization **only on the disposable copy**, preserving its encoding. It exports up to six BMPs at three-second intervals next to the test EXE. Use a clean directory and add `--read-kag-previews` to the probe. This option only collects existing diagnostic output, it does not modify game files. Do not add the script to an installed game, patch or release.

Inspect `diagnostics.frames` separately. A valid preview can demonstrate a changed internal scene despite a white OS window. It may omit native menus, movies, hardware compositing and final scaling. It never contributes to the count of usable OS frames. Stop blind input on an unresolved frame. For project adapters require a visually confirmed state, the same HWND/PID and a verified guard before each known action. Remove the disposable copy and compare the original baseline hashes. If the engine or desktop cannot supply a valid presented client, retain the blocker and finish applicable offline work.
