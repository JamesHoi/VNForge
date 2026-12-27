# Clean star handoff and lossless restore

## Prepare the adapter

Collect the visible records for the chosen project edition in **one** deterministic order, across files, branches and replay scripts. Use the game manifest or the adapter's explicit route order. The CLI sorts relative paths. One ID refers to one occurrence in this first export, never a line number or a deduplicated sentence. Publish the scope and ordering in private evidence. The first edition's 61st visible occurrence is `0000061` even if it comes from the second file. Fix parser mistakes by migration so later line numbers need not match the ID.

An extractor may emit any intermediate format. Preserve its stable native key, raw source, immutable control positions, encoding, line endings, speaker and voice in a private adapter. Convert records to keyed native star files using `star_txt.py` for the generic bridge. Use `plain` only for pre-separated visible strings. Use `kag` for supported bracket commands, quoted attributes, doubled opening brackets and trailing continuations. Inventory engine-specific commands first. Keep whole non-display commands out of the visible handoff. Handle custom codes, substitution tokens, ruby and strings with embedded newlines in a reversible adapter. Never strip arbitrary square brackets or run a global text substitution.

```text
python -B scripts/clean_stars.py export native batch --profile kag --namespace demo-edition --baseline initialized-native
python -B scripts/star_txt.py validate batch/source --require-initialized
python -B scripts/clean_stars.py check batch batch/working
python -B scripts/clean_stars.py restore batch returned new-native
```

`--baseline` checks the initialized native originals before importing an existing translation. A custom adapter can use `document(path, relative_name, profile, route=..., role=..., scope=..., baseline=..., annotate=callback)`. The callback receives `(key, raw_source)` and returns a dict. Supply permanent `anchor`, `speaker`, `voice`, `context`, `route`, `role` or `scope` where known. `literal=True` reserves an unchanged non-display line. `affix=[source_prefix, target_prefix, common_suffix]` reserves a verified wrapper. Feed all documents to `export(docs, namespace, output)` once. The adapter must also check native input hashes before invoking the game writer.

## Split the outputs

- Copy only initialized `source/` to `08_Asset/extract_txt/<revision>/`. Keep this read-only. Validate this exact directory again. Keep `registry.json`, `mapping.json`, `migration.json` and `anchors.json` under `08_Asset/mapping/<revision>/`. Back up the registry, high-water mark and full draft. Compare the recorded fingerprint with the operator's project evidence before use.
- Send a copy of `working/` or the reduced `galgame-translation-memory` assignment under `06_Translation/`. One clean pair is `★★0000061★★ 春の雨` followed immediately by `☆☆0000061☆☆ 春の雨`. Edit the latter text only. No paths, script tags, control markers, notes or context lines belong in this TXT. Keep both halves together in UTF-8. Files may be renamed, moved, split or combined within the assigned TXT directory. Keep the TXT extension. Preserve all leading zeroes. Keep notes and backups elsewhere.
- Use `check` and `restore` against the mapping directory and a complete returned edition. Duplicates anywhere, missing/extra IDs, changed originals, split pairs, malformed data, unresolved controls or a damaged mapping fail. An edited line crossing an inline control needs reviewed positions, e.g. `--pins pins.json` with `{"0000061":["春天的","雨"]}`. The pieces must join exactly to the returned text. Do not guess placement. Keep these sidecars private.
- Restore into a new directory. Compare each unchanged native file to its original SHA-256. Run the actual writer into another new directory. Prove an unchanged roundtrip by byte comparison, and test controlled edits against the expected changed records only. For non-deterministic containers also compare normalized member hashes and required metadata. Archive or presentation success remains a separate gate.

## Recover after a parser correction

```text
python -B scripts/clean_stars.py export corrected next --namespace demo-edition --profile kag --previous batch --returns returned
```

The old return must be complete, after expanding any reduced queue. Keep the old namespace. Match exact identity with trusted anchors, unchanged files, voice evidence, unique raw text or neighboring context and finally unique visible text in the same native file. Treat changes in voice, anchors or inline controls as review signals. Inspect the migration method for moved or repeated lines. Never assume the same row offset or a fuzzy match is a safe key. New IDs always follow the high-water mark. Retired records retain old source and translation in the report. Review split/join edits or changed source explicitly. Use `--links links.json` such as `[{"file":"route.txt","key":"line-key","from":"0000061"}]` for a verified one-to-one identity, then regenerate into a fresh directory. Conflicting simultaneous edits must be resolved in the input revision before restoring. Retain the previous baseline and all review evidence.
