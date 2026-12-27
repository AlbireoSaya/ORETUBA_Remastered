# 跨平台测试版

[首页](../README.md)　/　[Android 离线直装](ANDROID_SINGLE.md)　/　[Windows 构建](BUILD.md)　/　[数据分卷](PORTABLE_DATA.md)　/　[性能实测](PERFORMANCE.md)　/　[ZIP 更新计划](UPDATES.md)

## 准备

使用 GitHub 上的预览版时，先看[各平台所需文件和安装步骤](DISTRIBUTION.md)。桌面程序与四个数据 ZIP 可以合并解压，完整目录里的数据会被自动识别。Android 还可选[首次启动下载数据的轻量版](ANDROID_DOWNLOAD.md)。

**Android 玩家只需要一个签名 APK。** 直接按[离线安装说明](ANDROID_SINGLE.md)操作。桌面版使用共用的数据 ZIP，iOS 使用发布页上的 12 卷 WLD。已有完整 Windows beta1 安装目录的玩家也可复用其中的数据。请保留原始安装以及存档备份。

| 目标 | 交付内容 | 使用方法 |
| --- | --- | --- |
| Linux x86_64 | ZIP，需 glibc 2.28 或更高版本 | 解压并运行 `./Wingless` |
| Linux ARM64 | ZIP，AArch64，需 glibc 2.28 或更高版本，内存页为 4 或 16 KiB | 运行 `getconf PAGESIZE` 核对页大小。结果为 4096 或 16384 时，解压并运行同目录下的 `./Wingless`。当前模板不适配 65536 字节页 |
| macOS | 通用应用 ZIP，Intel 需 macOS 11 起，Apple Silicon 需 macOS 13 起 | 保留整个 `我们没有翅膀 重制版.app`。本地 ad hoc 签名，未经公证，系统可能阻止打开 |
| Android | [离线直装 APK](ANDROID_SINGLE.md)，arm64-v8a 和 x86_64 | 需要 Android 7.0 或更新版本及 OpenGL ES 3。点开安装即可。测试签名仅供本地测试 |
| iOS | Xcode 工程，iOS 15 起，ARM64 真机 | 需在 Mac 上用 Xcode 签名构建。在 Signing & Capabilities 的 All 分类设置团队和唯一 Bundle ID，选 Wingless 方案及 ARM64 真机。随包方案使用 Release，模拟器宿主仅有 x86_64 |

### 桌面

1. 将客户端和四个共用数据 ZIP 合并解压到同一个新目录，启动程序。Linux 解压工具若未保留执行位，可在可执行文件旁运行 `chmod +x ./Wingless`。避免在 Windows beta1 文件夹内覆盖同名的 PCK。
2. 需要复用其他目录时，在「准备游戏数据」选择已解压的游戏目录。它应包含 `formal_data`、`WinglessStory.wdb`、动效和音效库等。也可以拖入目录，或[从 WLD 导入](PORTABLE_DATA.md)。选择的外部目录会被记住。选择时快检 16 个关键文件的长度，仍需自行保留完整数据。
3. 要重选目录，先退出旧进程。在 Linux 的程序目录执行 `./Wingless -- --choose-content`。在 macOS 的应用所在目录执行 `open -n './我们没有翅膀 重制版.app' --args -- --choose-content`。
4. 便携启动器也支持与 Linux 程序、macOS 应用包同级的游戏数据。开发时可传入 `-- --formal-data-root=/绝对路径/formal_data`，此参数会直接进入播放器，不进行安装检查。

存档、设置和目录选择保存在 Godot 的 `user://`。桌面使用 `Wingless/Candidate-20261212-RC02`，Linux 默认位于 `~/.local/share`，macOS 位于 `~/Library/Application Support`。程序、游戏数据、个人存档分开管理。旧 Windows 版本的专用导入参数仅适用于原 Windows 程序。

### 手机和平板

Android 直装版已内置游戏数据，跳过下方导入步骤。以下导入方法仅供 iOS 与开发阶段的分卷测试客户端使用。

iOS 和 iPadOS 16 起，首次用 Xcode 配对后，如设备提示需要开发者模式，请在「设置 → 隐私与安全性 → 开发者模式」中开启并重启确认。后续覆盖安装应沿用同一签名团队和 Bundle ID，保留原应用和数据。

1. 在[预览版发布页](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)取得 12 卷 `.wld`。已有完整 beta1 时，也可在电脑运行 `python -B tools/portable_data_gui.py`，选原始游戏目录和独立的输出目录自行制卷。每卷约 564 MiB。应用数据需要 7.1 GB。逐卷传输并在成功后移走源卷时建议预留 9 GB。若全部分卷也放在设备上，建议预留约 16 GB。
2. Android 使用系统文件选择器打开本地分卷，支持乱序多选连续卷。iOS 先启动应用，再通过「文件」将分卷放入应用文稿目录中的「导入分卷」文件夹，或通过 Finder 放到应用文稿目录顶层。回到游戏点击「导入数据分卷」。可逐卷传输，已完成的卷不用重复选。
3. 保持游戏在前台。每卷检查文件哈希并保存进度，全部完成后再复核一次。若最终复核出错，从提示的卷号起按顺序重新导入。首次进入标题页前请在电脑上保留全部分卷。成功后可移走源分卷，保留应用内 `content`、存档和设置文件。卸载或清除应用数据可能会删除它们。

**触屏操作**　横屏轻触相当于左键，滑动可拖拽。双指轻触或单指长按约半秒后松开相当于右键。Android 系统返回键映射到 Esc。系统文件选择器和首次安装界面使用常规触控。游戏截图在 Android 由系统询问保存位置，iOS 存在应用文稿的 `Screenshots` 中。

NP 片尾名单在手机上分片绘制，首次观看保留原有跳过限制。重看时可以轻点跳过。切到后台时会等已经发起的自动存档完成，未发起存档时不会创建新进度。

使用 Android 分卷测试客户端时，系统文件选择器打开期间可能因内存不足回收游戏进程。重新启动后，如出现「文件选择已中断」，从提示的文件名继续选择。内存紧张时可以逐卷导入。启动器只用一个空目录记录本次选择是否结束，不保存上次选择的路径或授权。已完成的卷以安装记录为准。

首次安装文件使用内置可信清单。离线 ZIP 包用于[另一个版本更新流程](UPDATES.md)，目前只有独立演示和制作工具。切勿将 ZIP 改名为 WLD。

## 构建客户端

制作内置完整游戏的 Android 安装包，请按[直装版构建流程](ANDROID_SINGLE.md)操作。下方 `tools/ports.py` 的 Android 目标供独立测试分卷导入和维护旧安装使用。

以下步骤在 Linux x86_64 主机上验证。需 Python 3.14、Zig 0.14.1、官方 Godot 4.7.2 stable 和同版本导出模板。先按[开发指南](BUILD.md)还原 263 项输入。构建使用修改后的工作树，沿用 beta1 编译好的场景、字体和导入资源，源脚本会重新打包。若修改了场景或导入设置，需先处理对应的编译输入。不要直接从原 Windows 工程切换导出预设。

```sh
export ZIG=/opt/zig-0.14.1/zig
export WINGLESS_DATA=/path/to/extracted-beta1
python3 -B tools/runtime_inputs.py "$WINGLESS_DATA" --apply
python3 -B tools/build.py --modified
```

[导出工具](../tools/ports.py) 建立独立的 Godot 工程，恢复 UID 对应关系，嵌入可信清单与序章校验凭据，选择对应的图像及视频模块。输出路径必须尚不存在。可选 `--godot /path/to/godot` 和 `--work /new/workdir` 分别指定 Godot 引擎和保留中间产物的全新目录。默认标识符 `org.wingless.remastered` 仅供测试，正式发行前请用 `--identifier` 传入自己控制的应用标识符。

下面的命令启用 `--optimize-scripts`。它在独立的临时工程中转换不依赖源码校验的脚本，减少启动时的解析开销。临时工程只导出平台通用脚本数据，不生成 Linux 程序。原有资源索引、脚本源码和校验规则都保留在工作树中。要对照全源码脚本版，去掉这个参数即可。

### Linux 和 Android

Linux 和 Android 先按照[视频库构建说明](../tools/video_ports/README.md)生成四个架构目录和对应的许可文件。将 `--video-libs` 指向该目录，使用带连续音频预取和片尾排空修复的本地库。Linux x86_64 也支持旧的 `--ffmpeg-zip` 构建参数以便做版本对照。Android 构建前将 `ANDROID_NDK_ROOT` 设为 NDK r28c 的路径，使光栅库显式链接设备的 libc。Android 还需配置 Godot 的 JDK、SDK 路径，将 SDK Build-Tools 35.0.0 或兼容版本及 JDK 的 `bin` 加入 PATH。

```sh
python3 -B tools/ports.py --target linux-x86_64 --optimize-scripts \
  --video-libs private/mp4 --output dist/Wingless-linux-x86_64.zip
python3 -B tools/ports.py --target linux-arm64 --optimize-scripts \
  --video-libs private/mp4 --output dist/Wingless-linux-arm64.zip
python3 -B tools/ports.py --target android --optimize-scripts --video-libs private/mp4 \
  --debug-keystore private/android-test.jks --output dist/Wingless-test.apk
```

以上 `tools/ports.py --target android` 命令构建分卷导入测试端。给玩家提供的离线直装 APK 按[单 APK 构建说明](ANDROID_SINGLE.md)生成。

`--debug-keystore` 仅用于生成和复用本机测试密钥。不要提交密钥或用测试签名发布。省略此参数得到未签名 APK，需先进行 16 KiB 对齐，再按发布流程签名。签名或包名不同会阻止覆盖安装，测试前请保管好存档。分发时一并提供对应的解码库源码、构建脚本和第三方声明，详见[许可](../THIRD_PARTY_NOTICES.md)。

### macOS 和 iOS

```sh
python3 -B tools/ports.py --target macos --optimize-scripts --output dist/Wingless-macOS.zip
python3 -B tools/ports.py --target ios-arm64 --optimize-scripts --output dist/Wingless-iOS-Xcode.zip
```

- 苹果平台使用 [AVFoundation 视频模块](APPLE_VIDEO.md)。交叉构建使用最小系统接口声明。具备 Xcode 时，建议在 Mac 上用 `--apple-sdk` 针对官方 SDK 重编译和验收。macOS 发布还需要 Developer ID 签名、公证和 Gatekeeper 测试。
- iOS 解压后打开 `Wingless.xcodeproj`，在 Signing & Capabilities 选择可用团队，确认 Bundle ID、部署目标和自动签名。模板以 iOS SDK 26.1 编译，建议用 Xcode 26.1 或兼容更新版。两个自有 XCFramework 是静态库，只链接一次。真机构建使用 ARM64。Xcode 工程不包含私钥、团队账号或已签名 IPA。
- 本次使用的 Godot 4.7.2 模板在清单中列出两种模拟器架构，实际 `libgodot.a` 只含 x86_64 对象。工具逐个检查对象并修正清单。原生 ARM64 模拟器另需在具有 Xcode 的 Mac 上构建同一提交的模拟器宿主库，使用 `--ios-simulator-arm64 /path/to/libgodot.a` 合并。该参数仅接受带 iOS Simulator 平台标记且最低系统版本与模板相同的 ARM64 库，不能用真机静态库替代。

自编的 ARM64 模拟器宿主通常带有 `custom_build` 标记。即使提交相同，依赖官方版本标记的加速功能也可能回退到逐项解析。请使用随包 ARM64 真机宿主验收运行性能。

## 设备自检

缺少完整游戏数据时，可用[自检工具](../tools/test_device_kit.py)验证安装流程和原生模块。它从临时工程导出独立应用 Wingless QA，使用 `org.wingless.testing.devicekit` 和 `Wingless/DeviceQA`，不会进入剧情。仅使用配套的 3 个 `QA-Wingless-*.wld` 测试卷。请勿与游戏目录、正式分卷或发行签名混用。

在上述构建依赖外，主机需要能运行 `ffmpeg`，并支持 `testsrc2` 和 `libx264`。使用新输出目录。Android 可以指定独立测试密钥供以后升级使用，省略时每次生成临时密钥。两个 Apple 目标接收与客户端相同的 SDK 和模拟器选项。

```sh
python3 -B tools/test_device_kit.py --target linux-x86_64 \
  --video-libs private/mp4 --output dist/qa-x64
python3 -B tools/test_device_kit.py --target linux-arm64 \
  --video-libs private/mp4 --output dist/qa-arm64
python3 -B tools/test_device_kit.py --target android --video-libs private/mp4 \
  --debug-keystore private/qa-only.jks --output dist/qa-android
python3 -B tools/test_device_kit.py --target macos --output dist/qa-macos
python3 -B tools/test_device_kit.py --target ios-arm64 --output dist/qa-ios
```

1. 将 `volumes` 中的 3 个文件复制到待测设备。Android 安装 `DeviceQA.apk`，其他平台解压 `DeviceQA.zip`。iOS 仍需用 Xcode 构建和签名，可以将分卷放入 Wingless QA 的「导入分卷」目录。
2. 打开应用，选择 3 卷，等待 4 秒无声测试图播放完毕。核对 17 个合成文件、原生裁剪与缩放、独立存档、视频解码及资源释放。日志以 `DEVICE-QA` 开头。软件模拟和低速设备上的播放可能超过 4 秒。
3. 手动展开菜单，选择第二项，导出蓝色样图。确认能读取 128 × 96 的 PNG。完全退出，重新打开，确认无需再选卷，界面显示「重新启动后读档」，日志中 `first` 为 `false`。测试结果只覆盖合成数据。真实媒体、存档迁移和性能还要单独验收。

Linux 可在解压目录中用独立的临时用户目录连续运行两遍。第一次按 3、1、2 的顺序导入，第二次只读回。自动模式只检查前四项，不操作下拉菜单和截图。

```sh
cd dist/qa-x64
unzip DeviceQA.zip
export XDG_DATA_HOME="$(mktemp -d)"
./Wingless/Wingless --headless --audio-driver Dummy -- --qa-exit --qa-volumes="$PWD/volumes"
./Wingless/Wingless --headless --audio-driver Dummy -- --qa-exit
```

## 回归与发布验收

```sh
python3 -B tools/test_native_ports.py --all-targets --bench
python3 -B tools/test_port_libraries.py dist/Wingless-linux-x86_64.zip \
  dist/Wingless-linux-arm64.zip dist/Wingless-test.apk
python3 -B tools/test_script_tokens.py --linux /path/to/unpacked/Wingless
python3 -B tools/apple_video/test.py
python3 -B tools/test_portable_data.py -v
python3 -B tools/test_port_saves.py
python3 -B tools/test_port_slot.py --linux /path/to/unpacked/Wingless --runtime "$WINGLESS_DATA"
python3 -B tools/test_port_mounts.py --linux /path/to/unpacked/Wingless
python3 -B tools/test_port_menus.py --linux /path/to/unpacked/Wingless --driver x11
python3 -B tools/test_port_menus.py --linux /path/to/unpacked/Wingless --driver wayland
python3 -B tools/test_port_movie.py --linux /path/to/unpacked/Wingless
python3 -B tools/test_port_prelude.py --linux /path/to/unpacked/Wingless --runtime "$WINGLESS_DATA"
python3 -B tools/test_ios_link.py dist/Wingless-iOS-Xcode.zip --lld /path/to/ld.lld --also-rebuild
```

1. 导出自动检查包内脚本和资源字节、原生库架构和平台注册。Linux 和 Android 核对各架构的解码依赖、扩展入口与库路径，Android 额外检查 ELF 与 APK 布局。[库依赖回归](../tools/test_port_libraries.py) 在内存中逐个移除依赖、改动描述和截断程序头，确认这些情形会被拦截。macOS 静态核对签名页和资源封印。iOS 检查项目引用、架构与入口符号。静态检查无法判断设备实际渲染、声音或发行签名是否正常。
2. 在授权的完整数据上复测首次安装、按卷恢复、冷启动、目录重选、标题/章节跳转、自动与手动存档、已读进度、分级开关、图片和影片、暂停与跳过、系统切后台和内存警告。单独复核 162、164 章的全年龄路径、镜前雾气和 BGM 事件点。
3. 每种真机记录冷启动与稳定帧耗时、长时间内存、实际音画同步、截图导出以及刘海与系统手势区域。Windows 与其他平台共用播放器，性能数据和测试范围见[性能记录](PERFORMANCE.md)。

[下拉菜单回归](../tools/test_port_menus.py) 在临时副本中打开窗口模式、窗口尺寸和说话人筛选三个控件，各开关四次，并核对两次选择结果及关闭后父窗口的信号连接数。Linux 发行模板在支持子窗口的桌面上使用独立弹窗，避免 Godot 4.7.2 嵌入弹窗残留连接。两个命令分别在提供相应协议和输入设备的图形桌面上执行。无窗口或强制单窗口环境不适用。

[音频预读测试](../tools/test_cue_streams.gd) 在独立进程中使用临时的单声道、双声道静音 WAV。测试调度、切歌、交付、取消、关闭、自动释放和预读后文件内容变化。需要加载原生图像及音频辅助库、至少 4 个逻辑处理器和充足可用内存。Linux 解压客户端后，从仓库根目录执行以下命令。

```sh
repo=$PWD
(
  cd /path/to/unpacked/Wingless || exit 1
  godot --headless --audio-driver Dummy \
    --main-pack "$PWD/Wingless.pck" --script "$repo/tools/test_cue_streams.gd"
)
```

[跨进程存档测试](../tools/test_port_slot.py) 在两个临时 Linux 发行包和独立用户目录中写入选章书签。关闭后由另一程序读取，等「继续游戏」完成扫描，核对书签、场景和磁盘上的存档字节，再交换读写顺序。默认用同版程序的两个副本。可另加 `--compare /path/to/previous/Wingless` 比较其他 Linux 版本，或用 `--baseline-pck /path/to/agefix/Wingless.pck` 在相同启动器上对照可信的旧版 Windows 明文脚本。此项需要实际的目录和剧情元数据，未进入剧情播放。

[目录选择测试](../tools/test_port_mounts.py) 在 Linux 发行包的临时副本中使用稀疏占位文件，检查拖入目录、记住选择、手动重选、启动参数覆盖、同级数据回退和私有安装标记。进入标题前即退出，无需真实媒体。

可选的 [iOS 试链接](../tools/test_ios_link.py) 使用 LLVM 的 Darwin 链接器，比较未接入扩展与接入后的真实模板。检查两套扩展、注册器和链接参数，允许 Godot 已有的系统依赖和扩展声明的系统导入。此测试未连接 Apple SDK，无法核对系统实现、Swift 运行库或 Xcode 的最终产物。
