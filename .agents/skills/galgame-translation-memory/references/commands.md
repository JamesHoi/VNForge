# Operator guide

Run from the skill directory with Python 3.11 or newer. Use the clean snapshot with the intended namespace. `map` is its mapping directory. Every output below must be new. Only send the assigned TXT to the editor. Store the signed-off reference, mapping fingerprint, assigned IDs and library snapshot with the operator.

```text
python -B scripts/translation_memory.py map init lib
python -B scripts/translation_memory.py map find lib 0000061
python -B scripts/translation_memory.py map compare routeA routeB comparison
python -B scripts/translation_memory.py map plan lib queue
python -B scripts/translation_memory.py map expand lib queue/plan.json returned rebuilt
python -B scripts/translation_memory.py map audit lib rebuilt/full reviewed-copy
python -B scripts/translation_memory.py map learn lib rebuilt/full lib2 --state reviewed --origin review-round-1 --ids accepted.txt
python -B scripts/translation_memory.py map migrate lib2 next-map lib3
```

## Read and maintain the library

- `memory.tsv` stores occurrence IDs as text, state, scope, role, speaker, context, route, source, target and provenance. Preserve leading zeroes. Source and imported entries carry no approval. Draft entries stay individually editable. Reviewed and locked entries stay out of the work queue. `learn` accepts one seven-digit ID per line and refuses silent downgrades or changes to locked entries. Record the actual reviewer in the private provenance field.
- `terms.tsv` matches literal source substrings. Empty scope, role or speaker fields are wildcards. Separate valid alternatives and forbidden forms with `|`. Use `prefer` for a warning, `require` to block a missing term and `reference` for guidance. A forbidden match blocks import. Consider inflection, word boundaries, ellipsis, homographs and names interrupted in speech before enforcing anything.
- `characters.tsv` gives stable speaker ID, name, self-reference, address, tone, expressions to avoid and examples. Style flags are advisory. Check the intended addressee and scene. Keep examples private. Read `find` results for exact matches, other contexts, terminology and the applicable profile.
- Tables are UTF-8 TSV. Import ID columns as text in spreadsheet software. Avoid processing cells as formulas. Change tables before making an assignment. Keep its exact snapshot for expansion. Use a new revision for later edits.

## Review reuse and exceptions

Each candidate must match the exact visible source, scope, role, speaker and context. The default supplementary evidence is a matching voice identifier, an explicit context with matching voice, or a matching three-record passage with at least six letters or numbers. Shared assignments also require identical current targets and compatible inline control slots. Different existing translations appear in `conflicts.tsv`. Inspect divergent targets in context. Reuse of a sole approved match additionally requires compatible evidence and no outstanding term or style flag.

For operator-confirmed sibling routes, supply `--branches branches.json` to `plan` with a list such as `[["routeA","routeB"]]`. Names are adapter routes, usually native relative TXT paths. Only aligned equal spans qualify. Distinct nonempty voice identifiers prevent this match. Inspect `comparison` before declaring siblings. One changed word, even inside a long passage, remains separate. Count actual occurrence IDs after expansion, including protected and shared rows. The operator owns the plan and its branch declarations.

Edit only the returned `☆☆` rows. `expand` accepts the reduced assignment. `audit` accepts the complete set of visible records. Both build new `full/` and `native/` directories and write `warnings.tsv` and `files.json`. If internal commands split a line, keep a reviewed `--pins pins.json` beside the mapping. Key it by each affected destination ID. Reuse it with `learn` and later expansions. An exact concatenation is mandatory. Verify the downstream writer separately.

To merge work from a subset of full occurrence IDs, retain a copy of the initial complete edition and an operator file `{"registry":"<mapping fingerprint>","ids":["0000061"]}`. Run `python -B scripts/translation_memory.py map merge lib current-full assignment.json partial-return merged`. The partial return must have exactly those IDs. Concurrent edits to an assigned ID fail. Use `expand` for owner aliases. On new extraction, first build the direct successor with the old registry and full return, then migrate. Review `retired.tsv` and the extraction migration report before reassigning.
