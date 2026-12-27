# Technical localization pipeline

This document defines the technical localization milestone and the additional closure required for an explicitly authorized complete localization. Technical completion means translation and artwork can be supplied without another round of engine research; it does not establish that the requested full localization is finished.

## Resolve the authorized scope

Keep a technical-only request within the configured dialogue/UI probe budgets. An explicit complete-localization request covers scenario text, native UI, and Japanese text baked into system/menu/settings images for the named or active game. This includes a short request such as “汉化游戏” when the user has already expressly established that meaning; do not ask for the same authorization again. Record the accepted scope in the private project. Do not infer whole-game AI translation authority for unselected projects or from a technical probe alone.

For system images, preserve English lettering, exact dimensions, type style, alpha behavior and each button state. Scene/background/CG lettering remains outside this scope unless requested. Use `galgame-system-image-localize` for the edited images and the existing `galgame-ui-text` track for native controls; keep immutable exports and the original technical evidence.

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
   - Use `galgame-project-bootstrap` to create the v2 schema, standard paths, nested instructions, private Git baseline and state file. Verify both the local ignore rules and the public repository boundary.
   - Use the supplied playable install, or `galgame-install-media` to prepare the user's existing local installation materials when needed. Originals remain read-only.
2. Engine identification
   - Combine executable/archive evidence with VNDB, Kungal, and general web research.
   - Preserve release conflicts instead of borrowing a different edition's engine blindly.
3. Tool resolution
   - Search registered and unregistered contents of `tools`, environment overrides, repository candidates, PATH, and local config.
   - Confirm both reading and writing capability. Record missing pieces.
4. One-line text probe
   - First pass the `galgame-text-roundtrip` handoff gate: as soon as stable records are extracted, export translator-facing UTF-8 `★★ source` / `☆☆ target` TXT under `08_Asset/extract_txt/`, initialize targets from sources, and validate the directory. The extractor's intermediate format does not need to be JSON.
   - Use one persistent seven-digit occurrence ID per visible record across the agreed edition. Keep control tokens, original byte and record anchors, native keys, source hashes and the high-water mark in a private `08_Asset/mapping/<revision>` snapshot. Follow the [clean handoff guide](../.agents/skills/galgame-text-roundtrip/references/clean-handoff.md). Preserve previous drafts and ambiguous migrations. Match returns by global ID and original, independent of TXT names or pair order. Verify an unchanged byte roundtrip before testing edits.
   - Do not begin probe editing, archive rebuilding, or runtime testing while only a machine catalog, decoded buffer, console dump, or loose plaintext exists.
   - Extract a safe early script, change at most one dialogue line within `probe.max_dialogue_lines`, rebuild, deploy, and preserve the command.
   - Use the exact record reached by the saved baseline route. Prove decoded bytes, text/control dispatch, glyph/layout input, and the final presentation path; plaintext in memory is not sufficient.
   - If CP936 text decodes correctly but renders blank, inspect upstream CP932 lead-byte/control classifiers before changing fonts or adding broader API Hooks.
   - The probe is disposable technical evidence, not translation output and not permission for batch translation.
5. Native UI roundtrip
   - Use `galgame-ui-text` to inventory titles, PE resources, classic menu bars/drop-downs/submenus, dialogs, message boxes, and runtime-created controls. A translated title alone does not close this track.
   - Apply the bounded UI probe by default. An explicit request to complete the native UI authorizes that UI scope for the named project; record it and verify every applicable surface without expanding the dialogue probe budget. Never globally replace child-control text.
   - Complete-localization authorization supplies the corresponding scenario, native UI and system-image scope independently of the technical probe. Keep the probe as a small reproducible test; complete the authorized translation in separate drafts and build outputs.
6. Image inventory and roundtrip
   - Classify image-backed text, proprietary formats, archive ownership, movies, and loose overrides.
   - Export proprietary originals plus immutable, human-handoff PNGs under `08_Asset/`; keep returned/edited artwork under `06_Translation/`.
   - Run an unchanged decode→editable→native rebuild/repack→decode comparison, then prove sandbox loading. If there is no translatable image, record `not_applicable` with evidence.
   - For authorized system-image edits, also prove edited PNG→native→decoded-pixel equivalence and inspect the applicable screens and states. Do not report inventory or unchanged roundtrip as completed lettering work.
7. Patch build and deployment
   - Build hooks via MSBuild when required and prove the configured deployment in the sandbox. Prefer verified changed-resource overlays when appropriate. After that proof, deploy only owned changes to the explicitly declared writable game delivery directory, preserving backups, user saves and unknown files. Never use pristine `01_Game/` or `00_Raw/` as mutable deployment targets.
8. Sandbox smoke test
   - Reuse a verified saved route, or have the agent discover the shortest path to the first dialogue line from screenshots and save the actual inputs. Verify the saved route by replaying from a fresh launch.
   - For observed startup logos/movies, try a single skip input and re-check the screen before accepting a long playback wait. Keep the slow route until a shorter fresh-launch replay reaches the same first dialogue; do not blindly continue skipping into menus or dialogue.
   - Prefer hidden-desktop capture and background input when they work and fit the user's preference. Keep the existing human `record`/F8 flow as a fallback for a concrete capture/input/navigation blocker or an explicit manual preference; missing human recording alone is not a reason to stop.
   - Use `msvc-patch-workflow` for native builds. For every game launch, including baseline and packaged builds, arm the single-process guard before launch, verify the correct audio session and restore it after exit. Do not change device settings. Use [background capture](../.agents/skills/runtime-smoke-route/references/background-capture.md) and reject empty, clipped or stale frames. A layer preview, modal or logo cannot confirm the final dialogue.
   - Verify title/UI as applicable, the one-line text probe, and image loading. For a text-rendering failure, record the first broken boundary among decode, dispatch, glyph, and presentation rather than reporting only that the screenshot is blank.
   - Record success, failure, or a concrete blocker.
9. Complete-localization regression and delivery, when authorized
   - Use `galgame-translation-memory` for [private reference tables and reviewed assignment](../.agents/skills/galgame-translation-memory/references/commands.md). Compare sibling branches and replay scripts, inspect exceptions, share only exact supported matches and expand back to every original occurrence. Follow `translate-zh` for Chinese editorial work. Keep imported drafts and human approvals separate.
   - Reconcile every scenario batch and explicit exclusion with the merged build; report body text, repeated speaker names/choices, native UI and system-image coverage separately. Structural import success does not establish semantic accuracy or visual acceptance.
   - Use `galgame-render-regression` for normal/continued dialogue, speaker labels, choices and LOG/history. Verify original voiced dialogue during ordinary advancement and original voice replay from LOG where supported; missing or substituted audio is not a passing result.
   - Save into an unused test slot and inspect the generated default title, save/overwrite and load confirmations, and the save/load list. Close the game, relaunch, re-open the list and load that slot. Confirm persisted titles are readable and the expected dialogue/voice state resumes. Preserve existing saves and identify test-created files.
   - Verify the exact delivered build and actual game EXE in the declared game directory. Record its hashes, current host conditions, observed inputs and relevant screenshots/audio/resource evidence. Restore temporary skip, auto and diagnostic settings. Bounded coverage remains bounded; do not describe it as a full playthrough.

When every technical stage is `complete` or `not_applicable`, the technical state becomes `waiting-for-human-translation-and-art`. For a technical-only task this is the terminal target. If full translation is authorized, continue the agreed work and track its coverage, exclusions, build and acceptance evidence separately in existing project state fields or private reports; do not treat the technical state as full-localization completion or invent an incompatible schema state. After reviewed files arrive, reuse the proven import/rebuild/deploy commands.

## Reverse escalation

For an existing Crass archive handler, consult the [plugin reference](../.agents/skills/galgame-reverse-orchestrator/references/crass-plugins.md) before preparing a new tool.

For startup crashes, silent exits, hangs, or obsolete media/license dependencies, use `galgame-legacy-startup`. Prefer an applicable official compatibility update after verifying its edition and prerequisite data; a changed executable establishes a new baseline whose resources, addresses, and route must be revalidated. Diagnose the actual failing boundary and continue bounded local reverse engineering when needed. When localization is also authorized, verify separate original-language repair and localized variants from the same accepted repair implementation, each with a fresh direct launch through its first dialogue. A compatibility-only request requires only the original-language repair and does not authorize translation. Startup diagnostics may precede extraction; in a localization task, they do not waive the later text-handoff gate or count as localization completion.

For a requested original-language repair with direct-EXE acceptance, first prove a disposable game-directory candidate, then test the actual original-language game EXE by double-clicking it in the declared writable delivery directory. Verify first dialogue, normal exit and a fresh relaunch with original resources. A PowerShell/batch helper, diagnostic locale launcher, debugger, or manually prepared temporary disc mount can isolate a dependency, but success under those conditions alone is not a finished original repair. Diagnose and resolve the dependency within the authorized repair, or record it as an unresolved limit. Preserve the pristine original separately; never conceal a required launcher or mount behind a claim of direct startup.

Before native PE static or dynamic analysis, run `pe-unpack-preflight` on a copied executable. Use Detect It Easy as the reproducible CLI detector and Exeinfo PE only as optional corroboration. Prefer a recognized packer's own unpacker; use XVolkolak only as a candidate generator for its supported simple packers. An unpacked PE becomes the analysis baseline only after structural validation, a clean detector re-scan, and the real sandbox route pass.

Then start with strings, signatures, imports, xrefs, IDA-NO-MCP, and IDAPython against the selected binary hash. Move to Frida when plaintext exists only at runtime, calls are indirect, addresses are unstable, data is unpacked/decrypted dynamically, or static evidence cannot explain behavior. If no unpack candidate passes runtime validation, debug the packed original to its post-unpack OEP instead of feeding a broken dump to IDA. Use debugger automation or Unicorn only for the smallest remaining blocker. Save binary hashes, module-relative RVAs, scripts, sample inputs, logs, and conclusions.

## Completion evidence

“Tool exists”, “files extracted”, “DLL compiled”, and “PNG opens” are intermediate results. Technical completion requires reproducible commands plus sandbox evidence for the actual runtime route. Full-localization and original-repair delivery additionally require their authorized text/image/save/LOG/voice and direct-EXE acceptance in the declared game directory. A surface may be `not_applicable` only with evidence; it may not be silently skipped.
