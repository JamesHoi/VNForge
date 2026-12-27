---
name: galgame-text-roundtrip
description: Export and restore clean UTF-8 star pairs with persistent global IDs and private engine control mappings immediately after any galgame engine or tool successfully extracts stable text records, regardless of whether the source is JSON, CSV, XML, plaintext, a proprietary script parser, or in-memory data. Use before creating a text probe, rebuilding archives, running runtime smoke tests, or handing text to a human translator, especially when machine-readable catalogs exist but the configured asset handoff path (`08_Asset/extract_txt/` for new projects) is missing.
---

# Galgame Text Roundtrip

Treat translator-facing TXT as a mandatory gate between successful extraction and every probe or runtime test. Do not require the extractor's intermediate output to be JSON.

## Required order

1. Identify the edition and deterministic traversal order. Finish engine-specific extraction until each visible record has a stable native key and source text. Read the [clean handoff guide](references/clean-handoff.md) before exporting.
2. Read the handoff path from `project.json` and export UTF-8 TXT there immediately; new projects default to `08_Asset/extract_txt/`. If an active v2 project still declares the legacy `09_Asset` handoff path and no title-specific instruction explicitly requires preserving it, normalize the project paths to `08_Asset` before extraction instead of continuing the legacy layout. Keep existing handoffs as immutable evidence. Create a clean revision in its own directory and record its scope.
3. Run `scripts/clean_stars.py` or its adapter API over the entire edition. Assign seven-digit occurrence IDs across all files. Store native keys, voice, paths, formatting and controls privately. Expose only adjacent clean pairs.

       ★★0000061★★ 春の雨
       ☆☆0000061☆☆ 春の雨

   Initialize the editable ☆☆ target from the source. Keep the ★★ row immutable. Allocate new IDs after the high-water mark on re-extraction. Preserve the prior mapping, full return and migration report.
4. Run `python -B scripts/star_txt.py validate <TXT-or-directory> --require-initialized` from this skill directory. Check the working edition with `clean_stars.py check` and prove a byte-identical unchanged restore through the real writer.
5. Record the output path, file count, record count, source encoding, target encoding, and export command in project evidence and project.json.
6. Only after validation succeeds, create a separate technical-probe copy and continue to import, repack, or runtime testing.

Do not mark text extraction or the text probe complete when only JSON, CSV, XML, decoded buffers, console output, or loose plaintext exists.

## Source adapters

Keep proprietary parsing in the engine-specific tool. Once it yields (stable_key, source_text) records, call write_star_file from scripts/star_txt.py or emit the exact format yourself and validate it.

Prefer native offsets, labels, message IDs, or relative-path:offset keys. Do not use a bare list index if inserting an earlier record would renumber later keys. Reject embedded CR/LF unless the engine adapter defines and reverses an explicit escape convention.

Machine-readable catalogs may coexist as analysis evidence. They never replace the star TXT handoff.

## Import contract

- Import only ☆☆ text.
- Require each ☆☆ key to match its preceding ★★ key.
- Compare ★★ keys and source text with the extraction baseline and reject drift.
- Reject duplicate IDs across the full assignment, missing or unexpected IDs, empty edits, changed originals, control drift and stale mappings. Match by immutable ID and source. A file rename, regrouping or reordered pair must not move a translation to another line.
- Preserve the human handoff; place the one-line technical probe under 04_Workspace/probe/ or another explicitly separate path.
- Use `galgame-translation-memory` for reviewed terminology, character context, branch comparison, reduced assignments and expansion back to every occurrence. Use `translate-zh` for authorized Chinese editing. The technical probe never grants bulk translation permission.

## Acceptance gate

Before testing, require all of the following:

- at least one UTF-8 TXT exists under the configured handoff path;
- every source row has exactly one adjacent target row;
- initial target text equals source text;
- all keys are stable and paired;
- the export command is reproducible;
- the machine catalog, if any, is identified as secondary evidence.

Use `scripts/star_txt.py` for basic structure and existing native adapters. Run the registry checks in `scripts/clean_stars.py` for global identity, controls and return integrity. Do not send a control-bearing native file to the human editor.
