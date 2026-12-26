<p align="center">
  <img src="docs/title.svg" width="100%" alt="我们没有翅膀 重制版">
</p>

<p align="center">
  <a href="https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/latest"><strong>下载 Windows 最新版</strong></a>　 · 　<a href="docs/BUILD.md">构建指南</a>　 · 　<a href="assets/README.md">素材索引</a>　 · 　<a href="ASSETS_LICENSE.md">许可范围</a>
</p>

《我们没有翅膀 重制版》是一款用 **Godot 4.7.2** 重制的中文视觉小说。工程将六个来源的剧情、角色动效和影音资源整合到同一个播放器中，支持章节跳转、剧情流程图、进度管理和鉴赏。

## 从这里开始

| 你想做什么 | 需要的文件 | 第一步 |
| :--- | :--- | :--- |
| 玩游戏 | [beta1 的四个 Windows 分卷](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1) · 7.12 GB | 下载全部四卷，放在同一目录。用 7-Zip 从 `.001` 解压，再运行 `Wingless.exe`。[玩家指南](docs/PLAYER.md) |
| 改脚本或界面 | 本仓库和解压后的游戏 | [导入运行资源](docs/BUILD.md)，打开 [project.godot](game/project.godot) |
| 查剧情或做美术 | [剧情包和三份美术包](assets/README.md) · 按需下载 | 用场景名或图像键查找对应的 JSON 和 PNG |

**当前 Windows 版本为 beta1。** 玩家无需安装引擎或另行准备原作。发行包包含成人内容，请仅在达到适用年龄后访问。

## 第一次构建

在 Windows x64 上安装 Python 3.14。以下命令在 PowerShell 中运行，把示例路径换成解压后含 `Wingless.exe` 的目录。

```powershell
git clone --depth 1 https://github.com/AlbireoSaya/ORETUBA_Remastered.git
cd ORETUBA_Remastered
$env:WINGLESS_DATA = 'D:\Games\我们没有翅膀 重制版'
python -B tools/runtime_inputs.py "$env:WINGLESS_DATA" --apply
.\build.cmd --modified
```

当前 `main` 使用 beta1 运行资源，包含选章立绘修复。最后一条命令在内存中重建资源包，预期为 `847 members`、摘要开头 `69e05f9b` 和 `edits 4`。[复现原版 beta1、编译场景和生成 PCK →](docs/BUILD.md)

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
