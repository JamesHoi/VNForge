# Galgame localization pipeline instructions

## Mission and entry points

- This root repository is a reusable, publishable technical localization pipeline. Read this file, `docs/pipeline.md`, the active project's nearest `AGENTS.md`, `project.json`, and `pipeline_state.json` before acting.
- The technical terminal target is `waiting-for-human-translation-and-art`: engine/tool selection, text/UI/image roundtrips, patching, deployment, and a real sandbox smoke test are proven. This closes a technical-only task; it is an intermediate milestone when the user has authorized complete localization.
- `project.json` declares facts and commands. `pipeline_state.json` records progress and evidence. Repository skills contain executable workflow knowledge. Do not create a separate memory folder or rely on chat history as the source of truth.

## Safety and scope

- Treat `00_Raw/` and pristine files under `01_Game/` as read-only evidence.
- Perform executable rewriting, archive probes, and experimental deployment/runtime tests in `02_SandBox/` or another explicit disposable copy. After verification, deploy only owned, verified changes to the declared writable game delivery directory within the authorized scope, with backups and a rollback manifest. Preserve user saves and unknown files; `00_Raw/` and pristine `01_Game/` remain read-only.
- Without explicit authorization for AI scenario translation, do not perform bulk, deliverable, or substitute-for-human translation. A v2 project's `probe` budget permits at most one early dialogue line and up to the configured small UI sample solely to prove the technical roundtrip. Keep probe output separate from translation sources and authorized full-translation drafts.
- An explicit complete-localization request covers the named/current project's scenario text, native UI, and Japanese lettering in system/menu/settings images. When the user has already established this full meaning for a short request such as “汉化游戏”, honor that scope without asking again and record it in the active project. It does not authorize translation of other projects, and a technical-only request retains its probe limits.
- In authorized system-image work, preserve English lettering, dimensions, type style, alpha conventions, and button states. Scene/background/CG lettering and other replacement artwork require their own scope. Export immutable human-handoff PNGs under `08_Asset/` and keep returned/edited artwork under `06_Translation/`.
- Complete-localization acceptance includes save/load confirmation text and default save titles, save/load slot-list rendering after a fresh launch, LOG/history, and original voice playback/replay. Use `galgame-render-regression`; an opening-line screenshot alone does not close these surfaces.
- When original-language startup repair is in scope, verify a fresh direct double-click of the actual game EXE in the declared game delivery directory, through first dialogue and a subsequent relaunch. A sandbox `Game/` candidate can prove the repair before delivery. Diagnostic scripts, locale launchers, or temporary image mounts do not by themselves satisfy this direct-launch requirement; retain an unresolved dependency as a blocker instead of calling the original repaired.
- Use `runtime-smoke-route` to arm a per-process mute guard before every game launch, including baselines, movies, voice checks, retries and packaged builds. Check the correct session, repeated mute readback and restoration after exit. Never mute the device or unrelated applications. Prefer a private desktop with verified background input and client-only screenshot checks. Reject empty, partial, wrong-window or unexpected static frames. Engine layer previews remain diagnostic. Do not silently take foreground focus.
- Do not introduce Hyper-V or VM orchestration unless the user explicitly requests it later.
- Do not migrate legacy private projects unless the user explicitly includes them in scope. The public framework must not assume that any particular game project exists.

## Required workflow

1. Bootstrap or validate the project and initialize `pipeline_state.json`.
2. Identify the engine with `galgame-engine-identify`; retain title/version conflicts and local evidence.
3. Resolve tools with `galgame-tool-resolver`. Inspect the full `tools` inventory, including unregistered tools, before downloading or writing one. Shared files use logical tool IDs, never machine-specific absolute paths.
4. Prefer a verified extractor and writer/repacker before reverse engineering. Extraction alone is not a roundtrip.
5. Immediately after stable text extraction succeeds, use `galgame-text-roundtrip` to export and validate the human handoff before creating a probe, rebuilding, or starting any runtime test; then prove one bounded text probe and keep classic/native UI in the separate `galgame-ui-text` track.
   - Export clean, adjacent pairs for every visible occurrence using a seven-digit global ID across the chosen edition. Keep native keys, controls, anchors, paths, source hashes and the persistent counter in a private versioned mapping. Use `08_Asset/mapping/` for operator files. Do not send engine commands to translators. Keep notes separate. Allow renamed files and reordered whole pairs. Validate complete assigned ID coverage, exact sources and controls. Migrate earlier returns by identity and retain uncertain matches for review. Verify unchanged bytes through the actual writer.
   - The extractor's intermediate format is unrestricted. JSON, CSV, XML, plaintext, or in-memory records may be used internally, but none counts as the human translation handoff. Export translator-facing UTF-8 TXT under `08_Asset/extract_txt/` in the established star-pair format: immutable `★★0000061★★ source` followed by editable `☆☆0000061☆☆ target`. Initialize target text from source, import only the `☆☆` lines, and reject source/key drift. Machine-readable catalogs may coexist as analysis evidence but must not replace the star TXT deliverable.
   - A text probe is not complete when plaintext merely exists in an archive or decoded buffer. Prove the exact displayed record crosses text/control dispatch, glyph/layout, and final presentation. When CP936 bytes produce a blank box or never reach the glyph API, inspect upstream CP932 lead-byte classifiers before blaming fonts or adding broad API Hooks.
6. Inventory image-backed text with `galgame-image-assets`; prove unchanged rebuild/repack or record evidence-backed `not_applicable`.
   - With complete-localization authorization, finish the scenario/native-UI/system-image work in scope, retain explicit exclusions, and verify save/load, LOG, and original voices with `galgame-render-regression`. The technical handoff and probe remain separate evidence, not the full deliverable.
7. When blocked by runtime decoding, indirect calls, encryption, packing, or a missing writer, use `galgame-reverse-orchestrator`: static evidence first, then proactively collect dynamic evidence at the defined blocker. For an old game's startup failure, route through `galgame-legacy-startup`; verify the original-language repair, and a separate localized variant when localization is authorized.
   - Before native PE work in IDA, IDA-NO-MCP, IDAPython, Frida, or a debugger, run `pe-unpack-preflight`. Use the original when no packer/protector is found. Use an unpacked candidate only after structural checks, a detector re-scan, and the real sandbox smoke route pass; otherwise debug the packed original through its runtime OEP.
8. Prove builds and the configured route in the sandbox, then verify the exact authorized delivery directory and entry EXE when delivery is in scope. Record original-repair and localized results separately, including full-scope regression surfaces where applicable. Update pipeline evidence after each stage.

## Skill routing

- New projects, private Git initialization and publication boundaries: `galgame-project-bootstrap`
- Engine research: `galgame-engine-identify`
- Tool discovery and portability: `galgame-tool-resolver`
- Native PE packer/protector detection and verified analysis input: `pe-unpack-preflight`
- Scenario-text handoff immediately after any extractor succeeds: `galgame-text-roundtrip`
- Translation memory, terminology, character voice, branch and replay alignment: `galgame-translation-memory`. Review variants before reuse. Expand every occurrence with its own engine bindings.
- Chinese translation and editorial review within scope: `translate-zh`
- Static/dynamic binary analysis and Crass plugin reference: `galgame-reverse-orchestrator`
- Old-game startup compatibility and separate repair/localization variants: `galgame-legacy-startup`
- Local installer/archive/disc preparation: `galgame-install-media`
- PE resources, window titles, dialogs, menus, and runtime UI strings: `galgame-ui-text`
- Image-backed UI, CG overlays, proprietary images, extraction/rebuild/repack: `galgame-image-assets`
- Authorized system-image lettering: `galgame-system-image-localize`
- Save/load titles and lists, continuation/LOG, and original voice regression: `galgame-render-regression`
- Verified changed-resource overrides and delivery: `galgame-resource-overlay`
- TopCat/TCD formats: `topcat-tcd-workflow`
- NScripter titles: `nscripter-workflow`
- Build/deploy/release: `msvc-patch-workflow`, `setdll-deploy`, `runtime-smoke-route`, `enigmavb-release`

Project-local skills and instructions override only title-specific details. Reusable engine or workflow knowledge belongs in root `.agents/skills/`.

## Repository boundary

- Treat each real `projects/<GameXX>/` repository as private by default; the root repository ignores it and must not track game data implicitly.
- Keep root `.agents/skills/` independent of every concrete project and machine. Use `<GALGAME_ROOT>`, `<PROJECT_ROOT>`, logical tool IDs, schemas, and capability-based discovery. Put title names, executable names, hashes, RVAs, selectors, screenshots, and title-specific acceptance rules only in the private project.
- Do not commit third-party clones or binary tool packs merely because they exist under `tools/`. Record provenance in `tools/tools.sources.json` and audit licenses before redistribution.
- Public tests and examples use self-authored fixtures or a separately reviewed project. Extracted images, scripts, game binaries, translations, and IDA databases stay out of this public root by default.
