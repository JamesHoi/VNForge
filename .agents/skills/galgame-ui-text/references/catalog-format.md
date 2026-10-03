# UI catalog format

## Source identity and handoff

The catalog is a JSON object with `schema_version`, `text_format_version`, `source_exe`, `source_sha256`, `imports`, `entries`, and `resource_errors`. Extract from the immutable source module. Use one catalog/TXT per module, or add a module namespace when a project merges them; module-local resource IDs are not globally unique. Version 2 identifies menus/dialogs structurally. Version 1 used byte-offset scan keys; extract new output files and review an explicit old-to-new mapping before migrating targets. Do not overwrite old handoff files to silence a migration error.

Each entry contains:

- `key`: stable within the hashed source version, such as `pe:string/1041/123`, `pe:menu/1041/101/path/0.2`, `pe:dialog/1041/102/control/1001/index/3`, or `scan:cp932/0004D2CC`.
- `source_type`: `pe-resource`, `static-string`, or `runtime-api`.
- `resource_type`, `resource_id`, `language`, `control_id`: nullable PE identity fields. A string-table resource ID is the block; its key identifies the actual string ID.
- `file_offset`: source file offset when statically known. Offsets are evidence, not safe write locations for longer strings.
- `encoding`: `utf-16le`, `cp932`, or an API-specific encoding.
- `source`: immutable decoded original text, without trimming whitespace or changing line endings.
- `translation`: target text maintained by the human or within the user's explicit UI authorization; extraction leaves new targets empty.
- `caller_rva`: module-relative call site when known. Add `caller_module` and a stable selector for runtime entries.
- `translatable`: optional; defaults to true. Empty menu separators, ordinal image captions, and empty control captions stay in JSON for structural coverage with false and are omitted from the handoff.

Named resources use a `name/` prefix and percent-encoded UTF-8 in keys: ordinal `101` and name `"101"` become `.../101/...` and `.../name/101/...`. Slash and percent characters in names are escaped too. Numeric keys remain unchanged; an older named-resource key requires an explicit reviewed migration to new output files, never an automatic rename.

Menu entries retain `template_format`, `menu_path`, `command_id`, `is_popup`, `flags`, `item_type`, `state`, and `help_id`. `menu_help_id` retains the MENUEX header's root help ID independently of each popup's `help_id`; it is null for standard menus. A path contains zero-based sibling positions including separators and popups. Standard popup headers have no command ID; extended headers may. IDs and path together distinguish repeated labels/IDs. Source hashes prevent reusing a path blindly after another release rearranges the menu.

Dialog entries retain `template_format`, `control_id`, `control_index`, `window_class`, `bounds_dlu`, styles, and any ordinal title. The caption entry records font/menu metadata; font names and class names are not emitted as captions. Control index disambiguates repeated static IDs. A source hash/key change requires a reviewed migration even if the displayed text looks similar.

`RT_VERSION` and static scans are candidates requiring review; they may contain internal metadata, filenames, or duplicate copies of resource captions. Only confirmed user-visible text enters an application mapping. `resource_errors` lists an unsupported or malformed menu/dialog/string table and makes extraction return nonzero after writing its partial catalog. String tables require all 16 length fields, complete payloads, and valid UTF-16; malformed blocks are omitted as a whole. Resolve those errors or record a concrete blocker before claiming complete UI coverage.

## Star-pair import and export

The companion UTF-8 TXT uses an immutable `★★key★★ source` followed by editable `☆☆key☆☆ target`. Version 2 has a `# UI star-pair v2.` header and escapes backslash, CR, LF, and tab as `\\`, `\r`, `\n`, `\t`. These escapes keep each pair on exactly two physical lines without losing multi-line messages, literal paths, or tab-separated shortcut hints. Keep the header. Empty target means retain source until a target is supplied.

```powershell
python <SKILL_ROOT>/scripts/pe_ui_catalog.py <SOURCE_EXE> --catalog <UI_CATALOG> --text <UI_TXT>
python <SKILL_ROOT>/scripts/pe_ui_catalog.py --catalog <UI_CATALOG> --text <UI_TXT> --import-text
```

Import validates unique keys, complete paired lines, immutable sources, and known escaping before changing either output. Only target values are imported. Re-extraction first imports existing TXT targets, preserves per-entry review metadata/runtime entries, rejects changed source hashes, changed source text, or removed keys, and writes no output on a validation error. Do not let a rebuilt/translated EXE become the source catalog baseline.

Legacy single-line, unescaped TXT is accepted only with its `# Generated UI catalog.` header and an explicitly versioned `schema_version: 1` catalog whose `text_format_version` is absent or 1. Import rewrites the TXT with v2 escaping, records `text_format_version: 2`, and retains all old keys and the catalog schema. Thereafter a missing, unknown, or legacy TXT header fails validation instead of silently changing escape meaning. Unversioned catalogs and legacy messages spanning physical lines require an explicit reviewed conversion. If JSON and TXT targets differ, existing TXT is the translator-facing authority; import it before changing catalog targets programmatically.

## Runtime observations and coverage

A runtime-only identity uses owning module plus API/caller RVA and a stable menu/control/dialog selector. Never persist HWND/HMENU values or ASLR addresses as keys. Keep raw ANSI bytes and observed code page beside decoded candidates. Add `WM_INITMENUPOPUP`/dialog state context where the same call site emits multiple labels.

Catalog completeness and runtime verification are separate. Maintain a project-local report mapping catalog keys to surfaces/routes, scope authorization, application method, screenshots, and function/state verification; use the checklist in [native-ui-workflow.md](native-ui-workflow.md). Do not set the UI stage complete solely because the extractor returned entries.
