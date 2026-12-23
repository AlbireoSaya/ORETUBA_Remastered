"""Match authored 60 Hz times against the signed native windows and adjacent captures."""
from __future__ import annotations
from recheck import H,U,native,read,records,sha,checked,dump,signed
import argparse

TIMING={
 (8,0):'内眼角余一小道亮斜线。由半闭进入闭眼时没再看到成块橙带。',
 (11,0):'原画眼泪贴在眼缘，合眼过程保留泪光，复开时未见另一个瞳孔。',
 (47,2):'群像中这里只连续追第三人。上下睑相向时原下睑细线消退，其他人物只按八相和各自峰值复核。',
 (70,0):'斜脸上睫根保留低眉。靠外一段收合较快，未见原来的台阶。',
 (90,0):'镜框高光稳定。发端下仍有小凹口，邻帧没有突然露出另一个完整睑缘。',
 (130,0):'左眼鼻侧保留虹膜和原下眼线。闭合中亮笔出自同构图差分。高倍可见浅色横界。',
 (157,0):'侧脸下缘按原眼角收成弧线。第 7、18 帧原来偏直的白边已退，第 17 帧中段仍有细暗点贴线。蓝鬓发与睫根接处尚有浅明暗界。',
 (160,0):'睫毛与前景刘海分离，眨眼时保留发梢，原画暗色笔触没有新增重影。',
 (180,0):'恢复左眼鼻侧虹膜，内端和原下睑接续，外端没有游离黑三角。闭眼沿用同构图原笔。',
 (211,0):'前排眼尾贴发，收合时未见原肤色块深入侧发。后排另取独立时钟。',
 (211,1):'后排睫尾上方发隙尚有一条细褐线。邻帧未见双上睑或大片断发。',
 (214,0):'原画细眼自然收合。该连续窗只核眼部，手腕和蓝色纸卷另以整幅及 6.4、6.6、6.8 秒等实拍核对。'
}
TEMPLE={
 (5,0):'约第 7 至 18 帧，睫尾下方的深色发际和浅发束之间出现浅色缺口。',
 (6,0):'同方向发丝在闭合峰值留较窄的浅色间隙。与 5 号的眼线位置不同。',
 (20,0):'外眼角暖肤色沿深发线出现突出的斜方边，半闭时已可见。',
 (39,0):'外眼角贴着的细红色发丝在合眼后断开一小段。',
 (58,0):'靠鬓发的一侧闭眼后留浅色方角，上边缘与发丝方向不一致。',
 (185,0):'左眼外侧沿深蓝发际有一个浅肤色小尖角。睫中亮笔来自已登记的闭合原图，应当保留。'
}
PINS={
12:'8443fb6dae97b548eaa319857f91209d97211eead5362a925c2c2734eeeb634a',
13:'20d071a4f9f4d607b92d8719356f75b03631c51fd5cc3c2311d7407bc8d76e00',
15:'a2ebc51a74e094d8df1fcd03dfa3efcdb6603887da8a96e6f50214dd00db4051',
17:'63855262db7435d86ef98b28fe80bafda9cf45d3ae750b312f4249038411ce23'}
def compiled(version):
    path,doc,block,shots,stat=signed(version)
    stem=H/f'series-r{version:02d}.json'
    register=stem.with_suffix('.jsonl')
    if version in PINS:assert sha(stem)==PINS[version]
    summary=read(stem)
    assert all(summary[k]==v for k,v in stat.items())
    assert summary['index']==sha(register) and summary['result']==sha(path/'result.json')
    raw={(r['n'],f['person']):f for r in shots for f in r['film']}
    proofs={}
    for film in records(register):
        key=(film['n'],film['person'])
        assert key not in proofs and key in raw
        assert len(film['samples'])==len(raw[key]['samples'])==30
        assert film['onset']==raw[key]['onset']
        for j,(a,b) in enumerate(zip(film['samples'],raw[key]['samples'],strict=True)):
            assert j==a['tick'] and abs(a['t']-film['onset']-(j-2)/60.)<1e-6
            assert a['rect']==film['window']
            assert all(a[k]==v for k,v in b.items())
            assert doc['records'][a['file'][:-4]]==b
        proofs[key]=film
    assert len(proofs)==len(raw)==summary['films']
    return proofs,dict(summary=sha(stem),**summary)

def report(write=False):
    notes={};signatures={}
    for v in PINS:notes[v],signatures[v]=compiled(v)
    assert set(notes[12])==set(notes[13])==set(notes[15])==set(TIMING)
    assert set(notes[17])==set(TEMPLE)
    assert signatures[15]['files']==signatures[17]['files']==read(H/'eventtrial16.json')['files']
    out=[]
    for key,reason in {**TIMING,**TEMPLE}.items():
        n,person=key;series=(12,13,15) if key in TIMING else (17,)
        item=notes[series[-1]][key]
        r=dict(n=n,id=item['id'],sha256=item['sha256'],person=person,series=series,rect=item['window'],
               onset=item['onset'],count=30,ticks=list(range(30)),observed=reason,timing_changes={})
        if key in TIMING:
            r.update(overview='完整眼窗，缩放查看全部 30 个时刻',native=[7,8,18])
            if n==157:r['native']=[6,7,8,16,17,18,19]
        else:r.update(overview='同一眼窗中的发际局部，原比例 30 个时刻',native=list(range(30)),zoom_two=[2,6,10])
        for before,after in zip(series,series[1:]):
            diff=[]
            for a,b in zip(notes[before][key]['samples'],notes[after][key]['samples'],strict=True):
                assert all(a[k]==b[k] for k in ('tick','t','n','id','person','closure','rect'))
                assert (a['full']==b['full'])==(a['rgb']==b['rgb'])
                if a['rgb']!=b['rgb']:diff.append(a['tick'])
            r['timing_changes'][f'{before}-{after}']=diff
            if before==12:
                assert diff==[i for i in (6,7,8,15,16,17,18,19) if n!=130 or i!=15]
            if before==13:
                assert bool(diff)==(n in (130,157,180))
                if n==157:assert diff==[6,7,17,18,19]
        out.append(r)
    limits='按每秒 60 个动画时刻推进，采样间等待渲染完成。只检查所列眼窗与时刻，不能由此推断显示帧率、端到端流畅度或整库连续播放。'
    archive=dict(runtime=16,series=signatures,limits=limits,people=len(out),items=len({r['n'] for r in out}),
                 seconds_per_tick=1/60,frames=sum(r['count'] for r in out),closure=[s['closure'] for s in notes[15][(157,0)]['samples']])
    if write:
        archive['data']=checked(U/'series-r16.jsonl',dump(out))
        print(archive['data'],checked(U/'series-r16.json',dump([archive])))
    return out,archive

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    report(p.parse_args().write)
