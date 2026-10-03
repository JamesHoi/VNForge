---
name: galgame-ui-text
description: Inventory, extract, apply, and verify non-image galgame UI text, including classic Win32/MFC menu bars, drop-downs, dialogs, window titles, message boxes, and runtime controls. Use for the native UI track of technical localization, complete UI localization when explicitly requested, stable ui.txt roundtrips, and runtime UI tracing. Route image-backed text to galgame-image-assets.
---

# Galgame UI Text

Native menu bars and their drop-down/submenu items are part of UI localization by default. A translated window title alone does not prove this track. Keep scenario text and bitmap/image translation in their respective tracks.

## Scope and startup gate

Read project instructions, `project.json`, and `pipeline_state.json`. Inventory all applicable UI surfaces even when the translation allowance is small. By default, apply only `probe.max_ui_strings` under the probe workspace; leave the remaining targets for human translation. An explicit user request to translate the complete native UI authorizes that UI scope for the named project: record the authorization and applicable catalog keys in project evidence, translate and verify those entries, and keep the dialogue probe limit unchanged. Do not silently broaden every future project's default budget.

If the original game cannot start on the current system, use `galgame-legacy-startup` before claiming a UI result. Carry its verified common compatibility fix into both the original-language repair variant and the localization variant. Keep UI/scenario substitutions out of the repair-only variant, preserve the shared fix's provenance, and verify both variants independently. A license-related dialog is evidence to diagnose, not proof that an arbitrary license bypass is the correct repair.

Read [references/native-ui-workflow.md](references/native-ui-workflow.md) for the coverage checklist, implementation choices, and runtime acceptance.

## Static catalog

1. Resolve the EXE and its UI-owning DLLs from project/runtime evidence. Use logical tool IDs through `galgame-tool-resolver`.
2. Run `scripts/pe_ui_catalog.py <EXE> --catalog <ui_catalog.json> --text <ui.txt>` with the reverse Python environment. Use a separate catalog per module or a project-level module namespace.
3. Review structured `RT_MENU`/`MENUEX` and `RT_DIALOG`/`DIALOGEX` entries, `RT_STRING`, version data, string-scan candidates, and API imports. Resolve every `resource_errors` item; an unparsed resource is not absence of UI. Resource fonts/classes, filenames, format tokens, and version metadata are not automatically translatable captions. Distinguish reachable player UI from dormant developer/obsolete resources with evidence; do not open hidden tools merely to satisfy a coverage count.
4. Preserve source hashes, stable keys, and human targets. Re-extraction rejects source/key drift and imports existing `ui.txt` targets before rewriting outputs. Use `--import-text` to import reviewed targets without extracting again. Read [references/catalog-format.md](references/catalog-format.md) before adding a source type or adapting legacy catalogs.
5. If visible UI is unexplained, run `pe-unpack-preflight` before native PE disassembly/debugging, then use `galgame-reverse-orchestrator` for xrefs to resource loading, dialog/window creation, text setters, menu APIs, and owner-draw dispatch.

## Dynamic escalation

If static resources/xrefs do not explain a visible string, use `rev-frida` and run `scripts/trace_ui.py` against the sandbox EXE. The bundled tracer covers window text, MessageBox, CreateWindowEx, LoadString, menu text mutations, and SetDlgItemText; it logs raw API inputs, decoding candidates, caller module/RVA, handles/selectors, and a short backtrace to JSONL. Raw ANSI bytes are authoritative until the source code page is confirmed.

Check `resolved_exports`/`missing_exports` in the ready event. If user32 was not loaded when the script attached, reattach with `--pid` after window creation or add an event-driven module-load hook before interpreting missing events. Exercise each menu/dialog while tracing. Resource-created menus do not necessarily call AppendMenu, and custom controls may use SendMessage, WM_INITMENUPOPUP, WM_INITDIALOG, or owner-draw routines; absent tracer events never prove that a surface has no text. Extend the project trace at the observed missing boundary. Move confirmed observations into the catalog with API, caller module/RVA, resource/control ID or stable menu path, and source text; never use an ASLR address or HWND as a persistent key.

## Apply path

- Prefer structured PE resource replacement for static menus/dialogs when the resource loader and encoding path are verified. Rebuild whole templates with correct alignment; never overwrite longer strings in place. Modify only a sandbox copy, preserving IDs, styles, accelerators, and unrelated resources.
- Use a generated, narrowly selected patch-DLL mapping for runtime-created/reset text, ANSI conversion boundaries, or resources that cannot safely be replaced. Change menu labels without changing command IDs, submenu handles, state/check/radio flags, or item data.
- Match window/control/module identities and original text. Never globally replace every non-empty `CreateWindowEx` title or every matching string across unrelated controls.
- Preserve placeholders, tab-separated shortcut labels, and accelerator behavior. Use verified Unicode APIs or an explicit code-page conversion path; raw CP936 text in an ANSI API on a CP932 path is not a solution.
- Run the saved first-dialogue route plus the UI acceptance route from a fresh launch. Record a per-surface coverage result, screenshots, IDs/state/function checks, and unvisited/blocked cases in project evidence. Mark this stage complete only for the recorded authorized scope; a catalog, successful build, or title screenshot alone is insufficient.

## Maintainer verification

Run `python -B scripts/test_ui_catalog.py` in the reverse Python environment and `node scripts/test_windows_ui_trace.js` when changing these helpers. The self-authored fixtures cover resource structure, strict handoff/migration, spawned-process cleanup, and 32/64-bit API memory layouts; they do not substitute for the project's real UI acceptance route.
