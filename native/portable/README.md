# WinglessRaster 跨平台扩展

[构建脚本](../../tools/native_ports.py) 用 Zig 0.14.1 生成 Godot 4.7.2 的 64 位小端原生库。脚本先核对 [Windows 基线](../inputs.json) 中的头文件和公共代码摘要，在临时目录复用参数检查、采样坐标、混合公式及边界处理。Windows DLL 继续按[原流程](../../docs/BUILD.md)验证。

## 构建和验证

在仓库根目录运行。下例的 `--output` 需要一个尚不存在的文件名。

```sh
export ZIG=/opt/zig-0.14.1/zig
export GODOT=/opt/godot/godot
export ANDROID_NDK_ROOT=/opt/android-ndk-r28c
python3 -B tools/native_ports.py --target linux-arm64 --output private/arm64/libWinglessRaster.so
python3 -B tools/test_native_ports.py --all-targets --bench
```

| `--target` | 产物 | 说明 |
| --- | --- | --- |
| `linux-x86_64`、`linux-arm64` | `libWinglessRaster.so` | ELF 共享库，16 KiB 段对齐 |
| `android-arm64`、`android-x86_64` | `libWinglessRaster.so` | 各 ABI 单独打包，16 KiB 段对齐 |
| `macos` | `libWinglessRaster.dylib` | macOS 11 起，x86_64 与 arm64 通用库 |
| `ios-arm64` | `libWinglessRaster.a` | iOS 14 起，实机 arm64 |
| `ios-simulator` | `libWinglessRaster.a` | iOS 15 起，模拟器 x86_64 与 arm64 通用静态库 |

以上版本只说明扩展自身的最低部署目标。应用还受 Godot 导出模板和项目配置限制。[导出工具](../../tools/ports.py) 生成各平台的 GDExtension 描述，并将实机和模拟器静态库放入同一 XCFramework 的不同目录。扩展入口为 `wingless_raster_init`。

测试在独立临时工程运行，无需游戏素材。默认只构建当前 Linux 或 macOS 主机使用的库，分别测试缺少和加载原生扩展两种情况。`--all-targets` 额外交叉编译其余目标并检查二进制格式。iOS 检查涵盖静态库内每个对象的 CPU 和平台。运行其他目标仍需对应系统或模拟器。

`--bench` 比较 Godot 和原生路径处理同一份 1280 × 960 合成 RGBA8 缓冲区的 SHA-256、缩放至 1440 × 1080 和整页混合。先核对结果，再预热并输出九次耗时的中位数，单位为微秒。该结果仅衡量这三项操作。

## 实现和回落

- 双线性缩放与 16 位 PCM 解码在 x86_64 使用 SSE2，在 arm64 使用 NEON。分层合成按 16 行分块处理，缩放缓存保留中间精度。
- SHA-256 使用 Zig 标准库。x86_64 检查操作系统寄存器保存能力、AVX2 和 SHA 指令。Linux 与 Android arm64 通过弱引用 `getauxval` 检查 `HWCAP_SHA2`，查询失败或 CPU 缺少支持时使用基础指令。每次都重新计算当前字节的摘要。
- Android 的 Godot 文件接口可能无法读取 `/proc/meminfo`。两个 64 位版本通过 libc 的 `sysinfo` 查询空闲物理内存，不把交换空间和文件缓存计入预读预算。生成 Android 发布包时设置 `ANDROID_NDK_ROOT`，或安装 SDK 的 `ndk/28.2.13676358`。构建工具仅用 API 24 的导入库声明系统依赖。没有 NDK 时仍可独立编译，设备可能无法解析弱引用，此时回到 `OS.get_memory_info()`，未知预算会限制预读。Linux 和 Apple 继续使用 Godot 的查询。专用的 WFR 离线录制仅支持 Windows。
- 视频解码独立于光栅扩展，参见 [FFmpeg 构建说明](../../tools/video_ports/README.md) 和 [Apple 视频说明](../../docs/APPLE_VIDEO.md)。
