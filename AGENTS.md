# Galgame localization pipeline instructions

## Mission and entry points

- This root repository is a reusable, publishable technical localization pipeline. Read this file, `docs/pipeline.md`, the active project's nearest `AGENTS.md`, `project.json`, and `pipeline_state.json` before acting.
- The technical terminal target is `waiting-for-human-translation-and-art`: engine/tool selection, text/UI/image roundtrips, patching, deployment, and a real sandbox smoke test are proven; only human translation and artwork remain.
- `project.json` declares facts and commands. `pipeline_state.json` records progress and evidence. Repository skills contain executable workflow knowledge. Do not create a separate memory folder or rely on chat history as the source of truth.

## Safety and scope

- Treat `00_Raw/` and pristine files under `01_Game/` as read-only evidence.
- Perform executable rewriting, archive probes, rebuilt-file deployment, and runtime tests only in `02_SandBox/` or another explicit disposable copy.
- Do not perform bulk, deliverable, or substitute-for-human translation. A v2 project's `probe` budget permits at most one early dialogue line and up to the configured small UI sample solely to prove the technical roundtrip. Keep probe output separate from human translation sources.
- Do not generate replacement artwork unless the user explicitly asks. Export immutable human-handoff PNGs under `08_Asset/`, keep returned/edited artwork under `06_Translation/`, prove rebuild/repack, deployment, and unchanged roundtrip, then wait for human artwork.
- Do not introduce Hyper-V or VM orchestration unless the user explicitly requests it later.
- Do not migrate legacy private projects unless the user explicitly includes them in scope. The public framework must not assume that any particular game project exists.

## Required workflow

1. Bootstrap or validate the project and initialize `pipeline_state.json`.
2. Identify the engine with `galgame-engine-identify`; retain title/version conflicts and local evidence.
3. Resolve tools with `galgame-tool-resolver`. Inspect the full `tools` inventory, including unregistered tools, before downloading or writing one. Shared files use logical tool IDs, never machine-specific absolute paths.
4. Prefer a verified extractor and writer/repacker before reverse engineering. Extraction alone is not a roundtrip.
5. Immediately after stable text extraction succeeds, use `galgame-text-roundtrip` to export and validate the human handoff before creating a probe, rebuilding, or starting any runtime test; then prove one bounded text probe and keep classic/native UI in the separate `galgame-ui-text` track.
   - The extractor's intermediate format is unrestricted. JSON, CSV, XML, plaintext, or in-memory records may be used internally, but none counts as the human translation handoff. Export translator-facing UTF-8 TXT under `08_Asset/extract_txt/` in the established star-pair format: immutable `★★stable-key★★ source` followed by editable `☆☆stable-key☆☆ target`. Initialize target text from source, import only the `☆☆` lines, and reject source/key drift. Machine-readable catalogs may coexist as analysis evidence but must not replace the star TXT deliverable.
   - A text probe is not complete when plaintext merely exists in an archive or decoded buffer. Prove the exact displayed record crosses text/control dispatch, glyph/layout, and final presentation. When CP936 bytes produce a blank box or never reach the glyph API, inspect upstream CP932 lead-byte classifiers before blaming fonts or adding broad API Hooks.
6. Inventory image-backed text with `galgame-image-assets`; prove unchanged rebuild/repack or record evidence-backed `not_applicable`.
7. When blocked by runtime decoding, indirect calls, encryption, packing, or a missing writer, use `galgame-reverse-orchestrator`: static evidence first, then proactively collect dynamic evidence at the defined blocker. For an old game's startup failure, route through `galgame-legacy-startup`; verify the original-language repair, and a separate localized variant when localization is authorized.
   - Before native PE work in IDA, IDA-NO-MCP, IDAPython, Frida, or a debugger, run `pe-unpack-preflight`. Use the original when no packer/protector is found. Use an unpacked candidate only after structural checks, a detector re-scan, and the real sandbox smoke route pass; otherwise debug the packed original through its runtime OEP.
8. Build/deploy only to the sandbox and verify the configured route to the first dialogue line. Update pipeline evidence after each stage.

## Skill routing

- Project creation or normalization: `galgame-project-bootstrap`
- Engine research: `galgame-engine-identify`
- Tool discovery and portability: `galgame-tool-resolver`
- Native PE packer/protector detection and verified analysis input: `pe-unpack-preflight`
- Scenario-text handoff immediately after any extractor succeeds: `galgame-text-roundtrip`
- Static/dynamic binary analysis: `galgame-reverse-orchestrator`
- Old-game startup compatibility and separate repair/localization variants: `galgame-legacy-startup`
- PE resources, window titles, dialogs, menus, and runtime UI strings: `galgame-ui-text`
- Image-backed UI, CG overlays, proprietary images, extraction/rebuild/repack: `galgame-image-assets`
- TopCat/TCD formats: `topcat-tcd-workflow`
- NScripter titles: `nscripter-workflow`
- Build/deploy/release: `msvc-build`, `setdll-deploy`, `runtime-smoke-route`, `enigmavb-release`

Project-local skills and instructions override only title-specific details. Reusable engine or workflow knowledge belongs in root `.agents/skills/`.

## Repository boundary

- Treat each real `projects/<GameXX>/` repository as private by default; the root repository ignores it and must not track game data implicitly.
- Keep root `.agents/skills/` independent of every concrete project and machine. Use `<GALGAME_ROOT>`, `<PROJECT_ROOT>`, logical tool IDs, schemas, and capability-based discovery. Put title names, executable names, hashes, RVAs, selectors, screenshots, and title-specific acceptance rules only in the private project.
- Do not commit third-party clones or binary tool packs merely because they exist under `tools/`. Record provenance in `tools/tools.sources.json` and audit licenses before redistribution.
- Public tests and examples use self-authored fixtures or a separately reviewed project. Extracted images, scripts, game binaries, translations, and IDA databases stay out of this public root by default.
