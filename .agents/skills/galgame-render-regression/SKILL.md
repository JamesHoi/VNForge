---
name: galgame-render-regression
description: Check localized game frames for clipped text, mixed fonts, damaged punctuation and title drift. Verify LOG, labels, choices, save/reload and original speech in muted tests. Use before localized delivery and after any translation, UI, font, renderer or packaging change.
---

# Localized text regression

Read the active project's instructions, configuration, state, and previous runtime evidence. Use its accepted sandbox and saved smoke route. Keep a successful first-line probe as baseline evidence; it does not prove later text surfaces work.

## Launch and acceptance

Use runtime-smoke-route for per-process mute before every game test. Verify the owned session and restoration after exit. Test voice playback by process-scoped activity and original clip identity while staying muted. Keep audio suppression out of the delivered files. A device-wide or user-session mute is outside this workflow.

Validate every background frame with the [runtime capture workflow](../runtime-smoke-route/references/background-capture.md). Confirm the client belongs to the test PID, has the expected DPI and full dimensions, and shows the intended scene. Check transitions only where expected. Retain failed frames and rejected methods as evidence. A screenshot of a launch dialog, a static stale frame, a logo or an internal layer preview cannot close the final presentation gate.

Use [proactive visual checks](references/visual-checks.md) before showing a candidate to the user. Pick samples from the actual release and record which surfaces you opened. Inspect raw frames, including the final line and mixed Han in both dialogue and LOG. The optional pixel checks in scripts/review_frames.py can expose clipped corners, weight shifts and lost margins. A clean score still needs visual review. Retain known failures and a separate uncalibrated sample. Report blocked checks separately.

## Select meaningful cases

Use available authorized translations to cover the paths changed by this task:

- A normal dialogue and narration line, including punctuation and indentation.
- A continuation split across multiple source records, followed by the next speaker.
- That same continuation in LOG/history; also test narration joined by a trailing newline without an explicit continuation marker. Scroll, reopen, and return to dialogue.
- A translated speaker label and a visible choice, when present in scope.
- A voiced dialogue followed by continuation, narration, and a different speaker when names or control bytes changed; replay original voices from LOG where supported.
- The automatically generated default save title, save/overwrite and load confirmations, and both save/load slot lists. Include a title derived from continued or mixed-encoding text when that path is affected.

Capture the exact source keys and expected text. Do not generate additional dialogue merely to populate a checklist. If a surface is absent or cannot be reached, retain that limitation instead of treating it as passed.

## Require complete and consistent glyphs

Treat clipped strokes, missing or overlapping punctuation and unintended mixed typefaces within one text style as a failed surface. Start with any line or screen the user flagged. Compare original-language, earlier localized and candidate frames at the same scale. Keep the full frame and inspect at native resolution as well as magnified. Record the key, visible text, client size, scale, font/weight, evidence and verdict per case.

- Check first and last quotes, commas, periods, question marks, dashes, ellipses, accents or low strokes, outlines and shadows. Check a long wrap, a continuation, the final line and the page indicator. Test freshly rendered and restored text. Inspect all four edges of the line texture, its copy rectangle, the parent clip and the display surface. Measure advance separately from ink bounds and padding. Do not hide clipped punctuation by shortening a correct translation.
- In one line, compare common CJK glyphs with target-specific forms, speaker names, numerals and punctuation. Look for jumps in stroke weight, serif style, height, baseline or advance. Confirm font coverage and actual family resolution in the target locale. Inspect aliases, fallback, prerendered or embedded glyph tables, caches and saved font overrides. Preserve deliberate emphasis, speaker styling and original artwork.
- Compare the same passage in dialogue and history, including hover and replay. Check choices, confirmation text, save titles and slot lists independently. A configuration string, a complete character map or a successful API call cannot establish visual consistency.
- Isolate suspected causes one at a time in disposable builds. Prefer a scoped correction to the affected glyph source or line metrics. Re-run the failing sequence from the exact packaged entry after a fresh start and reload. Keep before/after frames and record any surfaces still unobserved. For baked titles and badges, apply the typography comparison in `galgame-system-image-localize`.

## Distinguish presentation from engine identity

Dialogue strings and names may also drive voice lookup, continuation state, name colors, punctuation tests, or resource lookup. Before translating a shared identifier, inspect its consumers. Prefer preserving engine identity and replacing only its rendered label when the same value has both roles.

Visible punctuation can be a control token. A script may compare CP932 quote bytes even when the renderer accepts CP936. Preserve or explicitly adapt those comparisons; proving glyph output alone does not prove voice numbering or control flow. Validate the source/target punctuation classification used by those branches; a translation that turns narration into a quote-ending string can change voice state even when every byte is valid.

Backlog may concatenate records, strip terminators, prepend names, or reuse cached layouts. An exact map of individual raw records can therefore miss the actual history string. Observe the transformation and validate the precise composed identity. Reject ambiguous mappings and avoid broad prefix matching or global encoding switches.

Save titles may be generated from the displayed dialogue or backlog, then copied, truncated, serialized, reloaded and painted through different paths. Trace the encoding at each relevant boundary. A correct dialogue frame does not prove that the default title, confirmation control or persisted slot list uses the same bytes. Preserve character boundaries when a byte-limited field truncates multibyte text; do not repair only the initial edit control while leaving stored data or list rendering corrupt.

## Exercise save/load persistence

Use an unused test slot and preserve existing save files. Inspect the offered default title before editing it, confirm the save, and inspect the slot list. If overwrite behavior is relevant, overwrite only the test slot. Inspect the load confirmation, then close the game normally and relaunch the same build before reopening the list and loading the test slot. Verify the persisted title, expected scene, speaker and subsequent original voice behavior. Record created test files and restore only owned test changes; never consume a user's occupied slot merely to make a test convenient.

Separate source-code-page legacy saves, newly localized titles and purely ASCII titles when the affected format supports them. Test existing saves only when supplied and authorized, without rewriting them as a side effect. Use exact format/version evidence for any encoding correction; do not infer that every save-title buffer is CP936 or globally recode user saves.

## Diagnose a failure at its first boundary

Trace only the needed record through imported bytes, script/control dispatch, glyph/layout input, and final presentation. Use `galgame-reverse-orchestrator` if static evidence leaves an indirect or runtime boundary unresolved. Keep the original-language comparison available in a disposable copy.

For missing voice/resource errors, record the requested name and compare it with the original archive index and the script that generates it. Check altered speaker keys and counter/quote semantics before adding files, suppressing errors, or substituting another asset. Fast skip may bypass actual voice reads, so verify ordinary advancement and, where available, LOG voice replay for the previously failing sequence. Confirm the expected original voice plays, retaining playback/resource evidence; a successful open alone does not establish audible playback, and silence or substitute audio is not a fix.

## Reproducible acceptance

Save a compact project-local report with deployed executable/patch/resource hashes, exact record keys, actual inputs or saved route, screenshots for dialogue, backlog, default titles, confirmations and slot lists, save/reload results, original-voice evidence, relevant logs, and pass/fail per tested surface. A glyph cache may suppress repeated logging; missing repeated glyph logs alone is not a rendering failure. Conversely, successful decode or a log line without a matching final frame is not visual acceptance.

Restore temporary skip/auto/settings changes. Repeat affected cases against the exact declared delivery game directory when delivery is in scope; a sandbox-only pass does not verify a different installed copy. Distinguish the tested build from newer drafts and state that a bounded regression is not a full playthrough. Update project state with evidence paths so the next agent can replay the checks without relying on chat history.
