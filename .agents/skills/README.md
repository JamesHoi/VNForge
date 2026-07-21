# Repository skills

本目录中的 skill 随仓库分发。支持仓库级 `.agents/skills` 的 Codex 会读取每个 `SKILL.md` 的 `name` 和 `description`，在任务匹配时再加载正文；不需要依赖 `$CODEX_HOME/skills` 中的个人安装。

## Galgame pipeline skills

`galgame-*`、各引擎 workflow、构建、部署与 smoke-route skills 是本仓库维护的第一方工作流。它们负责把引擎识别、工具选择、文本/界面/图片往返、逆向、补丁构建和沙箱验证连接为可复现流程。

## Vendored reverse-engineering skills

以下 8 个 skill 来自 [P4nda0s/reverse-skills](https://github.com/P4nda0s/reverse-skills)，本次获取时上游 `main` 为 `a2baa31c58a3567977188414da68c8c842057152`。上游 README 声明 MIT；上游当时未提供独立 `LICENSE` 文件，因此公开再分发前应再次核对许可证状态。`rev-dex-dumper` 还包含一个上游打包的 `panda-dex-dumper` 二进制，发布时需单独核对该二进制的来源和许可证。

| Skill | 用途 |
| --- | --- |
| `rev-symbol` | 根据反编译代码、字符串、常量和交叉引用恢复函数含义与建议符号名 |
| `rev-struct` | 汇总跨函数的内存偏移访问，推断结构体字段、大小和类型 |
| `rev-idapython` | 为 IDA GUI、IDALib、Hex-Rays、调试器和批处理分析生成 IDAPython 脚本 |
| `rev-frida` | 使用现代 Frida API 编写运行时 Hook、参数/返回值跟踪、内存读取和模块加载监控 |
| `rev-unicorn-debug` | 隔离模拟小型解密、解压或解析函数，并补齐外部调用和内存环境 |
| `rev-dex-dumper` | 从已授权 Android 应用的运行内存中导出解密后的 DEX |
| `rev-u3d-dump` | 从 Unity IL2CPP 构建恢复方法地址与类型信息，并生成 IDA/Ghidra 导入资料 |
| `rev-ios-dump` | 从已授权且已越狱的 iOS 设备导出解密后的应用二进制/IPA |

## dnSpy skill

`reverse-engineering-dotnet-malware-with-dnspy` 来自 [mukul975/Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills/tree/main/skills/reverse-engineering-dotnet-malware-with-dnspy)，本次获取时上游 `main` 为 `673da1f3b0b7be34ffc9624ef3858fe45f1c3bed`，许可证为 Apache-2.0，许可证正文保留在该 skill 目录中。

它用于已授权的 .NET 程序、工具、启动器或恶意样本分析：识别 CLR/混淆器、用 dnSpy/dnSpyEx 反编译 C# 或 VB.NET、跟踪资源与配置、调试运行时字符串解密。原生 PE 仍应交给 IDA、Frida 或 Unicorn 路线。

## Local normalization

- 将上游 `rev-ios-dump/skill.md` 规范为 Codex 可发现的 `SKILL.md`。
- 将 `rev-idapython` 示例中的作者本机目录改为 `<INPUT_DIR>` / `<OUTPUT_DIR>` 占位符。
- 将 dnSpy skill 的 YAML 头缩减为 Codex 使用的 `name` / `description`，保留正文和 Apache-2.0 许可证，并把触发描述扩展到已授权的普通 .NET 程序分析。
- `galgame-reverse-orchestrator` 已改为引用仓库内 vendored skills，不再假设用户目录预装依赖。

## Maintenance

- 更新第三方 skill 时记录上游 URL、提交号和许可证状态。
- 保留 `SKILL.md` 的仓库可移植性，不写机器专属绝对路径。
- 新增或修改后运行 `skill-creator/scripts/quick_validate.py`。
- 不把第三方来源说明藏在聊天记录中；以本 README 和上游许可证为准。
