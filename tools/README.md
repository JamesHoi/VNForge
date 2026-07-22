# Tools

这里存放跨游戏复用的解包、回封、补丁、构建和逆向工具。目录本身不是“把所有第三方二进制都提交进仓库”的发行包：准备开源时只提交自有脚本、配置、来源清单和许可证允许再分发的内容。

## Agent 如何找工具

1. `global_config.json` 解析已知、稳定、可直接调用的逻辑工具 ID。
2. `automation/tool_resolver.py` 在项目解析时还会递归盘点 `tools`，匹配引擎名、归档格式、扩展名和工具 ID。因此刚加入但尚未登记的工具也会出现在 `global_inventory` 中。
3. `tools.sources.json` 只记录来源，不等于允许再分发。许可证和发布物仍须逐项核对。
4. 本地缺少所需能力时，agent 应先按来源清单恢复已登记工具，再从官方仓库或厂商站点查找并固定可验证版本；仍无合适工具时，才编写最小可测试的项目适配器或通用工具。

已验证且满足需求的工具不会只因为上游出现新提交就无条件升级。只有缺少必要能力、存在相关明确缺陷或固定版本无法恢复时才更新，更新后必须重新做复制样本上的读写/回封验证，并把接受的版本或提交写回来源清单。

常用命令：

```powershell
python tools/automation/tool_resolver.py --repo-root . --inventory --find tcd3 --json
python tools/automation/validate_global_config.py
```

固定解析顺序为：命令行覆盖 → 项目相对覆盖 → 环境变量 → `global_config.local.json` → 仓库候选 → PATH/vswhere。共享 `global_config.json` 的候选路径只允许位于 `tools/`，不会再引用某个 `GameXX`。

## 自有目录

| 目录 | 用途 |
| --- | --- |
| `automation/` | 配置校验、工具解析、MSVC 构建和逆向环境自检 |
| `PatchTemplate/` | 新 Patch 项目生成器及独立工具解决方案 |
| `Patch_Utils/` | Patch 项目共享的 C++/Detours 代码 |
| `SusieDgf/` | 通过 32 位 Susie 插件批量解码 CROSSNET DGF；详细用法见目录内 README |
| `TopCatTools/` | 跨项目 TopCat/TCD3 文本与归档工具 |
| `ida_export/` | 自有 IDA 导出辅助脚本 |
| `Binaries/EnigmaVirtualBox/scripts/build_evb_release.py` | 自有 EVB 项目生成与单文件发布脚本；同目录厂商程序仍不入库 |
| `Binaries/` | 本机工具包和第三方发布物；默认不入库 |

## 第三方源码来源

| 本地目录 | 上游 |
| --- | --- |
| `BcsExtractor/` | [nel1391/BcsExtractor](https://github.com/nel1391/BcsExtractor) |
| `BGITool/` | [xmoezzz/BGITool](https://github.com/xmoezzz/BGITool) |
| `chinesize/` | [regomne/chinesize](https://github.com/regomne/chinesize) |
| `CMVS-Engine/` | [xmoezzz/CMVS-Engine](https://github.com/xmoezzz/CMVS-Engine) |
| `crass/` | [rinrin-/crass](https://github.com/rinrin-/crass) |
| `ExtractGames/` | [Kerisa/ExtractGames](https://github.com/Kerisa/ExtractGames) |
| `FuckGalEngine/` | [Inori/FuckGalEngine](https://github.com/Inori/FuckGalEngine) |
| `GalArc/` | [detached64/GalArc](https://github.com/detached64/GalArc) |
| `GalgameReverse/` | [YuriSizuku/GalgameReverse](https://github.com/YuriSizuku/GalgameReverse) |
| `galgametools/` | [000ylop/galgametools](https://github.com/000ylop/galgametools) |
| `GARbro-Mod/` | [nanami5270/GARbro-Mod](https://github.com/nanami5270/GARbro-Mod) |
| `KrkrExtract/` | [xmoezzz/KrkrExtract](https://github.com/xmoezzz/KrkrExtract) |
| `KrkrzExtract/` | [xmoezzz/KrkrzExtract](https://github.com/xmoezzz/KrkrzExtract) |
| `MajiroTools/` | [AtomCrafty/MajiroTools](https://github.com/AtomCrafty/MajiroTools) |
| `MalieUnRepaker_Camellia-ver/` | [sechsKatze/MalieUnRepaker_Camellia-ver.](https://github.com/sechsKatze/MalieUnRepaker_Camellia-ver.) |
| `MyVisualNovelTransTools/` | [julixian/MyVisualNovelTransTools](https://github.com/julixian/MyVisualNovelTransTools) |
| `Niflheim/` | [Yggdrasill-Moe/Niflheim](https://github.com/Yggdrasill-Moe/Niflheim) |
| `RxExHIBIT/` | [ZQF-ReVN/RxExHIBIT](https://github.com/ZQF-ReVN/RxExHIBIT) |
| `RxGSD/` | [ZQF-ReVN/RxGSD](https://github.com/ZQF-ReVN/RxGSD) |
| `RxISM/` | [ZQF-ReVN/RxISM](https://github.com/ZQF-ReVN/RxISM) |
| `RxMalie/` | [ZQF-ReVN/RxMalie](https://github.com/ZQF-ReVN/RxMalie) |
| `SExtractor/` | [satan53x/SExtractor](https://github.com/satan53x/SExtractor) |
| `SiglusExtract/` | [xmoezzz/SiglusExtract](https://github.com/xmoezzz/SiglusExtract) |
| `UniversalInjectorFramework/` | [AtomCrafty/UniversalInjectorFramework](https://github.com/AtomCrafty/UniversalInjectorFramework) |
| `VNSubtitle/` | [ZQF-ReVN/VNSubtitle](https://github.com/ZQF-ReVN/VNSubtitle) |
| `VNTranslationTools/` | [arcusmaximus/VNTranslationTools](https://github.com/arcusmaximus/VNTranslationTools) |

## 二进制与历史工具来源

| 本地目录 | 来源 | 说明 |
| --- | --- | --- |
| `DetectItEasy/` | [horsicq/DIE-engine 3.21](https://github.com/horsicq/DIE-engine/releases/tag/3.21) | `diec.exe` 为自动化 PE/壳/保护器检测入口 |
| `XVolkolak/` | [NTInfo XVolkolak 0.22](https://ntinfo.biz/#xvolkolak) | 模拟执行型通用候选脱壳器；输出必须再做结构和运行验证 |
| `SetDll/` | [Microsoft Detours `setdll` sample](https://github.com/microsoft/Detours/tree/main/samples/setdll) | 本地工程已适配当前 MSVC |
| `Binaries/GARbro-v1.5.44.2904/` | [morkt/GARbro](https://github.com/morkt/GARbro) | 官方旧版发布物 |
| `Binaries/EnigmaVirtualBox/` | [Enigma Virtual Box](https://enigmaprotector.com/en/aboutvb.html) | 厂商发布物，不随开源仓库再分发 |
| `Binaries/Locale.Emulator.2.5.0.1/` | [xupefei/Locale-Emulator](https://github.com/xupefei/Locale-Emulator) | 发布物 |
| `Binaries/Asmodean/` | [asmodean's reverse engineering page](http://asmodean.reverse.net/pages/tools_index.html) | 约 170 个历史 ZIP 工具包；扫描器可按文件名发现，例如 `extcd3.zip` |

没有可靠来源或许可证信息的本机工具先不写进表，也不要因为它当前能运行就直接随仓库发布。
