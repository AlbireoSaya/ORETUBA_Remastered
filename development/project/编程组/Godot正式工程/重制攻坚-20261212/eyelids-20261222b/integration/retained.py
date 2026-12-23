"""List unchanged slots, preserved views of a modified slot, and sampled no-ops."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import checkpoints as c
import inventory as inv
import matrix


def evidence(folder,tag,eyes):
    path=Path(folder)
    assert {p.name for p in path.glob(tag+'-eye*.png')}=={tag+'-eye%02d.png'%(i+1) for i in range(eyes)}
    if path.is_relative_to(b.ROOT):
        path=path.relative_to(b.ROOT)
    return str(path/(tag+'-eye*.png'))


def run(version,emit=False):
    _,delta=a.read(version)
    assert c.digest(c.QA/'baseline.tsv')=='3042a1664ba5953f6d95ff697c73fef1c3cfcd545471e2c5b941c3b945be36aa'
    index={(r['kind'],r['uid'] if r['kind']=='story' else r['picture']):r for r in inv.tsv(c.QA/'baseline.tsv')}
    assert len(index)==556
    all_views=defaultdict(list)
    for kind in ['gallery','story']:
        entries,stats,_=c.count(kind,version,True)
        for key,row in entries.items():
            all_views[row['slot']].append((kind,key,row))
    assert all_views.keys()==inv.ALL
    rows=[['槽位','鉴赏标题','原标签','未变范围','鉴赏状态','剧情保持原处理调用','剧情命中实拍相同调用',
           '保留依据','此前独审观察','未变鉴赏基线实拍','未变剧情基线实拍','本轮未变配置实拍','本轮确有变化剧情调用']]
    intact=[]
    partial=[]
    sampled=[]
    only_gallery=only_story=0
    for slot,records in sorted(all_views.items()):
        unchanged=[(kind,key,it)for kind,key,it in records if not it.get('changed')]
        if not unchanged:
            continue
        changed=[key for kind,key,it in records if it.get('changed') and kind=='story']
        whole=len(unchanged)==len(records)
        (intact if whole else partial).append(slot)
        was_checked=any('job'in it for _,_,it in unchanged)
        name='整槽保持' if whole else '部分入口保持'
        if was_checked:
            sampled.append(slot)
            name+='，有实拍相同配置'
        nodiff=[]
        held=[]
        before={'gallery':set(),'story':set()}
        newer=set()
        gallery='仅呼吸'
        for kind,key,it in records:
            if kind=='gallery':
                gallery=c.status(it)
            if it.get('changed'):
                continue
            marker=index[kind,key]
            assert int(marker['slot'])==slot
            before[kind].add(evidence(marker['folder'],marker['tag'],it['eyes']))
            if 'job'in it:
                assert it['same_boxes'] and not it['changed_eyes']
                newer.add(evidence(c.QA/it['job']/'lids',it['tag'],it['eyes']))
            if kind=='story':
                (nodiff if 'job'in it else held).append(key)
        only_gallery+=bool(before['gallery'])
        only_story+=len(nodiff+held)
        base=matrix.PRIOR_ROWS.get(slot,{})
        observation=base.get('独审观察','')
        if whole and not was_checked:
            assert observation and slot not in delta['slots']
            reason='原闭眼差分与原画笔触' if slot in inv.G and 'paired'in inv.G[slot]['programs'] else '按原画与既有修订保留'
        elif slot==615:
            assert nodiff==['69480'] and changed==['59345']
            reason='修订限制在600宽卡。800宽的69480同属该着色器，13相整帧与各眼12格逐项相同。'
        elif slot==1000:
            assert held==['704036'] and gallery=='定相实拍有变化'
            reason='鉴赏软睑已改。剧情704036为独立卡，颊光稳定，保留原处理。'
        else:
            reason='相同指采样的13个整帧与每眼12格，连续时间上的每个位置未逐点测试。'
        meta=b.mapping[slot]
        rows.append([slot,meta['title'],meta['row']['label'],name,gallery,inv.text(held),inv.text(nodiff),reason,observation,
                     ' | '.join(sorted(before['gallery'])),' | '.join(sorted(before['story'])),' | '.join(sorted(newer)),inv.text(changed)])
    assert set(intact+partial)<=inv.ALL and not set(intact)&set(partial)
    table=b.tsv(rows)
    summary=dict(pack=c.chain(version)[0][3],manifest=c.digest(b.HERE/version/'manifest.json'),table_sha=b.sha(table),
                 baseline_review=matrix.SHA,slot_unchanged=intact,slot_partial=partial,
                 slot_with_identical_sample=sampled,gallery_unchanged=only_gallery,story_unchanged=only_story)
    b.save(c.QROOT/(version+'-保留依据.tsv'),table,emit)
    b.save(c.QROOT/(version+'-保留依据.json'),b.pack(summary),emit)
    print('Preserved slots',intact,'partial',partial,'sampled equal',sampled,'gallery',only_gallery,'story',only_story,b.sha(b.pack(summary)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('--emit',action='store_true')
    run(**vars(parser.parse_args()))
