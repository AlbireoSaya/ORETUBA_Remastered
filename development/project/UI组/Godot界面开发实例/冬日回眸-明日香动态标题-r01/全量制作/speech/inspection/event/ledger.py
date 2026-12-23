"""Compile evidence only, without reading a raw game resource or altering a source asset.
Use --prepare to check the fixed baseline, --machine for candidate telemetry, and
the default mode once all changed frames have their assigned review.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from agenda import BROWSER
from evidence import (U,H,P,RUNS,MASTER,PINS,NAV,ORDER,ASSET,BASE,GUARD,PRIOR,
                      OLD_PROBES,pack,guard_result,sha,records,read,dump,checked)
from recheck import PREV,BLOCKS,sight,signed,baseline,TAGS
from review_plan import check_evidence,reviews,generate
from roll import LABEL

GEOMETRY='33d6bdbe27ff955e72aebf81e9527082997875eb06ab68cc6f30555853715272'
STRESS='d3d9661ef53422076f48bcd4bbf1365a1538fa773931a76a2feb5a965a671112'
PAPER='ea8805cf438fe65c6d8834c132371a7dadaa03be349a614409ea5d79f06a38f0'
STRAIN={
    85:([129,367,327,302],'侧发与外套边线连续。筷子和握持处未见松脱。'),
    165:([227,269,327,302],'左侧发梢在外缘轻动。书刊、手掌与背景直线未见局部扭折。'),
    211:([479,737,327,302],'发尾贴近袖口，刮刀经过手指与碗，未见接触点断开。'),
    214:([260,164,505,355],'蓝色纸卷原先在手腕上方弯折。修订后卷口、卷边与握持点同步移动，鼻尖和门框有轻微重采样差异。'),
}
PHASES=['art','early','before','peak','after','later']


def signed_files(path):
    outcome=guard_result(path)
    return {'result.json':outcome,**{s:sha(path/s) for s in ('actual.json','probe.json','godot.log')}}


def inputs():
    rows,cards,_=pack()
    old=sight(rows)
    refs=baseline()
    archive={'baseline':BASE,'asset_bundle':ASSET,'guard':GUARD,'order':ORDER,
             'cg_index':PINS[MASTER],'catalog':PINS[BROWSER],'agenda':sha(NAV),
             'release_prior':PRIOR,'old_probe_list':OLD_PROBES,
             'old_sight':PREV,'baseline_runs':{},'isolated_runs':{}}
    images=0; checks={}
    for no in range(1,6):
        label=f'events{no:02d}'
        info=read(H/(label+'.json'))
        entries=H/(label+'.jsonl')
        current=signed_files(RUNS/label)
        current['event.jsonl']=sha(RUNS/label/'event.jsonl')
        assert all(v==current[k] for k,v in info['inputs'].items())
        assert info['run']==label and sha(entries)==info['output']
        current.update(n=info['count'],native_frames=info['shots'],bytes_png=info['png_bytes'],
                       data_sha256=info['output'],summary_sha256=sha(H/(label+'.json')),
                       renderer=info['renderer'],packed=info['packed'])
        archive['baseline_runs'][label]=current
        images+=info['shots']
        for z in records(entries):
            q=rows[z['n']-1]
            for field in ('n','id','people','eyes'): assert q[field]==z[field]
            assert list(q['tags'])==z['tags']
            assert z['n'] not in checks and z['independent'] and not z.get('outside_fit',0)
            for name in PRIOR:
                if name in z['history']: assert z['history'][name]==[True,True]
            if q['eyes']:
                for phase in ('half','shut'):
                    assert z[phase]['outside_single']==z[phase]['outside']==0
                    assert min(z[phase]['windows'])>0
            checks[q['n']]=z
    assert len(checks)==242 and images==1066
    for path,digest in ((H/'mesh.jsonl',GEOMETRY),(H/'stress.json',STRESS),(H/'paper.json',PAPER)):
        assert sha(path)==digest
        archive[path.name]=digest
    grids={z['n']:z for z in records(H/'mesh.jsonl')}
    assert all(grids[q['n']]['id']==q['id'] for q in rows)
    for info in grids.values():
        if info['mode']=='motion':
            assert info['edge_normal']==0 and info['area'][0]>0
            assert all(p[2]==0 for p in info['fixed'])
    for label in ['eventstress01','eventtrial01','eventtrial02','eventtrial03','eventtrial04','eventtrial05','eventtrial06','eventtrial08']:
        archive['isolated_runs'][label]=signed_files(RUNS/label)
    # Negative control. The failed compilation is kept in its own folder.
    # Its viewport files must not be used even if individual hashes match.
    bad=RUNS/'eventtrial07'
    try: guard_result(bad)
    except AssertionError: pass
    else: raise AssertionError('Unsuccessful trial was accepted')
    rejected=read(bad/'result.json')
    assert rejected['errors'] and rejected['terminal']['returncode']!=0
    archive['rejected']={'eventtrial07':dict(result=sha(bad/'result.json'),exit=rejected['terminal']['returncode'],
                                                errors=len(rejected['errors']),used_frames=0)}
    return rows,old,refs,archive,checks,grids


def old_projection(q,record,notes,checks):
    n=q['n']
    z=notes[n]
    observation={k:z[k] for k in ('group','seen','eyes','verdict','note','rect') if k in z}
    if n==214: observation['note']=observation['note'].replace('话筒','蓝色纸卷')
    return dict(run=checks['run'],history=checks['history'],observation=observation,
                phase_rgb={t:record['frames'][t]['rgb'] for t in TAGS},
                png={t:record['frames'][t]['png'] for t in q['tags']},
                exit_rgb=record['exit_rgb'],phase_shoulder=checks['shoulder'],
                changed_low_high=checks.get('low_high_rgb',0),outside_fit=checks.get('outside_fit',0),
                edge_pixels=checks.get('edge_1px',0),margin=checks['margin'])


def current_projection(q,record,result,observation):
    frames={}
    for tag in TAGS:
        f=record['frames'][tag]
        obj=dict(rgb=f['rgb'],old_pixels=f['reuse'])
        if 'windows' in f:
            obj['eye_windows']=[{k:v[k] for k in ('person','rect','file','png','rgb')} for v in f['windows']]
        if 'file' in f: obj.update(file=f['file'],png=f['png'])
        frames[tag]=obj
    motion={t:result[t] for t in ('half','shut') if t in result}
    if not observation:
        verdict='pending'
    else: verdict=observation['verdict']
    if not result['changed']: scope='unchanged'
    elif result['full']: scope='full_and_eyes'
    else: scope='eyes_only'
    return dict(adjudication=verdict,scope=scope,observation=observation,
                registered_lid=record.get('lid_reference',''),extra_read_us=record.get('lid_us',0),
                changed=result['changed'],motion=motion,natural_peaks=record['natural'],exit_rgb=record['exit_rgb'],
                outside_eyes=result['outside_eyes'],unexpected=result['unexpected'],frames=frames)


def compile_record(no,machine_only=False,run=None):
    rows,old,refs,archive,checks,grids=inputs()
    plan,signature=generate(no,False,run)
    label=signature['label']
    path=H/(label+'.json')
    directions=H/(label+'.jsonl')
    assert read(path)==dict(signature,directions=sha(directions))
    assert directions.read_bytes()==dump(plan)
    _,_,current,summary,measured,_=check_evidence(no,run)
    base=RUNS/summary['label']
    archive['current']={**signed_files(base),'event.jsonl':summary['manifest'],'data_sha256':summary['review_sha256'],
                        'helper':summary['probe'],'runtime':summary['files'],'label':label,
                        'guide':sha(path),'directions':sha(directions),'inputs':sha(U/'revisions'/f'{no:02d}'/'corrections.json')}
    archive['current_sight']={}
    newer={}
    if not machine_only:
        for group in PREV:
            local,digest=reviews(plan,group)
            archive['current_sight'][group]=digest
            for q in local:
                assert q['n'] not in newer and q['label']==label
                newer[q['n']]={k:q[k] for k in ('seen','eyes','verdict','note','rect') if k in q}
                newer[q['n']]['group']=group
        assert sorted(newer)==sorted(summary['changed'])
    paper=read(H/'paper.json')
    out=[]
    for q,record,test in zip(rows,current,measured):
        n=q['n']
        assert record['n']==test['n']==n and record['id']==test['id']==q['id']
        old_data=old_projection(q,refs[n][2],old,checks[n])
        witness=newer.get(n) if test['changed'] else old_data['observation']
        actual=current_projection(q,record,test,witness)
        row=dict(n=n,id=q['id'],asset_sha256=q['sha256'],size=q['size'],mode=q['mode'],
                 static=q['mode']=='static',people=q['people'],eyes=q['eyes'],windows=q['windows'],
                 prior=old_data,current=actual,original_mesh=grids[n])
        if n in STRAIN:
            rect,description=STRAIN[n]
            raw=paper['previous']['phases'][str(n)]
            row['extra_motion']={'run':'eventstress01','crop':rect,'note':description,'viewed':PHASES,
                                 'peak_seconds':raw['peak'],'rgb':raw['data']}
            if n==214:
                row['extra_motion'].update(revised_run='eventtrial05',new_rgb=paper['actual']['views'],
                                            paper_control=test['paper_control'],geometry=paper['geometry'])
        out.append(row)
    assert len(out)==242 and sum(r['static'] for r in out)==6
    facts={'items':len(out),'dynamic':sum(not r['static'] for r in out),
           'static':[r['n'] for r in out if r['static']],'multi':sum(r['people']>=2 for r in out),
           'actors':sum(r['people'] for r in out),'blinking':sum(bool(r['eyes']) for r in out),
           'eyes':sum(r['eyes'] for r in out),'eye_windows':sum(len(r['windows']) for r in out),
           'old_verdict':dict(Counter(r['prior']['observation']['verdict'] for r in out)),
           'current_verdict':dict(Counter(r['current']['adjudication'] for r in out)),
           'old_visible':sum(len(r['prior']['observation']['seen']) for r in out),
           'current_changed':len(summary['changed']),'new_visible':sum(len(z['seen']) for z in newer.values()),
           'unchanged':len(out)-len(summary['changed']),'measured_per_version':len(out)*8,
           'without_new_capture':sum(v['old_pixels'] for q in out for v in q['current']['frames'].values()),
           'native_windows':summary['clips'],'full':summary['full'],'current_peaks':summary['peaks'],
           'unexpected':summary['unexpected'],'outside':summary['outside'],'switches':summary['switches'],
           'registered':{str(q['n']):[q['current']['registered_lid'],q['current']['extra_read_us']] for q in out if q['current']['registered_lid']},
           'problem_ids':{v:[q['n'] for q in out if q['current']['adjudication']==v] for v in ('watch','issue','uncertain','pending')}}
    archive['facts']=facts
    archive['records_sha256']=hashlib.sha256(dump(out)).hexdigest()
    archive['schema']='wings-demo-event-inspection/1'
    return out,archive


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--version',type=int,default=9)
    cli.add_argument('--label',default=None)
    cli.add_argument('--prepare',action='store_true')
    cli.add_argument('--machine',action='store_true')
    cli.add_argument('--write',action='store_true')
    opt=cli.parse_args()
    if opt.prepare:
        rows,notes,refs,cases,checks,grids=inputs()
        print(len(rows),'baseline',Counter(q['verdict'] for q in notes.values()),'entries',len(grids))
        return
    out,summary=compile_record(opt.version,opt.machine,opt.label)
    print(summary['facts'])
    if opt.write:
        target=H if opt.machine else U
        key=('machine' if opt.machine else 'events')+f'-r{opt.version:02d}'
        print(checked(target/(key+'.jsonl'),dump(out)))
        print(checked(target/(key+'.json'),dump([summary])))


if __name__=='__main__':
    main()

