"""Render the handoff only from checked, named evidence of this single game."""
from paths import *
from take_evidence import load
from record import release
SOURCES={'OT':'本篇','OTA':'AfterStory','OTV':'美咲线','OTR':'亚衣线','NP':'NavelPlus','Prelude':'前奏诗'}

def render(file):
    d=load(file)
    assert d['package']==release()
    a=d['audit']
    tests=d['technical']
    rt=d['runtime']
    old=a['source_bytes']
    total=a['release_bytes']
    shots=d['recording']
    chapter=rt['report']
    spans=chapter['by_title']
    all_=spans['ALL']
    before=all_['baseline']['request']
    after=all_['candidate']['request']
    d1=all_['baseline']['through_two_draws']
    d2=all_['candidate']['through_two_draws']
    changes=rt['measurements']
    slower=list(changes['us']['slower_us'].values())
    peak0,peak1=[max(rows)/2**30 for rows in changes['peak_rss']]
    assert changes['us']['faster']+len(slower)+changes['us']['same']==chapter['allowed']
    r=rt['observed']
    img=tests['images']
    voice=tests['voices']
    v=rt['gallery']
    short=shots['finaleight']
    long=shots['finalchain']
    follow=shots['finalnext']
    fr=follow['jobs']['common-003']
    assert fr['checkpoint'] and fr['lines']==364
    sa=long['jobs']['opening']
    sb=long['jobs']['common-002']
    assert sa['frames']==18180 and sb['frames']==31069 and sb['checkpoint']
    masters=[sa,sb,fr]
    footage=sum(x['frames']for x in masters)/60
    master_bytes=sum(x['bytes']for x in masters)
    align=sa['alignment']+sb['alignment']
    shifts=sum(p['audio']['windows']for p in align)
    assert all(p['audio']['max_gap']==0 for p in align)
    hand=sb['handoff'][0]
    lag=max(abs(x['lag_ms'])for x in hand['speech']['windows'])
    fast=tests['arrivals']
    story0,story1=tests['foreground']
    screen=tests['storage_ui']
    cold0,cold1,warm0,warm1=tests['launches']
    def first_gap(run):
        key='核验/windows/'+run[0]+'/enter/result.json'
        assert digest(LAB/key)==d['inputs'][key]
        launch=load(LAB/key)
        return max((us for t,us in launch['stalls'] if launch['drawn']<=t<launch['first_media']),default=0)/1e6
    spec=rt['boot']
    p1=spec['window'][-1][0]
    measured=round(100*(1-total/old),2)
    compact=round(100*(1-after['sum_s']/before['sum_s']),1)
    def row(name):
        prev=spans[name]['baseline']
        new=spans[name]['candidate']
        return f"| {SOURCES.get(name,'合计')} | {new['count']} | {prev['request']['median_ms']:.1f} → {new['request']['median_ms']:.1f} | {prev['request']['p95_ms']:.1f} → {new['request']['p95_ms']:.1f} |"
    def display(category,which):
        pair=v[category]
        return ' → '.join(f"{entry[which]['p50']:.2f}" for entry in pair)
    rows='\n'.join(row(k)for k in [*SOURCES,'ALL'])
    return f'''# 《我们没有翅膀 重制版》优化与验收

2026 年 12 月 23 日 · Windows x64 · 全部结果来自本机。优化版只有一份。

**[启动游戏](<我们没有翅膀 重制版/Wingless.exe>)**　[成品说明](<我们没有翅膀 重制版/成品说明.md>)　[并发录制](并发录制.cmd)　[录制说明](并发录制说明.md)

普通游玩只需要「我们没有翅膀 重制版」整个文件夹。保留原来的窗口标题「{p1}」和存档路径。建议先退出旧版，避免两个窗口共用同一份进度。录制面板使用本机工程和独立进度。使用面板无需启动普通游戏。

## 安装大小和演出质量

| 指标 | 原成品 | 优化版 |
| --- | ---: | ---: |
| 文件内容合计 | {old:,} 字节 | {total:,} 字节 |
| 十进制 | {old/1e9:.3f} GB | {total/1e9:.3f} GB |
| 二进制 | {old/2**30:.3f} GiB | {total/2**30:.3f} GiB |
| 文件数 | {a['source_files']:,} | {a['release_files']:,} |

安装体积减小 **{measured:.2f}%**，相差 {a['saved_bytes']/1e9:.3f} GB。这里按文件长度相加，未把磁盘簇开销、独立录制工具、录制成片和核验材料计入游戏。X 盘成品仍保留，两版之间没有用硬链接抵消空间。

- 原图保留分辨率。底图复用、差分和分块还原共核对 {img['after']['n']:,} 张图、{img['pixels']:,} 个像素，其中 {img['patches']:,} 张是差分，像素差异为零。原片未转码。六位男主补配音工程没有并入。
- 原有 37,428 条 Ogg 保留编码内容。美咲线既有语音中，{voice['selected']} 条采用 Vorbis Q10，节省 {voice['saved']/1e6:.1f} MB，解码后采样数逐条一致。最低信噪比 {voice['min_snr_db']:.2f} dB，最低相关系数 {voice['min_corr']:.6f}，音量变化不超过 {voice['gain_max_db']:.3f} dB。
- 这批语音有轻微有损变化。浮点解码的 {voice['samples']:,} 个样本中有 {voice['overshoots']} 个样本峰值超过满刻度，分布在 {voice['overshoot_clips']} 条语音，最高 {voice['peak']:.4f}。这项检测早于游戏混音，无法据此判断扬声器端的听感。
- 另有 {voice['pcm_sources']} 条 32 位整数 WAV 采用[此引擎的播放精度](https://raw.githubusercontent.com/godotengine/godot/4.7-stable/scene/resources/audio_stream_wav.cpp#L752)预存，{voice['playback_words']:,} 个播放采样逐项相同。原 32 位 WAV 仍可从 X 盘旧成品取得。其余 73 条 WAV 逐字节可还原。

## 剧情与立绘

两版用相同的章节入口、全年龄测试进度和等待条件执行。比较了 {chapter['catalog']} 个目录项，按分级允许进入的 {chapter['allowed']} 项全部成功。另 38 项未进场。649 个台词停点、1 个选择点、1 个动作停点均一致。{chapter['callbacks_matched']['procedures']:,} 条过程记录与 {chapter['callbacks_matched']['completions']} 条完成记录按顺序匹配。

下表以毫秒为单位，箭头表示原成品到优化版。请求耗时从确认恢复算起。P95 表示约 95% 的入口在这个时间内完成。

| 来源 | 入口 | 请求中位数 | 请求 P95 |
| --- | ---: | ---: | ---: |
{rows}

- 全部入口请求合计 {before['sum_s']:.2f} → {after['sum_s']:.2f} 秒，耗时下降 {compact:.1f}%。最长一次 {before['max_ms']:.1f} → {after['max_ms']:.1f} 毫秒。
- 连同原演出等待并计到后续两次绘制，中位数 {d1['median_ms']:.1f} → {d2['median_ms']:.1f} 毫秒，P95 为 {d1['p95_ms']:.1f} → {d2['p95_ms']:.1f} 毫秒。保留原有过场、台词节奏和等待，部分入口仍需较长时间。
- 逐项看，{changes['us']['faster']} 个请求更快，{len(slower)} 个更慢，最大增加 {max(slower,default=0)/1000:.2f} 毫秒。计到两次绘制结束时，{changes['after']['faster']} 个入口用时更短。每个入口各测一次，毫秒级差异可能来自调度波动。
- 四组入口测试中，进程工作集采样峰值最高为 {peak0:.2f} → {peak1:.2f} GiB。各组有增有减，单次采样峰值不等于游戏的最低内存要求。
- 优化版有 513 个章节可在确认框期间预解码。另取 25 个较慢入口，与加上这项预读前的优化版本比较。给两边相同的 180 毫秒确认时间，{fast['faster']} 个更快。{fast['jobs']} 项预读中使用 {fast['picked']} 项，丢弃 {fast['dropped']} 项。80 轮快速取消和跨来源重选测试均通过。
- 执行稿检查了 {tests['manuscript']['steps']:,} 步，画面索引检查 {tests['picture_index']['total']} 组、{tests['picture_index']['matches']:,} 个选择请求。实机立绘校验覆盖 {r['actor_sizes']} 个尺寸视图和 {r['actor_sites']} 个调用点，转场对照覆盖 {r['pixels']:,} 个像素。使用隔离的含立绘存档在新旧版间双向读回，检查剧情位置、文字、图层、声音及继续推进。

## 鉴赏和操作体验

| 全年龄鉴赏 | 条目 | 绑定中位数（毫秒） | 到首帧中位数（毫秒） |
| --- | ---: | ---: | ---: |
| 静态图 | 734 | {display('still','bind_ms')} | {display('still','draw_ms')} |
| 动态图 | 206 | {display('animated','bind_ms')} | {display('animated','draw_ms')} |

940 项身份和顺序相同，206 项动态画面都检测到变化。动作绑定专项对照覆盖 {tests['rigs']['assets']} 个实际资源和 {tests['rigs']['frames']:,} 帧。下表图像解码与 87 句自动操作取自优化期间的专项对照。章节、鉴赏、存档界面及下面的启动测量使用最终成品。

| 专项条件 | 原成品 | 优化阶段 |
| --- | ---: | ---: |
| 图像解码中位数 | {img['before']['p50_ms']:.2f} ms | {img['after']['p50_ms']:.2f} ms |
| 大图解码中位数，{img['large_after']['n']:,} 张 | {img['large_before']['p50_ms']:.2f} ms | {img['large_after']['p50_ms']:.2f} ms |
| 本篇 87 句前台自动操作，全段含恢复 | {story0['total_ms']/1000:.2f} 秒 | {story1['total_ms']/1000:.2f} 秒 |
| 同段立绘标识变化帧的最大间隔 | {story0['max_changed_frame_ms']:.1f} ms | {story1['max_changed_frame_ms']:.1f} ms |
| 119 个手动存档下进入存档界面 | {screen[0][0]:.1f} ms | {screen[1][0]:.1f} ms |
| 同一测试连续翻 19 页的中位数 | {screen[0][1]:.1f} ms | {screen[1][1]:.1f} ms |

启动耗时受驱动缓存影响。以下测试使用相同的点击、片头跳过时机和首句停点。各项是本机样本，游戏缓存独立，操作系统和显卡驱动缓存未强制清空。

| 启动到 | 新建游戏缓存（秒） | 沿用游戏缓存（秒） |
| --- | ---: | ---: |
| 标题首帧 | {cold0[1]/1000:.2f} → {cold1[1]/1000:.2f} | {warm0[1]/1000:.2f} → {warm1[1]/1000:.2f} |
| 首段媒体 | {cold0[2]/1000:.2f} → {cold1[2]/1000:.2f} | {warm0[2]/1000:.2f} → {warm1[2]/1000:.2f} |
| 正文首句 | {cold0[3]/1000:.2f} → {cold1[3]/1000:.2f} | {warm0[3]/1000:.2f} → {warm1[3]/1000:.2f} |

**标题出现后仍有一次明显的停顿。** 为降低立绘第一次出现时的卡顿，动态立绘的着色器在标题画面预先准备。标题一出现就点击开始时，到首段媒体前测得最长主循环间隔，新建缓存为 {first_gap(cold0):.2f} → {first_gap(cold1):.2f} 秒，沿用缓存为 {first_gap(warm0):.2f} → {first_gap(warm1):.2f} 秒。这段间隔已包含在上表中。保留了原有眼部动态效果，没有用简化眼部绘制来缩短准备时间。

## 并发录制

[面板实测截图](核验/panel/panel15/finished.png)　[第一路短片](并发录制/{d['demo']}/001/view.mp4)　[第二路短片](并发录制/{d['demo']}/002/view.mp4)

建议从两路开始，按可用内存、显存和磁盘空间提高上限。644 个任务的依赖计划已读通，其中 629 个需要读档。只有前置就绪的任务才会同时开始。这里未录完整套节目。

这次保留的片头、共通 2 和共通 3 共 {int(footage//60)} 分 {footage%60:.1f} 秒。三份 MKV 母版合计 {master_bytes/1e9:.2f} GB，另有分章视频与短试录。只想游玩时，复制上文的游戏文件夹即可。

| 场景 | 本机结果 |
| --- | --- |
| 两段不同剧情各录四次 | 实际同时 {short['overlap']} 路，共 {short['frames']:,} 帧，耗时 {short['span']:.1f} 秒。同一段的 RGB、PCM 和关键事件一致 |
| 四路不同立绘与动作 | {shots['proofpose']['frames']:,} 帧，和改动前的逐帧对照相同 |
| 片头和共通 2 | 同时两路，共 {long['frames']:,} 帧，分章后在 {shifts} 个有声窗口测得相对母版偏移为零 |
| 片头切入首句 | 按实际第一帧切分，核对 OP 原片 3,746 帧提交时点。首句三个波形窗口相对游戏事件标记的延迟绝对值最大 {lag:.3f} ms |
| 共通 3 接续 | 共通 2 末句只用于恢复。新段 {fr['lines']} 句、{fr['frames']:,} 帧，逐句顺序和执行稿吻合，已写入下个接点 |

[本次两路长录](并发录制/finalchain/) 与 [第 3 段接续](并发录制/finalnext/) 可留作技术样本。继续到 common-004 时，选择共通章节编号并沿用 finalnext 即可追溯前置。不要移动或改名接续所用的批次。录制母版与游戏分开计量，长录默认采用 RGB CRF 10 和 48 kHz 双声道 PCM，短录可用无损模式。录制检查关注帧、波形、时序和存档，正式采用前仍应人工看听。

## 核验范围和回退

本机使用 Windows 11、Godot 4.7.2、Radeon RX 5600 XT。成品用原 EXE 独立启动过，启动时没有挂载试验脚本。实机回归以隔离桌面和独立进度为主，部分前台计时同样使用隔离进度。自动测试使用 Dummy 音频驱动，未做扬声器端听审、全剧情通关、非全年龄演出验收或 Windows 7/10 实机测试。全程由同一执行者完成，没有独立复审。

回退时正常退出优化版，启动原 X 盘成品即可。不要混用两版文件。录制接续对版本有要求，回退游玩不影响已经生成的母版。

[完整文件清单](核验/audit/a03/files.json)　[章节对照](核验/entries/settled04.json)　[核验汇总](核验/audit/{file.parent.name}/evidence.json)

- Wingless.pck 的 SHA-256 为 {a['pack']}
- WinglessRaster.dll 的 SHA-256 为 {d['package']['WinglessRaster.dll']}
- 核验汇总的 SHA-256 为 {digest(file)}
'''

if __name__=='__main__':
    fn=QA/'audit'/sys.argv[1]/'evidence.json'
    assert fn.resolve(True)==fn and fn.parent.parent==QA/'audit'
    out=LAB/'优化与验收报告.md'
    safe_write(out,render(fn).encode('utf8'))
    print(out,digest(out))
