---
name: pe-unpack-preflight
description: Detect PE packers/protectors and prepare a validated analysis executable before IDA, IDA-NO-MCP, IDAPython, Frida, or debugger work. Use for native Windows EXE/DLL reverse engineering when packing is reported by Detect It Easy or Exeinfo PE, when sections/entry-point/entropy look packed, when static imports or xrefs are implausibly sparse, or before concluding that static analysis is trustworthy. Uses XVolkolak on copied samples for supported simple packers and rejects unpacked candidates that do not pass structural and sandbox runtime checks.
---

# PE Unpack Preflight

Treat packing as an analysis-input gate, not as permission to rewrite a pristine executable. A detector result is evidence; an unpacker exit code is not proof that its output is usable.

## Run the preflight

Create one empty case-local work directory outside `00_Raw/` and pristine `01_Game/`, then run:

```powershell
python <GALGAME_ROOT>/.agents/skills/pe-unpack-preflight/scripts/run_preflight.py `
  <INPUT_EXE_OR_DLL> `
  --repo-root <GALGAME_ROOT> `
  --project-root <PROJECT_ROOT> `
  --work-dir <PROJECT_ROOT>/05_RE_Analysis/cases/<case>/pe-preflight
```

The script copies the input, hashes it, checks its PE structure, scans it with the logical `detect-it-easy` and `xvolkolak` tools, saves logs, and writes `preflight.json`. It never executes the input program.

Use the manifest decision:

| Result | Action |
| --- | --- |
| no explicit packer/protector and no conflicting evidence | Use the original executable as the analysis baseline; do not unpack it speculatively. |
| UPX, ASPack, NsPack, MPRESS, MEW, Upack, FSG, or another simple packer supported by the local XVolkolak build | Re-run with `--unpack`; `auto` generates an XVolkolak candidate from the copied input. |
| generic heuristic only, unknown packer, commercial protector, virtualization, or anti-tamper | Do not claim success. Corroborate manually and route OEP/import recovery or runtime dumping through `galgame-reverse-orchestrator`. |

`--engine xvolkolak` explicitly selects the same bounded candidate path. Do not add a packer-specific tool merely to complete preflight; acquire one only when the user includes it in scope or XVolkolak fails and the reverse case establishes that it is necessary.

## Accept or reject an unpacked candidate

Never switch IDA or the debugger to a generated file merely because it exists or no longer has a packer signature. Require all of the following:

1. The output is a structurally valid PE with a plausible architecture, section table, entry RVA, image size, and imports/resources needed by the title.
2. A second detector pass no longer reports the target packer, or any remaining result is explained.
3. The candidate reaches the same bounded sandbox smoke route and externally visible behavior as the packed copy. Run this only in `02_SandBox/` or another explicit disposable copy.
4. The case records input/output SHA-256 values, tool/version, logs, validation result, and the selected analysis binary.

Byte identity with a historical pre-packed executable is not required. A crash, missing imports/resources, changed startup behavior, or failed smoke route rejects the candidate even when DIE can parse it.

## Feed reverse engineering

- Open the accepted unpacked executable in IDA/IDA-NO-MCP and base static exports, symbols, signatures, and IDB notes on its hash.
- Debug or instrument the unpacked executable only when it passes the real sandbox route. Otherwise run the packed original in the sandbox, trace to the post-unpack OEP, and dump/rebuild from runtime evidence.
- Never transfer raw addresses between packed and unpacked images. Record each binary hash and use module-relative RVAs tied to that hash.
- Keep the packed original as immutable evidence and as the runtime oracle.

## Tool roles and constraints

- `detect-it-easy` (`diec.exe`) is the primary reproducible terminal detector for packers, protectors, compilers, linkers, PE format, and heuristics. Exeinfo PE is optional human corroboration, not the automation dependency.
- `xvolkolak` scan syntax is `xvlkc.exe -S <file>`; automatic unpack syntax is `xvlkc.exe <file>`. It writes a sibling such as `name.unp.exe` and does not overwrite the input. Invoke it from its own directory so its runtime files are found.
- XVolkolak 0.22 is an old alpha emulator aimed at simple packers. Its public build is not a reliable general solution for VMProtect, ASProtect, virtualization, custom self-modifying loaders, or modern anti-tamper.
- XVolkolak is a candidate generator, not proof of a usable unpacked executable. Do not silently add another packer-specific tool as a dependency.

Keep `preflight.json`, `detect-it-easy*.txt`, `xvolkolak*.txt`, and `unpack.txt` with the reverse case evidence.
