# 素材与剧本

[返回首页](../README.md)　/　[下载文件](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1)　/　[许可范围](../ASSETS_LICENSE.md)

## 选取下载包

四个可选 ZIP 可独立解压。它们与 Windows 玩家分卷分开提供。若只想修改 GDScript，直接按[构建指南](../docs/BUILD.md)导入玩家版即可。

| 文件 | 内容 | 数量 |
| --- | --- | ---: |
| [剧情与演出](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/beta1/Wingless-beta1-story.zip) | `translations/` 中文译文、`scenario/` 场景与选择、`metadata/` 控制数据 | 1,076 |
| [美术 1](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/beta1/Wingless-beta1-art-1.zip) | 可编辑 PNG | 1,300 |
| [美术 2](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/beta1/Wingless-beta1-art-2.zip) | 可编辑 PNG | 1,264 |
| [美术 3](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/beta1/Wingless-beta1-art-3.zip) | 可编辑 PNG | 348 |

剧情包按场景和字段导出。可先从 `translations/scene_ot.jsonl` 阅读对白，再查 `scenario/r07/catalog.json` 定位执行稿。编辑这些资料不会自动改写游戏的 WDB。

## 从图像键找原图

[图像表](art.tsv)给出 5,438 个对象的尺寸、安装位置、开发路径和下载文件。3,039 张重制美术中有 127 张可在安装目录直接取得，另外 2,912 张按图像键分在三个 ZIP 中。用 PowerShell 查找文件名或摘要前缀，。

```powershell
Import-Csv .\assets\art.tsv -Delimiter "`t" -Encoding UTF8 |
  Where-Object { $_.图像键 -like '0016f718*' } | Format-List
```

结果的「下载文件」列指向美术 1。解压后打开「独立开发路径」对应的 PNG。标有 Windows 的条目请查「对应安装项」。其中 7 个附带对象不单独开放。

## 查找运行数据和重复项

| 清单 | 用途 |
| --- | --- |
| [runtime.tsv](runtime.tsv) | 49,572 条运行记录，含资源键、所在文件、偏移、长度和读取方式。表较大，建议在本地搜索 |
| [development.tsv](development.tsv) | 四个可选 ZIP 中每个文件的相对路径、大小和 SHA-256 |
| [aliases.tsv](aliases.tsv) | 1,772 个复用路径，列出安装文件、包内成员、动效图层或另一份开发文件的位置 |
| [install.json](install.json) · [members.json](members.json) | 7,473 个安装文件和 845 个 PCK 成员的构建基线 |
| [editable.json](editable.json) · [config.json](config.json) | 编辑源与编译结果的映射、项目配置 |
| [runtime-inputs.json](runtime-inputs.json) | 从玩家版恢复工程输入所需的路径、类型和摘要 |

分库声音的偏移和长度只涵盖音频主体，摘要对应拼上共享头之后的完整 Ogg。部分图像需要叠加在指定底图上。请结合「读取办法」和「底图或原键」解释各列。

用 [resolve_alias.py](../tools/resolve_alias.py) 查询复用项。添加 `--output` 时会核对摘要，目标文件必须尚不存在。

```powershell
python -B tools/resolve_alias.py game/fast/archive.idx
python -B tools/resolve_alias.py game/fast/archive.idx --runtime "$env:WINGLESS_DATA" --output .\archive.idx
```

历史制作脚本中的路径和版本号保留了当时的工作环境。[当前构建](../docs/BUILD.md)不依赖旧索引库或六套原始归档。
