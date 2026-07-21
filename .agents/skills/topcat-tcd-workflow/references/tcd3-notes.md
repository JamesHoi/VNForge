# TCD3 verified notes

- The archive starts with ASCII magic `TCD3`.
- A verified TCD3 variant stores scenario/script records in one of the `DATA*.TCD` archives. Detect the section and record layout locally instead of assuming a fixed archive number.
- The verified script chain is LZ unpack, rotate each byte right by one bit, then parse records; rebuilding reverses those operations. Treat this as a variant fingerprint and confirm it against local bytes before reuse.
- Directory/file tables and opaque index tails must be preserved unless their format is independently understood.
- A byte-identical archive is not required when compression is deterministic enough to produce an equivalent decoded archive, but decoded record content and runtime behavior must match.
- Resolve the maintained implementation by logical tool ID `topcat-text-tool`; its repository candidate is `<GALGAME_ROOT>/tools/TopCatTools/topcat_text_tool.py`. A project may keep a thin compatibility entry point under `<PROJECT_ROOT>/04_Workspace/` only when legacy commands require it.

## Runtime text portability

Successful TCD3 decode and repack do not prove that localized bytes reach the renderer. Some TopCat executables independently classify lead bytes in the text/control dispatcher, layout or measurement path, and final glyph rasterizer. For a CP932-to-CP936 conversion:

- locate the decoded record selected by the saved route;
- follow direct callers from the script dispatcher to the glyph function;
- search each function for CP932 `81-9F/E0-FC` classifiers and pointer increments;
- patch only version-verified sites whose expected bytes match;
- preserve untranslated CP932 behavior at mixed UI or script call sites;
- use an observation-only trace to prove the probe crosses decode, dispatch, glyph, and presentation boundaries.

Never place title names, executable names, hashes, RVAs, screenshots, translated records, or project-relative artifact paths in this repository-level skill. Store those facts under `<PROJECT_ROOT>/05_RE_Analysis/` or a title-specific `<PROJECT_ROOT>/.agents/skills/` directory.
