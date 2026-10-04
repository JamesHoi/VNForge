---
name: galgame-resource-overlay
description: Prove and package changed-resource overrides for a localized game without rebuilding all original archives. Use when loose resources or a small patch-only EXE are requested; verify native lookup precedence before adding loader hooks or choosing a packager.
---

# Changed-resource overlays

Read project configuration and existing archive/image/text roundtrip evidence. Prove changes in the sandbox; pristine installs and original archives stay read-only. An executable package may still depend on the installed original game. State that dependency explicitly.

## Discover loading behavior

Prefer native loose-file, patch-archive, or override-directory support. Inspect the actual loader and configuration for path roots, subdirectory lists, extension/case rules, filename limits, precedence, and fallback. Do not infer support from an engine family name alone.

Use existing local tools and `galgame-tool-resolver` before adding a converter. If the path is unclear, use `galgame-reverse-orchestrator`: static evidence first, then bounded file/loader tracing at the unresolved boundary. For native analysis, retain accepted `pe-unpack-preflight` evidence for the exact build.

## Prove the smallest override

Choose one authorized changed resource whose result is unambiguous. Build its native payload and verify it with the independent decoder/parser. Deploy only that member at the observed lookup path, retain the original archive, and verify it in game. Remove only the owned test override to prove original fallback, then restore the verified localized resource.

Record both positive and fallback results with archive hashes. A file appearing on disk, being opened, or decoding offline alone is not proof that the final game presentation used it. Verify each resource class separately; image override support does not automatically prove scenario/audio loading.

When native overrides are unavailable, consider the narrowest proven lookup adapter. Cover metadata, allocation size, offsets, partial reads, decompression expectations, and original fallback together. A read-only hook with an unchanged archive size query can overrun or truncate a larger replacement. Scope by module/version and an explicit manifest; do not redirect unrelated filesystem calls.

## Build and deploy by manifest

Build a manifest containing only changed files, logical destination names, sizes, hashes, original archive ownership, and validation results. Reject path traversal, case-folded collisions, and stale unlisted files. Keep originals as dependencies instead of silently bundling them.

Deploy while the target game is stopped. Back up existing owned replacements before updating them, record ownership, and preserve unknown user files. Do not glob an old build directory or delete a whole resource folder to synchronize it. Maintain a reversible removal/update procedure for exactly the installed patch files.

After sandbox proof, use the explicitly declared writable game delivery directory when delivery is authorized; keep pristine `01_Game/` separate. Verify the actual delivered entry EXE and owned resource manifest there, rather than assuming another sandbox copy proves the user's installed result. Preserve saves, settings and unknown files. An original-language repair must also pass its own requested direct-double-click route; a localized package or diagnostic launch script is not evidence for that variant.

## Optional single EXE

Choose packaging after loose loading works. For an Enigma package, use the available `enigmavb-release` workflow; another suitable packager is acceptable when its loading and distribution behavior are verified. Include the launcher/patch and changed resources, not complete original archives merely for convenience.

A packager may load virtual DLLs from a TLS callback before the original engine's IAT is resolved.

- Compare the original import layout with live IAT values at patch initialization; an import-name RVA is not a resolved function pointer.
- The outer packed PE may have zero `OriginalFirstThunk` fields. Validate descriptors before walking them, and verify the original engine's slots independently when needed.
- A guard that skips unresolved imports prevents a bad access but does not prove the required hooks were installed.
- If initialization is too early, consider a verified original-entrypoint trampoline that runs initialization synchronously on the main thread before engine startup; validate entry bytes and avoid a worker-thread race.
- Require explicit success for every mandatory hook, then repeat the clean-copy presentation tests. Keep exact titles, hashes, RVAs, live-pointer evidence, and acceptance results in the private project.

Test from a clean disposable copy of the required base install, with no stray development overlays, then verify the declared delivery directory when in scope. Use `galgame-render-regression` for affected dialogue, LOG and original voice playback/replay, save/load default titles, confirmations, slot lists and fresh-launch reload. Verify localized native/system-image UI, relative paths and fallback. Report payload size, original-game dependencies, actual tested scope, and remaining unverified routes. Never equate an EXE build with runtime acceptance.
