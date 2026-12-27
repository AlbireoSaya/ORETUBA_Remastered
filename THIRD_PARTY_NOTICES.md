# 第三方组件及对应源码

以下版本来自最终安装目录随附的声明和原生编译记录。完整的文件路径、长度与 SHA-256 由 [install.json](assets/install.json) 的 licenses/ 条目列出。发行第三方组件时随附对应原文。普通源码读者可按固定版本获取上游实现。

| 组件 | 版本和来源 | 保留内容 |
| --- | --- | --- |
| Godot | [4.7.2 stable](https://github.com/godotengine/godot/tree/4.7.2-stable)，编辑器 ed1daf0bf | MIT、Godot-MIT.txt 和 Godot-third-party.txt。SDK 的 gdextension_interface.h 保留文件头 |
| EIRTeam.FFmpeg | [84ea333](https://github.com/EIRTeam/EIRTeam.FFmpeg/tree/84ea333cb6b836b3a8951a70830b836d18c893d1) · [构建产物](https://github.com/EIRTeam/EIRTeam.FFmpeg/releases/tag/autobuild-2026-10-07-13-22) | MIT，ffmpeg/EIRTeam-Plugin-MIT.txt 及原插件配置 |
| FFmpeg 动态库 | [5b11ee9](https://github.com/FFmpeg/FFmpeg/tree/5b11ee94299fe4e07d3921a3b8f29fff72e1daa1) · [上游构建](https://github.com/EIRTeam/FFmpeg-Builds/releases/tag/autobuild-2023-07-24-08-52) | 随包声明 LGPL v3 or later。保留可替换 DLL、配置、NOTICE、许可原文和对应源码 ffmpeg/ffmpeg-5b11ee94299-source.tar.gz |
| Oleo Script Bold | Soytutype，2012 | OFL 及保留字体名称，见 OleoScript-OFL.txt |
| 霞鹜臻楷 Slab GB | LXGW、Klee Project | LXGWZhenKai-OFL.txt |
| 汇文正楷 1.001 | TerryWang，2022 | Fonts.txt 记录不得用字体牟利等限制。单独保留，不按 MIT 或 OFL 发布 |
| 编译和生成工具 | [Zig 0.14.1](https://github.com/ziglang/zig/tree/0.14.1)、[Python 3.14](https://github.com/python/cpython/tree/3.14) | 使用已安装工具，按原项目许可取得源码，不随自研代码重新授权 |

Windows 发行包保留完整的解码插件及对应声明。仓库包含 [插件源码摘录](dependencies/EIRTeam.FFmpeg/) 和 [许可原文](licenses/ffmpeg/EIRTeam-Plugin-MIT.txt)。

## 跨平台测试客户端

- Linux 和 Android 各自的 ARM64 与 x86_64 使用从固定版本构建的精简动态库。EIRTeam.FFmpeg 的本地补丁调整了片尾音频的缓冲排空与结束判定。该配置使用 LGPL 2.1 或更新版，保留更换兼容库和调试修改的权利。对应的 FFmpeg、EIRTeam.FFmpeg、godot-cpp 源码、许可证及构建脚本见配套 `licenses/ffmpeg-ports` 目录，Android APK 另附对应源码压缩包。[原生视频库说明](tools/video_ports/README.md)
- macOS 和 iOS 使用系统 AVFoundation。应用不附带 Apple 的 SDK 和媒体框架。iOS 工程含 Godot 导出模板所用的 [MoltenVK](https://github.com/KhronosGroup/MoltenVK)（Apache-2.0），许可原文与引擎第三方声明见 [Godot-third-party.txt](licenses/Godot-third-party.txt)。
- 便携图像扩展使用 Zig 0.14.1 编译，附[编译器运行库的 MIT 声明](licenses/Zig-MIT.txt)。离线更新开发工具通过 Python 的 cryptography 库进行签名和验证，按本机安装版本的 Apache-2.0 或 BSD-3-Clause 许可使用。

历史开发工具引用的 [ethornell-rs 固定版本](https://github.com/xmoezzz/ethornell-rs/tree/3ee43dab43854e2f9c614dd1d26213e17911d877) 按该工作区 Cargo.toml 列出的 MPL-2.0 单独提供。涉及上游的文件保留原作者声明及对应许可。
