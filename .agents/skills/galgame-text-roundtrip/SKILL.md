---
name: galgame-text-roundtrip
description: Export and validate translator-facing UTF-8 star-pair TXT immediately after any galgame engine or tool successfully extracts stable text records, regardless of whether the source is JSON, CSV, XML, plaintext, a proprietary script parser, or in-memory data. Use before creating a text probe, rebuilding archives, running runtime smoke tests, or handing text to a human translator, especially when machine-readable catalogs exist but the configured asset handoff path (`08_Asset/extract_txt/` for new projects) is missing.
---

# Galgame Text Roundtrip

Treat translator-facing TXT as a mandatory gate between successful extraction and every probe or runtime test. Do not require the extractor's intermediate output to be JSON.

## Required order

1. Finish engine-specific extraction until each record has a stable key and source text.
2. Read the handoff path from `project.json` and export UTF-8 TXT there immediately; new projects default to `08_Asset/extract_txt/`. If an active v2 project still declares the legacy `09_Asset` handoff path and no title-specific instruction explicitly requires preserving it, normalize the project paths to `08_Asset` before extraction instead of continuing the legacy layout. Use one file per source script/archive group when that preserves identity.
3. Write every record as an adjacent pair:

       ★★stable-key★★ source
       ☆☆stable-key☆☆ source

   Initialize the editable ☆☆ target from the source. Keep the ★★ row immutable.
4. Run python scripts/star_txt.py validate <TXT-or-directory> --require-initialized from this skill directory.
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
- Reject duplicate keys within one TXT file.
- Preserve the human handoff; place the one-line technical probe under 04_Workspace/probe/ or another explicitly separate path.
- Do not generate bulk translations.

## Acceptance gate

Before testing, require all of the following:

- at least one UTF-8 TXT exists under the configured handoff path;
- every source row has exactly one adjacent target row;
- initial target text equals source text;
- all keys are stable and paired;
- the export command is reproducible;
- the machine catalog, if any, is identified as secondary evidence.

Use scripts/star_txt.py as the shared writer and validator. Engine skills may wrap it but must not weaken this gate.
