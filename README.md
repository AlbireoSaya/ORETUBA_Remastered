<p align="center">
  <img src="docs/title.svg" width="100%" alt="我们没有翅膀 重制版">
</p>

<p align="center">
  <a href="https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2"><strong>Windows x64 · beta1-preview2 预览页</strong></a>　 · 　<a href="docs/PLAYER.md">玩家指南</a>　 · 　<a href="docs/BUILD.md">构建与打包</a>　 · 　<a href="ASSETS_LICENSE.md">许可范围</a>
</p>

《我们没有翅膀 重制版》是一款用 **Godot 4.7.2** 重制的中文视觉小说。你可以从标题画面进入本篇或「前奏诗」，通过流程图查找章节、查看分歧，在鉴赏模式中重温已解锁的画面、音乐和结局。

> **游戏含成人内容，请仅在达到当地规定年龄后访问。** 首次启动且没有既有设置时，默认为 R18。需要全年龄模式时，请在开始游戏或读档前进入「系统设置 → 存档与进度 → 内容分级」，选择「全年龄」。这项设置不会删除安装目录中的素材。

## 1920 × 1080 高清化测试

本分支默认使用 **宽屏 16:9**。普通背景按镜头等比取景，无法安全裁切的事件图保留完整构图。游戏中可在「系统设置 → 画面 → 画面比例」切回「原画 4:3」。

已有完整 Windows 预览版时，关闭游戏并备份进度和 `Wingless.pck`，只替换本分支生成的同名文件即可。首次安装时，用高清测试客户端配合下方四个共用数据包。下方发布页的标准客户端仍是预览版。

[安装与回退、验收清单、测试范围](docs/HD1080.md)　·　[从源码构建](docs/BUILD.md)

## 在 Windows 上开始游戏

`beta1-preview2` 是跨平台预览版。Windows 首次安装需要以下 **5 个独立 ZIP**。游玩无需安装 Godot 或 Python。

| 用途 | 需要下载的文件 |
| --- | --- |
| Windows x64 程序 | `Wingless-Windows-x64.zip` |
| 共用游戏数据（四份都要） | `Wingless-Data-1.zip`、`Wingless-Data-2.zip`、`Wingless-Data-3.zip`、`Wingless-Data-4.zip` |

1. 新建一个空文件夹，例如 `D:\Games\Preview2`。若玩过旧版，请先退出游戏并[备份存档](docs/PLAYER.md#存档与备份)。
2. 将五个 ZIP **逐个解压到同一个新建的空文件夹**，合并其中的 `Wingless` 目录。解压顺序不限，无需拼接文件。请勿为每个 ZIP 单独建立子目录或覆盖旧版。
3. 打开 `Wingless`，确认 `Wingless.exe`、`Wingless.pck`、`WinglessStory.wdb` 和 `formal_data` 在同一级，然后双击 `Wingless.exe`。

正文中按 **F** 打开流程图，按 **L** 查看台词日志，按 **F5 / F6** 存档或读档。更多操作和进度迁移方法见[玩家指南](docs/PLAYER.md)。

## 预览版已有改动

- 改善启动、流程图、长历史和静态标题界面的表现。见[测试方法及数据](docs/PERFORMANCE.md)。
- 保留已合入的 36 处选章立绘修复。补齐第 162、164 章的内容分级，全年龄模式保留镜前演出。修复音频预读和章节背景音乐恢复。
- [本地 ZIP 更新演示](docs/UPDATES.md)可以试用选包、校验和回退。正式游戏菜单尚未接入。

## 源码与平台

`main` 只维护 Windows 版。其他平台各有长期维护分支，构建和使用说明见 [Linux](https://github.com/AlbireoSaya/ORETUBA_Remastered/tree/linux)、[macOS](https://github.com/AlbireoSaya/ORETUBA_Remastered/tree/macos)、[Android](https://github.com/AlbireoSaya/ORETUBA_Remastered/tree/android) 和 [iOS](https://github.com/AlbireoSaya/ORETUBA_Remastered/tree/ios)。

从源码构建需要[原始 Windows beta1](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1) 运行资源。请按[构建指南](docs/BUILD.md)导入资源、生成 `Wingless.pck` 并测试便携包。预览版的 PCK 无法替代导入时校验的原始文件。

| 模块 | 入口 |
| --- | --- |
| 启动与标题 | [启动场景](game/formal/title_startup.tscn) · [标题逻辑](game/formal/title_startup.gd) · [启动配置](game/override.cfg) |
| 剧情与分支 | [播放器](game/formal/player.gd) · [执行数据](game/execution_store.gd) · [流程图](game/flowchart/) |
| 画面与声音 | [角色动效](game/motion/) · [对白界面](game/dialogue/) · [影片播放](game/formal/presentation_movie.gd) |
| 存档与鉴赏 | [进度读写](game/formal/player_storage.gd) · [鉴赏界面](game/gallery/) |
| 开发工具 | [素材索引](assets/README.md) · [原生扩展](native/raster.c) · [资源封包](tools/pack.py) · [开发工具与历史实现](development/) |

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
