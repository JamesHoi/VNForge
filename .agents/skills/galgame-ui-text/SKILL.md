---
name: galgame-ui-text
description: Extract, catalog, trace, and apply non-image galgame UI text from PE resources, CP932 or UTF-16 executable strings, native menus/dialogs, window titles, MessageBox calls, and runtime-created controls. Use when UI text is hidden in an EXE or classic MFC/Win32 resources, when ui.txt needs stable roundtrip keys, or when static analysis cannot reveal runtime-generated strings and Frida tracing is required.
---

# Galgame UI Text

Keep this track separate from scenario text and bitmap/image translation. Do not invent translations.

## Static catalog

1. Resolve the project EXE from `project.json`.
2. Run `scripts/pe_ui_catalog.py <EXE> --catalog <ui_catalog.json> --text <ui.txt>` with the reverse Python environment.
3. Review PE `RT_STRING`, `RT_MENU`, `RT_DIALOG`, and `RT_VERSION` entries, CP932/UTF-16 scans, and relevant imported APIs.
4. Preserve stable keys and existing translation fields on repeated extraction.
5. Use IDA-NO-MCP xrefs for `LoadString`, dialog creation, `CreateWindowEx`, `SetWindowText`, `MessageBox`, and menu APIs.

## Dynamic escalation

If static resources/xrefs do not explain a visible string, run `scripts/trace_ui.py` against the sandbox EXE. The bundled Frida script logs raw API inputs, decoded text, caller module/RVA, window/control handles, and a short backtrace to JSONL.

Move confirmed observations into the catalog. Keep runtime-only keys based on API plus caller RVA and a stable selector, never an ASLR absolute address.

## Apply path

- Prefer a generated patch-DLL mapping for title, MessageBox, and runtime control text.
- Modify PE resources only on a sandbox copy and only when a hook is inappropriate.
- Never globally replace every non-empty `CreateWindowEx` title; identify the top-level main HWND first.

Read `references/catalog-format.md` before adding a new source type.
