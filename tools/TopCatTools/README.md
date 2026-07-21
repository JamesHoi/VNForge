# TopCat Tools

`topcat_text_tool.py` 是从 Game14 已验证链路中提取出的仓库级 TCD3 工具，支持脚本文本导出、定长回写和 `DATA2.TCD` 回封。它不包含自动翻译。

从任意目录运行时显式给出项目根：

```powershell
python tools/TopCatTools/topcat_text_tool.py --project-root projects/<GameXX> export
```

默认相对路径遵循 v1 项目布局。任何归档输出和部署都应指向项目工作区或 `02_SandBox/`，不得覆盖原始证据。
