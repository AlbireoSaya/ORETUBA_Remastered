"""Install the local recording panel launcher alongside, never into, the one game."""
from paths import *
from stream import FF,PROBE
import re

def emit():
    check_root()
    window=Path(sys.executable).with_name('pythonw.exe')
    panel=HERE/'panel.py'
    cli=HERE/'record.py'
    required=(window,Path(sys.executable),panel,cli,GAME/'Wingless.exe',FF,PROBE)
    assert all(f.is_file() and f.resolve()==f for f in required)
    assert not any(re.search(r'[%!"]',str(f)) for f in required)
    check='\n'.join(f'if not exist "{f}" goto missing' for f in required)
    cmd=f'''@echo off
setlocal
chcp 65001 >nul
{check}
start "" /D "{HERE}" "{window}" -B -X utf8 "{panel}" %*
exit /b %errorlevel%
:missing
echo 当前计算机找不到录制所需的程序或工程。请查看同目录下的并发录制说明。
pause
exit /b 1
'''
    save=LAB/'并发录制.cmd'
    safe_write(save,cmd.replace('\n','\r\n').encode('utf8'))
    guide=readme().replace('@HERE@',str(HERE)).replace('@PYTHON@',sys.executable).replace('@FF@',str(FF.parent))
    doc=LAB/'并发录制说明.md'
    data=guide.encode('utf8')
    if doc.is_file() and doc.read_bytes()!=data:
        assert doc.resolve(True)==doc and doc.stat().st_nlink==1
        prior=doc.read_bytes()
        # The prior instructions remain available with their original release.
        previous=data.replace(MAP_RESUME.encode(),FLOW_RESUME.encode())
        assert prior==previous and sha(prior)=='033ed857b04e9a7d6ef382a171873ffe9f1ca40ce297d5d0b4abc52ca97ba472'
        safe_write(QA/'map/prior-branches'/doc.name,prior)
        temp=doc.with_name(doc.name+'.assembling')
        safe_write(temp,data)
        assert doc.read_bytes()==prior and temp.stat().st_nlink==1
        temp.replace(doc)
    safe_write(doc,data)
    print(save, digest(save),flush=True)

BUDGET='- 体积栏以 MiB 为单位。开录前显示任务上限，录制中显示当前音视频流大小和上限，达到 80% 会以橙色提示。演出中有大量雪花噪点时，文件会增长得较快。录制结束后显示已生成的媒体总大小，包含额外导出的分章。'
PREVIOUS_RESUME='旧版游戏的存档可正常用于游玩，录制接续只认同一发行身份的录制凭据。'
FLOW_RESUME='录制器按原批次的发行凭据复核资料。这次流程图更新保留了上版的剧情、画面和音频数据，可以从更新前的优化版单向接续。例如，选择 common-004 时可沿用 finalnext。其他版本仍需重新录制。'
MAP_RESUME='录制器按原批次的发行凭据复核资料。本版可以接续首次优化版和上次流程图更新版的录制。选择 common-004 时可沿用 finalnext。仅支持已核对版本向前接续，仍会复核母版和存档。'
def readme():
    return r'''# 《我们没有翅膀 重制版》并发录制

直接游玩请双击游戏目录里的 Wingless.exe。双击同级的 **并发录制.cmd** 可打开本机 J1 录制面板。录制工具使用这一份游戏。每路都有独立的桌面、个人目录、存档、画面通道和立体声混音，不占用系统麦克风，也不会修改玩家进度。

## 第一次使用

1. 默认的「两段短试录」各有三句台词，保持两路和自动选择即可。勾选「整段 MP4」可直接用常见播放器预览。
2. 点「读取任务」查看清单。确认后点「开始录制」。录制期间可以使用电脑，尽量给显卡、内存和 E 盘留出余量。
3. 双击任务可打开输出文件夹。每个批次有独立的目录，按序号归档。master.mkv 是母版，view.mp4 是整段观看版。勾选「分章 MP4」后，chapters 文件夹会另外保存每段影片。
4. 「录完当前再停」会让已启动的任务正常录完、校验和导出，余下任务显示「未启动」。「立即停止」会同时通知正在工作的各路退出。两种操作都保留已完成的文件。请等面板显示已停止或已收尾，避免强制结束进程。失败、中止和文件名含 part 的视频均不可当作已校验成品。

## 共通章节与接续

选择「共通章节编号」→「选择章节…」，可按中文名或数字检索，按住 Ctrl 或 Shift 多选。也可以用逗号输入 opening, common-002, common-003。所需的前置任务会被自动补齐，路线排序、选择、剧情起止和存档点沿用原 J1 计划。

- 录制器可设 1 至 8 路。第一次建议两路，独立短任务可用四路。并发数是上限。依赖同一前置成果的后续任务，须等该成果校验通过后才可能并行。等待显存、内存、硬盘或项目测试资源时，实际并发可能更低。
- 录制中的倍速表示最近一次采样期间生成的片长相对于实际用时的比例。0.5× 表示约两秒完成一秒画面。输出始终为每秒 60 帧。资源允许时，已经关掉游戏窗口的任务会在后台合成和校验，此时有空位的独立任务可继续录制。
@BUDGET@
- 用「选择批次…」选中最近一次接续的批次即可追溯它沿用的更早母版。同一面板可点「接上批」使用上次共通录制的结果。分开录制的独立分支可分别加入。每个前置只选一个来源，重复指向同一已验任务会自动合并。请保留原始批次目录。读取时会复核同版游戏标识、录制记录、母版和相关存档，长片校验可能需要一段时间。
- 续录以闭合的任务为单位。已经录完的前置会复用，未完成的任务从它自己的入口重录。旧版游戏的存档可正常用于游玩，录制接续只认同一发行身份的录制凭据。
- 选择「J1 任务清单」可一次载入多个 JSON 任务或索引。只用本项目的全年龄任务，不要把个人存档当作录制种子。

## 画质和空间

录制画面为 1440×1080、每秒 60 帧。每帧对应 800 对 48 kHz 立体声样本。J1 音乐总线使用 70% 的独立增益，语音与音效保持各自的游戏混音。母版保留 32 位 PCM，观看版使用 BT.709 H.264 和 AAC。

| 选项 | 适用情况 |
| --- | --- |
| 自动选择 | 按清单的最大时长选择，90 秒以内用无损 RGB，长任务用高质量 RGB |
| 全程无损 | 适合画面对照，动态画面体积可能很大，须留意清单内的字节上限 |
| 高质量 RGB | H.264 RGB，CRF 10，有轻微损失，适合长篇录制 |
| 逐帧校验 | 逐帧比较截取前后的解码 RGB，另核对捕获前的 PCM。无损直连模式还核对编码前的原始 RGB，耗时更长 |

录制和合成期间，临时流与母版可能短暂并存。正常完成后会回收该任务的临时音视频流。勾选两种 MP4 会同时额外占用空间。建议分批录制，空间不足时保留已完成的批次，留好余量后再接续。任务上的字节上限也会独立生效。

## 怎样判读结果

批次的 batch.json 记录成功、失败、前置阻塞及实际画面并发峰值。任务目录的 receipt.json 记录生效的游戏版本、起止点、台词顺序、输出文件摘要和接续信息。master.json 提供帧数、音频和章节检查。失败时可检查 failure.json 和 engine.log。录制通过表示技术校验完成，正式使用前仍应看听画面、音量、口型、转场和片头片尾。

## 本机命令行

在 PowerShell 中运行以下命令。末行只预览计划，需要录制时删去 --describe。指定 --resume-from 批次名可接续已验批次。

~~~powershell
$record = '@HERE@\record.py'
& '@PYTHON@' -B -X utf8 $record --demo --lanes 2 --deep --mp4
& '@PYTHON@' -B -X utf8 $record --target opening --target common-003 --lanes 2 --segments --describe
~~~

可重复使用 --job 文件路径 或 --target 任务编号，两个入口分开使用。--quality 支持 auto、rgb、lossless。--cold 可禁用录制专用的图形缓存，--relay 可启用兼容的单管道接收。--no-pipeline 会让校验和导出占用录制名额，适合需要降低同时运行任务数的电脑。不要向同名批次追加写入。

本机录制依赖 E 盘游戏、录制辅助目录、X 盘 J1 工程和原有任务数据、已安装的 Python（含 tkinter、psutil、numpy）及下列 FFmpeg 工具。游戏目录本身可独立搬走游玩。移动录制工具或工程后需要相应更新启动路径和发行身份。

- 录制脚本位于 @HERE@
- 编码工具位于 @FF@
'''.replace('@BUDGET@',BUDGET).replace('读取时会复核同版游戏标识','读取时会复核发行版本').replace(PREVIOUS_RESUME,MAP_RESUME)

if __name__=='__main__':emit()
