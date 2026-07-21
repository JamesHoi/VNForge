# Patch Template

这里是新游戏 Patch 项目的统一入口。共享 C++ 代码仍放在相邻的 `Patch_Utils/`，本目录只负责生成项目和维护工具解决方案，不再把任何 `GameXX` 写进 Global Tools。

生成一个补丁项目：

```powershell
python tools/PatchTemplate/scripts/new_patch_project.py projects/<GameXX> --target-exe game.exe --display-name "游戏名"
```

生成器会创建 `03_Patch/*.vcxproj`、`dllmain.cpp` 和 `game.h`，所有 MSVC 配置均启用 `/utf-8`，输出 DLL 名固定为 `Patch.dll`。项目是否需要 Hook 仍由引擎分析决定；新建目录本身不会自动注入 DLL。

生成或审查每个 Patch 时还要单独判断 Locale 兼容性：如果原游戏只有在日文系统区域或转区工具下才能启动，补丁必须在非日文 Windows 上验证直接启动，并按实际依赖选择局部 API Hook、UIF 风格的补丁内自重启，或明确保留外部启动器。不要默认修改用户的系统区域，也不要仅凭文本显示正常就判定 Locale 兼容完成。

`PatchTools.sln` 只包含 `SetDll` 和 `Patch_Utils`，用于维护共享工具。每个游戏的 Patch 应直接构建自己的 `.vcxproj`，不再加入一个跨游戏总解决方案。
