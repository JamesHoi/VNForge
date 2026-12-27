# Native UI coverage and acceptance

## Inventory before applying translations

Create a project-local coverage report linked from the UI stage. For each surface record its owning module, source kind, catalog keys/IDs, route, expected scope (`probe` or explicitly authorized complete UI), application method, runtime evidence, and status. Use `present`, `absent-with-evidence`, `verified`, `blocked`, `not_reachable-with-evidence`, or `not-yet-visited`; do not hide unexplored surfaces behind `not_applicable`.

| Surface | Required discovery and runtime check |
| --- | --- |
| Main title and auxiliary windows | Identify the real main HWND and owned windows; check creation and subsequent title changes. |
| Menu bar, drop-downs, nested and context menus | Enumerate every level including disabled/checked/radio entries and separators; open each popup. Include game-added system-menu items; standard OS-owned labels follow the OS language. |
| Settings, audio/video, key assignment, about/help dialogs | Inspect captions, static labels, buttons, tabs, group boxes, combo/list entries, tooltips, and status text. Expand lists and change tabs; a closed combo's selected item is not its full inventory. |
| Save/load/exit/reset/overwrite confirmations | Cover game-owned message text and captions; exercise safe confirm/cancel paths using disposable sandbox saves. |
| Startup and error UI | Record observed and statically identified game-owned messages. Verify reachable safe cases; list exceptional cases that cannot be induced safely instead of claiming they were shown. |
| Image or owner-drawn UI | Route bitmap text to `galgame-image-assets`. For drawn glyph text, identify the actual draw/layout boundary before selecting a patch. |

Enumerate menus both at startup and after relevant state transitions: games often rebuild labels and enabled/check states when starting play, entering fullscreen, or opening a popup. Static resource enumeration and runtime observation complement one another. Resource scans may include unused languages, obsolete dialogs, or embedded developer editors; retain them in the catalog and identify their reachability. Full UI authorization applies to the actual software interface. Do not expose hidden development tools or count their strings as runtime-verified UI. Mark dormant resources `not_reachable-with-evidence` only when resource-loading xrefs, window/menu creation, command dispatch, and the observed normal routes support that conclusion; otherwise keep them unvisited.

Missing `RT_MENU` resources alone do not prove that there is no native menu: code can create menus dynamically. An `absent-with-evidence` result should combine the observed main/owned-window menus and normal state transitions with relevant class-menu registration, window creation, menu API, and command-dispatch evidence. Distinguish the standard OS system menu from game-added items.

The full inventory is required in both scope modes. With a bounded probe, translate the configured small sample, validate its path, and leave the rest as handoff. With explicit complete-native-UI authorization, translate all applicable entries within that scope, keep the authorization in project evidence, and report untranslated/blocked entries explicitly. Do not spend the dialogue probe budget on UI or treat full UI authorization as scenario translation authorization.

## Select a reproducible application method

For resource-backed menus/dialogs, preserve resource type/name/language, command/control IDs, hierarchy, styles, checked/enabled state, radio groups, tab order, default buttons, and creation data. Resource identifiers can be names, not just integers. Rebuild `MENU`/`MENUEX` and `DIALOG`/`DIALOGEX` structurally; caption-length changes can shift alignment and later records. Keep an unchanged parse/rebuild/load check before applying translated text. The catalog extractor reads templates; it is not itself a writer.

Confirm whether the game consumes a resource via ANSI or Unicode APIs. Resource strings are UTF-16, but an ANSI LoadString/dialog/control path can lose Chinese during conversion. Prefer a narrow Unicode-aware boundary or a verified resource loader path. Select a font covering the actual target glyphs and adjust dialog dimensions/control widths when necessary; test the launch system's DPI. Do not change the process-wide code page merely to mask one failing control.

For runtime menus, use identities such as module plus menu resource/creation call site plus command ID or submenu path. Read/update labels with Unicode-capable APIs when the target menu path supports them. Retain `wID`, `hSubMenu`, `fState`, `fType`, item data, owner-draw callbacks, and shortcut labels; label replacement must not recreate commands. Refresh the menu bar when required. Reapply at the narrow, observed creation/reset boundary instead of repeatedly overwriting all windows.

For dialogs, select the dialog resource/class and control ID together. IDs such as `IDC_STATIC` can repeat; include template index/class/parent identity where needed. For MessageBox, match owner/caller and original caption/body. Preserve formatting tokens (including argument order), line endings, `&`/`&&` mnemonic semantics, `\t` accelerator suffixes, and intentional punctuation. Test keyboard activation as well as mouse selection.

Before building a DLL or modifying the sandbox PE, emit a reviewable mapping with source, target, selector, and handling of encoding/layout. Resolve tooling through `galgame-tool-resolver`; follow `msvc-patch-workflow`/`setdll-deploy` when applicable. Original files remain read-only.

When observing a caller-filtered patch, avoid intercepting the patch function's own entry unless the instrumentation preserves the machine return address used by that patch. A tracer may report a normalized caller while the patch's `_ReturnAddress()` sees a trampoline and rejects the call. Compare a fresh run without instrumentation before changing the patch; prefer tracing the original call site, downstream Unicode API, or an internal point after caller validation. Keep an instrumented failure separate from direct-launch acceptance, and do not weaken a valid caller guard to accommodate the diagnostic tool.

## Runtime acceptance

Save a UI route alongside the normal `runtime-smoke-route` first-dialogue route. On a fresh launch of the actual deployed localization variant:

1. Capture the title and every in-scope top-level popup/submenu, including expanded combo/list options and dialog tabs. Verify Chinese glyphs, clipping, overlaps, placeholder values, shortcut hints, and mnemonic collisions.
2. Compare original and localized menu command IDs/control IDs, hierarchy, states, and behavior. Exercise safe settings changes and their visible effects; verify selection/check/radio updates after closing and reopening the menu. Cancel destructive actions or use disposable saves.
3. Revisit surfaces after transitions that recreate them. Ensure Japanese labels do not return on `WM_INITMENUPOPUP`, dialog initialization, save/load, or fullscreen changes.
4. Follow the authorized acceptance route and return/exit normally. When a scenario-text probe is also in scope, reach its bounded first Chinese dialogue; a UI-only request does not itself authorize a dialogue substitution. Translation is proven by actual presentation; text found in a PE, log, or memory buffer is insufficient.
5. If startup repair is required, replay the original-language repair variant independently and confirm it contains the same compatibility fix with original UI/scenario content. Follow `galgame-legacy-startup` for its shared-fix manifests and release contract.

Attach screenshots and machine-readable observations when available. Report exact coverage counts and unresolved cases. A full UI claim requires no unexplained untranslated game-owned labels on the covered routes; a deliberately unvisited error branch remains explicitly unverified.

## Win32 format references

The structured extractor follows Microsoft's [standard menu template](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-menuitemtemplate), [extended menu header](https://learn.microsoft.com/en-us/windows/win32/menurc/menuex-template-header), [extended menu item](https://learn.microsoft.com/en-us/windows/win32/menurc/menuex-template-item), [standard dialog item](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-dlgitemtemplate), [extended dialog header](https://learn.microsoft.com/en-us/windows/win32/dlgbox/dlgtemplateex), and [extended dialog item](https://learn.microsoft.com/en-us/windows/win32/dlgbox/dlgitemtemplateex) layouts. Standard and extended dialog creation-data lengths have different semantics; preserve the selected format when writing.
