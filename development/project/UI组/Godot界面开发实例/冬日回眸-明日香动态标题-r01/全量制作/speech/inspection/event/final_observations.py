"""Concise final roster. The adjacent detailed ledger preserves all earlier observations."""
from __future__ import annotations
import argparse,hashlib
from collections import Counter
from recheck import H,U,pack,sha,read,records,dump,checked,signed,TAGS,RUNS
from review_temple import prepare
from review_more import review
from series_report import compiled
from candidate_update import verify
from ledger import signed_files

def seal(data):
    return hashlib.sha256(dump([data])).hexdigest()

def capture(version):
    folder,doc,block,shots,meta=signed(version)
    return {item['n']:item for item in shots},dict(signed_files(folder),**meta)

def build(write=False,installed=False):
    revision=18
    checked_run=verify(revision,installed)
    source=read(U/'events-r16.json')
    base=records(U/'events-r16.jsonl')
    assert source['records_sha256']==sha(U/'events-r16.jsonl') and len(base)==242
    assertion,packet=prepare()
    obs={}
    signatures={}
    for group in 'AD':
        findings,digest=review(group,6,assertion)
        signatures[group]=digest
        for r in findings:
            assert r['n'] not in obs
            obs[r['n']]=dict(r,group=group)
    assert set(obs)=={5,6,20,39,58,185}
    signed16,head16=capture(16)
    signed18,head18=capture(18)
    filmed,head19=compiled(19)
    changes=records(H/'compare-16-18.jsonl')
    pairs=read(H/'compare-16-18.json')
    assert pairs['rows']==sha(H/'compare-16-18.jsonl')
    assert set(pairs['eyes'])==set(pairs['peaks'])==set(obs)
    assert set(pairs['identical'])==set(signed18)-set(obs)
    assert set(pairs['common'])==set(signed18)
    assert head16['files']['motion/cg/paper.gdshader']==head18['files']['motion/cg/paper.gdshader']
    assert head18['files']==head19['files']
    out=[]
    for prior in base:
        n=prior['n']
        now=prior['current']
        state=signed18[n] if n in obs else signed16[n]
        assert state['n']==n and state['id']==prior['id'] and state['sha256']==prior['asset_sha256']
        assert not state['failures']
        assert state['exit_rgb']==prior['prior']['exit_rgb']
        for tag in TAGS:
            if tag in ('half','shut') and n in obs:continue
            assert state['frames'][tag]['rgb']==now['frames'][tag]['rgb']
        latest=obs.get(n,now['observation'])
        line={k:prior[k] for k in ('n','id','asset_sha256','mode','static','people','eyes')}
        line.update(old=prior['prior']['observation'],final=latest,
            view_source='eventtrial18' if n in obs else now['review_source'],
            test_source='eventtrial18' if n in obs else 'eventtrial16',tested=list(TAGS),
            test_row_sha256=seal(state),peak_counts={str(x['person']):len(x['peaks']) for x in state['natural']},
            sampled_people=[w['person'] for w in prior['windows']],exit_verified=True,
            detailed_row_sha256=seal(prior))
        assert line['sampled_people']==latest['eyes']
        if prior.get('extra_motion'):
            line['motion_check']=prior['extra_motion']['note']
        if prior.get('r09_watch_reason'):line['earlier_watch_reason']=prior['r09_watch_reason']
        if now['registered_lid']:line['paired_plate']=now['registered_lid']
        if n in obs:
            line['supersedes']=now['observation']
            line['corner_delta']=next(r for r in changes if r['n']==n)
            line['continuous']=[dict(person=0,trial=19,range=[0,29],roi='发际和相邻睫尾',note=latest['note'])]
            assert filmed[n,0]['id']==state['id'] and len(filmed[n,0]['samples'])==30
        elif 'continuous' in prior:
            line['continuous']=[dict(person=s['person'],trial=15,range=[0,29],roi=s['overview'],
                                     native=s['native'],note=s['observed']) for s in prior['continuous']]
        else:line['continuous']=[]
        out.append(line)
    graded=dict(Counter(r['final']['verdict'] for r in out))
    facts=dict(graded=graded,cards=len(out),static=[r['n'] for r in out if r['static']],
        motion=sum(not r['static'] for r in out),multiple=sum(r['people']>=2 for r in out),
        people=sum(r['people'] for r in out),eyes=sum(r['eyes'] for r in out),
        registered_people=sum(len(r['sampled_people']) for r in out),has_lid=sum(bool(r['eyes']) for r in out),
        full_frame_measurements=len(out)*len(TAGS),
        peak_pairs=sum(sum(r['peak_counts'].values()) for r in out),
        adjacent_items=sum(bool(r['continuous']) for r in out),
        adjacent_windows=sum(len(r['continuous']) for r in out),
        latest_from=dict(Counter(r['view_source'] for r in out)),
        concerns={k:[r['n'] for r in out if r['final']['verdict']==k] for k in ('issue','uncertain','watch')})
    assert facts['cards']==242 and facts['motion']==236 and facts['eyes']==419
    assert facts['adjacent_items']==17 and facts['adjacent_windows']==18 and facts['peak_pairs']==442
    assert set(graded)<={'ok','watch'}
    manifest=dict(schema='wings-demo-event-inspection/3',runtime=checked_run,
        previous={'ledger':sha(U/'events-r16.jsonl'),'manifest':sha(U/'events-r16.json')},
        detailed_runs={'eventtrial16':head16,'eventtrial18':head18,'eventtrial19':head19},
        signed_comparison=sha(H/'compare-16-18.json'),corner_navigation=sha(H/f"{packet['label']}-corners.json"),
        changed=sorted(obs),independent=signatures,facts=facts,
        basis='R16 全部 242 项。R18 只换六只眼的发际曲线，十项重测中的其余四项与 R16 八相及自然峰完全相同。其余 236 项沿用 R16 的配置和实拍。',
        limits='各组只复看已登记画面和人物。取样不覆盖连续全片、显示帧率或所有系统；无事件语音和口型测试。')
    for path,data in [(U/'events-r18.jsonl',dump(out)),(U/'events-r18.json',None)]:
        if data is None:
            manifest['records_sha256']=sha(U/'events-r18.jsonl')
            data=dump([manifest])
        if write: print(path.name,checked(path,data))
        else:assert path.read_bytes()==data,path
    print(facts['graded'],facts['latest_from'])
    return out,manifest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--installed',action='store_true')
    args=p.parse_args()
    build(args.write,args.installed)
