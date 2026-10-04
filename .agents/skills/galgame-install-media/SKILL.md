---
name: galgame-install-media
description: Prepare a playable galgame sandbox from local installer archives or disc images. Use when a project contains nested archives, ISO/MDF/MDS media, setup executables, or CAB payloads but no verified installed game, or when a legitimate local game requires its existing installation media.
---

# Galgame Installation Media Preparation

Turn the user's existing installation materials into a reproducible sandbox runtime. A request to install or repair the named local game authorizes ordinary extraction, sandbox installation, and necessary local first-run initialization. Keep source archives, disc images, pristine installs and user saves unchanged. Deploy accepted results only to the writable game directory declared by the authorized delivery scope, preserving backups and unknown files.

## Establish what is present

Read the root and nearest project instructions, `project.json`, and `pipeline_state.json`. For an explicitly selected project without configuration, use `galgame-project-bootstrap` to add the missing framework without moving or relabeling existing originals.

Distinguish these states from file evidence:

- An outer archive may contain another archive, a disc image, an installed directory, or several editions. List each relevant layer before extracting; do not equate an extracted outer archive with an installed game.
- A folder containing `setup` and cabinet payloads is usually installation media. Confirm the actual game executable and required data from its payload list or installer manifest.
- Disc descriptor files contain layout metadata; they do not replace missing image payloads. Preserve edition, release, and prerequisite conflicts between filenames, installer metadata, and installed executable versions.

Use `galgame-tool-resolver` to inspect registered and unregistered tools before adding an extractor or installer adapter. Save source hashes, archive listings, extraction results, and the selected edition under the private project.

## Build the sandbox runtime

1. List and test the selected archive or image with an existing suitable tool. Check absolute paths, traversal entries, multipart requirements, and extraction errors before accepting its contents. Put extracted media and installed output in separate disposable directories.
2. Prefer a supported official installer when it is available and works. Inspect its destination and options, keep installation inside the declared sandbox, and avoid unrelated bundled software, obsolete drivers, global locale changes, or system-wide compatibility toggles.
3. Direct payload extraction is appropriate when the format is supported and its complete installed layout can be reconstructed. Preserve relative names, embedded manifests, code-page-sensitive filenames, and all required payloads. Record any installer-created configuration, registry values, font registration, or first-run step still needed; extraction success alone is not installation success.
4. Treat every unexpected payload according to evidence. A file named like a cabinet may not be a cabinet. A disc image can have readable files while reporting a truncated extent. Do not silently discard a failed payload, assume it is padding, concatenate unrelated files, or fill missing bytes with zeros. Establish which installed assets and media checks consume it; preserve unresolved integrity limits.
5. When the game asks for its local disc, first try a read-only mount of the matching existing image to diagnose the dependency. Record the image identity and discovered volume; do not hardcode a drive letter. Track whether this task created the mount and how to detach that same image after the diagnostic route. Never eject unrelated user media. A mount-dependent success proves only that diagnostic route; it does not satisfy a requested direct-EXE original-repair deliverable.
6. If an observed first-run dialog needs a serial already supplied with the user's local materials, use that value only for the named game. Keep the value out of console logs, screenshots, manifests, and shared skills. Do not substitute a downloaded crack or another person's credentials for diagnosis.

For CAB payloads, inspect the original `CFFILE` name bytes and attributes when non-ASCII paths are present. The UTF-8 name flag (`0x80`) distinguishes UTF-8 names; an unflagged name still needs the release's evidenced source code page. Some extractors decode these ANSI names using the host code page and return success while creating unusable paths. Compare archive names with the extracted paths before launch, including both directory components and filenames. A later missing-file dialog may expose this mismatch even though the file count and content are correct. Repair only the sandbox using a one-to-one map from original name bytes, validate sizes or hashes, reject collisions and missing entries, and preserve the map as deployment evidence. Do not globally rename every non-ASCII path by a guessed encoding roundtrip.

Make a repeatable preparation command or deployment manifest once the accepted layout is known. On rerun, recognize the supported state or create a fresh disposable candidate; never overwrite user saves or layer untracked changes over an unknown runtime.

## Verify and hand off to the next track

Launch the real game executable from its expected working directory. Use `runtime-smoke-route` to reach the first actual dialogue and replay the observed route from a fresh launch. Record required media, initial configuration, normal shutdown, and whether the next launch retains initialization.

When the requested endpoint is an original-language game that starts by double-clicking its EXE, verify that exact action in the declared writable game delivery directory after the sandbox candidate passes. Retain source/pristine copies separately, including `01_Game/` where configured. Do not count a launch script, diagnostic locale wrapper, debugger session or temporary mounted image as the completed repair. Continue the evidenced dependency through `galgame-legacy-startup`, or state that direct startup is still blocked. Verify first dialogue and a fresh relaunch with original-language resources; a localized executable alone does not prove the original variant works.

A failed hidden-desktop launch is not by itself a game defect. Inspect the owned process, modal windows, capture, and input support; compare a coordinated normal-desktop launch when the evidence points to desktop or input-service initialization. Keep the two results distinct.

For an installer crash, missing runtime, locale difference, or game startup failure, route the specific boundary to `galgame-legacy-startup`; use its official-update and bounded reverse workflow. Do not call a title screen, a surviving process, or a completed file copy full startup acceptance.

Update project evidence with original locations, sandbox and delivery entry points, preparation command, source and output hashes, external runtime/media dependencies, actual direct-launch results, screenshots, rollback, and exact unresolved limits. Installation preparation alone does not authorize scenario translation, UI changes, artwork replacement, or redistribution of game data; an already recorded complete-localization request supplies its own separate scope.
