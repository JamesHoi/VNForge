# Project v2 field guide

- `project`: stable identity, titles, developer, release, and external links.
- `engine`: conclusion plus evidence; preserve conflicting edition evidence.
- `runtime`: executable, architecture, encodings, and a narrow main-window selector.
- `paths`: project-relative workspace layout.
- `archives`: each runtime container and logical tool IDs capable of handling it.
- `text`: manual source of truth and deterministic build commands. New projects keep translator-facing star TXT under `08_Asset/extract_txt/`; keep private native mappings alongside the handoff in `08_Asset/mapping/` and editable clean copies and translation libraries under `06_Translation/`. Automatic translation is off by default.
- `probe`: strict technical-only budget. It may change at most one early dialogue line and a tiny UI sample to prove the pipeline; it is never translator output.
- `ui`: catalog, translator file, runtime log, source types, and apply mode.
- `images`: image inventory, immutable proprietary originals, immutable PNG handoff under `08_Asset`, returned/edited artwork under `06_Translation`, rebuilt files, deployment method, tools, and roundtrip evidence.
- `patch`: build project, DLL output, generated config, and deployment method.
- `smoke`: reusable route and expected probes.
- `research`: generated engine/tool reports and external evidence.
- `tools`: required logical IDs and optional project-relative overrides.
- `pipeline`: project-relative state file and the technical terminal target. Reaching the target means implementation is proven and human translation/art can begin.

Validate against `schemas/project.schema.json`. Shared files must not contain drive-letter, UNC, or root-absolute paths.
