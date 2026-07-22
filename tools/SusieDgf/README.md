# SusieDgf

`SusieDgf` 是仓库自有的 Win32 命令行宿主，用于通过 Susie 图片插件将 CROSSNET DGF 文件批量解码为 PNG。工具本身不包含 DGF 解码算法。

它加载外部 32 位插件 `ifdgf.spi`，把 DGF 文件内容从内存传给插件的 `GetPicture` 接口，再通过 Windows Imaging Component 写出 PNG。宿主使用 Unicode 路径，并避免让旧插件直接打开日文路径。

## 工具登记

- 逻辑工具 ID：`susie-dgf`
- 工程：`tools/SusieDgf/SusieDgf.vcxproj`
- 默认产物：`tools/SusieDgf/Release/SusieDgf.exe`
- 架构：Win32/x86
- 插件：`tools/galgametools/SUSIE_PLUG-IN_SPI/ifdgf.spi`

`ifdgf.spi` 是独立第三方插件，其来源和再分发边界按 `galgametools/` 的来源记录处理，不属于 `SusieDgf` 自有代码。

## 构建

在仓库根目录执行：

```powershell
python tools/automation/build_vcxproj.py tools/SusieDgf/SusieDgf.vcxproj --configuration Release --platform Win32
```

必须构建为 `Win32`，因为当前使用的 `ifdgf.spi` 是 32 位插件。

## 使用

单文件转换：

```powershell
tools/SusieDgf/Release/SusieDgf.exe `
  tools/galgametools/SUSIE_PLUG-IN_SPI/ifdgf.spi `
  input/example.dgf `
  output/example.png
```

目录批量转换：

```powershell
tools/SusieDgf/Release/SusieDgf.exe `
  tools/galgametools/SUSIE_PLUG-IN_SPI/ifdgf.spi `
  input/images `
  output/images
```

批量模式递归处理扩展名为 `.dgf` 的文件，保留相对目录，并输出为 `<原文件名>.png`。例如，`system/title.dgf` 对应 `system/title.dgf.png`。

## 退出码

- `0`：全部转换成功。
- `1`：目录批量转换中至少一个文件失败；其他可转换文件仍会继续处理。
- `2`：参数、插件加载、导出解析或初始化失败，输入目录遍历失败，或单文件转换失败。

## 限制

- 只支持插件返回的 24 位或 32 位未压缩 DIB。
- 只提供 DGF 到 PNG 的解码和人工图片交付，不提供 PNG 到 DGF 编码。
- PNG 是否能以松散覆盖、改扩展名或其他方式被游戏加载，仍须在具体项目沙盒中验证。
