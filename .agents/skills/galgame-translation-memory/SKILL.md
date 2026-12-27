---
name: galgame-translation-memory
description: Manage per-edition visual novel translation memory, terminology, character voice, branch comparison, deduplicated assignments and reviewed returns. Use after galgame-text-roundtrip creates a clean registry, when matching route or replay variants, reviewing inconsistent translations, or carrying work forward after a new extraction.
---

# Translation memory and branch review

1. Start with a validated clean registry from `galgame-text-roundtrip`. Work in a private project. Keep bindings, controls, tables and assignments outside the translator TXT tree. Confirm whether scenario translation is authorized. Creating a source library never authorizes drafting.
2. Open the [operator guide](references/commands.md). Initialize one library for this snapshot. Record the correct speaker, role, story scope and meaningful context in the engine adapter before planning. A blank field means unknown. Separate different story worlds, alternate names, narration, dialogue and menus.
3. Use `compare` on suspected sibling routes and replay scripts. Inspect replacements, insertions, deletions, control-only differences and existing translation variants. Approve an explicit branch pair only for two renderings of the same scene. A repeated short answer alone is insufficient evidence.
4. Run `plan`. Inspect `conflicts.tsv`, `warnings.tsv` and the owner and reason of each proposed reuse in `occurrences.tsv`. If an alias is wrong, narrow the adapter's context and regenerate from the prior mapping. Keep separate translations when speaker, address, scene, timing, voice or intended meaning differ. A repeated source can legitimately have multiple translations.
5. Give editors the `work` TXT only, plus separate read-only references as needed. Look up IDs using `find`. Use `translate-zh` for Chinese editorial decisions. Keep previously imported translations distinct from human approval. Never label unreviewed rows as reviewed.
6. Run `expand` on the returned work or `audit` on a complete draft. Recompute the assignment against the same library. Check all occurrence IDs and each destination's own controls, including inline anchors. Retain the previous full revision. Send validated native files to the engine writer and compare rebuilt assets with the baseline before any runtime test.
7. Use `learn` with an explicit reviewed ID list and provenance. Keep versioned snapshots. On parser or edition updates, reconcile stable IDs first, inspect retired and ambiguous records, then `migrate` and re-plan. Never reassign work by position or filename.

Tests use only invented fixtures. Run `python -B scripts/test_translation_memory.py -v` from this skill directory.
