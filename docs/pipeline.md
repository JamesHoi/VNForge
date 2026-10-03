# Technical localization pipeline

This document defines what “AI completed the technical localization” means. It does not mean the game has been machine-translated. It means a human can now supply translation and artwork without another round of engine research.

## State model

Every v2 project has:

- `project.json`: stable identity, paths, evidence, tools, build commands, probe limits, and text/UI/image deployment contracts.
- `pipeline_state.json`: current stage, evidence, blockers, next action, and human-input state.
- a private project Git repository for code, normalized text, config, and notes; game files and extracted assets are ignored by default.

Update state with:

```powershell
python tools/automation/pipeline_state.py set-stage <PROJECT_ROOT> <stage> <status> --evidence <relative-path>
```

## Ordered closure

1. Project bootstrap
   - Create the v2 schema, standard paths, nested instructions, local ignore rules, and state file.
   - Human installs or copies the playable game; originals remain read-only.
2. Engine identification
   - Combine executable/archive evidence with VNDB, Kungal, and general web research.
   - Preserve release conflicts instead of borrowing a different edition's engine blindly.
3. Tool resolution
   - Search registered and unregistered contents of `tools`, environment overrides, repository candidates, PATH, and local config.
   - Confirm both reading and writing capability. Record missing pieces.
4. One-line text probe
   - First pass the `galgame-text-roundtrip` handoff gate: as soon as stable records are extracted, export translator-facing UTF-8 `★★ source` / `☆☆ target` TXT under `08_Asset/extract_txt/`, initialize targets from sources, and validate the directory. The extractor's intermediate format does not need to be JSON.
   - Do not begin probe editing, archive rebuilding, or runtime testing while only a machine catalog, decoded buffer, console dump, or loose plaintext exists.
   - Extract a safe early script, change at most one dialogue line within `probe.max_dialogue_lines`, rebuild, deploy, and preserve the command.
   - Use the exact record reached by the saved baseline route. Prove decoded bytes, text/control dispatch, glyph/layout input, and the final presentation path; plaintext in memory is not sufficient.
   - If CP936 text decodes correctly but renders blank, inspect upstream CP932 lead-byte/control classifiers before changing fonts or adding broader API Hooks.
   - The probe is disposable technical evidence, not translation output and not permission for batch translation.
5. Native UI roundtrip
   - Use `galgame-ui-text` to inventory titles, PE resources, classic menu bars/drop-downs/submenus, dialogs, message boxes, and runtime-created controls. A translated title alone does not close this track.
   - Apply the bounded UI probe by default. An explicit request to complete the native UI authorizes that UI scope for the named project; record it and verify every applicable surface without expanding the dialogue probe budget. Never globally replace child-control text.
6. Image inventory and roundtrip
   - Classify image-backed text, proprietary formats, archive ownership, movies, and loose overrides.
   - Export proprietary originals plus immutable, human-handoff PNGs under `08_Asset/`; keep returned/edited artwork under `06_Translation/`.
   - Run an unchanged decode→editable→native rebuild/repack→decode comparison, then prove sandbox loading. If there is no translatable image, record `not_applicable` with evidence.
7. Patch build and deployment
   - Build hooks via MSBuild when required, produce `Patch.dll`, and deploy with the configured method only to the sandbox.
8. Sandbox smoke test
   - Reuse a verified saved route, or have the agent discover the shortest path to the first dialogue line from screenshots and save the actual inputs. Verify the saved route by replaying from a fresh launch.
   - For observed startup logos/movies, try a single skip input and re-check the screen before accepting a long playback wait. Keep the slow route until a shorter fresh-launch replay reaches the same first dialogue; do not blindly continue skipping into menus or dialogue.
   - Prefer hidden-desktop capture and background input when they work and fit the user's preference. Keep the existing human `record`/F8 flow as a fallback for a concrete capture/input/navigation blocker or an explicit manual preference; missing human recording alone is not a reason to stop.
   - Verify title/UI as applicable, the one-line text probe, and image loading. For a text-rendering failure, record the first broken boundary among decode, dispatch, glyph, and presentation rather than reporting only that the screenshot is blank.
   - Record success, failure, or a concrete blocker.

When every technical stage is `complete` or `not_applicable`, the state becomes `waiting-for-human-translation-and-art`. After reviewed human files arrive, run the already-proven import/rebuild/deploy commands; do not repeat engine discovery.

## Reverse escalation

For startup crashes, silent exits, hangs, or obsolete media/license dependencies, use `galgame-legacy-startup`. Prefer an applicable official compatibility update after verifying its edition and prerequisite data; a changed executable establishes a new baseline whose resources, addresses, and route must be revalidated. Diagnose the actual failing boundary and continue bounded local reverse engineering when needed. When localization is also authorized, verify separate original-language repair and localized variants from the same accepted repair implementation, each with a fresh direct launch through its first dialogue. A compatibility-only request requires only the original-language repair and does not authorize translation. Startup diagnostics may precede extraction; in a localization task, they do not waive the later text-handoff gate or count as localization completion.

Before native PE static or dynamic analysis, run `pe-unpack-preflight` on a copied executable. Use Detect It Easy as the reproducible CLI detector and Exeinfo PE only as optional corroboration. Prefer a recognized packer's own unpacker; use XVolkolak only as a candidate generator for its supported simple packers. An unpacked PE becomes the analysis baseline only after structural validation, a clean detector re-scan, and the real sandbox route pass.

Then start with strings, signatures, imports, xrefs, IDA-NO-MCP, and IDAPython against the selected binary hash. Move to Frida when plaintext exists only at runtime, calls are indirect, addresses are unstable, data is unpacked/decrypted dynamically, or static evidence cannot explain behavior. If no unpack candidate passes runtime validation, debug the packed original to its post-unpack OEP instead of feeding a broken dump to IDA. Use debugger automation or Unicorn only for the smallest remaining blocker. Save binary hashes, module-relative RVAs, scripts, sample inputs, logs, and conclusions.

## Completion evidence

“Tool exists”, “files extracted”, “DLL compiled”, and “PNG opens” are intermediate results. Completion requires reproducible commands plus sandbox evidence for the actual runtime route. A stage may be `not_applicable`; it may not be silently skipped.
