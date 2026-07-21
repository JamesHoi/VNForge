# Repository and project layout

## Publishable pipeline repository

```text
<GALGAME_ROOT>/
  AGENTS.md                 agent entry point and mandatory routing
  README.md                 human entry point
  ROADMAP.md                unfinished pipeline engineering
  schemas/                  versioned JSON contracts
  requirements.txt          reproducible Python environment
  locks/                    upstream skill/plugin provenance
  docs/                     pipeline and layout documentation
  .agents/skills/           reusable repository skills
  tools/          shared automation and locally hydrated tools
  projects/              ignored private game repositories
```

There is no `02_Memory` layer. Durable rules live in `AGENTS.md`, explanations in `docs/`, work remaining in `ROADMAP.md`, machine contracts in `schemas/`, and executable knowledge in skills/scripts.

`global_config.json` stores only logical tool IDs, capabilities, environment variable names, repository-relative candidates, and PATH commands. Real absolute paths belong in ignored `global_config.local.json`.

## Private game project

```text
<PROJECT_ROOT>/
  AGENTS.md
  project.json
  pipeline_state.json
  00_Raw/                   immutable source/installer
  01_Game/                  pristine playable evidence
  02_SandBox/               only mutable runnable copy
  03_Patch/                 patch source and project files
  04_Workspace/             target-specific scripts, builds, logs, probes
  05_RE_Analysis/           lightweight evidence and generated reports
  06_Translation/           returned/in-progress human translations and edited images
  07_Release/               requested distributable output
  08_Asset/                 extracted text, proprietary originals, and handoff-ready source PNGs
```

Each real game is a separate private Git repository by default. Track project code, config, lightweight catalogs, commands, and reviewed source-of-truth text as appropriate. Ignore original games, sandboxes, releases, extracted copyrighted assets, build products, logs, OCR output, and reverse databases. Publish a game project only after a deliberate legal/content audit.

Reusable automation moves upward into `.agents/skills/` or `tools/automation/`. Engine-specific reusable knowledge becomes a root skill. Title-specific offsets, selectors, hooks, and acceptance rules stay in `<PROJECT_ROOT>/.agents/skills/`.

Repository-level skills must also pass `python tools/automation/validate_skill_portability.py`. They may reference only placeholders such as `<GALGAME_ROOT>` and `<PROJECT_ROOT>`, logical tool IDs, repository-relative candidates, and generic or synthetic examples. Concrete game identifiers and machine paths are project-local state.
