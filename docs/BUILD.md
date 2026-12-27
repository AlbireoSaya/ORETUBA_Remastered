# Windows 开发指南

本页默认构建包含修复和移植代码的工作树。生成当前 PCK 的方法见第 3 节，跨平台客户端见[移植指南](PORTS.md)。第 1 节另列原版 beta1 的复现步骤。

[首页](../README.md)　/　[下载 beta1](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1)　/　[素材定位](../assets/README.md)

## 1　还原基线

Git 仓库提供可编辑工程。解压后的 Windows 游戏提供音视频、运行数据库和编译资源。日常开发只需这一份安装目录。可选的美术和剧情包用于检索与编辑，不参与基线构建。

准备 **Python 3.14**，脚本使用标准库的 `compression.zstd`。从仓库根目录运行 PowerShell。

```powershell
$env:WINGLESS_DATA = 'D:\Games\我们没有翅膀 重制版'
python -B tools/runtime_inputs.py "$env:WINGLESS_DATA" --apply
.\build.cmd --modified
```

导入器依据 [runtime-inputs.json](../assets/runtime-inputs.json) 核对 263 个输入，恢复缺失文件。已有文件和预期内容不一致时会停下，保护你的修改。去掉 `--apply` 可仅检查。引擎启动前要先完成导入，否则会缺少字体、贴图和原生库。

上面的命令在内存中构建当前 PCK 并逐项回检。如需单独检查完整的剧情数据，可运行 `python -B tools/portable_data.py --verify --runtime "$env:WINGLESS_DATA"`。它只读核对 7,436 个数据文件，支持已经替换 PCK 的安装。详见[数据校验与分卷](PORTABLE_DATA.md)。

### 仅复现原始发行包时

在**未修改的 beta1 源码**中还原同一批输入后执行 `.\build.cmd --runtime "$env:WINGLESS_DATA"`。该命令要求生成的 PCK 与原版摘要相同，同时核对安装清单，连说明文件的差异也会造成校验失败。只需检查原版 PCK 时运行 `.\build.cmd` 即可。

| 原版核对对象 | 预期 |
| --- | --- |
| 发行 ZIP，四段依序拼接 | `3afbce971c6e4253aa6b1fb577ee72d00363df64919838da866f0cda16dfc375` |
| Wingless.pck | `dd4f882e3f1b14f219bc33f5a3f0c0672ca0e0b188c78f85412ab0772c178609` |
| 完整安装目录 | 7,473 个文件，共 7,296,553,734 字节 |

## 2　编辑与调试

用 **Godot 4.7.2 stable** 的 Windows x64 控制台程序。首次运行时让引擎导入纹理、场景和字体，接着加载标题菜单。编辑器与发行版使用相同的存档标识，需要测试独立进度时请使用单独的测试账户或隔离用户数据目录。

```powershell
$env:GODOT = 'D:\Tools\Godot_v4.7.2-stable_win64_console.exe'
.\build.cmd --modified --compile-check --godot "$env:GODOT"
& $env:GODOT --path .\game -- "--formal-data-root=$env:WINGLESS_DATA\formal_data"
```

保留 `formal_data` 与同级的 WDB、动效包、`np-media` 和 `prelude-source`。四处旧 JPG 路径由同名的 `.remap` 文件指向无损 PNG，移动相关图片时一起维护映射。

**影片调试**　发行版使用随附的 FFmpeg 插件。编辑器直接加载该发行插件可能在退出时崩溃，默认工程将插件声明放在 [dependencies](../dependencies/EIRTeam.FFmpeg/) 下。请用 Windows 发行运行时验证影片。重新打包时会恢复原始插件配置。

## 3　导出修改

```powershell
.\build.cmd --modified --optimize-scripts --godot "$env:GODOT" --output .\Wingless-dev.pck
```

`--optimize-scripts` 使用官方 Godot 4.7.2 stable 的 Zstandard 压缩脚本令牌格式。构建工具只在临时工程里转换适用脚本，保留运行时校验需要的源码和依赖。校验器拒绝错误映射和不完整的脚本对。去掉这个参数可以生成全源码脚本版，便于对照调试。默认的原版复现路径不启用转换。耗时与内存对照见[性能实测](PERFORMANCE.md)。

选择尚不存在的输出路径。未修改的场景和导入数据复用最终版编译结果，保留 UID 与二进制布局。修改过的场景、资源和项目设置由 Godot 重新编译。新增场景时要同时登记 [资源映射](../assets/editable.json) 和加载路径。发布测试需要使用匹配的 `override.cfg`，保留原来的玩家安装目录和存档。

在仓库根目录执行选章立绘回归测试。该脚本直接加载刚生成的 PCK，读取 beta1 书签，在无窗口模式下检查舞台接管、首次换页和换表情。

```powershell
& $env:GODOT --headless --audio-driver Dummy --script .\tools\ot_chapter_portraits_check.gd -- .\Wingless-dev.pck "$env:WINGLESS_DATA\formal_data"
```

## 4　原生扩展（可选）

默认使用从游戏恢复的 DLL。若要修改 [raster.c](../native/raster.c)，使用 **Zig 0.14.1** 和仓库中的 [Godot 头文件](../native/include/gdextension_interface.h)。

```powershell
$env:ZIG = 'D:\Tools\zig-0.14.1\zig.exe'
python -B tools/native.py --zig "$env:ZIG" --include .\native\include --output .\WinglessRaster-check.dll --verify
```

`--verify` 会核对编译器、源码和生成物的摘要。修改 C 代码后去掉该参数，并检查 [boot.gd](../game/fast/boot.gd) 绑定的 DLL 摘要。

## 已验证范围

基线工程通过 37 项可编辑资源检查，重建的 845 个 PCK 成员与最终版一致。Windows 无窗口测试已加载标题菜单和原生扩展，退出时引擎报告 9 个未释放实例。上述检查未覆盖全路线、各段影片和实际音响输出。外部 WDB 复用发行数据，构建过程不会从六套原始归档重新压制这些数据库。
