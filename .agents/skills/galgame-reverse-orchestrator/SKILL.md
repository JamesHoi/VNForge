---
name: galgame-reverse-orchestrator
description: Investigate crass archive plugins and orchestrate authorized galgame reverse engineering from static IDA-NO-MCP evidence to dynamic Frida tracing, IDAPython debugging, structure recovery, symbol work, or Unicorn emulation. Use when an engine/tool workflow is blocked by unknown parsing, encryption, decompression, runtime-generated text, indirect calls, packing, unstable addresses, unexplained legacy startup failures, or behavior that static decompilation cannot explain; also use when rebuilt dialogue is correct in an archive or decoded buffer but renders blank, garbled, truncated, skipped, or never reaches a text/glyph API, especially across CP932-to-CP936 localization.
---

# Galgame Reverse Orchestrator

Work on the user's game and tools only. Preserve original files and use module-relative addresses in all durable notes.

## Existing archive handlers

For a matching crass plugin or an unfamiliar `.cui` or `.loc` module, use [crass plugin triage](references/crass-plugins.md) before a new format implementation. Preserve the independent proof of import and rebuild.

## Legacy startup blockers

When an old game cannot reach its first dialogue because of a crash, silent exit, hang, unsupported runtime/driver, or media/license dialog, use `galgame-legacy-startup` to establish the failing boundary and manage the repair. Do not stop at the dialog wording or the game's age. Apply the static/dynamic workflow below to its concrete reverse case, then return to that skill for guarded deployment and direct-launch acceptance. Verify only the original-language repair for a compatibility-only request; produce separate repair and localization variants when localization is also authorized. A repair that reaches only the title screen is not a completed smoke route.

## Static-first workflow

1. Create a case with `scripts/new_reverse_case.py` describing one concrete question.
2. Run `pe-unpack-preflight` on the copied native EXE/DLL. Use its accepted unpacked candidate only after the sandbox route passes; otherwise keep the original as the analysis/runtime input and escalate through the runtime OEP when packing blocks static work.
3. Run the reverse doctor and resolve IDA/IDA-NO-MCP.
4. Export strings, imports, exports, target functions, xrefs, and relevant memory through IDA-NO-MCP from the selected binary hash.
5. Use the repository-bundled `rev-idapython`, `rev-struct`, and `rev-symbol` skills where they match.
6. Record hypotheses and evidence before changing code.

## Keyed extraction blockers

For game-script archives that need a title-specific key, such as `$XXXXXXXX`, treat key recovery as a normal reverse task. Before declaring a blocker:

- Search GARbro/GARbro-Mod source and resource data for the engine, title aliases, archive signatures, and decryptor constants.
- Inspect any existing GUI-only extractor/plugin statically: exports, string tables, config files, support lists, decrypt routines, and how the key is consumed.
- Inspect the game executable and nearby DLL/config/archive metadata for the key literal, derivation seed, title hash, scenario loader, and decrypt callsite.
- If static work identifies the algorithm but not the key, write a small project-local verifier that tests candidate keys against known plaintext or structural invariants rather than relying on manual GUI entry.
- If three focused static passes do not recover the key or plaintext, escalate dynamically with Frida/IDA debugger on a sandbox copy, unless the user's current scope explicitly forbids running the game. Save enough trace data to implement a reproducible extractor/importer.

Do not stop at "GUI tool requires a key" when the user asked for technical localization work; either recover the key/algorithm or record the explicit user-imposed reason that dynamic recovery was not allowed.

For a managed .NET executable or DLL, route decompilation and debugger work through `reverse-engineering-dotnet-malware-with-dnspy`; keep native PE work in IDA/Frida.

## Mandatory dynamic escalation

Do not remain stuck in static analysis when any of these conditions holds:

- plaintext or keys exist only after runtime initialization;
- the target is reached through indirect/virtual dispatch with no reliable xref;
- unpacking, self-modifying code, or runtime module loading invalidates the static view;
- a hook address is build-specific or cannot be expressed as a stable module-relative signature;
- three focused static passes do not answer the case question.

Escalate in this order:

1. `rev-frida`: trace exported Win32 APIs or a stable module-relative function and capture arguments, returns, bytes, caller RVA, and backtrace.
2. `rev-idapython`: use the IDA debugger when Frida cannot observe the necessary state.
3. `rev-unicorn-debug`: emulate a small isolated decode/decompress routine when full-process state is unnecessary.

These reverse skills are vendored under the repository's `.agents/skills/`; do not assume a matching user-level installation exists.

Read `references/escalation-matrix.md` for artifact requirements. A dynamic result must feed back into the IDA database or a project-local implementation and must be reproducible from saved scripts/logs.

## Dialogue rendering failures

When a bounded probe is correct after archive decode but is not visibly correct, read `references/dialogue-rendering-closure.md` and prove all four boundaries: decoded record, text/control dispatcher, glyph rasterizer, and final presentation. Do not conclude that a font or API Hook is the cause merely because no string appears at `TextOut`, and do not stop after proving plaintext exists in memory.

Treat CP932 lead-byte tests (`81-9F` or `E0-FC`), control-opcode switches, pointer increments, measurement loops, and glyph loops as separate classifiers. Patch only the classifiers observed on the real route, but inspect every direct caller between the script buffer and renderer; changing only the final glyph function is insufficient when an upstream dispatcher rejects CP936 bytes.
