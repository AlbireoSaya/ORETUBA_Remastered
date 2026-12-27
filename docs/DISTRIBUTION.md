# beta1-preview2 下载与安装

打开 [GitHub 发布页](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)，按设备选下面的一种安装方式。完整 APK 的下载入口见发布说明，其他文件在页面下方的 **Assets** 中按文件名查找。普通安装无需下载 GitHub 自动生成的 Source code 压缩包。

**新配置默认使用 R18 模式。** 游戏含成人内容，仅供达到当地规定年龄的玩家使用。如需全年龄模式，请在开始游戏或读档前到「系统设置 → 存档与进度 → 内容分级」切换。更新前请先退出游戏并备份存档。

## Windows、Linux 和 macOS

下载表中 **1 个客户端 ZIP**，再下载共用的 **4 个数据 ZIP**，即 `Wingless-Data-1.zip`、`Wingless-Data-2.zip`、`Wingless-Data-3.zip` 和 `Wingless-Data-4.zip`。

| 系统 | 客户端 | 解压后在 `Wingless` 目录中启动 |
| --- | --- | --- |
| Windows x64 | `Wingless-Windows-x64.zip` | 双击 `Wingless.exe` |
| Linux x86_64 | `Wingless-linux-x86_64.zip` | 运行 `./Wingless` |
| Linux ARM64 | `Wingless-linux-arm64.zip` | 运行 `./Wingless` |
| macOS，Intel 或 Apple Silicon | `Wingless-macOS-universal.zip` | 打开 `我们没有翅膀 重制版.app` |

1. 新建空文件夹，将 **5 个 ZIP 分别解压到同一个位置**。遇到同名 `Wingless` 文件夹时选「合并」，不要替换整个文件夹。每个 ZIP 都能独立解压，无需拼接，也不要沿用旧版 `.zip.001` 的解压方法。
2. 确认最终只有一层 `Wingless`，其中启动程序、`WinglessStory.wdb` 和 `formal_data` 目录并列。如果解压工具给每个 ZIP 单独建了目录，请合并各自 `Wingless` 里的内容。不要把多个平台的程序混在一起或覆盖旧安装。
3. 按表启动。Linux 若提示无执行权限，先运行 `chmod +x ./Wingless`。macOS 预览版未经公证，系统可能阻止启动。Linux 和 macOS 如出现「准备游戏数据」，选择刚合并的 `Wingless` 目录。

Linux 需要 glibc 2.28 或更高版本，ARM64 还要求 4 或 16 KiB 内存页。Intel Mac 需要 macOS 11 起，Apple Silicon 需要 macOS 13 起。详见[平台要求与目录重选](PORTS.md)和[玩家指南](PLAYER.md)。

## Android

需要 Android 7.0 或更新版本、64 位系统（ARM64 或 x86_64）及 OpenGL ES 3。**两个 APK 选一个即可**，它们使用同一包名，不能并排安装。预览版使用测试签名。请保留原应用和数据，卸载或清除数据可能丢失进度。

### 推荐使用完整离线版

从[发布说明](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)进入完整 APK 下载页，用浏览器直接下载 `Wingless-Android-offline.apk`。建议下载前预留 13 GB，已有 APK 时仍留 9 GB。核对文件大小 **3,782,582,678 字节** 和下方命令中的 SHA-256 后，点开 APK 安装。如需临时允许此来源安装应用，安装后请关闭。首次启动即可断网，无需解压或导入数据。

**单文件下载中断时**，也可以在电脑上下载 `Wingless-Android-offline.apk.001` 至 `.015` 共 15 段，保留原名，全部放在本分支源码根目录下的 `parts` 文件夹。在源码根目录运行以下命令，Windows 可将 `python3` 换成 `py`。

```sh
python3 -B tools/android_delivery.py --join ./parts --output ./Wingless-Android-offline.apk --expected-sha256 4079818ff709a3d4b208155bd083721531f631328c62746e11d955cf64163b2f
```

工具在整包摘要匹配后才生成 APK，且不会覆盖已有文件。只把合并后的 APK 传到手机。分段不能单独安装。安装器报错时见[离线版故障排查](ANDROID_SINGLE.md#故障排查)。

### 备选轻量版

如果手机能稳定访问 GitHub，可只下载 `Wingless-Android-download.apk`（约 126 MB），安装前建议预留 5 GB。首次打开时连接 Wi-Fi，点「下载并安装 3.66 GB」，让游戏保持在前台。应用已包含程序部分，会自动下载并校验其余 **14 段**（`.002` 至 `.015`）。中断后按提示继续，进入标题后可以断网。详见[轻量版安装与续传](ANDROID_DOWNLOAD.md)。

## iPhone 和 iPad

需要 Mac、Xcode 和运行 iOS 或 iPadOS 15 及以上的 ARM64 真机。请准备 `Wingless-iOS-Xcode.zip` 和 `Wingless-001.wld` 至 `Wingless-012.wld` 共 12 卷。也可用已有 beta1 数据在电脑上[自行制作分卷](PORTABLE_DATA.md)。

1. 在 Mac 上解压工程，打开 `Wingless.xcodeproj`。在 Signing & Capabilities 的 All 下设置团队和唯一 Bundle ID，选择 Wingless 方案和目标设备，签名构建并运行。工程 ZIP 无法直接在手机上安装。
2. 首次启动后，用「文件」把 12 卷放入应用文稿中的「导入分卷」文件夹，或用 Finder 放入应用文稿顶层。回到游戏点「导入数据分卷」，保持前台直到复核完成。
3. 一次传入全部分卷建议预留 16 GB。逐卷传入并在每卷成功后移走源卷可降至约 9 GB。电脑上的原件请保留到首次进入标题。开发者模式与签名设置见[移植指南](PORTS.md)。

## 维护者重新打包与验证

以下命令在 Linux 上从仓库根目录执行，使用 Python 3.14。按[构建指南](BUILD.md)还原输入，按[移植指南](PORTS.md#构建客户端)准备 Godot、Zig、导出模板和视频库。将 `WINGLESS_DATA` 指向已解压、未经改动的完整 Windows beta1 目录，另选全新的输出位置。

### 桌面与 iOS

从 `main` 的干净副本按 Windows 构建指南生成新 PCK，再分别从 `linux`、`macos` 和 `ios` 分支导出对应客户端。将新 PCK、两个 Linux 客户端和 macOS 客户端按上表文件名汇总到移植分支工作目录的 `dist/clients`。注意给 macOS 的 `--output` 指定 `dist/clients/Wingless-macOS-universal.zip`。Windows 的其余程序文件取自原版目录。下列步骤在已经汇总文件的移植分支根目录执行，iOS 工程的导出在 `ios` 分支执行。

```sh
python3 -B tools/portable_release.py --runtime "$WINGLESS_DATA" --clients dist/clients --output dist/release
python3 -B tools/ports.py --target ios-arm64 --optimize-scripts --output dist/release/Wingless-iOS-Xcode.zip
python3 -B tools/portable_data.py --runtime "$WINGLESS_DATA" --output dist/wld
```

桌面工具会回读校验 8 个 ZIP 的目录、权限、长度和逐文件 SHA-256，每个 ZIP 必须小于 2 GiB。确认每个文件都有 `Verified` 输出。仅补缺失包时可在第二条命令后加 `--only data1` 等选项，工具拒绝覆盖同名文件。发布时选用 `dist/release` 内的成品和 `dist/wld` 内的 12 卷。

### Android

按[离线版构建说明](ANDROID_SINGLE.md)生成签名 APK。将 `OFFLINE` 设为该文件路径，`PIN` 设为独立核对过的该文件 SHA-256，`TAG` 设为目标发布标签。上方还原命令中的摘要仅适用于本次完整预览包，自行签名后需重新核对。

```sh
mkdir -p dist
python3 -B tools/android_single.py --verify "$OFFLINE" --expected-sha256 "$PIN"
python3 -B tools/android_delivery.py --split "$OFFLINE" --tag "$TAG" --expected-sha256 "$PIN" --output dist/parts
python3 -B tools/android_delivery.py --join dist/parts --expected-sha256 "$PIN" --output dist/reassembled.apk
```

按[轻量版构建步骤](ANDROID_DOWNLOAD.md#为后续发布重新构建)使用同一离线 APK、标签和签名密钥运行 `tools/android_download.py`。核对它输出的 `plan_sha256` 与 `dist/parts/Wingless-Android-parts.json` 中的值一致。将轻量 APK、所有连续分段和这份 JSON 放在同一 Release，另在发布说明中提供完整 APK 的下载入口和摘要。更换分段需使用新标签并重建轻量版。

发布前按[回归与发布验收](PORTS.md#回归与发布验收)在各目标设备上复测安装、启动、音画、存读档和升级，另测轻量版断点续传。随包提供校验表及[第三方许可要求的文件](../THIRD_PARTY_NOTICES.md)。
