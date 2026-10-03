---
name: galgame-legacy-startup
description: Diagnose and repair an old galgame that fails to start or reach its first dialogue on modern Windows, including obsolete runtime, rendering, locale, local media-check, or abandoned verification dependencies. Use for startup crashes, silent exits, hangs, or license/media dialogs that block an authorized local game. For localization tasks, produce separate original-language repair and localization variants from one verified repair baseline.
---

# Legacy Galgame Startup Repair

Make the user's local game start reliably before depending on it for localization evidence. A request to repair or technically localize that game already authorizes ordinary investigation and reversible sandbox compatibility work; do not repeatedly request the same permission. Work within the user's named project and preserve `00_Raw/` and pristine `01_Game/`.

Use this workflow proactively when startup blocks the configured route. A game's age or an error containing “license” is not a diagnosis. Investigate the actual failing dependency, including obsolete local verification code when necessary. Age alone also does not establish that every check can safely be removed.

## Establish the failing boundary

1. Read the project instructions, `project.json`, and `pipeline_state.json`. Resolve existing tooling with `galgame-tool-resolver`, including the full unregistered inventory, before downloading or writing another tool. Keep case evidence under `<PROJECT_ROOT>/05_RE_Analysis/` and disposable runs under the configured sandbox.
2. Reproduce a direct launch from a fresh disposable copy and the intended working directory. Record the executable/module SHA-256 values, command, OS/process architecture, active locale, visible error or last screen, exit status, process lifetime, and whether a game window was created. Capture the real failure before proposing a patch. A black capture alone is inconclusive; verify capture/input support and whether the process actually rendered.
3. Identify which layer failed: installation/data discovery, loader/runtime, local media/verification, graphics/audio/movie initialization, game logic, or text presentation. Read existing project evidence first and preserve contradictory results. Test one evidenced hypothesis at a time; keep failed attempts and restore a clean baseline between incompatible experiments.
4. Check the publisher's verified primary sources for an official correction, modern-Windows compatibility update, replacement installer, or retired-service/verification update before implementing a custom repair. Confirm the exact edition, prerequisite patches/data versions, installer inputs, and application order; an executable-only replacement from a cumulative update may fail against older archives. Keep the official package/hash and source URL as project evidence, install only into a disposable copy, and test the same route. An official supported fix that passes is preferable to reimplementing it. Preserve an unsuccessful official test and its reason, then continue local diagnosis.
   - An accepted official update establishes a new original-language baseline; preserve the initial pristine install and record every official executable/archive/data change separately from local repairs. Re-check edition/engine evidence and packer preflight when the executable changes. Re-extract changed scripts/resources and revalidate stable keys, original UI catalogs, the first displayed record, and the human handoff before reusing localization patches. Old RVAs, expected bytes, catalog keys, and routes are candidates until verified against the new baseline.
5. Prefer a reversible local correction when it explains the failure. Use the checks below selectively, based on the error, imports, file access, or trace; this is not a list of settings to toggle blindly.

| Evidence | Targeted investigation |
| --- | --- |
| Missing file, DLL, class, or entry point | Check completeness of the installed data, working directory, loader bitness, documented redistributable, and required registration. A missing data file is not fixed by bypassing its existence check. Obtain a needed runtime from its verified primary source; never download individual DLLs from an unknown mirror. |
| Failure varies by path or launch location | Compare a short project-local path and the expected working directory; trace failing path conversion, fixed-size buffers, config/registry lookup, and write location. Avoid global PATH, registry, or permission changes as a substitute for identifying the dependency. |
| Failure varies between direct and Japanese-locale launch | Compare direct launch with a CP932/ja-JP diagnostic launch, then follow `galgame-tool-resolver` locale guidance. A diagnostic launcher is not proof of a self-contained direct-launch patch. Do not change the host system locale automatically. |
| Window appears but initialization crashes, hangs, or stays black | Inspect the failing graphics/audio/movie API and its return value, requested mode, surface format, callback, or codec. Resolve a maintained compatible wrapper through the tool resolver only when the evidence supports it; validate its architecture, configuration, provenance, and license. |
| Old driver/service/OS check or local media/license dialog | Trace the check and its callers to distinguish an unsupported driver/API, missing legitimate installation metadata, unavailable media/data, and a retired verification dependency. The wording of the dialog does not distinguish these cases. |

Do not introduce a VM, disable host security, install an obsolete kernel driver, or change machine-wide settings merely to make an experiment pass. Prefer process-local or sandbox-local fixes. If essential game assets are absent, record exactly what is missing and continue independent extraction/analysis that remains possible; do not manufacture an apparent success by jumping into code that needs those assets.

## Escalate to a bounded reverse case

When ordinary installation/runtime checks cannot explain or repair the observed failure, open one concrete case through `galgame-reverse-orchestrator`. Run `pe-unpack-preflight` before native IDA, IDAPython, Frida, or debugger work. If the original cannot reach a route, there is no passing runtime oracle for an unpacked candidate: keep the packed original as the authoritative input, record the baseline failure, and use its runtime OEP when necessary. Structural validity or a clean detector scan alone does not promote a dump to the accepted executable.

Start with imports, strings, xrefs, initialization callers, branch conditions, and error paths. Trace the implicated calls dynamically when initialization is runtime-dependent, indirect, packed, or remains unexplained after three focused static passes. Record arguments, return values, last-error values when meaningful, caller/module RVAs tied to hashes, and the first diverging control flow. Choose Frida or the IDA debugger according to what can observe that boundary; avoid broad tracing once the question is answered.

For obsolete media or verification dependencies, inspect what a successful check actually supplies: a Boolean decision, path/config data, a device capability, decrypted bytes, or another required runtime value. Within the user's authorized local repair, reconstruct or replace the obsolete dependency only to the extent supported by that evidence. Do not label the user or copy as unauthorized based on an error dialog, or stop solely because the old vendor component or license mechanism is unavailable. Do not download unknown cracks, obtain somebody else's credentials, alter unrelated accounts/services, or treat a missing decryption input as if a forced success return could replace it.

Implement the smallest project-local repair that satisfies the observed initialization contract. Prefer a targeted shim, wrapper configuration, import-compatible DLL, or guarded binary change as appropriate. A conditional-branch change needs evidence for the success-path postconditions and the downstream data it consumes. Preserve error handling for unrelated failures. Save the original behavior, patch rationale, source, repeatable build/deploy command, and a rollback method in the project.

## Build two distinct variants

For a compatibility-only request, produce and verify only the original-language repair; do not add localization without that scope. The two-variant requirements below apply when localization is also authorized. In a repair-only task, apply the original-language acceptance checks and omit translation-only handoff/probe work.

When a startup repair is necessary for a localization task, keep a single shared repair implementation and produce two separately deployable outputs. Suggested labels are `original-repair` and `localized`; actual paths and commands belong in `project.json` or project-local build manifests.

| Variant | Contents and acceptance |
| --- | --- |
| Original-language repair | The verified official original-language baseline, local compatibility repair, and required runtime dependencies. Preserve that baseline's scenario, native UI, and image resources; the manifest must distinguish official data updates from custom repair changes. The first original-language dialogue and original native UI must remain correct. |
| Localization on the repair baseline | The exact same accepted official baseline and repair revision/configuration plus the project's authorized scenario/UI/image changes. Honor probe budgets and human handoff gates; prove the first bounded Chinese dialogue and applicable Chinese UI. |

Build each variant from immutable source inputs into separate disposable sandbox directories; never create the original-repair variant by trying to remove translations from an already modified executable or archive. Translation switches must be off for the original-repair build, including window titles, native menus/dialogs, fonts/encodings used only for Chinese, and substituted images. Share compatibility code instead of maintaining two diverging fixes.

The shared repair may replace a broken ANSI display path with explicit source-code-page decoding and Unicode APIs while preserving the exact original-language text. Record that as a compatibility change in both variants; Chinese substitutions and Chinese-only glyph mappings remain disabled in the original-language repair.

Route native menu/dialog/control localization through `galgame-ui-text`. Its default remains the bounded UI probe; an explicit user request to complete the native UI authorizes that specified UI scope without turning the scenario probe into bulk translation. Record that scope and the UI inventory in the private project; the one-dialogue-line limit remains in force.

Record a project-local deployment manifest for each variant: source hashes, shared repair revision, expected original bytes/signatures for each patch, changed files with before/after hashes, dependencies, and localization additions. Reapplying deployment must produce the same outputs or recognize an already-applied supported state. Reject unknown input hashes, mismatched expected bytes, and mixed variant directories before changing files; do not accumulate patches over previous runs. Restrict writes and rollback to the declared disposable/deployment roots.

Provide separate patch packages/build targets when producing a release; use the configured release directory only when release packaging is in scope. The two verified sandbox variants are required evidence even when no distributable release was requested. Do not redistribute original game content as part of a compatibility patch by default.

## Verify closure independently for both variants

1. Finish `galgame-text-roundtrip` human handoff immediately after any stable extraction, before a text probe/rebuild or localization runtime test. Startup diagnostics needed to obtain a runnable baseline may precede extraction; they do not waive that later handoff gate.
2. Use `runtime-smoke-route` to discover or reuse the shortest observed route to the first actual dialogue. Save the original-language baseline scene and text, then replay from a fresh launch for both variants. Use the same logical menu/dialogue route; if translated window titles affect selectors, save variant-specific selectors without changing the intended scene.
3. Launch each deployed variant directly with its intended entry point on the current host. A debugger, Frida attachment, a previously launched instance, or a diagnostic locale launcher must not be required unless that launcher is explicitly part of the accepted deliverable. Record the actual host locale and packaged runtime/wrapper dependencies; do not claim untested OS or locale support.
4. Confirm visible rendering, responsive input, the expected first line, and the relevant native UI/menu behavior. A surviving process, successful injection, bypassed dialog, or title screen alone is not completion. If graphics, audio, or movies were touched, verify the affected feature on the route or a small additional observed check. Keep first-line evidence separate from a claim of full-game compatibility.
5. Compare manifests to prove original resources remain original in `original-repair`, with every necessary executable/config/dependency change accounted for; compare the localized manifest to the same repair baseline. Run each deploy command again to verify its idempotent behavior, then perform fresh-launch acceptance on those outputs.
6. Record screenshots, trace/build/deploy logs, variant manifests, route commands/results, remaining limits, and rollback in the private project. Link the case and both acceptance results from `pipeline_state.json` using existing schema fields; do not invent a completed startup stage or mark localization complete when only startup was repaired.

If a concrete blocker remains, record the failing boundary, attempted hypotheses, next executable experiment, and any genuinely missing input. Continue authorized independent work. Do not repeatedly retry an unchanged hypothesis or end with “too old” or “needs a license” as the entire explanation.

Keep title names, executable names, hashes, addresses, screenshots, selectors, and game-specific acceptance rules under `<PROJECT_ROOT>`. Shared knowledge here must remain portable.
