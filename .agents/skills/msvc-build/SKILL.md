---
name: msvc-build
description: Build Visual C++ `.vcxproj` patch or tool projects with MSBuild from the command line. Use when Codex needs to compile `03_Patch/*.vcxproj`, `tools/SetDll/SetDll.vcxproj`, or any repo Visual Studio C++ project without relying on manual IDE steps.
---

# MSVC Build

Use the shared CLI helper first:

```powershell
python <GALGAME_ROOT>\tools\automation\build_vcxproj.py <path-to.vcxproj> --configuration Debug --platform Win32
```

Resolve `<GALGAME_ROOT>` by walking upward from the current workspace until `tools/` and `global_config.json` are found.

Default build target:
- `Build`

Typical uses:
- build a game patch DLL from `03_Patch/*.vcxproj`
- build `SetDll.vcxproj` if no `SetDll.exe` is available

Rules:
- Prefer `Win32` for older galgames unless the target is confirmed x64
- Require `/utf-8` for patch projects containing non-ASCII source or generated text configuration
- Capture a log file when debugging build failures
- Treat `.vcxproj` as the source of truth; do not invent a `.sln` dependency unless the project already requires one

Useful example:

```powershell
python <GALGAME_ROOT>\tools\automation\build_vcxproj.py <PROJECT_ROOT>\03_Patch\<PatchProject>.vcxproj --configuration Debug --platform Win32 --log-file <PROJECT_ROOT>\04_Workspace\logs\build-hook.log
```
