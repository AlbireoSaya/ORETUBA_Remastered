# Android 离线直装版

[首页](../README.md)　/　[玩家指南](PLAYER.md)　/　[其他平台](PORTS.md)　/　[更新计划](UPDATES.md)

**玩家只需一个完整的签名 APK。** 游戏从已安装的 APK 直接读取剧情、图片、声音和影片。首次启动和后续游玩都可断网，无需另装素材、解压、导入分卷或授予全盘访问权限。

完整单文件下载入口见[本次发布页](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)。首次启动方便联网时，也可使用[轻量版](ANDROID_DOWNLOAD.md)，经确认后自动下载和安装数据。两种版本只需选一种。

**新配置默认使用 R18 模式。** 需要全年龄模式时，请在开始游戏或读档前，进入「系统设置 → 存档与进度 → 内容分级」，选择「全年龄」。该选项会保留到下次启动。

## 安装与升级

1. 确认设备运行 Android 7.0（API 24）或更新版本，支持 OpenGL ES 3 和 64 位 `arm64-v8a` 或 `x86_64`。两个架构在同一个 APK 内。
2. 传输前建议在设备内部存储留出 **13 GB**。若 APK 已在设备上，建议仍有 **9 GB** 可用。实际临时空间由系统安装器决定。
3. 从可信来源取得完整 APK，核对发布方提供的 SHA-256，在文件管理器中点开安装。Android 8 及以上若有提示，仅临时允许当前可信来源安装应用。Android 7.x 若需开启「未知来源」，返回后如果只看到文件列表，再点一次同一个 APK。确认应用名为「我们没有翅膀 重制版」后点「安装」。安装后请立即关闭临时开启的权限。
4. 可用飞行模式启动，确认能直接进入标题，开始游戏并保存。退出后重新打开，检查能否读档。安装成功后可移走传入的 APK 文件。

当前预览版使用测试自签名，包名为 `org.wingless.remastered.offline.preview`，`versionCode=3`，`versionName=1.0.0-beta1.preview2`。存档和设置保存在应用私有目录。版本码 3 与上次发出的版本码 2 使用同一把测试签名密钥，可直接覆盖安装。新版调整了影片解码队列的补帧时机，并修复了旧版 Android 从桌面图标返回时可能重新启动游戏的问题。所有游戏数据文件沿用上一版的字节内容。

本次完整预览版 `Wingless-Android-offline.apk` 为 **3,782,582,678 字节**（约 3.78 GB / 3.52 GiB），SHA-256 为 `4079818ff709a3d4b208155bd083721531f631328c62746e11d955cf64163b2f`。个别文件管理器或厂商安装器对超过 2 GB 的 APK 有额外限制。传输后请先确认长度和摘要。

**升级时保留原应用及其数据。** 使用相同包名、相同签名且 `versionCode` 更高的完整 APK 覆盖安装。卸载或清除数据可能丢失进度。自行生成的测试签名通常与已有预览版不同，无法覆盖。正式版 `org.wingless.remastered.offline`、预览版和分卷测试端的包名各异，无法直接共享进度。游戏内 ZIP 更新尚未接入。

### 为什么安装时要多留空间

在一台无账号、断网的 Android 7.1.1 x86_64 模拟器上，用系统文件管理器从虚拟存储卡选择完整 APK。下表列出相对点开前的内部存储占用变化，不含存储卡上的源文件。

| 阶段 | 内部存储多用的空间 |
| --- | ---: |
| 显示安装确认页 | 3.78 GB |
| 系统安装中 | 7.57 GB |
| 显示「应用已安装」，关闭「未知来源」后返回 | 7.65 GB |
| 点「打开」进入游戏，系统释放了暂存空间 | 3.87 GB |

把 APK 放在内部存储时，还需为源文件另留约 3.78 GB。以上是几个时点的实测值，实际峰值可能更高。不同安装器的暂存方式会有差异。

本次从安装后的应用目录回读了整个 APK，大小及 SHA-256 与签名成品一致。旧系统安装时记录了 `dex2oat` 映射文件失败的预优化警告，随后安装完成，游戏进入主循环并初始化 H.264 解码器。该测试只覆盖这一款模拟器，实体手机仍需单独验证。

## 在电脑上重建预览版

以下命令在 Linux x86_64 主机上从仓库根目录执行。提前在本地备齐工具和有权使用的 beta1 数据。已有同一版本的可信 `.wba` 引擎模板时，可跳过第 1 步。模板仅供电脑封包使用。

请用新版工具重新导出旧模板。Godot 4.7.2 默认使用 Android 12 才引入的 `singleInstancePerTask`。离线导出时只把游戏主界面 `GodotApp` 的启动模式改为 `singleTask`，保留桌面入口 `GodotAppLauncher` 与其余组件。封包时会检查该设置。复测时请从系统安装器点「打开」，按 Home 回桌面，再点游戏图标，确认进度保持原样。系统因内存紧张回收应用时仍可能需要读档。

### 1　从源码导出模板

准备 Python 3.14、官方 Godot 4.7.2 stable（`ed1daf0bf`）及同版本导出模板、Zig 0.14.1、NDK r28c。配置 `ANDROID_NDK_ROOT` 和 Godot 的 JDK、Android SDK 路径，将工具及 SDK Build-Tools 的 `aapt` 加入 `PATH`。按[视频库说明](../tools/video_ports/README.md)准备本地源码归档，离线构建时省略 `--fetch`。已有匹配的 `private/mp4` 库和许可目录可跳过视频库构建命令。

```sh
export WINGLESS_DATA="$HOME/Games/Wingless"
python3 -B tools/runtime_inputs.py "$WINGLESS_DATA" --apply
python3 -B tools/build.py --modified
python3 -B tools/video_ports/build_eir.py --sources private/video-sources \
  --target android-arm64 --target android-x86_64 --output private/mp4
python3 -B tools/android_template.py --preview --version-code 3 \
  --version-name 1.0.0-beta1.preview2 --video-libs private/mp4 \
  --output private/preview.wba
```

这里的 `WINGLESS_DATA` 指向[解压后的 Windows beta1 安装目录](BUILD.md)。模板导出会检查包名、版本、最低 API 24、目标 API 36、无权限声明及不可调试配置。改动脚本、原生库、包名或版本后需重新导出模板。

### 2　核验本地数据并签名封包

准备 Python 3.14（含 `compression.zstd`）、带编解码功能的 libwebp、`ffmpeg`（含 `libvorbis` 和 `libx264`）、`ffprobe`、JDK 的 `java` 和 `keytool`、支持 `--alignment-preserved` 的 Android `apksigner`。

`--runtime` 和 `--audit` 均接受含 `WinglessStory.wdb`、`formal_data` 等的安装目录，也可直接指定 `Wingless-beta1.zip.001`，原版四卷 `.001` 至 `.004` 必须同目录且名称不变。直接读卷无需拼接或运行 Windows 程序。选择源目录和分卷目录之外的输出位置，确保有空间同时容纳转码文件、签名前后的 APK，以及从分卷临时提取的运行数据。输出文件名必须尚不存在。

```sh
RUNTIME="$HOME/Games/Wingless"
# 若使用原始四卷，改用下行
# RUNTIME="$HOME/Games/beta1/Wingless-beta1.zip.001"
python3 -B tools/android_single.py --audit "$RUNTIME"
python3 -B tools/android_single.py --runtime "$RUNTIME" \
  --template private/preview.wba --output private/Wingless-preview.apk \
  --debug-keystore private/preview.jks --budget 3800000000 \
  --quality 91 --mono-kbps 40 --stereo-kbps 0 \
  --video-height 1080 --video-kbps 2500
```

单独的 `--audit` 可提前排查输入问题。构建时会再次核对数据。`--debug-keystore` 会创建或复用本地测试签名库，后续覆盖升级需保留它。

**签名后的完整 APK 上限为 3,800,000,000 字节**，包含引擎、索引和签名。以上起始参数优先保留图像尺寸、全部剧情及演出。

| 内容 | 处理方式 |
| --- | --- |
| 图片 | 可转换的 WFI 使用原尺寸 WebP，质量为 91。检查透明通道，保留受保护的遮罩等原始文件。 |
| 声音 | 适用的单声道 Vorbis 目标为 40 kbps，核对采样率和样本数。`--stereo-kbps 0` 逐字节保留所有立体声流。 |
| 影片 | 保留原始标志影片。其余 13 段以最高 1080p、H.264 2500 kbps 为目标，保留宽高比、帧数及播放时间，复制 AAC 音轨和字幕。 |

转码结果没有缩小时保留原件。若超出上限，先小幅降低 `--quality` 或 `--video-kbps`，复用同一模板重新构建。保持原有高度设置、立体声直通和 AAC 复制，避免删减演出。实际参数以本次构建报告为准。

#### 本次 beta1 的空间实测

原版运行数据共 7,436 个文件、7,095,254,797 字节。嵌入 APK 的运行数据仍为 7,436 个文件，合计 3,652,856,369 字节，减少 48.52%。加上双架构客户端、索引、对齐和签名，整包比原版运行数据小约 46.69%。未改写电脑端数据。WebP、Vorbis 和 H.264 均为有损编码，保留原始尺寸或帧数不代表画质音质无损。

| 处理范围 | 原字节数 | 处理后字节数 | 核查结果 |
| --- | ---: | ---: | --- |
| WFI 图片 | 2,145,722,264 | 410,881,004 | 转换 2,274 个，保留 64 个，逐张比较尺寸及透明度 |
| 8 个声音库 | 2,508,802,657 | 1,540,166,585 | 转换 33,853 条，保留 4,519 条，核对采样率、长度和索引 |
| 14 段影片 | 1,417,303,945 | 678,382,849 | 重编码 11 段，原样保留 3 段，含厂标 |

对最终 APK 的全部 14 段影片核对了 66,283 个视频帧时间戳和 89,666 个 AAC 包，并检查按时间跳转。校验覆盖数据对应关系，主观观感、扬声器效果和不同机型的流畅程度仍需在真机上确认。

### 3　验证与复现

```sh
python3 -B tools/android_single.py --verify private/Wingless-preview.apk
aapt dump badging private/Wingless-preview.apk
apksigner verify --verbose --print-certs private/Wingless-preview.apk
```

`--verify` 检查签名、大小、ZIP32 结构、对齐、引擎索引和内置数据摘要。完整游戏应显示 `"sample": false` 和 `"embedded_files": 7436`。核对特定发行包时，向该命令追加 `--expected-sha256` 和可信的 APK 摘要。仅通过验签无法确认发布者身份，还应核对签名证书指纹或可信发行摘要。

复现时记录源码版本、工具版本、完整命令和构建报告中的 `media`、`template_sha256`、`plan_sha256`、`bytes`、`sha256`。可给封包命令追加 `--template-sha256` 和模板的可信小写摘要。更换编码器或签名可能改变最终字节和摘要。静态验证后还需在设备上断网检查触控、存读档、立绘、转场、语音、音乐和影片片尾，并在保留存档的安装上测试覆盖升级。

## 正式签名与自检

- **正式发布**　导出模板时去掉 `--preview`，指定正式版本号和新的输出名。封包时使用正式模板，以 `--keystore "$RELEASE_KEYSTORE" --alias "$RELEASE_ALIAS"` 替换 `--debug-keystore private/preview.jks`，由开发者使用已有签名库并按提示输入密码。妥善备份签名库，不提交或分发私钥。测试签名仅供预览，`--unsigned` 产物无法直接安装。分发时按[第三方声明](../THIRD_PARTY_NOTICES.md)提供对应源码、构建脚本和许可，玩家无需安装这些文件。
- **独立自检**　导出时将 `--preview` 改为 `--qa`，封包时将 `--runtime "$RUNTIME"` 改为 `--sample`，使用自检模板、独立测试签名和新的输出名。主机的 `ffmpeg` 需支持 `testsrc2`。自检包 `org.wingless.testing.offline` 只运行合成数据测试，不包含游戏剧情。

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 无法安装、解析出错 | 核对 APK 摘要、可用空间、系统版本和 64 位 ABI。确认复制完整且文件已经签名。 |
| 提示签名冲突或禁止降级 | 对照包名、证书指纹与 `versionCode`。取得原签名的新版本，保留现有安装。 |
| 启动提示无法读取安装包中的游戏数据 | 在电脑上复核完整 APK。用通过验证的同签名完整包覆盖安装。若出现导入分卷界面，检查是否装成了旧分卷测试端。 |
| 分卷或运行数据校验失败 | 用 `--audit` 检查缺卷、改名、损坏、混用版本或符号链接。按报错恢复原始文件。 |
| 模板或目录校验失败 | 核对模板摘要、工具版本和源码版本，区分游戏模板和自检模板。使用匹配版本重新导出，保留校验逻辑。 |
| 找不到编码库或签名工具 | 可将 `WINGLESS_LIBWEBP` 设为动态库绝对路径，或将 `WINGLESS_APKSIGNER_JAR` 指向兼容的签名工具 JAR。确认 `ffmpeg` 和 `ffprobe` 均可从 `PATH` 调用。 |
