<p align="center">
  <img src="docs/title.svg" width="100%" alt="我们没有翅膀 重制版">
</p>

<p align="center">
  <a href="https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2"><strong>下载跨平台预览版</strong></a>　 · 　<a href="docs/DISTRIBUTION.md">安装与校验</a>　 · 　<a href="docs/BUILD.md">构建指南</a>　 · 　<a href="assets/README.md">素材索引</a>　 · 　<a href="ASSETS_LICENSE.md">许可范围</a>
</p>

《我们没有翅膀 重制版》是一款用 **Godot 4.7.2** 重制的中文视觉小说。工程将六个来源的剧情、角色动效和影音资源整合到同一个播放器中，支持章节跳转、剧情流程图、进度管理和鉴赏。

## Android 预览版

优先使用约 3.78 GB 的完整离线 APK，点开即可安装。需要较小的首包时可选[轻量版](docs/ANDROID_DOWNLOAD.md)，首次下载约 3.66 GB 数据。

[本平台构建指南](docs/ANDROID_SINGLE.md) · [安装与校验](docs/DISTRIBUTION.md) · [Windows 主分支](https://github.com/AlbireoSaya/ORETUBA_Remastered/tree/main)

## 从这里开始

| 你想做什么 | 需要的文件 | 第一步 |
| :--- | :--- | :--- |
| 在 Windows 上玩 | [预览版客户端和四个数据 ZIP](docs/DISTRIBUTION.md) | 五份分别解压到同一新目录，合并 `Wingless` 文件夹后运行 `Wingless.exe`。[玩家指南](docs/PLAYER.md) |
| 改脚本或界面 | 本仓库和解压后的游戏 | [导入运行资源](docs/BUILD.md)，打开 [project.godot](game/project.godot) |
| 在 Android 上玩 | [离线直装版](docs/ANDROID_SINGLE.md)或[轻量版](docs/ANDROID_DOWNLOAD.md)，二选一 | 在 64 位设备上点开 APK 安装。离线版已含全部数据，轻量版首次确认后自动下载 |
| 在 Linux 或 macOS 上试用 | [对应客户端和四个数据 ZIP](docs/DISTRIBUTION.md) | 也可选择完整的 beta1 目录或导入[数据分卷](docs/PORTABLE_DATA.md)。macOS 预览版未经公证 |
| 构建 iPhone 或 iPad 预览版 | [iOS 工程](docs/PORTS.md) 和[数据分卷](docs/PORTABLE_DATA.md) | 先在 Mac 上用 Xcode 构建、签名并安装到设备，再导入数据 |
| 查剧情或做美术 | [剧情包和三份美术包](assets/README.md) · 按需下载 | 用场景名或图像键查找对应的 JSON 和 PNG |

**发行包包含成人内容，新配置默认采用 R18。** 请仅在达到适用年龄后访问。需要全年龄模式时，请先到「系统设置 → 存档与进度 → 内容分级」切换。构建需要[原始 Windows beta1](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1) 的完整目录，预览版 PCK 不能代替原始导入文件。

## 还原开发输入

先按本平台构建指南准备工具。以下为 Windows x64、Python 3.14 上的 PowerShell 示例。把示例中的分支名换成目标平台对应的 `linux`、`macos`、`android` 或 `ios`，数据路径指向原始 beta1 安装目录。

```powershell
git clone --depth 1 --branch android https://github.com/AlbireoSaya/ORETUBA_Remastered.git
cd ORETUBA_Remastered
$env:WINGLESS_DATA = 'D:\Games\我们没有翅膀 重制版'
python -B tools/runtime_inputs.py "$env:WINGLESS_DATA" --apply
.\build.cmd --modified
```

最后一条命令在内存中重建当前工作树并回读资源包。通过后按[平台构建指南](docs/PORTS.md#构建客户端)或[Android 直装说明](docs/ANDROID_SINGLE.md)继续导出。此分支保留了 beta1 发布后的改动。只有原版未修改的基线才使用无参数构建和固定的发行摘要。[编译场景、生成 PCK 和调试原生扩展 →](docs/BUILD.md)

## 测试分支

查看[性能实测与复测方法](docs/PERFORMANCE.md)、[跨平台构建及验收](docs/PORTS.md)和[离线 ZIP 更新设计](docs/UPDATES.md)。更新工具目前提供独立演示，游戏内入口尚未接入。

## 代码地图

| 模块 | 从哪个文件读起 |
| :--- | :--- |
| 启动与标题 | [启动场景](game/formal/title_startup.tscn) · [标题逻辑](game/formal/title_startup.gd) · [启动配置](game/override.cfg) |
| 剧情与分支 | [播放器](game/formal/player.gd) · [执行数据](game/execution_store.gd) · [流程图](game/flowchart/) |
| 画面与声音 | [角色动效](game/motion/) · [对白界面](game/dialogue/) · [影片播放](game/formal/presentation_movie.gd) |
| 存档与鉴赏 | [进度读写](game/formal/player_storage.gd) · [鉴赏界面](game/gallery/) |
| 引擎与工具 | [资源加载](game/fast/) · [C 扩展](native/raster.c) · [封包工具](tools/pack.py) · [开发工具与历史实现](development/) |

## 许可与致谢

项目自有代码、译文、演出、最终采用的美术及本版运行所需的自有原生素材按 [MIT](LICENSE) 开放。未采用的原始素材、完整原始归档和第三方组件有单独的[范围说明](ASSETS_LICENSE.md)与[许可清单](THIRD_PARTY_NOTICES.md)。

独立开发者　[**AlbireoSaya**](https://github.com/AlbireoSaya)

| 类别 | 名称与版本 |
| :--- | :--- |
| 工具 | Codex / ZCode / DeepseekHarness |
| 模型 | GPT-6/6.2/6.3 Astra |
| 模型 | GPT-6.1/6.2 Sol |
| 模型 | DeepseekV3.2/V4/V4.1 Flash |
| 模型 | Deepseek V4 Pro |
| 模型 | GLM-5.2/5.3 Flash |
