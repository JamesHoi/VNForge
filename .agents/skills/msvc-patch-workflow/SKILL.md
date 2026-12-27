---
name: msvc-patch-workflow
description: Build and verify Visual C++ game localization patches and Windows helper projects with MSBuild. Use for DLL or EXE patch projects, architecture selection, UTF-8 compiler flags, build isolation and reproducible smoke checks.
---

# MSVC patch workflow

1. Resolve the repository root from `tools/` and `global_config.json`. Use the shared tool resolver for Visual Studio. The existing tool capability ID is independent of the skill name.
2. Read the selected `.vcxproj` and its supported configurations. Match an in-process DLL to the target EXE architecture. A separate helper may use a different supported architecture. Keep `/utf-8` for sources containing non-ASCII literals. Build a copied project inside the private build workspace when the source directory is read-only.
3. Prefer the shared CLI. Pass the actual configuration and platform, preserve the compiler log and verify the exit code.

```powershell
python <GALGAME_ROOT>/tools/automation/build_vcxproj.py <PROJECT_ROOT>/03_Patch/Patch.vcxproj --configuration Release --platform Win32 --log-file <PROJECT_ROOT>/04_Workspace/logs/build.log
```

4. Reopen the output, check architecture, file size, hash, dependencies and build timestamp. Never use a previously built binary after an unsuccessful compile or link. Keep intermediates, debug databases and binaries out of public commits.
5. For a game patch, retain pristine files and stage only owned changes in a sandbox copy. Use `setdll-deploy` or `galgame-resource-overlay` as applicable. Run the relevant route with `runtime-smoke-route` under its per-process mute guard. Verify the actual rendered change and the restore path. For a standalone helper, exercise the expected success case and a bounded failure case.
6. Keep delivery evidence in the private project. Build success, runtime verification, deployment and release are separate results.
