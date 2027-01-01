# 在 Windows x64 上构建和测试

[返回首页](../README.md)　/　[beta1-preview2 预览页](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)　/　[玩家指南](PLAYER.md)

本页针对 `main` 分支。只想玩游戏时，请按[首页的解压说明](../README.md#在-windows-上开始游戏)操作。以下命令在仓库根目录的同一个 PowerShell 窗口执行。请换成实际路径，每一步成功后再继续。

## 1　导入原始资源

准备 Python 3.14（标准库含 `compression.zstd`）、官方 Godot 4.7.2 stable Windows x64 控制台程序和完整解压的[原始 Windows beta1](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1)。请将旧版 `Wingless-beta1.zip.001` 至 `.004` 放在同一目录，用 7-Zip 从 `.001` 开始解压。预览版的五个独立 ZIP 不用于这一步。保留这份原始目录，开发和测试输出写到别处。

`WINGLESS_DATA` 指向含 `Wingless.exe`、`Wingless.pck` 和 `formal_data` 的目录。导入工具要求原始 PCK 的 SHA-256 为 `dd4f882e3f1b14f219bc33f5a3f0c0672ca0e0b188c78f85412ab0772c178609`。如果安装目录已替换为预览版 PCK，请改用保留的原始副本。

```powershell
$env:WINGLESS_DATA = 'D:\Games\beta1\Wingless'
$env:GODOT = 'D:\Tools\Godot_v4.7.2-stable_win64_console.exe'
& $env:GODOT --version
python -B tools/runtime_inputs.py "$env:WINGLESS_DATA" --apply
```

Godot 应显示 `4.7.2.stable.official.ed1daf0bf`。导入工具按[输入清单](../assets/runtime-inputs.json)核对 263 项资源，只补齐缺失文件。已有文件与预期不同会中止，去掉 `--apply` 可只检查。剧情和影音数据库沿用运行目录中的文件，无需另下剧情包或美术包。

## 2　生成并检查 Wingless.pck

工程包含场景改动，打包和复核脚本都需要 Godot 编译场景。命令行的 `--godot` 优先于环境变量 `GODOT`。如需核对多个平台的优化脚本，`tools/test_script_tokens.py` 也会将同一引擎传给对照包的构建步骤。

在非 Windows 主机上，构建工具会将场景复制到临时工程，复用已导入的素材，跳过仅供 Windows 使用的光栅扩展。原工程的编辑器缓存和发布包的扩展清单保持不变。

首次构建和复现当前预览版都要保留 `--modified --optimize-scripts`。下例将输出写入新目录。重复构建时换一个空目录，工具拒绝覆盖已有 PCK。

```powershell
$work = '.\private\preview2'
New-Item -ItemType Directory -Path $work -ErrorAction Stop
.\build.cmd --modified --optimize-scripts --godot "$env:GODOT" --output "$work\Wingless.pck"
```

[构建工具](../tools/build.py)接受相对原始 beta1 的源码改动，调用 Godot 在临时工程中[压缩适用的脚本](../tools/script_tokens.py)，保留需要按源码核验的脚本，然后回读整个 PCK 并打印 SHA-256。省略 `--output` 可只在内存中构建和检查。此处不要加 `--runtime`，它会要求新 PCK 与原始 beta1 完全一致。

以下两项分别用模拟数据测试 ZIP 打包逻辑，以及用刚生成的 PCK 和真实书签检查选章后的立绘、换页与表情切换。

```powershell
python -B tools/test_portable_release.py -v
& $env:GODOT --headless --audio-driver Dummy --script .\tools\ot_chapter_portraits_check.gd -- "$work\Wingless.pck" "$env:WINGLESS_DATA\formal_data"
```

### 背景恢复回归（可选）

完成第 1 节后即可直接测试 `game` 源码。请保留原始 beta1 的完整目录，包括 `formal_data` 及其同级的剧情和音频数据库。

```powershell
$checks = 'test_chapter_bookmarks', 'test_ot_background', 'test_ota_background_restore',
          'test_age_background', 'test_legacy_background',
          'audit_story_background', 'audit_continuous_background'
foreach ($check in $checks) {
    & $env:GODOT --headless --single-threaded-scene --audio-driver Dummy --path game --script "../tools/$check.gd" -- "--formal-data-root=$env:WINGLESS_DATA\formal_data"
    if ($LASTEXITCODE -ne 0) { throw "背景回归失败 $check" }
}
```

前三项核对书签改动范围及本篇和后日谈的选章背景。接下来两项检查直接选章和连播时的全年龄跳段接续，以及旧版黑白转场是否误盖背景。最后两项检查六个来源的选章入口、场景连接和图像解码。部分旧图请求可能已由其他演出接管，不能按未绑定请求数推算黑屏次数。请在实机复查章首、举牌后和换景时的画面与声音。

### 剧情演出回归（可选）

沿用第 1 节导入的工程和完整运行目录。以下检查覆盖选章立绘、读档转场、全年龄跳段、影片触发位置、画面震动、对白和音频。列表中可只保留要运行的脚本。

```powershell
$checks = 'test_story_layers', 'audit_story_layers', 'audit_story_layers_guards',
          'test_visual_resume_otr', 'test_age_native', 'test_age_mirror',
          'test_story_routes_films', 'test_story_motion', 'test_story_motion_options',
          'test_story_voice_nameplate', 'test_story_voice_np_wait', 'audit_story_voice',
          'test_story_audio_routes', 'test_story_audio_fade', 'test_story_audio_20a',
          'test_bath_bgm', 'test_bath_media', 'audit_story_audio'
foreach ($check in $checks) {
    & $env:GODOT --headless --single-threaded-scene --audio-driver Dummy --path game --script "../tools/$check.gd" -- "--formal-data-root=$env:WINGLESS_DATA\formal_data" "--np-r10-media-root=$env:WINGLESS_DATA\np-media"
    if ($LASTEXITCODE -ne 0) { throw "演出回归失败 $check" }
}
```

运行 `test_story_layers` 或 `audit_story_layers` 时，可在参数末尾加 `--scope=OT` 限定来源。上节的 `test_chapter_bookmarks` 也检查立绘入口。两个 `test_bath_*` 脚本分别核对配乐恢复和音频解码。实机复查时请留意转场画面、声音大小和播放时机。

## 3　打包并试运行

[便携包工具](../tools/portable_release.py)从 `--clients` 目录读取新生成的 `Wingless.pck`，从 `--runtime` 目录读取原始程序、DLL、配置、许可和游戏数据。用 `--only` 逐个生成 Windows 程序包及四份共用数据包。

```powershell
foreach ($part in 'windows', 'data1', 'data2', 'data3', 'data4') {
    python -B tools/portable_release.py --runtime "$env:WINGLESS_DATA" --clients "$work" --output "$work\zip" --only $part
    if ($LASTEXITCODE -ne 0) { throw "打包失败 $part" }
}
```

每个 ZIP 写完后会回读核对，已有同名文件时会停止。只修改 PCK 且共用数据未变时，可在新的输出目录单独生成 `--only windows`。分发时保留程序包内的许可文件和完整的 `licenses` 目录。

将 `Wingless-Windows-x64.zip` 和 `Wingless-Data-1.zip` 至 `Wingless-Data-4.zip` **逐个解压到同一个新建的空目录**，合并 `Wingless` 文件夹。以 `D:\Games\Preview2` 为例，核对解压后的共用数据和 PCK。

```powershell
$game = 'D:\Games\Preview2\Wingless'
python -B tools/portable_data.py --verify --runtime "$game"
Get-FileHash -Algorithm SHA256 -Path "$work\Wingless.pck", "$game\Wingless.pck"
```

数据校验应报告 7,436 个文件全部通过，两份 PCK 的摘要应相同。数据校验不检查程序、DLL 或存档。请在 Windows 测试账户中启动解压后的 `Wingless.exe`，检查开场影片、标题菜单、选章、语音、存读档和正常退出。无窗口测试无法确认实际画面、声音或全路线表现。

## 4　编辑与调试（可选）

导入资源后可打开 [game/project.godot](../game/project.godot)。编辑器和游戏共用存档标识，调试前请[备份进度](PLAYER.md#存档与备份)。如需重新检查场景编译并在编辑器中运行，执行以下命令。

```powershell
.\build.cmd --modified --optimize-scripts --compile-check --godot "$env:GODOT"
& $env:GODOT --path .\game -- "--formal-data-root=$env:WINGLESS_DATA\formal_data"
```

新增场景要登记[资源映射](../assets/editable.json)和加载路径。发行用 FFmpeg 插件在编辑器退出时可能导致崩溃，工程将[插件声明](../dependencies/EIRTeam.FFmpeg/)单独存放，打包时恢复。请用打包后的 Windows 程序验证影片。

默认沿用原始 `WinglessRaster.dll`。要复核[原生扩展](../native/raster.c)，请用 Zig 0.14.1 和仓库中的 Godot 头文件。

```powershell
$env:ZIG = 'D:\Tools\zig-0.14.1\zig.exe'
python -B tools/native.py --zig "$env:ZIG" --include .\native\include --output "$work\WinglessRaster-check.dll" --verify
```

`--verify` 会核对编译器、源码和生成物的摘要。修改 C 代码后去掉此参数，并核对 [boot.gd](../game/fast/boot.gd) 中绑定的 DLL 摘要。第 3 节的打包命令仍会读取和校验原始 DLL。

[本地 ZIP 更新工具](UPDATES.md)提供独立演示，尚未接入游戏菜单。上面的五个便携包用于直接解压运行。
