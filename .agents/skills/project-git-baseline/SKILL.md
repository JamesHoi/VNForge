---
name: project-git-baseline
description: Initialize a private per-game git repository and create a project-local .gitignore that keeps code, scripts, and notes while ignoring raw installs, sandbox copies, asset dumps, OCR outputs, and MSVC build artifacts. Use when a new game project under projects does not yet have a usable git baseline, or when auditing whether a game repository is safe to publish.
---

# Project Git Baseline

Run this at `<PROJECT_ROOT>`, not at `<GALGAME_ROOT>`.

Minimum steps:
1. If `.git/` is missing, run `git init`.
2. Add a project-local `.gitignore`.
3. Keep scripts, docs, and lightweight source text if needed.
4. Ignore:
   - `00_Raw/`
   - `01_Game/`
   - `02_SandBox/`
   - the configured release directory (`07_Release/` for new projects)
   - extracted asset dumps under the configured asset directory (`08_Asset/` for new projects)
   - OCR screenshots and reports
   - MSVC `Release/`, `Debug/`, `x64/`, `.obj`, `.pdb`, `.exp`, `.lib`, `.ilk`, `.tlog`

Do not rely on the repo-root `.gitignore` when a game project is its own separate git repo. Add the local `.gitignore` explicitly.

## Public release boundary

Treat per-game Git as a private working repository by default. Before publishing one, also exclude full script dumps, translations, UI catalogs, extracted images/audio/video, proprietary binaries, IDA databases, runtime logs, screenshots, and releases unless distribution rights are clear. A public pipeline repository should ignore `projects/*`; expose a sanitized fixture or deliberately reviewed game repo through a submodule only when needed.
