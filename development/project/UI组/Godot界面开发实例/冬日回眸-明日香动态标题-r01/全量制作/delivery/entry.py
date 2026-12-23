"""Render a local navigation page only for an installed and exercised release."""
from compose import *
from retain import SNAPSHOT,ORIGINAL

def page():
    installed=read(E/'部署.json')
    tag=installed['candidate']['tag']
    root=E/('候选-'+tag)
    stats=read(root/'编目.json')
    proof=read(root/'总表.json')['summary']
    prior=(SNAPSHOT/'当前版本.md.txt').read_text('utf8')
    chapters=prior[prior.index('## 十五景标题'):prior.index('## 版本与记录')].strip()
    chapters=chapters.replace('前五项只显示试演提示','「鉴赏模式」进入立绘和事件 CG，其余剧情入口显示试演提示')
    classroom=prior[prior.index('动作循环，'):prior.index('## 十五景标题')].strip()
    static=proof['cg']['mode'].get('static',0)
    wording=f"其中 {static} 张保留静态原图。" if static else ""
    return f"""# 我们没有翅膀 · 十五景与动态鉴赏

**[启动 Windows 试演](Windows/AsukaMotion.exe)**　[观看 39 秒原速有声演示](证据/全量制作/全量试演.mp4)　[验收范围](证据/全量制作/验收说明.md)

## 从这里开始

| 在标题上 | 可以看到 |
| --- | --- |
| **L** 或点「鉴赏模式」 | {len(stats['actors'])} 人、{stats['portraits']:,} 项立绘与 {stats['cg']} 张普通事件图。再按 **L** 切换两类画面 |
| **U** | 模拟本篇结局，查看能解锁的标题景。关闭试演后清空，不读写正式存档 |
| **0** | 保留的明日香教室演示，包含对嘴、表情、两次换姿 |
| **1–9** | 直接看十五景，自由选景不改变模拟通关情况 |

移动试演时请保留整个 [Windows 文件夹](Windows/)。程序、同名数据包和素材档必须放在一起。试演独立运行，尚未接入故事、真实通关或存档。

## 看人物说话和换姿

按 **L**，再按 **F** 输入 **asu02**，回车选中第一个结果。按 **H** 收起界面，用 **R** 重听明日香的一句原声。按 **Tab** 换姿，用 **← / →** 比较表情。再按 **H** 展开列表，选择另一位人物。

**换姿会保留完整旧姿势 150 毫秒，然后一帧切到新姿势。** 中间不叠图、不淡化、不模糊，也不做肢体过渡。等待时呼吸、眨眼和对嘴继续。暂停后按英文句号，每步 1/60 秒，可以看到第九步直接换姿。

| 鉴赏按键 | 操作 |
| --- | --- |
| **↑ / ↓**、**Q / E**、**C** | 依次换人物、衣装、景别。在事件图页可按人物切换画组 |
| **Tab**、**← / →** | 立绘页换姿、换表情。事件图页换画组、换差分 |
| **PgUp / PgDn**、**A** | 按当前筛选逐项查看，或开关自动轮播 |
| **F** 或 **/** | 搜索人物、原编号、差分。输入时快捷键让位给搜索框，按 **Esc** 退出输入 |
| **H** 或 **回车**、**F11** | 收起或展开选择界面，切换全屏 |
| **B**、**R**、**V** | 试眨眼、重播、开关原声与对嘴。切换同一人物的姿势不会重播语音 |
| **F2**、**F3** | 对照原图、显隐网格 |
| **F4** 或 **空格**、**英文句号** | 暂停或恢复，单步前进 |
| **Esc** | 逐层返回标题 |

{stats['voices']} 人各有一句代表原声。未找到有效原声的冰室保持安静。嘴被遮住或难以可靠定位时，保留原画。当前收录 {stats['cg']} 张事件图。{wording}事件图不另配人物台词。

## 模拟解锁

在 **U** 页用 **↑ / ↓** 选女主角，回车切换她的本篇结局是否已通关。每人通关解锁对应的两景，按 **← / →** 分别查看第一景和第二景。羽田小鸠本篇结局通关后，还能按 **G** 看四人景。也可用鼠标直接点选。

## 保留的明日香教室

按 **0** 进入教室。从头播放时，第 5.15 秒切为扶颌，第 10.15 秒切回背手。独立表情变化用时 230 毫秒。

{classroom}

{chapters}

## 工程与历史

- [本次制作范围](全量制作/制作范围与验收.md)　[可编辑工程](project/project.godot)　[运行文件清单](证据/全量制作/冻结清单.sha256)　[验证材料](证据/全量制作/候选-{tag}/)
- [上一版操作说明](证据/全量制作/更新前文本/当前版本.md.txt)　[明日香直切版验收与历史](证据/明日香直切/验收说明.md)　[上一版清单](证据/明日香直切/冻结清单.sha256)
"""

def write():
    assert sha(S/'当前版本.md')==ORIGINAL and (E/'实包核验.json').is_file() and (E/'验收说明.md').is_file()
    target=T/'current-page.md'
    assert not target.exists() and (S/'当前版本.md').stat().st_nlink==1
    text=page()
    for rel in re.findall(r'\]\(([^)]+)\)',text):
        assert (S/rel).resolve().exists(),rel
    put(target,text.encode('utf8'))
    assert sha(S/'当前版本.md')==ORIGINAL
    os.replace(target,S/'当前版本.md')
    print(sha(S/'当前版本.md'))

if __name__=='__main__':write()

