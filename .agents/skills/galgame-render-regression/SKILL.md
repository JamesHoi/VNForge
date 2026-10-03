---
name: galgame-render-regression
description: Verify localized visual-novel text beyond the first line, including continuation lines, LOG/backlog, speaker labels, choices, and linked voice behavior. Use after changing text encodings, display hooks, or translation imports; this does not authorize new translation.
---

# Localized text regression

Read the active project's instructions, configuration, state, and previous runtime evidence. Use its accepted sandbox and saved smoke route. Keep a successful first-line probe as baseline evidence; it does not prove later text surfaces work.

## Select meaningful cases

Use available authorized translations to cover the paths changed by this task:

- A normal dialogue and narration line, including punctuation and indentation.
- A continuation split across multiple source records, followed by the next speaker.
- That same continuation in LOG/history; also test narration joined by a trailing newline without an explicit continuation marker. Scroll, reopen, and return to dialogue.
- A translated speaker label and a visible choice, when present in scope.
- A voiced dialogue followed by continuation, narration, and a different speaker when names or control bytes changed.

Capture the exact source keys and expected text. Do not generate additional dialogue merely to populate a checklist. If a surface is absent or cannot be reached, retain that limitation instead of treating it as passed.

## Distinguish presentation from engine identity

Dialogue strings and names may also drive voice lookup, continuation state, name colors, punctuation tests, or resource lookup. Before translating a shared identifier, inspect its consumers. Prefer preserving engine identity and replacing only its rendered label when the same value has both roles.

Visible punctuation can be a control token. A script may compare CP932 quote bytes even when the renderer accepts CP936. Preserve or explicitly adapt those comparisons; proving glyph output alone does not prove voice numbering or control flow. Validate the source/target punctuation classification used by those branches; a translation that turns narration into a quote-ending string can change voice state even when every byte is valid.

Backlog may concatenate records, strip terminators, prepend names, or reuse cached layouts. An exact map of individual raw records can therefore miss the actual history string. Observe the transformation and validate the precise composed identity. Reject ambiguous mappings and avoid broad prefix matching or global encoding switches.

## Diagnose a failure at its first boundary

Trace only the needed record through imported bytes, script/control dispatch, glyph/layout input, and final presentation. Use `galgame-reverse-orchestrator` if static evidence leaves an indirect or runtime boundary unresolved. Keep the original-language comparison available in a disposable copy.

For missing voice/resource errors, record the requested name and compare it with the original archive index and the script that generates it. Check altered speaker keys and counter/quote semantics before adding files, suppressing errors, or substituting another asset. Fast skip may bypass actual voice reads, so verify ordinary advancement or LOG voice replay with successful resource reads for the previously failing sequence.

## Reproducible acceptance

Save a compact project-local report with deployed executable/patch/resource hashes, exact record keys, actual inputs or saved route, screenshots for dialogue and backlog, relevant logs, and pass/fail per tested surface. A glyph cache may suppress repeated logging; missing repeated glyph logs alone is not a rendering failure. Conversely, successful decode or a log line without a matching final frame is not visual acceptance.

Restore temporary skip/auto/settings changes. Distinguish the tested build from newer drafts and state that a bounded regression is not a full playthrough. Update project state with evidence paths so the next agent can replay the checks without relying on chat history.
