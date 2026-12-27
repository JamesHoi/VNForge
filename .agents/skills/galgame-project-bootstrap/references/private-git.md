# Private project Git baseline

Run the bootstrapper for a new project. It initializes the nested repository by default and respects an existing repository or ignore file. Use `--no-git` for an isolated fixture. For a selected existing project, check the resolved path and nearest instructions before making changes. Never initialize the public root as a game repository.

On the selected private project run the following checks.

```powershell
git -C <PROJECT_ROOT> rev-parse --show-toplevel
git -C <PROJECT_ROOT> check-ignore --no-index 00_Raw/sample.iso 01_Game/sample.exe 02_SandBox/save.dat 04_Workspace/build/a.obj 07_Release/local.zip 08_Asset/extract_txt/sample.txt
git -C <PROJECT_ROOT> status --short --untracked-files=all
git -C <PROJECT_ROOT> diff --cached --name-status
git -C <GALGAME_ROOT> check-ignore --no-index projects/<GameXX>/project.json
```

Compare the Git top level with the resolved project itself. If it points to a parent, the nested repository has not been initialized. Check each ignore result individually. Missing exclusions belong in the project's ignore rules. Existing tracked content remains tracked despite an ignore rule. Inspect staged changes before any commit. Keep MSVC intermediates, debugger databases, test screenshots, logs, OCR output, raw media, pristine installs, sandbox contents and extracted assets out of normal project commits.

Keep real translations, terminology, character profiles, engine bindings and screenshots private. The public root must ignore each real project even when a nested repository has no local ignore file. Public examples use original synthetic records. A push of the public framework gives no authority to publish a private game repository or third-party tool tree.
