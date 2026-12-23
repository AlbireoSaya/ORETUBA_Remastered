"""Update the study entry while preserving the original file in the reviewed archive."""
from preserve import *
ENTRY=S/'当前版本.md'
PROPOSAL=U/'入口候选-05.md'
def render(text):
    def once(old,new):
        nonlocal text
        assert text.count(old)==1,old
        text=text.replace(old,new)
    once('[观看 39 秒原速有声演示](证据/全量制作/全量试演.mp4)　[验收范围](证据/全量制作/验收说明.md)',
         '[听三人说话 · 18 秒](证据/口型修订-r03/口型试演.mp4)　[看人物和事件图 · 39 秒](证据/口型修订-r03/全量试演.mp4)　[本版验收范围](证据/口型修订-r03/验收说明.md)')
    once('## 看人物说话和换姿',"""## 看日和子、巴尼Ｄ和牧师说话

按 **L** 进入鉴赏，按 **F** 搜索 **HIY07C**，回车选中玉泉日和子。用同样的方法搜 **BAN01** 看巴尼Ｄ，搜 **BOK01** 看牧师。按 **H** 收起面板可以看大图。

- 搜索后，方向键和 **Tab** 只在当前结果中切换。想保留这张图再换姿，按 **F** 选中搜索词，按退格键清空，再按 **Esc** 退出输入。
- **R** 从头再听。默认只播一遍。鉴赏立绘页按 **T** 循环试听，再按一次关闭。**0** 号教室只循环动作，语音每次进场播一遍，按 **R** 可重听。
- **V** 开关原声和对嘴。面板中原声按钮下沿显示播放进度，播完会提示「再听 R」。
- 录音里的短停顿会收口，整句结束后回到原画表情。牧师第一声后停顿约 1.2 秒，接着还会开口。

18 秒短片依次从第 0、7、15 秒开始播放三个人的完整台词。39 秒演示还可看明日香换姿、亚衣、戴眼镜的日和子和单人、多人事件图。两段都按原速播放。也可以直接查看[原尺寸实机画面](证据/口型修订-r03/实机画面/)。

## 换姿和表情""")
    once('| 鉴赏按键 | 操作 |',"""同一姿势换表情用时 230 毫秒。眉眼等深色线条在中点只换一次，较浅的色调继续过渡。动作不同的两张图按上面的换姿规则处理。

| 鉴赏按键 | 操作 |""")
    once('嘴被遮住或难以可靠定位时，保留原画。','4 张嘴部被遮挡的图保留原画。')
    once('**B**、**R**、**V** | 试眨眼、重播、开关原声与对嘴。','**B**、**R**、**V**、**T** | 试眨眼、重播、开关原声与对嘴、开关循环试听。')
    once('两张实机图取自明日香标志调位版，本次复核十五景的标题和无标题画面均与该版一致。','两张实机图取自明日香标志调位版，供核对标志位置。')
    once('片长 85.5 秒，动作沿用至今。','片长 85.5 秒，供对照早期构图与时序。')
    once('- [本次制作范围](全量制作/制作范围与验收.md)　[可编辑工程](project/project.godot)　[运行文件清单](证据/全量制作/冻结清单.sha256)　[验证材料](证据/全量制作/候选-r2/)',
         """- [本次制作与验收](全量制作/speech/制作与验收.md)　[可编辑工程](project/project.godot)　[运行文件清单](证据/口型修订-r03/冻结清单.sha256)　[上一版回退资料](证据/口型修订-r03/更新前-r2/)
- [旧版 39 秒演示，保留原口型](证据/全量制作/全量试演.mp4)　[旧版验收](证据/全量制作/验收说明.md)　[旧版运行文件清单](证据/全量制作/冻结清单.sha256)　[旧版验证材料](证据/全量制作/候选-r2/)""")
    once('上一版操作说明','明日香直切版操作说明')
    once('上一版清单','明日香直切版清单')
    once('试演独立运行，尚未接入故事、真实通关或存档。','这是独立试演。它不加载正式剧情，不读写本篇通关记录和游戏存档。')
    return text
def draft():
    assert sha(ENTRY)==TEXT_PIN
    b=render(ENTRY.read_text('utf8')).encode('utf8')
    if not PROPOSAL.exists():put(PROPOSAL,b)
    assert PROPOSAL.read_bytes()==b
    print('Proposed',sha(PROPOSAL))
def confirm(pin):
    assert not sys.flags.optimize and guard.app_idle()
    assert sha(PROPOSAL)==pin and sha(ENTRY)==TEXT_PIN and (U/'installation.json').exists()
    assert (U/'installation.json').resolve().is_relative_to(U)
    receipt=read(U/'installation.json')
    assert sha(M/'冻结清单.sha256')==receipt['runtime']
    assert {p.name:sha(p)for p in WIN.iterdir()}==receipt['windows'] and project_source(SRC)==receipt['inputs']
    assert verify()['files']['当前版本.md']==TEXT_PIN
    assert render(ENTRY.read_text('utf8')).encode('utf8')==PROPOSAL.read_bytes()
    files=re.findall(r'\]\(([^)]+)\)',PROPOSAL.read_text('utf8'))
    assert files and all((S/k).exists() and (S/k).resolve().is_relative_to(S) for k in files)
    pending=U/'publish-entry.md'
    assert not pending.exists() and ENTRY.stat().st_nlink==1 and ENTRY.resolve()==ENTRY
    put(pending,PROPOSAL.read_bytes())
    assert sha(pending)==pin and sha(ENTRY)==TEXT_PIN
    os.replace(pending,ENTRY)
    assert sha(ENTRY)==pin
    print('Current entry',pin,'links',len(files))
if __name__=='__main__':draft()

