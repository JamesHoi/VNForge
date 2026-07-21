---
name: crass-plugin-re
description: Analyze `crass` unpacker plugins and related PE modules when a game format may already be supported there. Use when Codex sees `crass` as a candidate tool, especially files with extensions like `.cui` or `.loc`, and needs to determine plugin behavior or rewrite extraction logic from the shipped binaries or partial source tree.
---

# Crass Plugin RE

`crass` is not a pure black box.

Facts already verified in this repo:
- `<GALGAME_ROOT>\tools\crass\crage\Release\cui\mts.cui` starts with `MZ`
- `<GALGAME_ROOT>\tools\crass\crage\Release\language\SimplifiedChinese.loc` starts with `MZ`
- therefore `.cui` and `.loc` files can be PE modules even without a `.dll` suffix
- `<GALGAME_ROOT>\tools\crass\crage\crage.cpp` references `package_core`, `resource_core`, and `io_request`

Working assumptions:
- `.cui` files are engine plugins or format handlers
- `.loc` files are language or localization plugins
- `crage.exe` and related frontends load these modules dynamically

Use this workflow:

1. Check whether the target engine name or file extension matches a `crass\crage\Release\cui\*.cui` plugin.
2. If a candidate plugin exists, inspect its first bytes. If it starts with `MZ`, treat it as a DLL for reverse purposes.
3. Search the `crass` tree for matching old VC6 source first:
   - plugin folder names
   - `common\SDK\include\`
   - `package_core`, `resource_core`, `io_request`
4. If there is no useful source for the exact plugin, invoke `galgame-reverse-orchestrator` and export the `.cui` PE module through IDA-NO-MCP.
5. Recover:
   - archive header parsing
   - index format
   - compression or encryption steps
   - filename decoding
6. Rewrite the logic as a project-local Python extractor or repacker when using `crass` directly is too opaque or fragile.

Practical rules:
- Do not reject a plugin just because the extension is unusual.
- Prefer using `crass` as an oracle before reimplementing from zero.
- If the plugin behavior is clear enough, write a minimal extractor for the current game instead of trying to modernize all of `crass`.

Useful starting paths:
- `<GALGAME_ROOT>\tools\crass\crage\Release\cui\`
- `<GALGAME_ROOT>\tools\crass\common\SDK\include\`
- `<GALGAME_ROOT>\tools\crass\package_core\`
- `<GALGAME_ROOT>\tools\crass\resource_core\`
- `<GALGAME_ROOT>\tools\crass\io_request\`
