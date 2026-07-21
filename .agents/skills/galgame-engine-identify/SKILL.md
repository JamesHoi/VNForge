---
name: galgame-engine-identify
description: Identify a visual-novel engine and edition using executable/archive fingerprints plus VNDB, Kungal, and general web evidence. Use when starting a new game, when the engine is unknown or disputed, when choosing an extractor, or when website metadata may describe a different release. Always create an evidence report and locally verify online claims.
---

# Galgame Engine Identify

## Workflow

1. Run `scripts/identify_engine.py <PROJECT_ROOT>` to collect PE architecture, hashes, archive extensions, and known magic values.
2. Query VNDB by title/alias and inspect release-specific `engine` fields.
3. Search Kungal by title and its engine wiki. Use the URLs written by the script as starting points.
4. If either site is missing, ambiguous, or edition-mismatched, search the general web for the exact title, executable, archive extension, and developer.
5. Reconcile every claim with local evidence. A local archive header or verified runtime behavior outranks an inherited engine value from another edition.
6. Save both JSON and Markdown reports under the project analysis path.

Do not hide conflicts. Mark the conclusion `high`, `medium`, `low`, or `unknown` and explain why.

Read `references/evidence-policy.md` before finalizing a disputed engine result.
