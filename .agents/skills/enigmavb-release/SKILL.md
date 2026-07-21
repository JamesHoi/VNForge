---
name: enigmavb-release
description: Build a galgame release as a single EXE with Enigma Virtual Box. Use when a project already has a verified sandbox runtime and the user wants a distributable release under its configured release directory (`07_Release/` for new projects), including the SetDll-patched EXE, `Patch.dll`, rebuilt text/runtime data, original archive files, required loose DLL/config files, and movie files if present.
---

# EnigmaVB Release

Use this only after the runnable sandbox path is already proven.

## Release rule
- Read `project.json.paths.release`; put the final output there (`07_Release/` for new projects)
- Use the already-verified SetDll-patched EXE as the Enigma input EXE
- Standardize the patch DLL name as `Patch.dll`
- Stage runtime-needed files, not whole duplicate game folders
- Prefer original archive/VFS files for untouched assets; only add loose replacement images or videos when they actually changed
- If the title has movie files, include them in the stage
- If the title has no movie files, record that explicitly in project docs

## What to stage

Typical stage contents:
- `Patch.dll`
- rebuilt text/runtime files such as `nscript.dat`
- original archives such as `arc.nsa`, `arc1.nsa`, `data*.xp3`, or equivalent runtime packs
- required loose support files such as engine DLLs, configs, font files, env data, codecs
- loose replacement images or videos only when they are real translation overrides
- OP/ED/movie files if the game uses loose video assets

Do not stage:
- extracted working folders from the configured asset root, such as `08_Asset/archive_extract/` in new projects
- full duplicate runtime trees just because they already exist
- English-only OCR triage outputs
- temporary OCR screenshots or reports unless the user explicitly wants them shipped

## Workflow

1. Confirm the sandbox runtime works
- The input EXE should already be SetDll-patched
- The sandbox should already contain the final `Patch.dll` and rebuilt script/data files

2. Build a release stage
- Create a small stage folder under the configured release root, such as `07_Release/build/stage/`
- Copy only runtime-needed files into that stage
- Preserve original relative paths for any subfolders
- If extra translated images/videos exist, copy only those changed runtime files into the stage

3. Generate an `.evb` project
- Use `<GALGAME_ROOT>\tools\Binaries\EnigmaVirtualBox\scripts\build_evb_release.py`
- Point `--input-exe` at the SetDll-patched EXE
- Point `--stage-root` at the stage folder
- Point `--output-exe` at the final file under the configured release root
- Keep the generated `.evb` under that release root's `build/` directory for reproducibility

4. Build the single EXE

- Resolve the logical `enigmavb` tool ID before invoking the builder.
- If `enigmavbconsole.exe` is missing, invoke `galgame-tool-resolver` and complete its missing-tool recovery ladder. Hydrate the vendor tool locally and keep its binaries ignored; do not replace the missing console with an unverified download or commit it with the first-party builder.

```powershell
python <GALGAME_ROOT>\tools\Binaries\EnigmaVirtualBox\scripts\build_evb_release.py `
  --input-exe <patched-exe> `
  --stage-root <release-stage-dir> `
  --output-exe <final-release-exe> `
  --project <release-build-dir\project.evb>
```

5. Record the exact release composition
- In the project `QUICKSTART.md` or runbook, state exactly which files are embedded
- If archives remain original and only text/DLL changed, say that explicitly
- Record movie status as present-and-packed or confirmed absent

## Enigma-specific notes
- Enigma Virtual Box should live under `<GALGAME_ROOT>\tools\Binaries\EnigmaVirtualBox\`
- `enigmavbconsole.exe` usage is `enigmavbconsole project.evb`
- Official local help is already extracted under:
  - `<GALGAME_ROOT>\tools\Binaries\EnigmaVirtualBox\help_extract\Overview.htm`
  - `<GALGAME_ROOT>\tools\Binaries\EnigmaVirtualBox\help_extract\Settings\Files.htm`
  - `<GALGAME_ROOT>\tools\Binaries\EnigmaVirtualBox\help_extract\Settings\Packaging.htm`

## File-selection rule
- Most games do not need every extracted image packed back individually
- If the runtime already reads the original archive or VFS container, keep using that archive in the release
- Only ship loose replacement images when they actually override the original runtime asset
- For videos, follow the same rule: keep the original runtime file if unchanged; stage only changed loose files or the original loose video when the game depends on it
