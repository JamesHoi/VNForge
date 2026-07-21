---
name: galgame-tool-resolver
description: Discover, hydrate, update, and select portable tools for galgame extraction, repacking, patch builds, deployment, static analysis, and dynamic instrumentation. Use after an engine candidate exists, when a required tool or capability is missing, when shared scripts contain hardcoded paths, when moving the repository to another machine, or before deciding to write a replacement tool.
---

# Galgame Tool Resolver

## Workflow

1. Validate `project.json`.
2. Run `scripts/resolve_project_tools.py <PROJECT_ROOT>`. Project resolution automatically scans `tools` and records engine/format matches under `global_inventory`.
3. Inspect missing required tools, candidate attempts, inventory matches, and `tools/tools.sources.json` provenance.
4. If a required capability is missing, follow the recovery ladder below. A resolver `missing` result is a prompt to continue discovery, not a terminal conclusion.
5. Prefer the lowest-risk verified capability match: existing engine-specific tool, generic archive tool, project-local script, then reverse engineering.
6. Probe tools only against copied/sample inputs. Never use a packer or EXE rewriter on pristine evidence.
7. Store machine-specific absolute paths only in ignored `global_config.local.json`.

## GUI-only and keyed tools

Do not stop at "a tool exists" when the only known tool is GUI-only, requires a game-specific key, or cannot be scripted reproducibly. Treat that as a reverse-engineering blocker to resolve, not as a handoff to the user.

- Search local generic tools and source trees first, especially GARbro/GARbro-Mod `ArcFormats`, scheme/resource files, and release binaries, for engine names, archive signatures, title aliases, known keys, and existing decryptors.
- Inspect the GUI tool's plugins, exports, config, support lists, and bundled scripts. If it requires a `$XXXXXXXX`-style key, record the exact requirement and then recover the key from the game executable, config, archive metadata, or the plugin algorithm.
- If no CLI exists, build a project-local reproducible extractor/importer from the recovered algorithm or by wrapping the tool/plugin only after its inputs are fully understood. A GUI screenshot or manual click path is not a completed tool resolution.
- Escalate to `galgame-reverse-orchestrator` after local tool/source searches fail; do not mark text extraction or rebuild blocked merely because the next step is ordinary key recovery.

Resolution precedence is command-line override, project-relative override, environment, local config, repository candidate, PATH/vswhere, then an actionable missing result.

For an unregistered or newly copied tool family, search the inventory directly:

```powershell
python <GALGAME_ROOT>/tools/automation/tool_resolver.py --repo-root <GALGAME_ROOT> --inventory --find <engine-or-format> --json
```

ZIP packages such as the Asmodean collection are discovery candidates, not directly executable resolved tools. Inspect and extract a selected package only after matching it to local file evidence.

## Missing-tool recovery ladder

1. Exhaust local inventory first, including unregistered directories, archived packages, PATH, environment overrides, and buildable source already under `tools/`.
2. Hydrate a registered source when `tools/tools.sources.json` names a suitable but absent tool. Verify the upstream URL from the primary repository or vendor site, then clone/download it into its registered ignored path.
3. If no registered source provides the capability, search current primary sources online. Check exact engine/format support, read and write/repack coverage, CLI reproducibility, release freshness, architecture, and license before selecting anything.
4. Do not blindly update a working, verified tool. Fetch or update an existing checkout only when the current revision lacks the required capability, has a relevant confirmed defect, or cannot be reproduced. Re-test against copied fixtures and pin the accepted release or commit.
5. Record every hydrated or newly selected third-party tool in `tools/tools.sources.json` with its upstream URL, kind, accepted revision/version when known, and license status. Keep third-party clones and binaries ignored unless redistribution has been reviewed.
6. Re-run resolution and prove the needed capability. Extraction alone does not satisfy a task that also requires import, rebuild, or repack.
7. Only after local and online candidates fail, implement the smallest testable fallback. Keep title-specific adapters inside the private project; put genuinely reusable first-party code under an allowlisted `tools/` directory, register it as `first-party`, and add a fixture or dry-run test.

If network access fails, preserve the attempted URLs and concrete missing capability as a blocker; do not claim that no tool exists based only on an offline search.

Read `references/selection-policy.md` when several tools claim the same format.

## Patch-side locale compatibility

When analyzing or writing a patch, explicitly check locale compatibility if the original game requires a Japanese system locale, changes behavior under a locale launcher, or uses locale-sensitive startup, path, text-conversion, charset, LCID, or time-zone behavior. Successful text rendering on the development machine is not evidence that the patched game starts directly on a non-Japanese Windows installation.

Before finalizing the patch design, compare direct launch with a CP932/ja-JP launch and identify the actual dependency. Use no locale layer when direct launch already passes; otherwise select the smallest verified solution: targeted API hooks for a narrow dependency, a patch-side self-relaunch under the required locale environment for broader legacy assumptions, or an external launcher only when it is an explicitly accepted release dependency. Never change the host system locale automatically, and record a direct-launch sandbox smoke test on a non-Japanese locale.

Resolve `universal-injector-framework` and inspect its `locale_emulator` feature before implementing patch-side relaunch from scratch. It checks the active ANSI code page and can relaunch the current executable with configured code page, LCID, charset, and time zone. Its `locale_emulator.cpp/.h` are not standalone: the implementation calls `LoaderDll.dll!LeCreateProcess` and also requires the matching Locale Emulator runtime, so verify architecture, runtime files, and license before adapting it. The standalone `locale-emulator` tool may be used as a diagnostic oracle, but it is not the default patch architecture.
