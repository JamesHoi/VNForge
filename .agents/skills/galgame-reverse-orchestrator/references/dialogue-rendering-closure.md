# Dialogue rendering closure

Use this workflow when rebuilt dialogue is present in an archive or decoded memory but the game shows blank text, mojibake, missing characters, half-width glyphs, or no text API calls.

## Four boundaries

1. **Archive and decode**: prove the exact record selected by the saved route contains the bounded probe after decrypt/decompress. Keep the archive diff confined to that record.
2. **Text/control dispatch**: identify the loop that decides whether the current byte is text, a control opcode, or a terminator and how far it advances the pointer.
3. **Glyph and layout**: identify character measurement and rasterization entry points, the byte count passed per glyph, font/charset selection, and caller RVA.
4. **Presentation**: identify the actual sink, such as GDI-to-DIB, DirectDraw surface copy, Direct3D texture atlas, engine bitmap font, or a Unicode API.

Completion requires evidence at all applicable boundaries plus a sandbox screenshot. Plaintext in memory alone is not a rendering roundtrip.

## Controlled comparison

Use one short probe in the exact record displayed by the baseline route. Prefer probe bytes that expose the suspected distinction; for CP936 versus CP932, include a GBK lead byte in `A0-DF`, which CP932 does not treat as a lead byte. Keep Frida observation-only so runtime mutation cannot contaminate the result.

Capture the unchanged baseline first, then the one-record probe with the same route and timing. At minimum log:

- decoded buffer address, size, record offset, raw bytes, and decode candidates;
- dispatcher entry/current pointer, branch or classifier bytes, pointer advance, and caller RVA;
- glyph entry raw bytes, selected byte length, coordinates, and caller RVA;
- final API/surface operation, module-relative call site, and screenshot.

Interpret the first broken boundary:

| Decode | Dispatch | Glyph | Screen | Likely blocker |
|---|---|---|---|---|
| no | no | no | no | extraction, rebuild, archive selection, or runtime decode |
| yes | no | no | blank | text/control tokenizer or lead-byte classifier |
| yes | yes | no | blank | layout, measurement, queueing, or a second classifier |
| yes | yes | yes | wrong/blank | code-page conversion, font/charset, rasterizer, or surface copy |
| yes | yes | yes | correct | technical text roundtrip complete |

## Static patterns to search

- CP932 lead-byte ranges: `81-9F` and `E0-FC` in comparisons or `_ismbblead`-style helpers;
- `CharNextA`, `IsDBCSLeadByte`, `MultiByteToWideChar`, `TextOutA`, `GetTextExtent*`, and font creation;
- loops that use `ptr += 1/2`, control-byte switches below `0x20`, string terminators, or per-glyph calls;
- direct xrefs to the confirmed glyph function and every caller on the route;
- duplicate classifiers in dispatcher, measurement, wrapping, backlog, and rasterization paths.

For a CP936 conversion, `81-FE` is the lead-byte range, but never patch a remembered RVA blindly. Verify the executable hash/signature and expected machine bytes, make the change in the sandbox-loaded patch, and log the active bytes at runtime. Preserve untranslated CP932 behavior explicitly; a global “decode all ANSI as GBK” hook can corrupt original UI and mixed content.

## Evidence and stopping rule

Before another runtime attempt, state which boundary the attempt distinguishes and what observation will confirm or reject it. Stop broad API tracing once the first broken boundary is known, analyze that function statically, then run one focused validation. Save the Frida script, JSONL, summarized report, screenshot, module-relative RVAs, expected/patched bytes, and archive-diff report in project source truth.
