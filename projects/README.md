# Projects

`projects/` 是本机游戏工作区容器，不属于可公开复用的 pipeline 源码。根仓库会忽略这里的所有真实游戏目录；每个游戏可以保留自己的私有 Git 仓库。

## 推荐边界

私有的单游戏仓库可以提交：

- `project.json`、`pipeline_state.json`、`AGENTS.md`、项目专属 skill
- `03_Patch/` 源码
- `04_Workspace/` 中可复现的脚本与少量配置
- `05_RE_Analysis/` 中人工整理的结论和不含大段游戏内容的轻量报告
- `06_Translation/` 中的人工文本和修图，且仅限私有协作或确认具有发布权时

默认不提交：

- `00_Raw/`、`01_Game/`、`02_SandBox/`、`07_Release/`
- `08_Asset/` 的解包资源
- EXE、DLL、归档、音视频、图片、IDA 数据库、构建产物、运行日志与截图
- 几乎完整复现原作文本的导出、翻译文件或 UI catalog，除非已经确认授权

## Git 组织

每个游戏一个 Git 仓库适合本地/私有开发，因为历史和工具链互不干扰；但不要让根 pipeline 仓库直接追踪这些嵌套仓库。若某个经过版权审查的游戏补丁也要公开，单独发布它，或显式作为 submodule 接入。用于演示 pipeline 时应提供自制 fixture，而不是原作数据。
