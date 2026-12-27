# VNForge

> Agent-Assisted Visual Novel Localization Toolkit

VNForge 是一个 Galgame 汉化工程工具箱，包含引擎识别、资源提取与回写、界面和图片处理、逆向分析、补丁构建以及运行验证所需的脚本和工作流。

使用时，把下载的游戏文件放进项目的 `00_Raw/`，把安装后或解压后的完整游戏目录放进 `01_Game/`，然后交给 coding agent 继续处理。项目配置、分析记录和当前进度都会保存在对应的游戏项目中。

## 主要功能

| 功能 | 说明 |
| --- | --- |
| 项目管理 | 为每个游戏保存配置、进度、命令、分析报告和构建结果 |
| 引擎识别 | 根据程序、归档格式、资源签名和字符串判断游戏引擎与版本 |
| 工具发现 | 从统一配置、本地工具库、环境变量和 PATH 中查找可用工具 |
| 剧本文本 | 全局七位编号，纯净双星稿，分离控制代码，按原始位置回填并核对文件哈希 |
| 翻译校对 | 对照分支和回想，保留异译，复用相同段落，维护翻译记忆、术语和人物口吻 |
| 界面文本 | 处理窗口标题、菜单、对话框、程序内字符串和运行时控件文本 |
| 图片资源 | 盘点图片文字，导出可编辑 PNG，并重建编辑后的图片资源 |
| 格式分析 | 分析未知压缩、加密、索引和脚本结构，补充对应的读写实现 |
| 补丁工程 | 构建 DLL Hook、代理 DLL、资源补丁、文件重定向、编码和字体修复 |
| 回封测试 | 回封归档或部署松散文件，并在测试目录中检查实际运行效果 |
| 发布构建 | 整理补丁发布目录，或按需制作单文件版本 |

## 人工翻译

首次导出时，`0000061` 代表本版约定范围内第 61 条可见文本。全项目连续编号。编号、原文和译文以外的信息留在工程侧。下面是一对译好的示例。

```text
★★0000061★★ 「また明日。」
☆☆0000061☆☆ 「明天见。」
```

译者只改 `☆☆` 后的文字，可以改 TXT 文件名、拆并文件、移动整对。请保留编号、原文、上下两行的配对和 UTF-8 编码。回收时检查漏号、重号、原文改动和控制符位置。解析器修正后保留已确认的旧编号，新增内容用新号，匹配不清的单列复核。

- [纯净导出与无损回填](.agents/skills/galgame-text-roundtrip/references/clean-handoff.md)说明如何分开保存初始稿、人工稿和映射。
- [分支、翻译记忆和校对](.agents/skills/galgame-translation-memory/references/commands.md)说明如何筛出分支差别、复用对照明确的译文，并按每处原有控制代码展开。
- [中文翻译与校译](.agents/skills/translate-zh/SKILL.md)说明如何核对语境、人物口吻和参照资料。

## 静音与画面检查

测试前只对本次启动的游戏进程准备静音，检查音频会话，退出后核实恢复。优先在隐藏桌面验证，不切换用户桌面。检查客户区尺寸、黑白屏、画面残缺以及操作后预期的变化。能读到引擎图层时可以辅助定位，最终显示仍须单独验证。详见[后台截图](.agents/skills/runtime-smoke-route/references/background-capture.md)和[显示回归](.agents/skills/galgame-render-regression/SKILL.md)。

## 适配方式

不同游戏使用的引擎、归档和文本格式差异很大，项目会按以下顺序补齐所需能力：

1. 优先复用已有的提取器、写入器和补丁模板。
2. 工具只能读取时，继续寻找打包器、松散文件覆盖或运行时替换方式。
3. 格式未知时，从文件结构、程序字符串和调用关系恢复解析方法。
4. 文本只在运行时出现时，追踪解密、文本处理和最终显示路径。
5. 没有通用工具时，编写对应的解析器、导入器、Hook 或补丁工程。
6. 把确认过的命令、格式结论和测试结果保存在项目中，方便后续继续处理。

## 目录结构

```text
VNForge/
├─ AGENTS.md                 coding agent 工作入口
├─ .agents/                  可复用工作流
├─ docs/                     流程与项目结构说明
├─ schemas/                  项目配置的 JSON Schema
├─ tools/                    自动化脚本、补丁基础设施和本地工具
├─ projects/                 各个游戏的工作区
├─ requirements.txt          Python 环境依赖
├─ global_config.json        可移植的工具注册表
└─ global_config.local.json  当前机器的工具路径
```

单个游戏项目使用统一布局：

```text
projects/GameXX_标题/
├─ 00_Raw/          下载的游戏文件、安装包或原始压缩包
├─ 01_Game/         安装或解压后的完整游戏目录
├─ 02_SandBox/      补丁部署和运行测试目录
├─ 03_Patch/        补丁源码与工程
├─ 04_Workspace/    项目脚本、构建文件和日志
├─ 05_RE_Analysis/  格式与程序分析结果
├─ 06_Translation/  翻译和编辑后的图片
├─ 07_Release/      发布文件
├─ 08_Asset/        提取文本、图片和交接材料
├─ project.json
└─ pipeline_state.json
```

## 工具环境

项目主要在 Windows 下使用，推荐 Python 3.11 或更新版本、PowerShell 和 Git。项目初始化包含[私有 Git 检查](.agents/skills/galgame-project-bootstrap/references/private-git.md)。逆向流程附有 [Crass 插件参考](.agents/skills/galgame-reverse-orchestrator/references/crass-plugins.md)。原生补丁按 [MSVC 补丁工作流](.agents/skills/msvc-patch-workflow/SKILL.md)构建和验证。以下外部软件根据项目需要自行安装：

- **IDA Pro**：分析未知引擎、程序逻辑和资源处理流程。
- **Visual Studio 2022 / Build Tools**：编译 C/C++ 补丁、Hook 和辅助工具。
- **Enigma Virtual Box**：可选，用于制作单文件发布版本。

IDA、MSBuild 等本机路径写在 `global_config.local.json` 中。其他解包、图片和调试工具统一放在 `tools/` 下或由工具注册表发现。
