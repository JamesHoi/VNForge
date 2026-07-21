---
name: nscripter-workflow
description: Handle NScripter / nscript-engine games. Use when a project contains `nscript.dat`, `.nsa`, `.sar`, `NScripter`, or ONScripter-style script/assets and you need to identify the engine, extract translator-facing star text, rebuild `nscript.dat`, extract UI/movie assets, and decide whether loose deployment, archive repack, patch DLL, or `SetDll` is actually required.
---

# NScripter Workflow

## Overview

Use this for the phase-one workflow of an `NScripter` title: identify the engine, extract script and assets, prove one text roundtrip, and document the minimal runnable deployment rule.

Keep the workflow path-portable. In reusable instructions, use `<GALGAME_ROOT>`, `<PROJECT_ROOT>`, `<REVERSE_ROOT>`, and `<IDA_ROOT>` instead of machine-specific absolute paths.

## 1. Confirm the engine first

- Strong `NScripter` signals:
  - runtime file `nscript.dat`
  - archives such as `.nsa` or `.sar`
  - extracted script commands like `rmenu`, `insertmenu`, `select`, `bg`, `dwave`
  - tool support entries under `crass` / `GARbro` for `NScripter`
- Record the actual runtime root under `01_Game/` and identify:
  - target EXE
  - script file location
  - archive files
  - whether the game already reads loose files beside the EXE
- Do not start with hooks or OCR. First prove that script text can be extracted and rebuilt.

## 2. Choose the cheapest working toolchain

Selection order:
1. Existing engine-specific tool under `<GALGAME_ROOT>/tools/`
2. Existing generic extractor such as `GARbro`
3. Existing project-local script under `<PROJECT_ROOT>/04_Workspace/`
4. Reverse only when the previous three do not produce a working extract/rebuild path

Practical defaults:
- Prefer `crass` / `crage.exe` first for `nscript.dat` and `.nsa/.sar` when the title or variant matches support.
- Use `GARbro` mainly for asset extraction when it already opens the archive cleanly.
- Reuse an existing project-local rebuild script if one already solves the title-specific encryption variant.
- If `crass` can unpack but no rebuild path exists, it is acceptable to study the existing tool behavior and reproduce it in a project-local script.

## 3. Establish the text source of truth

- Extract `nscript.dat` to plain script first.
- Export translator-facing text to the configured asset handoff path as UTF-8 star-marked text, typically `08_Asset/extract_txt/nscript.txt` in a new project.
- Keep the translator exchange format stable: `★★offset★★ original` plus `☆☆offset☆☆ translation`.
- Decode original Japanese from the original game encoding, usually `CP932`, before writing UTF-8. Do not copy mojibake that only appears under a Chinese locale.
- If classic menu text lives in script commands such as `rmenu` or `insertmenu`, also export that into a separate `ui.txt` track for translators.

Typical extraction command pattern with `crage.exe`:

```powershell
Push-Location <GALGAME_ROOT>\tools\galgametools\crass-0.4.14.0-final
.\crage.exe -p <PROJECT_ROOT>\01_Game\<game>\nscript.dat -u nscripter -O game=<variant> -o <PROJECT_ROOT>\04_Workspace\crass_out
Pop-Location
```

Typical archive extraction pattern:

```powershell
Push-Location <GALGAME_ROOT>\tools\galgametools\crass-0.4.14.0-final
.\crage.exe -p <PROJECT_ROOT>\01_Game\<game>\arc.nsa -u nscripter -O game=<variant> -o <PROJECT_ROOT>\08_Asset\archive_extract
Pop-Location
```

`game=<variant>` is game-specific. Resolve it from existing support lists, existing project notes, or prior reverse results before assuming a default.

## 4. Rebuild and deploy pragmatically

- Rebuild the returned star text back into plain script, then encode/encrypt it back into runtime `nscript.dat`.
- If the title already loads loose `nscript.dat`, stop there and copy the rebuilt file into `02_SandBox/`. Do not pretend a full archive repack exists when it is unnecessary.
- Treat one successful roundtrip as the first milestone:
  - export
  - edit one safe line
  - rebuild
  - deploy to sandbox
  - run and verify the changed line appears
- Keep the source-of-truth text file human-editable; the binary `nscript.dat` is a build artifact.

`SetDll` and patch DLLs are not default NScripter steps. Use them only when the title has a real runtime blocker such as:
- CP936 / font / locale display issues
- hook-backed window title replacement
- native menu or messagebox translation that is outside the script
- other EXE-side text that cannot be solved by script rebuild alone

When a patch is needed:
- standardize the deployed DLL name as `Patch.dll`
- treat `SetDll` as a one-time rewrite per EXE copy
- apply it to the sandbox EXE, not blindly to every copy of the game

## 5. Handle archives, assets, and movies explicitly

- Extract `.nsa/.sar` assets early if they contain CG, UI, system assets, audio, or movies needed later.
- Record what actually exists:
  - extracted archives
  - extracted image roots
  - extracted movie files
  - confirmed absence of movies if none are present
- Do not assume every game has OP or ED videos.
- If later release packaging is requested, usually keep original runtime archives and only add changed loose files unless the game truly requires archive repack.

## 6. Treat non-image UI text as a separate track

For `NScripter`, traditional UI text can come from multiple places:
- script-backed menu text such as `rmenu` / `insertmenu`
- window title strings
- native menu items
- confirmation dialogs and `MessageBox` captions/text
- save/load/version/exit prompts exposed by the EXE

Rules:
- export these strings to a separate UTF-8 file under the configured asset handoff path, such as `08_Asset/extract_txt/ui.txt` in a new project
- exclude image-based buttons and bitmap text from this track
- if source bytes are Japanese but runtime display is mojibake on a Chinese system, still decode and export the Japanese source text
- if a UI string is EXE-side, solve it with the patch/hook path rather than pretending it belongs in `nscript.txt`

## 7. Reverse only when blocked

- Reverse is justified when:
  - the `nscript.dat` encryption variant is unknown
  - available tools unpack but cannot rebuild
  - the real text path is EXE-side rather than script-side
  - title/menu/messagebox text must be intercepted at runtime
- Prefer `galgame-reverse-orchestrator`, project-local scripts, and IDA-NO-MCP exports.
- Do not front-load full binary analysis if text roundtrip already works.

## 8. What to leave behind in the project

After proving the workflow, update the project docs so the next agent does not have to rediscover it.

Minimum per-project notes:
- confirmed engine and evidence
- tool used for script extract and rebuild
- tool used for archive extraction
- translator-facing source-of-truth paths
- exact build command that turns star text into runtime `nscript.dat`
- exact runtime target file in `02_SandBox/`
- whether archive repack exists, is unnecessary, or is still unsolved
- UI text method and `ui.txt` status
- movie/OP/ED status: extracted or confirmed absent
- whether `Patch.dll` / `SetDll` is required
- one simple human-readable repack note in `QUICKSTART.md`

Repository hygiene rules still apply:
- initialize git at the project root if missing
- add a project-local `.gitignore`
- prefer one sandbox runtime copy instead of duplicating full game folders
