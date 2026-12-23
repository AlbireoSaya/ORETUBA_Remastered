"""Audit every CG decision against a signed library and the assembled catalog.

Only an admitted primary may own a packaged motion record and original file.
An alias needs its own clearance, even if its bytes match the primary exactly.
No images are opened. --phase03 only writes to the isolated scratch directory.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from build import CATALOG, HERE, OUT, P, ROOT, REVIEW, flat, load_catalog, save
from supplemental import (CORRECTIONS, LINKS, GAPS, VISUAL, LIBRARY, Q, ADMISSION,
                          approved, signed_library, table, trial_entries)


def read(path):
    return json.loads(path.read_text('utf-8-sig'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summary(keys,cards,coverage):
    rows=[coverage[k] for k in keys]
    geometries={flat([cards[k]['rect'],[{n:v for n,v in a.items() if n!='eyes'}
              for a in cards[k]['people']]]) for k in keys if cards[k]['people']}
    return dict(records=len(keys),groups=len({r['group'] for r in rows}),
                motion=sum(r['mode']=='motion' for r in rows),
                static=sum(r['mode']=='static' for r in rows),
                geometry=len(geometries),blinking=sum(bool(r['eyes']) for r in rows),
                blinking_actors=sum(bool(n) for r in rows for n in r['eyes_by_actor']),
                eyes=sum(r['eyes'] for r in rows))


def audit(phase=False,compiled=None):
    directory=P/'catalog/phase03' if phase else P/'catalog'
    runtime=directory/'index.json' if phase else OUT.parent/'catalog/index.json'
    library_path=ROOT/'临时/Wingless-Assets-20261219/library/phase02/entries.jsonl' if phase else LIBRARY
    receipt=read(directory/'assembly.json')
    assert receipt['schema']=='wings-approved-assembly/3'
    assert receipt['sample'] is phase and receipt['stage']==('phase03' if phase else 'release')
    assert receipt['library']==library_path.relative_to(ROOT).as_posix()
    signed_visual=ROOT/receipt['visual']
    assert signed_visual in (VISUAL,Q/'visual/r01/visual.jsonl',Q/'visual/r02/visual.jsonl')
    paths=[runtime,directory/'aliases.jsonl',directory/'pack.jsonl',library_path,
           library_path.with_name('manifest.json'),CATALOG,REVIEW,CORRECTIONS,LINKS,GAPS,
           OUT/'index.json',HERE/'approved_visual.json',HERE/'coverage.jsonl',signed_visual,ADMISSION]
    correction=P/'catalog/phase03-r6.json'
    assert digest(correction)=='74094e9712ef126a5e60349b5da862268e2e0245ccfb65269e677322bee655a1'
    update=read(correction)
    assert update['schema']=='wings-cg-eye-update/1' and update['changed_ids']==['cg:mis72']
    assert update['coverage_sha256']==digest(HERE/'coverage.jsonl')
    assert update['current']==digest(OUT/'index.json')
    if not phase:
        paths.append(correction)
    for path in paths:
        relative=path.relative_to(ROOT).as_posix()
        if phase and path==OUT/'index.json':
            assert update['assembly']==digest(directory/'assembly.json')
            assert update['source']==relative and update['prior']==receipt['pins'][relative]
        else:
            assert receipt['pins'][relative]==digest(path),path
    rows,review=load_catalog()
    manifest=read(library_path.with_name('manifest.json'))
    assert manifest['outputs']['entries.jsonl']==digest(library_path)
    assert manifest['inputs'][VISUAL.relative_to(ROOT).as_posix()]==digest(signed_visual)
    entries=table(library_path,'key') if phase else signed_library()
    admissions=table(ADMISSION,'key')
    assert digest(ADMISSION)=='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
    if phase:
        entries=trial_entries(entries,admissions,True)
    for k,frozen in admissions.items():
        assert all(entries[k][f]==value for f,value in frozen.items()),k
    vetted=table(signed_visual,'key')
    cards=read(OUT/'index.json')['items']
    coverage=table(HERE/'coverage.jsonl','id')
    candidates=set(read(HERE/'approved_visual.json'))
    offline=set(read(HERE/'r3-retained.json')['items'])
    assert set(coverage)==set(rows) and set(cards)==candidates
    assert candidates=={i for i,c in coverage.items() if c['mode']!='excluded'}
    assert offline<=candidates
    masters=read(runtime)['cg']
    primary={r['id'] for r in masters}
    assert len(masters)==len(primary)==len({r['sha256'] for r in masters})
    lookup={}
    for r in masters:
        p=r['id']
        assert r['eligible'] is True and r['file']=='res://motion/assets/'+r['sha256']+'.blob'
        assert r['mode']==cards[p]['mode'] and r['size']==cards[p]['size']
        for k in [p,*r['alias_ids']]:
            assert k not in lookup and k in candidates and k not in offline,k
            assert cards[k]['sha256']==r['sha256']==rows[k]['sha256'],k
            assert all(cards[k][f]==cards[p][f] for f in ('mode','size','rect','people')),k
            lookup[k]=p
    aliases={k:r for k,r in table(directory/'aliases.jsonl','id').items() if k.startswith('cg:')}
    pack={k:r for k,r in table(directory/'pack.jsonl','id').items() if k.startswith('cg:')}
    assert {k:r['main_id'] for k,r in aliases.items()}==lookup
    assert set(pack)==primary
    for r in masters:
        p=r['id']
        assert pack[p]['uri']==r['file']
        assert all(pack[p][k]==rows[p][k] for k in ('file','bytes','size','sha256'))
    if compiled:
        actual=read(compiled)
        assert actual['items']=={k:cards[k] for k in primary},compiled
    # Three source corrections failed at intake and therefore never acquired a
    # layout. Keep them visible in this audit without treating them as new art.
    fixes=table(CORRECTIONS,'id')
    decisions={**table(LINKS,'id'),**table(GAPS,'id')}
    for k in fixes.keys()-rows.keys():
        assert fixes[k]['eligible'] is False and decisions[k]['decision']=='hold',k
        rows[k],review[k]=fixes[k],decisions[k]
    statuses=[]
    for k,b in sorted(rows.items()):
        code=b.get('library_key','h:'+k[3:])
        c=coverage.get(k,{})
        v=entries.get(code,{})
        s=review[k]
        if k not in coverage:
            gate,why='supplement_hold',s['reason']
        elif c['mode']=='excluded':
            gate,why=c['gate'],c['reason']
        elif not approved(b,vetted,entries):
            if v.get('kind')=='cutin':
                gate,why='cutin','素材复核确认为切入图，不列入事件 CG。'
            elif v.get('trial_excluded') is True:
                gate,why='trial_hold','该来源不在本次独立试演许可范围。'
            else:
                gate,why='unconfirmed',v.get('preview_reason') or '缺少该原图的独立核准。'
        else:
            assert b['eligible'] is True and s['decision']=='ordinary' and s['evidence'],k
            assert code==aliases[k]['library']['key'] and b['sha256']==c['sha256']
            assert c['eyes_by_actor']==[len(a['eyes']) for a in cards[k]['people']]
            assert c['mode']==cards[k]['mode'] and c['reason']==cards[k]['reason']
            gate,why=('released',c['reason']) if k in primary else ('alias','同一原画，按主图号展示。')
        admitted=gate in ('released','alias')
        assert admitted==(k in lookup),k
        assert bool(why),k
        statuses.append(dict(id=k,library_key=code,gate=gate,reason=why,main_id=lookup.get(k),
              candidate=k in candidates,runtime=admitted,packaged=k in primary,
              mode=c['mode'] if admitted else 'excluded',eyes=c['eyes'] if admitted else 0))
    assert candidates-set(lookup)==offline
    assert {r['library_key'] for r in statuses if r['runtime']}==set(admissions)
    # Other approved sources may reference the same bytes, but never grant
    # implicit access to an unreviewed source as an alias or as an input path.
    assert not {rows[k]['file'] for k in offline}.intersection(r['file'] for r in pack.values())
    forbidden=offline|{k[3:] for k in offline}
    for r in masters:
        assert {k.lower() for k in r.get('aliases',[])}.isdisjoint(forbidden)
    counts=Counter(r['gate'] for r in statuses)
    result=dict(stage=receipt['stage'],counts=counts,
                approved=summary(lookup,cards,coverage),primary=summary(primary,cards,coverage),
                assembly=digest(directory/'assembly.json'),eye_update=digest(correction),
                library=digest(library_path),admission=digest(ADMISSION),
                catalog=digest(runtime),motions=digest(OUT/'index.json'),coverage=digest(HERE/'coverage.jsonl'))
    return statuses,result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase03',action='store_true',help='Use the isolated test catalog only.')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--compiled',type=Path,help='Optional path to the selected packaged motion/cg/index.json.')
    args=parser.parse_args()
    records,report=audit(args.phase03,args.compiled)
    dest=ROOT/'临时/Wingless-FullMotion-20261219/cg' if args.phase03 else HERE
    name='phase03-r6' if args.phase03 else 'release_gate'
    outputs={dest/(name+'.jsonl'):''.join(flat(r)+'\n' for r in records),
             dest/(name+'.json'):flat(report)+'\n'}
    for path,payload in outputs.items():
        if args.check:
            assert path.read_bytes()==payload.encode('utf8'),path
        else:
            save(path,payload)
    print(flat(report))


if __name__=='__main__':
    assert __debug__
    main()

