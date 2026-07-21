# Roadmap

The v2 framework defines the technical closure and image roundtrip contract. Remaining pipeline engineering should be done against self-authored fixtures before calling the repository publication-ready.

- Add CI for JSON schemas, tool registry validation, skill validation, bootstrap smoke tests, and deterministic image catalog/roundtrip fixtures.
- Audit every entry in `tools/tools.sources.json` for source URL, pinned revision/version, license, and redistribution policy.
- Add a non-destructive tool hydration command that downloads only explicitly selected open-source tools and verifies hashes.
- Add more engine workflows only after a real title proves the extractor, writer/repacker or loose override, and sandbox test route.
- Add a thin orchestrator command that advances `pipeline_state.json` while still delegating technical decisions to the relevant skills.
- Publish one synthetic demonstration project showing text, native UI, image, patch, and smoke stages without copyrighted game material.
