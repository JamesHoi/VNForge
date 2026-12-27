---
name: galgame-project-bootstrap
description: Create a new portable galgame localization project with the repository v2 project.json schema, technical pipeline state, standard directories, nested AGENTS.md, patch scaffold routing, local ignore rules, private Git initialization, and publication boundary checks. Use when adding a new GameXX project or when a new title needs a clean framework before engine extraction, reverse engineering, UI/image work, or patch development begins. Do not migrate legacy projects unless the user explicitly asks.
---

# Galgame Project Bootstrap

Create only new projects or explicitly selected projects. Never mass-normalize legacy Game directories.

## Workflow

1. Resolve the repository root from `global_config.json`.
2. Run `scripts/bootstrap_project.py` with the project directory, stable ID, original title, localized title, and target EXE basename.
3. Review the generated `project.json` and `pipeline_state.json`; keep paths project-relative and executable references as logical tool IDs.
4. Validate with `<GALGAME_ROOT>/tools/automation/validate_project.py`.
5. Run the engine-identification and tool-resolver skills before adding engine-specific code.
6. If native hooks are actually required, pass `--with-patch`; this invokes `tools/PatchTemplate/scripts/new_patch_project.py` and creates a `/utf-8` MSVC project. Use `msvc-patch-workflow` for native patch builds and verification. Otherwise leave `03_Patch/` empty.

The scaffold disables bulk/deliverable automatic translation and does not create Hyper-V configuration. Its bounded technical probe permits at most one early dialogue line and the configured small UI sample only to prove the runtime roundtrip.

Create this contiguous standard layout for new projects:

`00_Raw`, `01_Game`, `02_SandBox`, `03_Patch`, `04_Workspace`, `05_RE_Analysis`, `06_Translation`, `07_Release`, `08_Asset`.

Do not create a `locks/` directory or leave an unused `06_` slot. Do not migrate existing projects to these names unless the user explicitly requests that separate migration.

## Private Git baseline

For new projects and publication audits read [private Git boundaries](references/private-git.md). Check that the private repository owns its metadata and that the public root ignores the game. Use the generated ignore rules for new projects and preserve user changes on existing projects. The star handoff and translation libraries remain project-local.

## Safety

- Refuse to overwrite an existing `project.json` unless `--force` was explicitly requested.
- Treat `00_Raw/` and `01_Game/` as original evidence.
- Put runtime mutations in `02_SandBox/`.
- Keep machine paths in `global_config.local.json`, never in a project file.

Read `references/project-fields.md` when adding or changing schema fields.
