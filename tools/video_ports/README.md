# 原生 MP4 解码器

在 Linux x86_64 主机上，下面的命令会交叉编译 Android 与 Linux 各自的 ARM64、x86_64 的 Godot 4.7 解码器。跨平台库统一通过 `FFmpegVideoStream` 读取 Godot 的本地文件。仅启用 MOV/MP4 解复用器和 H.264、HEVC、MPEG-4 Part 2、AAC、MP3、ALAC 及两种 PCM 解码器等所需组件。网络协议和编码器均关闭。

## 构建

需要 Python 3.12 以上、GNU make、patch、GNU binutils。准备源码时可用 curl。Android 使用 NDK r28c（28.2.13676358）和 API 24。Linux 两个架构使用 Zig 0.14.1，最低 glibc 2.28。LLVM 归档工具来自 NDK 或本机 PATH。交付构建的 PATH 还包含 NASM 2.16.03，以启用 x86_64 的汇编优化。缺少 NASM 时改用 C 实现。

```sh
export ANDROID_NDK_ROOT=/opt/android-ndk-r28c
export ZIG=/opt/zig-0.14.1/zig
python3 tools/video_ports/build_eir.py --fetch --sources private/video-sources \
  --target android-arm64 --target android-x86_64 --target linux-arm64 --target linux-x86_64 \
  --output private/mp4
```

`--output` 选择未创建的目录。可单独指定目标。只在首次缺少源包时使用 `--fetch`。构建脚本用 SHA-256 校验全部三个源码归档。输出包含每个目标的六个动态库和共用的 `licenses/ffmpeg-ports` 目录。将同一目标的库一起放在运行目录，在 Godot 的 GDExtension 描述中使用入口 `ffmpeg_init` 指向 `libgdffmpeg.so`。Android 使用对应 ABI 的本地库目录并在导出时保证 APK 原生库对齐。

随包源码离线重建时，进入 `licenses/ffmpeg-ports`，直接运行 `python3 build_eir.py --target android-arm64 --output /tmp/mp4-arm64`。构建工具及平台 SDK 另行提供。脚本自带的版本表记录源码仓库、提交及归档摘要。

## 播放与替换

构建工具校验原版归档后，在临时目录对 EIRTeam.FFmpeg 应用 `audio_tail.patch`。首帧画面提交后，解码器可以在取到音频的同一次更新中送入混音器。只有时间戳相接的声音才允许提前排队，最多提前 140 毫秒。第一包、跳转后的首包和时间戳中断处仍按播放时钟提交。视频缓存仍为三帧。这样可以减少帧率波动时混音缓冲断供，主线程长时间卡住时仍可能听到间断。

视频先结束时保留最后一帧，按 Godot 实际接受的音频帧数处理队列，暂时写不下的声道样本在混音恢复时续写。片尾使用静音填充测量混音缓冲是否排空，连续 2 秒无法写入时允许退出。暂停与主动跳过仍由播放器处理。该逻辑依赖 Godot 4.7.2 的 `AudioRBResampler` 以及项目默认的 500 毫秒缓冲。改动这两项需复测。游戏原有片尾淡出时机和音量包络保持不变。

Linux 可在关闭游戏后替换同目录中 ABI 兼容的动态库，保留文件名和依赖关系。Android 可以从随附源码重建库并替换构建目录中对应 ABI 的库，同时刷新该目标 JSON 中的文件摘要，再生成模板并用自己的密钥重签 APK。自签包请使用独立的应用标识，以免影响已有安装和存档。

## 本机回归

仓库内的 `python3 -B tools/test_port_movie.py --linux 解压后的程序目录 --check-audio-tail` 同时检查有声和无声的合成片段。测试使用 Dummy 音频后端。左声道的测试标记位于画面中段，右声道的两个标记全在最后一帧之后。测试还覆盖暂停、跳过、重播、资源释放与解码失败回报。

加上 `--measure-audio-continuity` 会在 60、24、15 FPS 上限下各播放一次约 6 秒的合成片。左声道每 500 毫秒一次标记，`drift_frames` 表示首末标记间隔偏离理论值的采样帧数。右声道只有两段刻意保留的静音，44.1 kHz 时 `gaps_frames` 预计约为 `[8379, 3263]`。多出的间隔可能表明供给中断。脚本检查自然结束、12 次标记和采集溢出，间隔只作诊断，须查看打印的数值。Dummy 按批次混音，主机调度会影响结果。比较时请用相同设备，关闭其他高负载程序，并记录实际帧率。

在空目录建立最小工程，将 `linux-x86_64` 的库复制进该目录。以下示例生成不足一秒的静默色块并检查视频尺寸、播放位置和自然结束。需安装支持 H.264 编码的命令行 FFmpeg。

```sh
printf 'config_version=5\n' > project.godot
mkdir -p .godot
printf 'res://ffmpeg.gdextension\n' > .godot/extension_list.cfg
printf '[configuration]\nentry_symbol="ffmpeg_init"\ncompatibility_minimum="4.2"\n[libraries]\nlinux.x86_64="res://libgdffmpeg.so"\n' > ffmpeg.gdextension
ffmpeg -loglevel error -f lavfi -i color=blue:s=96x64:r=24 -frames:v 20 -an -c:v libx264 -threads 1 silent.mp4
godot --headless --path . --script /path/to/test_video.gd
```

## Third-party notices and source

EIRTeam.FFmpeg is copyright Álex Román (EIRTeam) and contributors. The plugin and godot-cpp use the MIT License. See the accompanying MIT notices. The build uses the upstream binding and shader generators. It selects the needed C++ wrappers and omits the unused Resource.get_local_scene wrapper from the generated API.

This package uses the separately replaceable FFmpeg shared libraries built from revision `5b11ee94299fe4e07d3921a3b8f29fff72e1daa1`, copyright the FFmpeg developers, under the GNU Lesser General Public License version 2.1 or later. Replacement of these libraries with compatible modified versions and reverse engineering for debugging such modifications are permitted. See FFmpeg-LGPL-2.1.txt and FFmpeg-license.txt. The accompanying FFmpeg.tgz contains the complete corresponding upstream source. The included build_eir.py supplies the configuration, generated build adjustments and link commands. Keep the source archives, notices and build script with redistributions.
