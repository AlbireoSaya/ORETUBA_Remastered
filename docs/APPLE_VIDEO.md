# macOS 和 iOS 的本地 MP4 播放

[原生读取器](../native/apple_video/reader.m) 使用 Apple 的 AVFoundation 读取已获授权的本地 MP4。[Godot 播放脚本](../game/ports/apple_video.gd) 把画面和声音交给现有 `VideoStreamPlayer`。播放器继续处理布局、遮罩、渐变、暂停、音量和跳过。默认不要求额外转码，也不随应用分发额外的 FFmpeg 库。

**验证边界**　Linux 构建覆盖 macOS 双架构动态库、iOS arm64 真机静态库和 iOS 模拟器双架构静态库。使用合成画面与静音替身验证了 Godot 4.7.2 绑定。尚未在 Apple 设备或模拟器上运行 AVFoundation，尚未用 Xcode 验证完整应用的链接、签名和播放。发布前请完成下方原生测试。

## 接入

- 便携导出工具 [ports.py](../tools/ports.py) 同时打包 `res://ports/apple_video.gd`、扩展描述和对应原生库。入口为 `wingless_apple_video_init`，在场景初始化阶段注册 `WinglessAppleVideo`。选择播放路径时由[统一入口](../game/ports/movie_stream.gd) 将受信的本地 MP4 绝对路径传入脚本。若随构建提供了发行方批准的 OGV 伴随文件，先核对该文件。
- macOS 将 `libWinglessAppleVideo.dylib` 放入应用的 Frameworks 路径，按应用交付流程签名。iOS 将对应平台的 `libWinglessAppleVideo.a` 链入宿主项目并保留入口符号。需链接 AVFoundation、Foundation、CoreVideo、CoreMedia、CoreFoundation 和 libobjc。即使 CPU 同为 arm64，设备与模拟器也必须使用各自的库。可通过 XCFramework 交由 Xcode 自动选择。
- 也可在 Xcode 直接编译 [bridge.c](../native/apple_video/bridge.c)、[reader.m](../native/apple_video/reader.m)，添加 [reader.h](../native/apple_video/reader.h) 及 `native/include/gdextension_interface.h` 的头文件目录，对 Objective-C 开启 ARC 和异常支持。不要同时链接同名静态库。Godot 头文件应匹配 4.7.2 构建。

## 构建单个组件

在仓库根目录执行，输出路径必须尚不存在。生产验收优先使用 Apple 官方 SDK。安装 Xcode 后，整包导出可使用 `--apple-sdk`。单独的组件构建脚本使用 `--xcode`。

```sh
python3 -B tools/apple_video/build.py --xcode --target macos --output private/mac/libWinglessAppleVideo.dylib
python3 -B tools/apple_video/build.py --xcode --target ios-arm64 --output private/ios/libWinglessAppleVideo.a
python3 -B tools/apple_video/build.py --xcode --target ios-simulator --output private/simulator/libWinglessAppleVideo.a
```

交叉构建可去掉 `--xcode`，使用 Zig 0.14.1，可通过 `--zig` 或 `ZIG` 指定路径。它只使用[公开接口的最小声明](../native/apple_video/cross_api.h)和构建时生成的系统链接符号表。没有 Apple SDK 下载步骤。macOS 产物包含 x86_64 与 arm64，最低目标为 macOS 11。真机静态库最低目标为 iOS 14，最终应用以宿主工程的最低版本为准。模拟器库包含 x86_64 与 arm64，最低目标为 iOS 15。交叉构建成功只能证明生成了目标格式的文件，仍要验证系统符号、编解码支持和设备行为。

## 播放与资源生命周期

1. [C 绑定](../native/apple_video/bridge.c) 每次播放建立独立的 `RefCounted`，只接受本地绝对路径和小写 `.mp4`。上层负责核准数据目录和资源身份。它不接受网络 URL。
2. [AVAssetReader](https://developer.apple.com/documentation/avfoundation/avassetreader) 按显示时间戳读取画面，最多额外保留一张待显示帧。转为 RGBA8 时逐行处理步幅和旋转、镜像矩阵，支持正交变换，单边限制 4,096 像素。普通方向直接交换颜色通道，同尺寸帧复用纹理。保留最后一张画面到下一个渲染周期。
3. 第一条音轨通过 [AVAssetReaderAudioMixOutput](https://developer.apple.com/documentation/avfoundation/avassetreaderaudiomixoutput) 输出 48 kHz 双声道 Float32 PCM。按时间戳校正初始偏移和跳转，提前送入约 100 毫秒的样本。Godot 混音器吞不下整块时保留偏移量，下次继续。无音轨的影片可以独立播放。
4. 暂停时停止推进时钟。跳转重新建立指定时间范围的读取器。停止、跳过或销毁播放对象时释放待显示帧和读取器，必要时调用 `cancelReading`。没有驻留的自建解码线程。读取和颜色转换同步执行，首帧启动、慢存储和高分辨率场景必须实测主线程开销。
5. 打开、读取音视频与关闭均设置 Objective-C 异常边界。读取器失败、取消、异常时间戳、无效像素或非有限 PCM 样本会终止当前播放。清理路径依次解锁像素、释放样本和读取器。Godot 可能对解码失败同样发出 `finished`，调用方应检查流的 `get_meta(&"wingless_decode_failed", false)` 区分异常停止与自然结束。下次播放会重置标记。

## 自测与发布前检查

```sh
# Linux，系统 C 编译器和 Godot 4.7.2，无需影片或安装数据
python3 -B tools/apple_video/test.py
# macOS，Xcode、Godot 4.7.2、支持 libx264 和 AAC 的 FFmpeg
python3 -B tools/apple_video/test.py --real
# 在 Mac 上核验实际交付的动态库
python3 -B tools/apple_video/test.py --library private/mac/libWinglessAppleVideo.dylib
# Linux 或 macOS，校验模拟器的两个架构、Mach-O 平台字段和最低系统版本
python3 -B tools/apple_video/test.py --simulator private/simulator/libWinglessAppleVideo.a
# 在 Mac 上用 Xcode 工具查看架构和各对象的 LC_BUILD_VERSION
xcrun lipo -archs private/simulator/libWinglessAppleVideo.a
xcrun otool -arch all -l private/simulator/libWinglessAppleVideo.a | grep -A 5 LC_BUILD_VERSION
```

可设置 `GODOT` 指向可执行文件。Linux 测试使用实际的 Godot C 绑定和播放器，临时替换 Apple 解码器，覆盖带填充行的 BGRA、八种正交变换、中文路径、静音 PCM、首帧、暂停、跳转、停止、重播和自然结束。还检查无效输入、逆序与非有限时间戳、异常音频样本、播放中途读取失败及错误后的释放。

Mac 测试在临时目录生成 64×48 合成色块与单声道静音 MP4，调用原生库，不读取游戏影片。`--real` 还会用本机 Xcode 编译并运行[故障注入测试](../tools/apple_video/test_faults.m)，分别在帧复制、音频复制和取消时触发 Objective-C 异常，检查异常不会传到宿主且占用的资源得到释放。此测试只编入独立测试程序。

最终验收还应覆盖 Intel Mac、Apple Silicon Mac 和 iPhone/iPad 真机，核验有音轨和无音轨影片、音画同步、画面方向、背景切换、中途跳过、连续重开和结尾交接。记录 1080p 长片的峰值内存、首帧时间及慢帧。用已获许可的目标文件确认实际编码组合可由系统解码。遇到不支持的编码、非正交变换或解码失败时，检查发行数据和兼容路径。
