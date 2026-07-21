---
name: topcat-tcd-workflow
description: Identify, extract, rebuild, and verify TopCat Engine TCD/TCD3 archives and compressed or rotated script records. Use when local files begin with TCD3, the title is attributed to TOPCAT, a project contains DATA*.TCD or TITLE.DAT, or a working TopCat extractor/repacker needs to be audited and reused across games.
---

# TopCat TCD Workflow

## Workflow

1. Confirm `TCD3` magic and record which archive contains script, assets, and metadata.
2. Resolve `topcat-text-tool` from `tools/TopCatTools/`; treat extraction and repacking as separate capabilities. Keep only a thin compatibility entry point in a game project when old commands require it.
3. Run `extract-scripts` against the original TCD3 archive and use that output as the trusted text baseline; never assume an old loose `TXT` directory is pristine.
4. Export translator-facing text from decoded script records while retaining stable record offsets and sizes. Let `import` generate a changed-file manifest, then pass that manifest to `pack-archive` so unchanged compressed entries remain byte-identical.
5. Rebuild one unchanged archive and compare its decoded contents before editing text.
6. For non-script sections, pass the explicit section extension to `pack-archive` (for example `--extensions .SPD`) and preserve archive-relative replacement paths to avoid basename collisions.
7. Deploy only the rebuilt archive to `02_SandBox/`; break any sandbox-to-original hardlink before replacement and verify the original hash afterward.
8. If record lengths, index tails, encryption, compression, or a native asset writer remain unclear, invoke the reverse orchestrator rather than guessing.
9. If a decoded TopCat record contains CP936 text but the dialogue box is blank or no glyph call occurs, use the reverse orchestrator's dialogue-rendering closure. Search the script dispatcher and every direct glyph caller for independent CP932 lead-byte tests; do not patch only `TextOutA` or the final rasterizer.

Read `references/tcd3-notes.md` for the format evidence already verified in this repository.
