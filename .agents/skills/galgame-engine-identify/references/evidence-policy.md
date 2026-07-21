# Engine evidence policy

Use independent evidence classes:

1. Runtime/local: archive magic, imported modules, executable strings, verified extractor behavior.
2. Release metadata: VNDB release engine, official publisher/developer pages, package readme.
3. Community metadata: Kungal engine pages and established reverse-engineering notes.
4. Generic search results: hints only until corroborated.

Confidence guidance:

- `high`: a distinctive local signature plus a matching independent source, or a successful extract/repack/runtime roundtrip.
- `medium`: multiple metadata sources agree but local format confirmation is incomplete.
- `low`: title/developer inheritance or one unverified web result only.
- `unknown`: evidence is absent or contradictory.

Never silently copy an engine from an original release to a remake, complete edition, or re-release.
