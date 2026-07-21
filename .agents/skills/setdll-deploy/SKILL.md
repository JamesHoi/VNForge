---
name: setdll-deploy
description: Deploy a patch DLL beside a game EXE and modify the EXE import table with SetDll. Use when a patch DLL is already built and the game requires `SetDll` to load it at runtime.
---

# SetDll Deploy

Use the shared deployment wrapper:

```powershell
python <GALGAME_ROOT>\tools\SetDll\scripts\deploy_with_setdll.py <target-exe> <patch-dll> --build-if-missing
```

Resolve `<GALGAME_ROOT>` by walking upward from the current workspace until `tools/` and `global_config.json` are found.

What it does:
1. Locate or build `SetDll.exe`
2. Copy the patch DLL beside the target EXE
3. Run `SetDll.exe /d:<patch-dll> <target-exe>`

Important details:
- `SetDll` rewrites the EXE and leaves a backup with `~`
- treat `target.exe~` as the first quick signal that this EXE copy has already been rewritten
- do not rerun `SetDll` blindly on the same EXE copy; first check backup/import status
- if a sandbox was rebuilt from a fresh clean EXE, that fresh copy may need `SetDll` again
- the default deployed DLL basename should be `Patch.dll`
- if the built source DLL has some other filename, the wrapper should still deploy it beside the EXE as `Patch.dll`
- the patch DLL must export ordinal `#1`
- shared `Patch_Utils/utils.h` already provides a dummy export for this

Use this after the patch build succeeds, not before.
