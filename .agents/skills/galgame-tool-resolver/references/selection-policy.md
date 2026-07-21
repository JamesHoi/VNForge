# Tool selection policy

Rank candidates by:

1. Verified roundtrip on the exact game edition.
2. Explicit support for the detected engine and format variant.
3. Repack capability when runtime modification requires it.
4. Deterministic CLI behavior and reproducible logs.
5. Source availability or transparent project-local implementation.
6. Verifiable upstream provenance, a pinned accepted revision, and a license compatible with the intended use or redistribution.

Treat extraction-only support and repack support as separate capabilities. Record why the selected tool won and why rejected candidates failed. A filename match alone is not proof of format compatibility.

## Acquisition and update policy

- Prefer an already verified pinned revision when it supplies the required capability.
- Hydrate a missing registered tool from its primary upstream before searching for substitutes.
- Search current primary repositories or vendor sites when the registry and local inventory do not cover the capability.
- Update an existing tool only for a relevant capability or defect, then re-run the copied-fixture probe and record the accepted revision.
- Do not commit third-party clones, binary releases, or uncertain-license code merely because the agent downloaded them.
- Write a minimal fallback only after the local inventory, registered upstreams, and current online candidates have been exhausted.
