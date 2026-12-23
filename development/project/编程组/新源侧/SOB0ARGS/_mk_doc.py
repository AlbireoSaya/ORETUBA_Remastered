# -*- coding: utf-8 -*-
"""只读：以 位置token映射.tsv + args_promote 的实测结果组装 说明.md。"""
import csv, io, sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TBL = io.open("_table.md", encoding="utf-8").read().rstrip("\n")

DOC = u"""# SOB0 三源「新源侧」实参提列 + 位置 token 展开 · 交付说明

- **Issue**：`ISSUE-20261008-09` ｜ **模块**：`SOB0ARGS` ｜ **角色**：editor（编程组）
- **上游任务书**：`工程\\我们没有翅膀——格雷塔迦露德与柳木原\\编程组\\新源侧\\00_任务书.md` §二 A 层
  （「`ot`/`otr`/`otp`(SOB0) 实参提升与位置 token 展开」）
- **输入（只读）**：`编程组\\SOB0解码\\解出_ot.tsv`（49,741 行）、`解出_otr.tsv`（2,954）、`解出_otp.tsv`（9,595），均 14 列
- **裁判（只读）**：`编程组\\PSV演出\\立绘事件流.tsv`（26,712 行 × 20 列；`cx` 为 1280×720 系）
- **性质**：**只读解析 + 写本模块目录 4 件产物**。未改任何既有文件、未 commit、未回写游戏目录。
- **产物 4 件**：`解出_ot_args.tsv` / `解出_otr_args.tsv` / `解出_otp_args.tsv` / `位置token映射.tsv`
  （★ 2026-10-09 订正，RV-C R9：前 3 件属**已剔出库的可再生中间件**，**本分支（入库副本）里不存在**；
  `--check` 对它们打印 `SKIP`（不算 MISS），要复现请跑一次默认（生成）模式。**入库交付件只有
  `位置token映射.tsv`**，由 `--check` 逐字节守护。）

> **一句话**：把 `evidence` 里 `args=[N:…,S:…]` 的实参向量**逐字升成独立列** `args_json`
> （全库 62,290 条带 `argc` 的行**逐行与 `argc` 对账 0 不符**），并把立绘族控制串里的**方向 token**
> 展开成**档位 + 实测命中率**（核心 8 token 严口径 **240/244 = 0.9836**，逐 token 命中率与反例见 §五）。

---

## 一 产物清单

| 文件 | 内容 | 规模 |
| --- | --- | --- |
| `args_promote.py` | 生成器 + `--check`（严只读幂等）+ `--verify`（验收 V1–V8）+ `--selfcheck-mutate`（变异自证） | 29.5 KB |
| `解出_ot_args.tsv` | `ot` 14 列 + 5 追加列（★ **已剔出库**的可再生中间件，入库副本里可能不存在 ⇒ `--check` 打 `SKIP`） | 49,741 行 / 10,807,288 B |
| `解出_otr_args.tsv` | `otr` 同上（★ 已剔出库） | 2,954 行 / 853,760 B |
| `解出_otp_args.tsv` | `otp` 同上（★ 已剔出库） | 9,595 行 / 2,007,625 B |
| `位置token映射.tsv` | **逐 token 一行**：档位 / map_cx / 粒度 / 严·宽命中率 / 反例（**入库交付件**，`--check` 逐字节守护） | **76 行 / 14,512 B** |
| （侦察用只读探针） | `_probe_families.py`（V 实参画像）、`_probe_dist.py`（token→PSV cx 分布）、`_mk_table.py`（渲染本说明的 token 表） | — |

**行数守恒**：三源输出行数与输入**逐源相等**（49,741 / 2,954 / 9,595），无丢行、无增行。

---

## 二 复跑命令

```bash
cd "<checkout>/工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/新源侧/SOB0ARGS"
# ★ 2026-10-09 修复：工作区根改为多候选解析（不再按固定层数）⇒ 本模块**入库原位可跑**；
#   旧开发位置 `子代理工作区\\ISSUE-20261008-09\\SOB0ARGS\\` = 历史副本，勿用。
#   输入（解出_*.tsv / 立绘事件流.tsv，均被 .gitignore 排除）在真实工作区时会被自动命中（只读）；
#   也可用 `--ws-root <工作区根>` 或环境变量 GRETA_WS_ROOT 显式指定。
python -X utf8 args_promote.py                     # 生成 4 件产物，随后自动跑一次 --check 与 --verify
python -X utf8 args_promote.py --check             # 严格只读幂等复核（不写盘）；缺输入报 INPUT_MISSING/退出码 3
python -X utf8 args_promote.py --verify            # 验收 V1–V8（不写盘；★ 另需本目录已生成 解出_*_args.tsv，缺则报 INPUT_MISSING/退出码 3——先跑第一行默认模式）
python -X utf8 args_promote.py --selfcheck-mutate  # 变异自证：改坏映射表一处，必须 FAIL
python -X utf8 _probe_families.py                  # 侦察：按 V 的实参画像（只读）
python -X utf8 _probe_dist.py                      # 侦察：主 token → PSV cx 分布（只读）
python -X utf8 _mk_table.py                        # 只读：渲染 token 表为 markdown
```

---

## 三 输入与口径（**3 条硬事实，其中第 1 条影响所有下游**）

### 3.1 `evidence` 的 `args=[...]` **不可用非贪婪正则解析**（本批新发现）

`evidence` 里实参向量以 `args=[…] ctrl=…` 的**纯文本**形式存在，但这份文本**不是机器可安全切分的格式**：

1. **串实参可含 `]`**：如 `args=[N:0,N:100,S:],N:0] ctrl=None`（控制串原文就是 `]`）。
   用常见写法 `re.search(r"args=\\[(.*?)\\]", ev)` 会在**第一个** `]` 处截断 ⇒ 实参个数错。
   实测受影响：`ot` 95 行 / `otp` 23 行 / `otr` 8 行。
2. **串实参可含 `,`**：如坐标串 `S:(0,0,1)(400,300,2)`（`0x12E94` 族）⇒ 按 `,` 盲切会多切出实参。
3. **串实参可带尾随空格**：如 `S:_ _ `（**尾随 1 空格**）⇒ 任何 `.strip()` 都会破坏逐字保真。
   实测受影响 25 行（`ot` 4 / `otp` 20 / `otr` 1）。

**本脚本的稳健解法**（写在 `parse_args` / `split_top`）：

- 取 **`args=[` 到 ` ctrl=` 之间的全部内容**（贪婪，不是到第一个 `]`）；
- 按**括号感知的顶层逗号**切分（`(`/`)` 深度 0 的逗号才算分隔）；
- **不 strip**，逐 token 保留原文。

**自证**：对全库 **62,290** 条带 `argc` 的行，**解析出的实参数 == `argc`，0 不符**
（非贪婪正则口径下为 126 行不符）。见 §九 V1/V3。

> ⚠️ **对下游的意义**：任何直接读 `解出_*.tsv` 的 `evidence` 去数实参的代码（含既有探针与
> `decode_sob0.py` 之外的消费方）都应改用本脚本同款口径，否则会在含 `]`／`,`／尾空格的
> 约 126 行上得到错的实参向量。**本批产出的 `args_json` 可作为该向量的权威列。**

### 3.2 立绘族的 **V 号每源本地**，跨源不得搬用

`V` 是 `func_lib.sob` 代码缓冲内的偏移，**每个 build 各自一套**（作品专属 skill §四·补：
「V 空间每 build 组本地」）。实测：

- `ot` 与 `otr` **共用一套**（`otr ⊆ ot`）：`0x1C43C` 在两源分别是 10,578 / 471 行；
- `otp` **另一套**：`ot` 的 CharacterOpen `0x1C43C` 在 `otp` 对应的族是 `0x1A618`（2,079 行）。

故本脚本的注册表**按源分域**（`FAMILY[src][V]`）。判据：`ot` 侧角色来自 `SOB0解码\\说明.md` §5.1
「严口径 V→PSV Tasktype 众数」；`otp` 侧先按**实参形态签名**对齐，再用严口径对拍复核（见 §3.3）。

### 3.3 立绘族注册表（三源）

| 源 | V | 命令角色（依据） | argc | 实参布局 | argmap |
| --- | --- | --- | ---: | --- | --- |
| `ot`/`otr` | `0x1C43C` | **CharacterOpen**（说明§5.1：8,844/8,924 = 99.1%） | 6 | `[未证, 未证, 未证, ms, chr_name, slot]` | `3=ms,4=chr_name,5=slot` |
| `ot`/`otr` | `0x1C5B0` | **CharacterDelete**（346/346 = 100%） | 3 | `[未证, 未证, ms]`（实参恒 `[0,-1,·]`） | `2=ms` |
| `ot`/`otr` | `0x18B74` | **CharacterAction/Move**（70+43） | 4 | `[未证, ms, ctrl, slot]` | `1=ms,2=ctrl,3=slot` |
| `ot`/`otr` | `0x19808` | **CharacterActionEnd**（678 + Wait 207） | 3 | `[未证, 未证, slot]` | `2=slot` |
| `ot`/`otr` | `0x186C8` | **CharacterOpen(chr_in)**（控制串路径 `l<2`→Open 35/36） | 3 | `[未证, ctrl, slot]` | `1=ctrl,2=slot` |
| `ot`/`otr` | `0x10428` | **未定**（说明§5.3 曾记 `bg_anime`，**与任务书归入「立绘族」不一致**，见 §十） | 6 | `[未证,未证,未证,未证, ms, ctrl]` | `4=ms,5=ctrl` |
| `ot`/`otr` | `0x14084` | **未定**（高频；项目既有结论「未定名·高频」，与 `0x17514` 恒相邻） | 3 | `[未证, chr_name, slot]` | `1=chr_name,2=slot` |
| `ot`/`otr` | `0x17514` | **未定**（同上） | 4 | `[未证,未证,未证, slot]` | `3=slot` |
| `otp` | `0x1A618` | **CharacterOpen**（360/363 = 99.2%） | 4 | `[未证, ms, chr_name, slot]` | `1=ms,2=chr_name,3=slot` |
| `otp` | `0x1A970` | **CharacterDelete**（12/12 = 100%） | 1 | `[未证]` | — |
| `otp` | `0x15BAC` | **CharacterAction/Move**（7/7） | 4 | `[未证, ms, ctrl, slot]` | `1=ms,2=ctrl,3=slot` |
| `otp` | `0x16828` | **CharacterActionEnd**（66 + Wait 9） | 3 | `[未证, 未证, slot]` | `2=slot` |
| `otp` | `0x156E8` | **CharacterOpen(chr_in)**（控制串路径 `l<2`/`r>2`） | 4 | `[1, 未证, ctrl, slot]` | `2=ctrl,3=slot` |
| `otp` | `0x11078` | **未定**（`ot` `0x14084` 的对应族，按形态签名 + 角色对拍） | 3 | `[未证, chr_name, slot]` | `1=chr_name,2=slot` |
| `otp` | `0x14534` | **未定**（`ot` `0x17514` 的对应族） | 4 | `[未证,未证,未证, slot]` | `3=slot` |

**核对任务书给出的画像**（逐条复核结论）：

| 任务书表述 | 复核结果 |
| --- | --- |
| `0x1C43C` argc=6 `[0,-1,0/-1,ms,角色名串,槽]` | ✅ 一致（`ot` 10,578 行全 argc=6；pos4 实测 779 个不同角色名） |
| `0x1C5B0` argc=3 `[0,-1,ms]`（退场） | ✅ 一致；**补注**：pos2 实测 ∈ {0,50,100,300,500,800,1000}，**恒**为 ms 量级 |
| `0x18B74` argc=4 `[0,ms,控制串,槽]` | ✅ 一致（pos2 实测 533 个不同控制串） |
| `0x19808` argc=3 `[0,1,槽]` | ✅ 一致（pos0 恒 0、pos1 恒 1） |
| `0x186C8` argc=3 `[flag,控制串,槽]` | ✅ 一致（pos0 实测恒 1；pos1 42 个不同控制串） |
| `0x10428` argc=6 `[0,0,0,0,ms,控制串]` | ✅ 形态一致；**但命令归属存疑**（说明§5.3 记 `bg_anime`） |
| 「位置在 `0x1C43C` 的字符串实参位」 | ❌ **订正**：`0x1C43C` 的字符串位是**角色名**（`KAZ01`…），**不带方向 token**；方向 token 只在 `0x18B74`(pos2) / `0x186C8`(pos1) / `0x10428`(pos5) 三个位置 |
| `l<2` / `r>2` 属 `0x186C8` | ✅ 一致（`l<2` 92、`r>2` 87，另有 `b l<2` 41 / `b r>2` 39） |

---

## 四 输出列义（**19 列** = 原 14 列 + 追加 5 列）

原 14 列**逐列保留**：`scene_id seq op target arg1 arg2 arg3 evidence confidence time_ms time_frame time_family time_conf slot`。

追加列（本批新增，**顺序即表尾顺序**）：

| 列 | 含义 |
| --- | --- |
| `args_json` | **实参向量逐字原文**的 JSON 数组，如 `["N:0","N:4294967295","N:0","N:0","S:KAZ01","N:0"]`。**不 strip、不转型**（`N:` → 无符号 32 位十进制；`S:` → 原串）。非立绘族行**同样填**（全库 62,290 行有实参）。 |
| `argmap` | 实参位语义表（JSON 对象，下标 → 语义名）。**未解的位一律写 `未证`**。**非立绘族行留空**（本批只登记立绘族）。 |
| `dir_token` | 控制串里**第一个方位 token**（长优先：`![clr]` > `[lr]?[<>]\\d+` > `[clr][+-]\\d+` > `<>` > `[clr]` > `[+-]\\d+` > `du` > `_$`）。非带 token 的族 / 无方位串留空。 |
| `x_est` | 该 token **档位代表值 ×1.5**（**1920×1080 系**，与金标 `x1920` 同系）。**只在档位有代表值时填**（像素档 / 部分档位档）；画外、保持、纵向、未证一律留空。 |
| `pos_conf` | 该行位置证据强度（闭集见下）。 |

> ⚠️ **`pos_conf` 是「按 token」而非「按行」**：它取**该行 token 的严口径命中率**分档
> ⇒ 同一 token 的所有行取**同一个** `pos_conf`。它描述「这个 token 的档位可靠不可靠」，
> **不是**「这一行是否命中 PSV」。逐行是否命中见 `位置token映射.tsv` 的反例列。

**`pos_conf` 闭集（9 值）**：

| 值 | 含义 | 三源合计行数 |
| --- | --- | ---: |
| （空） | **非立绘族行**（V 不在注册表） ⇒ 本批不给位置 | 30,979 |
| `no_token` | 立绘族，但该族位置**不由 token 携带**（`0x1C43C`/`0x1C5B0`/`0x19808`/`0x14084`/`0x17514`/`0x1A618`/`0x11078`/`0x14534`/`0x16828`/`0x1A970`） | 27,632 |
| `psv_ok` | 有 token，严口径命中率 **≥ 0.95** | 1,674 |
| `hold` | `_` / `$`＝姿态/动画控制，**无位移** | 1,380 |
| `unsolved` | token 语义**未证**，不预测位置 | 279 |
| `out` | **画外**（`!l` x<0 / `!r` x≥1500），档位＝不等式 | 246 |
| `tier` | 有 token 但**无金标样本**（strict_n=0）⇒ 只给档位 | 54 |
| `vert` | `d` / `u`＝**纵向**，不涉 x | 35 |
| `psv_lo` | 严口径命中率 0.50–0.95 | 7 |
| `psv_bad` | 严口径命中率 < 0.50 | 4 |

**`slot` 列的处理——与任务书「追加 `slot`」的差异（须主代理过目）**：
原表**已有**第 14 列 `slot`（`decode_sob0.SLOT_FAMILY`，只为 `chr_anime` 一族解出）。
本批**不重复追加同名列**（会造成同表两个 `slot` 表头、`DictReader` 静默丢列），
改为**原地扩展**：对原已覆盖的行**逐行不变**（V4 已机检：改动 0），只把其余立绘族的槽位补上。
⇒ 输出为 **19 列**而非 20 列。若主代理要求严格 20 列，加一列 `slot_promoted` 即可（一条命令）。

---

## 五 位置 token 映射表（`位置token映射.tsv` 全文，76 行）

**口径**：

- **严口径**（判别口径）：该 `(scene_id, seq)` 上**带 token 的族**（`0x18B74`/`0x186C8`/`0x10428`/`0x15BAC`/`0x156E8`）
  的 PC 节点**恰 1 个** ∧ 金标该 `(scene_id, seq)` **恰 1 条带 `cx` 的事件** ∧ 该事件 `task_type` **∈ 该 V 的允许集**
  （`Action/Move` 族 → {CharacterMove, CharacterAction}；`chr_in` 族 → {CharacterOpen, CharacterOpenBS}；
  `0x10428` → {SpriteMove, SpriteBS, SpriteBG}）。
- **宽口径**（召回口径）：PC 有 token ∧ 金标该 `(scene_id, seq)` **有 ≥1 条带 `cx` 的事件**，命中＝**任一** `cx` 落在该 token 的判据内。
- **反例**：`严反例`＝严口径未命中数；`宽反例`＝宽口径未命中数。具体 `scene_id:seq` 见 `位置token映射.tsv` 的
  `counterexamples` 列（**严反例排在前**，上限 20 条）。
- 粒度：`像素档`＝档内固定值；`档位`＝档内值域宽；`不等式`＝画外；`保持`／`纵向`／`未证`＝不给 x。

> **宽口径普遍低于严口径不是数据缺陷**：PSV 同一 `(scene_id, seq)` 常有多名角色同时在画面，
> 而 PC 的 token 只描述**一个**立绘 ⇒ 拿「本 seq 全部 `cx`」去要求命中必然被其它角色污染
> （最典型：`l` 宽 50/105 = 0.48、`r` 宽 58/109 = 0.53，而严口径 100%）。**判别口径是严口径。**

""" + TBL + u"""

**核心 8 token 合计（严口径）：240 / 244 = 0.9836。**

**逐条严反例（全表 **8 个 token 行、共 9 条反例**，全部列出）**：
（★ 2026-10-09 订正，RV-C I7：原写「全表只有 8 条」——行数 8、**条数 9**，差在 `+24` 行含 2 条
（`ot_s03_12a:81`、`ot_s03_12a:89`）；`位置token映射.tsv` 的 `ce_strict_n` 合计＝9。）

| token | 反例 `scene_id:seq`（金标 cx） |
| --- | --- |
| `c` | `ot_s04_20a:393`（psv=590） |
| `l<2` | `ot_s03_12h:70`（psv=336） |
| `r>2` | `ot_s04_22b:144`（psv=944） |
| `!r` | `ot_s02_03b:9`（psv=-220） |
| `<5` | `ot_s03_09b:158`（psv=640） |
| `>5` | `ot_s03_09b:164`（psv=640） |
| `+24` | `ot_s03_12a:81`、`ot_s03_12a:89`（均 psv=336） |
| `+26` | `ot_s04_13b:128`（psv=236） |

---

## 六 命中率口径与作品页「41/41」的复核

- 作品专属 skill §四·补 与 `SOB0解码\\说明.md` §5.2 记「方向 token → PSV `:Position.x`
  **严口径 41/41 = 100%**（`!l` 28/28、`c` 6/6、`r` 3/3、`!r` 3/3、`l` 1/1）」。
- **本批复核**（不含 `!c` 的同一 7 个 token）：在**更宽的同族样本**（不再排除多节点 seq）上得到
  **`!l` 58/58、`c` 19/20、`l<2` 65/66、`r>2` 60/61、`r` 6/6、`l` 3/3、`!r` 17/18** ⇒ 合计 **228/232 = 0.9828**。
- **结论**：41/41 **不被推翻**（它是本样本的子集，且本样本用不同口径）；
  但在更宽的严口径样本上**存在 4 个立绘类反例 token（`c` / `l<2` / `r>2` / `!r` 各 1 条）
  + 4 个弱 token 反例 token（`<5` / `>5` 各 1 条、`+24` **2 条**、`+26` 1 条）＝ 8 个 token 行 / **9 条反例**（§五已逐条列出）**，
  **故「100%」应降级表述为「≈98.3%，9 条反例已登记（8 个 token 行）」**。
  （★ 2026-10-09 订正，RV-C I7：原写「4 条立绘类反例 + 4 条弱 token 反例」未区分「token 行数/反例条数」。）
- **`!l → x<0` 复核**：本批 58/58 全部 `<0`（众数 −220，另有 −620/−520/−280）
  ⇒ 与 `资源组\\逆向\\_调研小结_第一波.md` 的「113/114」一致（我这里是另一套样本，零反例）。
- **`!r → x≥1500` 复核**：本批 17/18；**唯一反例 `ot_s02_03b:9`（psv=−220）** ——
  该 seq 金标是**左退场**而 PC 写 `!r`，属**源侧与移植侧方向不一致**的个案，已登记。
- **`<2` / `>2`（不带 `l`/`r` 前缀）与本表 `<N`/`>N`（N≥3）**：值域**明显宽于**固定档
  （`<2` 实测 `236/186/136/86/36/−14`，步长 50）⇒ 只按**档位**用，**不给像素精度**。
- **`otr` 的逐行 `seq` 不可用**（作品专属 skill §四·补、`SOB0解码\\说明.md` §5.1：
  「`otr` 的序数映射在 11/21 场不成立」）⇒ `otr` 贡献的 121 条带 token 行**不做逐行位置依据**，
  其行只按「场级顺序 + 已解 V」使用。`位置token映射.tsv` 的 `count_otr` 列已单列，便于剔除。

---

## 七 位置粒度声明（**不得当像素坐标用**）

**方向 token 给的是「档位」，不是逐像素坐标。** 各档在 PSV 金标上的实测对应：

| 档位 | PSV `cx`（1280 系） | 换算 1920 系 | 实测证据 |
| --- | ---: | ---: | --- |
| 中央 | **640** | 960 | 金标 `cx` 众数 12,187 行；`c`/`!c` 严口径 31/32 |
| 左槽 | **336** | 504 | 金标 2,483 行 |
| 右槽 | **944** | 1416 | 金标 2,347 行 |
| 左外槽 | **236** | 354 | 金标 998 行；`l<2` 65/66 |
| 右外槽 | **1044** | 1566 | 金标 1,015 行；`r>2` 60/61 |
| 画外左 | **不等（x<0）** | — | `!l` 58/58；众数 −220、另有 −620/−520 |
| 画外右 | **不等（x≥1500）** | — | `!r` 17/18；众数 1500，另有 1600/1700/1800/1900 |
| 左半屏 | **不等（x<640）** | — | 裸 `<N`（N≥3）用此档 |
| 右半屏 | **不等（x>640）** | — | 裸 `>N`（N≥3）用此档 |

**「左/右」随同屏人数变化**（作品专属 skill §四·补）：1 人 → 640；2 人 → 336/944；
3 人 → 236/640/1044。⇒ **同一 token 在不同拥挤度下对应不同的槽**，这正是「只能给档位」的根因。
`x_est` 列填的是**上表的档位代表值 ×1.5**；**不是该行立绘的真实像素位置**。

---

## 八 未证清单（**一律不猜**）

| # | 未证项 | 范围 | 证据 / 卡点 |
| --- | --- | --- | --- |
| 1 | `0x1C43C` 实参 pos0 / pos1 / pos2 | `ot` 10,578 + `otr` 471 行 | 值域窄（pos0 ∈{0}、pos1 恒 −1、pos2 ∈{0,−1}）但**无判别力**，不给名 |
| 2 | `0x1C5B0` 实参 pos0 / pos1 | `ot` 597 + `otr` 47 行 | pos1 恒 −1（哨兵）；pos0 恒 0，语义未证 |
| 3 | `0x18B74` 实参 pos0 | 2,267 + 96 行 | 恒 0，语义未证 |
| 4 | `0x19808` 实参 pos0 / pos1 | 2,161 + 95 行 | 恒 0 / 恒 1，语义未证 |
| 5 | `0x186C8` 实参 **pos0** | 337 + 25 行 | **任务书点名**：实测恒 1，无判别力 |
| 6 | `0x10428` 实参 pos0–pos3 | 119 + 7 行 | 恒 0；且该族命令归属本身未定（§3.3） |
| 7 | `0x14084` / `0x17514` / `otp` `0x11078` / `0x14534` 的**命令名** | `ot` 8,359 + `otr` 458 + `otp` 1,913 行 | 项目既有结论「未定名·高频」（`SOB0解码\\落地_说明.md` §292–293：与 `Tag` 等全覆盖型 type 高度共现，无鉴别力）。本批**只给实参位形态，不给命令名**（★ 2026-10-09 订正：原写 `落地_说明.md` 未带目录，实际文件在 `编程组\\SOB0解码\\落地_说明.md`） |
| 8 | `<N` / `>N`（**N≥3**，合计 136 行）与 `l<N` / `r>N`（N≥3，合计 32 行）的**数字语义** | 168 行 | 样本 ≤6 且值域混合（`l<3`→236/184/186；`r>3`→1094；`r>4`→1144）；**只按箭头给档位**，不推公式 |
| 9 | 裸 `<` / `>`（**不带数字**） | 92 + 12 行 | 实测出现在**多步转场序列**里（`<> <3 <2 b >5`、`<_ >_ <_ >_`、`+ <> + <> +`）⇒ 是**步记号**，**不给方向档**（本批修正：不得当「左半屏/右半屏」用） |
| 10 | `l>N` / `r<N` 两个形态 | 16 + 9 行 | 与 `l<N`/`r>N` 方向相反或组合，样本 1–3，语义未证 |
| 11 | `(无方位)` 控制串 | 150 行 | 控制串内**无任何方位字符** ⇒ 不预测 |
| 12 | `0x1A970`（`otp` 退场）实参 pos0 | 101 行 | 值域 {0, 500} ⇒ 可能是 ms，但**样本 1 条**，不写 `ms` |

---

## 九 验收（**真实输出**）

### 9.1 生成

```
$ python -X utf8 args_promote.py
WROTE 4 files:
   E:\\...\\SOB0ARGS\\解出_ot_args.tsv  (10807288 bytes)
   E:\\...\\SOB0ARGS\\解出_otr_args.tsv  (853760 bytes)
   E:\\...\\SOB0ARGS\\解出_otp_args.tsv  (2007625 bytes)
   E:\\...\\SOB0ARGS\\位置token映射.tsv  (14512 bytes)

== CHECK ==
  OK       解出_ot_args.tsv           10807288 bytes  sha256=709397d4cfbbb46c
  OK       解出_otr_args.tsv           853760 bytes  sha256=740cb6eb2a07f04f
  OK       解出_otp_args.tsv          2007625 bytes  sha256=2c0fb2daf5e9f4a7
  OK       位置token映射.tsv              14512 bytes  sha256=accc75de025b2e52
ALL_PASS=True  files=4  diff_files=0
READONLY=True（本模式不写任何文件）
```
（★ 2026-10-09 注：上表是**旧开发位置**（4 件齐全）的原始输出；在**入库副本**里前 3 件已被剔出库，
`--check` 对它们打印 `SKIP`，只守护 `位置token映射.tsv`——该件 sha256 两处逐字节相同 `accc75de025b2e52`。）

### 9.2 `--check` 幂等（**连跑两次，均为只读**）

```
$ python -X utf8 args_promote.py --check        # 第 1 次
== CHECK ==
  OK       解出_ot_args.tsv           10807288 bytes  sha256=709397d4cfbbb46c
  OK       解出_otr_args.tsv           853760 bytes  sha256=740cb6eb2a07f04f
  OK       解出_otp_args.tsv          2007625 bytes  sha256=2c0fb2daf5e9f4a7
  OK       位置token映射.tsv              14512 bytes  sha256=accc75de025b2e52
ALL_PASS=True  files=4  diff_files=0
READONLY=True（本模式不写任何文件）
EXIT=0

$ python -X utf8 args_promote.py --check        # 第 2 次（结果逐字节相同）
== CHECK ==
  OK       解出_ot_args.tsv           10807288 bytes  sha256=709397d4cfbbb46c
  OK       解出_otr_args.tsv           853760 bytes  sha256=740cb6eb2a07f04f
  OK       解出_otp_args.tsv          2007625 bytes  sha256=2c0fb2daf5e9f4a7
  OK       位置token映射.tsv              14512 bytes  sha256=accc75de025b2e52
ALL_PASS=True  files=4  diff_files=0
READONLY=True（本模式不写任何文件）
EXIT=0
```

### 9.3 验收 V1–V8（`--verify`，只读；**前置＝本目录已生成 `解出_*_args.tsv`**，缺则 `INPUT_MISSING`/退出码 3）

```
$ python -X utf8 args_promote.py --verify
== VERIFY（严格只读）==
  V1/V3 ot   全库  49741 行 差异 0 ｜ 抽样 200 行(seed=20261008) 差异 0  → PASS
  V1/V3 otr  全库   2954 行 差异 0 ｜ 抽样 200 行(seed=20261008) 差异 0  → PASS
  V1/V3 otp  全库   9595 行 差异 0 ｜ 抽样 200 行(seed=20261008) 差异 0  → PASS
  V2  ot   列数 19（原 14 + 追加 5）表头一致 → PASS
  V2  otr  列数 19（原 14 + 追加 5）表头一致 → PASS
  V2  otp  列数 19（原 14 + 追加 5）表头一致 → PASS
  V4  ot   原 slot 非空行的值被改动：0 → PASS
  V4  otr  原 slot 非空行的值被改动：0 → PASS
  V4  otp  原 slot 非空行的值被改动：0 → PASS
  V5  ot   立绘族行数 期望 24418 实得 24418 → PASS
  V5  otr  立绘族行数 期望 1199 实得 1199 → PASS
  V5  otp  立绘族行数 期望 5694 实得 5694 → PASS
  V6  位置token映射.tsv 76 行 自洽违规 0 → PASS
  V7  ot   逐行列数：49741 行，列数异常 0 → PASS
  V7  otr  逐行列数：2954 行，列数异常 0 → PASS
  V7  otp  逐行列数：9595 行，列数异常 0 → PASS
  V8  READONLY=True（--verify 不写任何文件）
ALL_PASS=True
```

**判据说明**：
- **V1/V3**：`args_json`（JSON 解析后按 `,` 重连）**逐行等于** `evidence` 里 `args=[` 到 ` ctrl=` 之间的原文；
  **全库 62,290 行差异 0**，并按固定 `seed=20261008` **随机抽 200 行**再核一次，差异 0。
- **V2**：表头前 14 列逐字等于输入 14 列，总列数 19。
- **V4**：原表 `slot` 非空的行，新表 `slot` **逐行不变**（证明「原地扩展」没改原值）。
- **V5**：新表 `argmap` 非空的行数 == 注册表 V 在输入里的行数和（立绘族行不丢不增）。
- **V6**：token 表每行 `strict_hit ≤ strict_n`、`loose_hit ≤ loose_n`、token 非空。
- **V7**：逐行 TAB 计数 == 18（19 列），证明无串列、无破行。

### 9.4 变异自证（**两种改坏方式都必须 FAIL**）

**（a）改坏内置映射表一处（`--selfcheck-mutate`，只读）**：

```
$ python -X utf8 args_promote.py --selfcheck-mutate
== CHECK(MUTATE: 映射表 l(左槽)=336 → 9999) ==
  DIFF     解出_ot_args.tsv           112 行不一致
  DIFF     解出_otr_args.tsv          4 行不一致
  DIFF     解出_otp_args.tsv          39 行不一致
  DIFF     位置token映射.tsv            1 行不一致
ALL_PASS=False  files=4  diff_files=4
READONLY=True（本模式不写任何文件）
MUTATE_SELFTEST=PASS（期望 False）
EXIT=0
```

**（b）改坏磁盘上的映射表一处（`位置token映射.tsv` 的 `l<2` 行 `map_cx1280` 236 → 9999）**：

```
$ python -X utf8 -c "...把 位置token映射.tsv 的 l<2 行 map_cx1280 236 改成 9999..."
MUTATED on-disk 位置token映射.tsv: l<2 map_cx1280 236 -> 9999

$ python -X utf8 args_promote.py --check
== CHECK ==
  OK       解出_ot_args.tsv           10807288 bytes  sha256=709397d4cfbbb46c
  OK       解出_otr_args.tsv           853760 bytes  sha256=740cb6eb2a07f04f
  OK       解出_otp_args.tsv          2007625 bytes  sha256=2c0fb2daf5e9f4a7
  DIFF     位置token映射.tsv            1 行不一致
ALL_PASS=False  files=4  diff_files=1
READONLY=True（本模式不写任何文件）
EXIT=1

$ cp _bak_map.tsv 位置token映射.tsv && rm _bak_map.tsv   # 还原
$ python -X utf8 args_promote.py --check
  OK       位置token映射.tsv              14512 bytes  sha256=accc75de025b2e52
ALL_PASS=True  files=4  diff_files=0
READONLY=True（本模式不写任何文件）
```

⇒ **`--check` 有牙齿**：内置映射与磁盘产物任一处被改坏都会 FAIL。

### 9.5 行样例（**取自真实产物**，逐字核对）

**`0x1C43C`（CharacterOpen，位置不由 token 携带）**
```
ot_s01_02a seq33 op=other arg3=V=0x1C43C
  evidence : script=s01_02a; SOB0 node code#1835 V=0x1C43C k=24 argc=6 args=[N:0,N:4294967295,N:0,N:0,S:KAZ01,N:0] ctrl=None
  args_json: ["N:0","N:4294967295","N:0","N:0","S:KAZ01","N:0"]
  argmap   : {"0":"未证","1":"未证","2":"未证","3":"ms","4":"chr_name","5":"slot"}
  slot=0  dir_token=  x_est=  pos_conf=no_token
```
**`0x186C8`（chr_in，带方向 token，`pos_conf=psv_ok`）**
```
ot_s01_14b seq118 arg3=V=0x186C8
  evidence : script=s01_14b; SOB0 node code#4691 V=0x186C8 k=12 argc=3 args=[N:1,S:l<2,N:0] ctrl='l<2'
  args_json: ["N:1","S:l<2","N:0"]
  argmap   : {"0":"未证","1":"ctrl","2":"slot"}
  slot=0  dir_token=l<2  x_est=354  pos_conf=psv_ok
```

**`0x18B74`（chr_anime，带方向 token）** — 同 seq 另有 `l<2` 的**宽口径反例**（见 `位置token映射.tsv`）：
```
ot_s02_03g seq263
  V=0x18B74  args=["N:0","N:300","S:l<2_","N:0"]  slot=0 dir_token=l<2 x_est=354 pos_conf=psv_ok
  V=0x19808  args=["N:0","N:1","N:0"]             slot=0 dir_token=     pos_conf=no_token
  V=0x1C43C  args=[...,"S:ERI03I","N:1"]          slot=1 dir_token=     pos_conf=no_token
  该 seq 金标 cx=640 ⇒ `l<2` 判据（band 236 以下）未命中，属**宽口径反例**；
  但 `l<2` 的**全库严口径 65/66** 仍 ⇒ 该行 `pos_conf=psv_ok`（按 token 分档，见 §四注）。
```

**`0x10428`（token 为纵向）**
```
ot_s01_02b seq8 arg3=V=0x10428
  args_json: ["N:0","N:0","N:0","N:0","N:1000","S:d"]
  argmap   : {"0":"未证","1":"未证","2":"未证","3":"未证","4":"ms","5":"ctrl"}
  dir_token=d  x_est=  pos_conf=vert
```
**`0x14084`（未定族，仍给实参位形态）**
```
ot_s01_14b seq118 arg3=V=0x14084
  args_json: ["N:1","S:MAS01","N:2"]
  argmap   : {"0":"未证","1":"chr_name","2":"slot"}
  slot=2  dir_token=  x_est=  pos_conf=no_token
```

---

## 十 边界与需裁决点

1. **列数 19 而非 20**（§四末）：因原表已有 `slot` 列，本批**原地扩展**而不重复追加同名列。
   如主代理要求严格按「14 + 6」出 20 列，加 `slot_promoted` 一列即可（改一行）。
2. **`0x10428` 是否算「立绘族」**：任务书把它列入立绘族，而项目文档
   （`SOB0解码\\说明.md` §5.3）记它是 `bg_anime`（背景动画），且其 PSV 角色是 `SpriteMove` 族、
   token 以 `d`/`u`（纵向）为主。本批**照任务书纳入**，但在 `role` 与 `argmap` 中如实标「未定」。
   **请裁决**：保留在立绘族、还是移出。
3. **`0x14084` / `0x17514` 及其 `otp` 对应族**：项目既有结论为**未定名·高频**，
   本批**未给命令名**，只给实参位形态（`chr_name` / `slot` 是**数据层观测**，不是语义猜测）。
   若需命令名，须另派定名任务（任务书 §五.2 已列为已知风险）。
4. **`otr` 计入 token 统计**：`otr` 的逐行 `seq` 已知不可靠（11/21 场），其 121 条带 token 行的
   对拍结果**污染极小但非零**。`位置token映射.tsv` 已单列 `count_otr` 以便剔除。
   **建议**：下游若只用 `ot`/`otp`，按 `count_ot` / `count_otp` 复算即可。
5. **「100%」应降级为「≈98.3%，9 条反例（8 个 token 行）」**（§六）：建议把作品专属 skill §四·补
   与 `SOB0解码\\说明.md` §5.2 的表述**由主代理增量更新**（本批不改既有文件）。
6. **`args_json` 的语义**：本批刻意做成**逐字原文**（不做类型化/符号化），
   以便「与 `evidence` 逐行一致」这条验收**可机检**。若下游想要类型化（`{"t":"N","v":0}`），
   那是另一个转换，不在本批。
7. **未覆盖**：本批**不含**层序（Priority）、时长在非登记族上的取值、`0x12E94` 等非立绘族的
   实参语义；也**未**改 `decode_sob0.py` 的 `evidence` 生成侧（§3.1 的解析陷阱仍留在源头，
   下游须用本脚本口径或等源头修）。
8. **未实测项**：全部结论来自**并集口径的静态解析 + PSV 金标对拍**，**未实机运行**；
   `x_est` 是**档位代表值**，**不是该行的真实渲染坐标**。
"""

io.open("说明.md", "w", encoding="utf-8", newline="").write(DOC)
print("wrote 说明.md  %d bytes" % len(DOC.encode("utf-8")))
