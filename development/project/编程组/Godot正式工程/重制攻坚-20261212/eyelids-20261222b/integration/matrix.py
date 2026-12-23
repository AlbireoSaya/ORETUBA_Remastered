"""Produce an auditable register for all 199 slots and the 11 named groups."""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import inventory as inv
import assemble as a
import checkpoints as c

REVIEWS=b.HERE.parent/'reviews'
PRIOR=REVIEWS/'正式05-补查91.tsv'
SHA='4a9372961012ab6222d85fa44d73e6e8e6fdfba99027cbc97b6e96cb81371faf'
assert c.digest(PRIOR)==SHA
PRIOR_ROWS={int(r['槽位']):r for r in inv.tsv(PRIOR)}
assert PRIOR_ROWS.keys()==inv.ALL-inv.DETAIL-inv.SKIN and len(PRIOR_ROWS)==91


def visual_rows(version, require_review, history=None):
    by_slot={}
    evidence={'正式05-补查91.tsv':SHA}
    for rev,delta,receipt,pack in reversed(c.chain(version)):
        tag='sweep'+rev[1:]
        file=REVIEWS/(tag+'-逐图独审.tsv')
        note=REVIEWS/(tag+'-独审.md')
        proof=b.T/'reviews'/(tag+'-实拍核对.json')
        if not require_review and not all(p.exists()for p in (file,note,proof)):
            continue
        rows=inv.tsv(file)
        evidence[file.name]=c.digest(file)
        evidence[note.name]=c.digest(note)
        evidence[str(proof)]=c.digest(proof)
        observed=b.load(proof)
        mh=c.digest(b.HERE/rev/'manifest.json')
        assert observed['manifest']==mh and observed['pack']==pack and observed['pack_delta']==receipt
        assert observed['delta']==c.digest(b.HERE/rev/'delta.json')
        assert observed['incremental']==delta['incremental']['slots']
        text=note.read_text(encoding='utf-8-sig')
        assert mh in text and pack in text and file.name in text
        for kind in ('gallery','story'):
            session=observed[kind]
            root=c.QA/session['job']
            assert c.digest(root/'complete.json')==session['complete']
            assert c.digest(root/'probe.gd')==session['probe'] and c.digest(root/'lids/result.json')==session['result']
            expected={v['slot']if kind=='gallery'else v['use_id']for v in delta['incremental'][kind]}
            logged={v['slot'] for v in session['samples']}if kind=='gallery'else {u for v in session['samples']for u in v['calls']}
            assert len(expected)==session['requested'] and logged==expected
        expected=set(delta['incremental']['slots'])
        seen=set()
        for row in rows:
            slot=int(row['槽位'])
            assert slot not in seen and slot in inv.ALL
            assert (row['鉴赏标题'],row['原标签'])==(b.mapping[slot]['title'],b.mapping[slot]['row']['label'])
            seen.add(slot)
            by_slot[slot]=(rev,row)
            if history is not None:
                history[slot,rev]=row
        if require_review:
            assert expected<=seen,(rev,'review coverage',expected-seen)
    return by_slot,evidence


def ordered(values):
    return ' / '.join(str(x) for x in dict.fromkeys(values) if x)


def use_sets(rows):
    return (sorted(k for k,v in rows.items() if v.get('changed')),
            sorted(k for k,v in rows.items() if 'job' in v and not v.get('changed')),
            sorted(k for k,v in rows.items() if 'job' not in v))


def summarize(version,emit=False,preview=False):
    assert not (preview and emit)
    meta,delta=a.read(version)
    gallery,gstat,_=c.count('gallery',version,True)
    story,sstat,_=c.count('story',version,True)
    charts={item['slot']:item for item in gallery.values()}
    calls={int(uid):item for uid,item in story.items()}
    assert charts.keys()==inv.G.keys() and calls.keys()==inv.S.keys()
    history={}
    review,pins=visual_rows(version,not preview,history)
    table=[['槽位','鉴赏标题','原标签','初始分组','原点名','鉴赏另25','剧情另8','旧表主要检查项','鉴赏模式',
            '鉴赏相对blink05','鉴赏变化眼框','鉴赏实测批次','剧情眨眼调用总数','剧情配置数','剧情定相实拍有变调用',
            '剧情定相实拍相同调用','剧情保留原处理调用','剧情直接取图调用','剧情同配置复用调用','剧情实测批次',
            '当前代码来源','基线独审观察','本轮最近审查版','鉴赏观察','剧情观察','保留依据','遗留与返修','独审结论','鉴赏ID',
            '鉴赏复审版','剧情复审版','各版独审结果']]
    groups={}
    for slot in sorted(inv.ALL):
        mapped=b.mapping[slot]
        visual=charts.get(slot)
        related={uid:calls[uid] for uid in inv.USES.get(slot,[])}
        changed,equal,retained=use_sets(related)
        assert len(changed)+len(equal)+len(retained)==len(related)
        actual=sorted(uid for uid,item in related.items() if 'job' in item and not item['reused'])
        reused=sorted(uid for uid,item in related.items() if item.get('reused'))
        assert len(actual)+len(reused)==len(changed)+len(equal)
        base=PRIOR_ROWS.get(slot,{})
        rev,row=review.get(slot,('',{}))
        owners=delta['owners'].get(str(slot),[])
        gresult=c.status(visual) if visual else '保持仅呼吸'
        gdiff=bool(visual and visual.get('changed'))
        if not preview and owners:
            assert rev,(slot,'changed slot not reviewed')
        gv=visual.get('version','') if visual else ''
        sv=sorted({it['version']for it in related.values() if 'version' in it})
        if not preview:
            assert all((slot,v) in history for v in [gv]+sv if v)
        gvrow=history.get((slot,gv),row)
        story_review=ordered(history.get((slot,v),row).get('剧情观察','') for v in sv) if sv else row.get('剧情观察','')
        track=ordered(v+' '+r['独审结论'] for (s,v),r in history.items() if s==slot)
        table.append([slot,mapped['title'],mapped['row']['label'],inv.group(slot),int(slot in b.named),
                      int(slot in inv.G.keys()-b.flagged),int(slot in inv.EXTRA),
                      inv.INITIAL.get(slot,{}).get('07主要检查项',base.get('检查方向','')),b.modes[slot],
                      gresult,inv.text(visual.get('changed_eyes',[])) if visual else '',
                      visual.get('job',visual['ref_job']) if visual else '',len(related),len(set(map(inv.config,related))),
                      inv.text(changed),inv.text(equal),inv.text(retained),inv.text(actual),inv.text(reused),
                      ordered(v.get('job',v['ref_job']) for v in related.values()),inv.text(owners),base.get('独审观察',''),
                      rev,gvrow.get('鉴赏观察',''),story_review,row.get('保留依据',''),row.get('遗留与返修',''),
                      row.get('独审结论',base.get('检查方向','未收到本轮逐图审查')),mapped['row']['id'],gv,inv.text(sv),track])
        assert len(table[-1])==len(table[0])
        groups[slot]=dict(gallery_changed=gdiff,story_changed=bool(changed),story_uses_changed=len(changed),
                          changed=gdiff or bool(changed), code_scope=bool(owners),review=rev,
                          gallery_sampled=bool(visual and 'job' in visual),story_sampled=bool(actual or reused),
                          equal_scope=bool(owners) and not gdiff and not changed)
    assert len(table)==200
    named=[['槽位','鉴赏标题','原标签','模式','鉴赏相对blink05','剧情实拍有变调用','剧情实拍相同调用','剧情保留调用','总表复核版','备注']]
    for slot in sorted(b.named):
        match=next((r for r in table[1:] if r[0]==slot),None)
        m=b.mapping[slot]
        if match:
            named.append([slot,m['title'],m['row']['label'],b.modes[slot],match[9],match[14],match[15],match[16],
                          match[22],ordered([match[25],match[26],match[27]])])
        else:
            assert b.modes[slot] in ('breath','static') and not any(v=='motion' for _,v in b.uses_by_slot[slot])
            named.append([slot,m['title'],m['row']['label'],b.modes[slot],
                          '保持静态' if b.modes[slot]=='static' else '保持仅呼吸','','','','',inv.INITIAL[slot]['风险和复核点']])
    assert len(named)==24 and len({r[1] for r in named[1:]})==11
    scoped=lambda subset:[s for s in sorted(subset) if s in groups]
    stats={}
    for key,slots in [('all',inv.ALL),('pending108',inv.DETAIL|inv.SKIN),('detail64',inv.DETAIL),('skin44',inv.SKIN),
                      ('previous56',inv.BEFORE),('previous164',b.flagged),('extra_story8',inv.EXTRA),
                      ('extra_gallery25',inv.G.keys()-b.flagged),('extra_story_only4',inv.ALL-inv.G.keys()-inv.EXTRA),
                      ('named23',b.named)]:
        seq=scoped(slots)
        stats[key]=dict(total=len(slots),with_blink=len(seq),**{flag:sum(groups[s][flag] for s in seq)
                         for flag in ('gallery_changed','story_changed','changed','story_uses_changed','code_scope','equal_scope')},
                         unchanged=[s for s in seq if not groups[s]['changed']],
                         no_candidate_capture=[s for s in seq if not groups[s]['gallery_sampled'] and not groups[s]['story_sampled']])
    assert stats['all']['gallery_changed']==gstat['changed_entries']
    assert stats['all']['story_uses_changed']==sstat['changed_entries']
    by_entry={
        'gallery_only':sorted(s for s,v in groups.items() if v['gallery_changed'] and not v['story_changed']),
        'story_only':sorted(s for s,v in groups.items() if v['story_changed'] and not v['gallery_changed']),
        'both':sorted(s for s,v in groups.items() if v['gallery_changed'] and v['story_changed']),
        'neither':stats['all']['unchanged']}
    assert sorted(s for batch in by_entry.values() for s in batch)==sorted(inv.ALL)
    assert len(by_entry['gallery_only'])+len(by_entry['both'])==gstat['changed_entries']
    assert len(by_entry['story_only'])+len(by_entry['both'])==stats['all']['story_changed']
    print('Gallery',gstat)
    print('Story',sstat)
    print('Changed per scope', {k:(r['gallery_changed'],r['story_changed'],r['changed'])for k,r in stats.items()})
    print('Latest review distribution',Counter(v['review'] or 'baseline' for v in groups.values()))
    print('Unchanged',stats['all']['unchanged'])
    if preview:
        return
    checkpoint=c.run(version,emit,True)
    files={version+'-逐槽199.tsv':b.tsv(table),version+'-点名23.tsv':b.tsv(named)}
    for name,blob in files.items():
        b.save(c.QROOT/name,blob,emit)
    output=dict(version=version,manifest=c.digest(b.HERE/version/'manifest.json'),pack=checkpoint['pack'],
                frame_report=b.sha(b.pack(checkpoint)),initial_register=c.digest(c.QROOT/'基线.json'),
                latest_verdict_counts=dict(Counter(v['独审结论'] for _,v in review.values())),
                latest_other_verdicts={s:row['独审结论'] for s,(rev,row) in review.items() if row['独审结论']!='通过'},
                independent=pins,tables={n:b.sha(blob)for n,blob in files.items()},groups=stats,changed_by_entry=by_entry)
    b.save(c.QROOT/(version+'-范围汇总.json'),b.pack(output),emit)
    print('Matrix',b.sha(b.pack(output)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    flags=parser.add_mutually_exclusive_group()
    flags.add_argument('--emit',action='store_true')
    flags.add_argument('--preview',action='store_true')
    summarize(**vars(parser.parse_args()))
