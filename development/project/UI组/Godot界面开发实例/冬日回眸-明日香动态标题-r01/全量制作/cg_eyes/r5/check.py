"""Verify r3 data without artwork, or recompute admitted primaries only.

--frozen [--archive] checks r3's sealed numerical tables (optional r3 import).
--r4                  checks the r4 archive against the signed phase01 selection.
--current             checks the live import using the named catalog selection.
--ids                 only recomputes those explicitly packaged primary IDs.
Only the latter two modes read original artwork. No files are written.
"""
from __future__ import annotations
import argparse
import re
import json
import sys
from frozen import (HERE,BASE,P,TEMP,ROOT,ALLOW,INDEX,COVER,CHANGED,
                    archived_r3,archive,bridge,frozen,overlay,
                    read,digest,table,records,require)

Q=next(p for p in P.parents if (p/'资源组').is_dir())/'资源组/美术统一/素材去重与CG归类_20261219'
VISUAL=Q/'visual/visual.jsonl'
ORIGINAL_VISUAL=Q/'visual/r01/visual.jsonl'
ADMISSION=Q/'library/cg-admission.jsonl'
ADMIT_SHA='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
PHASE_SHA='9c803c0688fffcc7926b503c808fafc5f8c234cfb1c7d6ea7640fde91a81a18f'
PHASE_INDEX='2767ec15c2e18e4c790272f6dbbfb253765d302a16b7a8828f9557dcb0c2bd3f'
R4_COVER='f5fc98ed1bf3ad3be4e8b822d543cd039594a384b47d2aa21014d2e7f0fccab0'


def rel(path):
    return path.relative_to(ROOT).as_posix()


def admission(stage,eyes,live,archived):
    """Join every identity on the approved IDs, never on a shared hash alone."""
    release=stage=='release'
    require(release or re.fullmatch(r'phase[0-9]{2}',stage),stage)
    directory=P/'catalog' if release else P/'catalog'/stage
    runtime=P/'project/motion/catalog/index.json' if release else directory/'index.json'
    assembly=directory/'assembly.json'
    receipt=read(assembly)
    require(receipt['sample'] is (not release) and receipt['stage']==stage,'selection stage')
    lib=ROOT/receipt['library']
    if release:
        require(lib==Q/'library/entries.jsonl','release library')
    else:
        require(re.fullmatch(r'临时/Wingless-Assets-20261219/library/phase[0-9]{2}/entries.jsonl',receipt['library']),'sample library')
    sign=lib.with_name('manifest.json')
    require(lib.resolve().is_relative_to(ROOT) and receipt['library']==rel(lib),'selection library')
    pins=receipt['pins']
    covered=[directory/'aliases.jsonl',directory/'pack.jsonl',runtime,lib,sign,
             P/'catalog/cg.jsonl',P/'cg_review/decisions.jsonl',P/ALLOW]
    for p in covered:
        require(pins[rel(p)]==digest(p.read_bytes()),rel(p))
    require(read(sign)['outputs']['entries.jsonl']==pins[rel(lib)],'library manifest')
    dna=read(ADMISSION.with_suffix('.json'))
    require(digest(ADMISSION.read_bytes())==dna['sha256']==ADMIT_SHA,'admission list')
    require(dna['visual']==rel(ORIGINAL_VISUAL) and
            digest(ORIGINAL_VISUAL.read_bytes())==dna['visual_sha256'],'signed visual')
    if stage=='phase01':
        require(pins[rel(VISUAL)]==dna['visual_sha256'],'phase visual')
        require(pins[rel(lib)]==dna['phase_entries_sha256'] and
                pins[rel(sign)]==dna['phase_manifest_sha256'],'phase library pins')
        require(pins[rel(P/INDEX)]==PHASE_INDEX and pins[rel(P/COVER)]==R4_COVER,'phase binding')
    else:
        require(pins[rel(ADMISSION)]==ADMIT_SHA,'catalog admission pin')
        require(pins[rel(ORIGINAL_VISUAL)]==dna['visual_sha256'],'catalog visual pin')
    if not archived:
        require(pins[rel(P/INDEX)]==digest(live[INDEX]) and
                pins[rel(P/COVER)]==digest(live[COVER]),'the selected catalog must pin the live index and coverage')
    if archived:
        require(pins[rel(P/INDEX)]==digest(archived[INDEX]) and
                pins[rel(P/COVER)]==digest(archived[COVER]),'r4 version')
    approved=table(ADMISSION,'key')
    library=table(lib,'key')
    require(set(approved)=={k for k,v in library.items() if k.startswith(('h:','a:'))
                            and v['kind']=='cg' and v['preview_ok'] is True},'library admissions')
    for code,a in approved.items():
        require(all(library[code][n]==v for n,v in a.items()),('library',code))
    visuals=[table(p,'key') for p in (ORIGINAL_VISUAL,VISUAL)]
    masters=read(runtime)['cg']
    main={p['id']:p for p in masters}
    require(len(main)==len(masters)==len({p['sha256'] for p in masters}),'primary uniqueness')
    aliases={k:a for k,a in table(directory/'aliases.jsonl').items() if k.startswith('cg:')}
    pack={k:a for k,a in table(directory/'pack.jsonl').items() if k.startswith('cg:')}
    lookup={}
    for p in masters:
        require(p['eligible'] is True and p['file']=='res://motion/assets/'+p['sha256']+'.blob',p['id'])
        for k in [p['id'],*p['alias_ids']]:
            require(k not in lookup,k)
            lookup[k]=p['id']
    require(main.keys()==pack.keys() and {k:a['main_id'] for k,a in aliases.items()}==lookup,
            'primary or alias selection')
    require(set(approved)=={q['library']['key'] for q in aliases.values()},'alias grants')
    gate_path=P/'cg/release_gate.jsonl' if release else TEMP/'cg/phase01.jsonl'
    if not release:
        require(digest(gate_path.read_bytes())==PHASE_SHA,'phase gate')
    gate=table(gate_path)
    totals=read(gate_path.with_suffix('.json'))
    if release or stage=='phase01':
        require(totals['assembly']==digest(assembly.read_bytes()) and
                totals['catalog']==pins[rel(runtime)] and totals['library']==pins[rel(lib)] and
                totals['motions']==pins[rel(P/INDEX)] and totals['coverage']==pins[rel(P/COVER)],
                'gate receipts')
    # Later samples use the same signed ID grant. They must prove exact
    # primary/alias selection equality with the original phase.
    require({k:v['main_id'] for k,v in gate.items() if v['runtime'] is True}==lookup and
            {k for k,v in gate.items() if v['packaged'] is True}==main.keys(),'gate selection')
    from eligible import rows
    require({'cg:'+k for k in rows}==eyes.keys(),'frozen scope')
    current=json.loads(live[INDEX])['items']
    for k in sorted(eyes.keys() & lookup.keys()):
        r,c=rows[k[3:]]
        a,g=aliases[k],gate[k]
        primary=lookup[k]
        code=r.get('library_key','h:'+k[3:])
        u=a['library']
        require(a['id']==k and a['main_id']==primary and
                u['key']==code==g['library_key'] and g['candidate'] is True,k)
        require(g['gate']==('released' if k==primary else 'alias') and
                g['mode']=='motion' and g['eyes']==len(eyes[k]['eyes']),k)
        require(u['age_gate']==u['visual_age_gate']==u['selected_gate']=='all_ages' and
                u['preview_ok'] is True and u['kind']=='cg',k)
        for v in [m[code] for m in visuals]:
            require(v['age_gate']=='all_ages' and v['review'] is False and v['preview_ok'] is True
                    and v['kind']=='cg' and v['sha256']==r['sha256'] and v['path']==r['file']
                    and v['evidence'] and v['reason'] and v['age_evidence']
                    and v['age_evidence']==library[code]['age_evidence'],('visual',k))
        b=library[code]
        require(b['path']==r['file'] and b['bytes']==r['bytes'] and [b['width'],b['height']]==r['size'],k)
        require(b['sha256']==r['sha256']==c['sha256']==eyes[k]['sha256']==main[primary]['sha256'],k)
        require(main[primary]['size']==c['size'] and c['mode']==main[primary]['mode']=='motion',k)
        require(all(c[n]==current[primary][n] for n in ('sha256','size','rect','people')),k)
        if k==primary:
            require(all(pack[k][n]==r[n] for n in ('bytes','file','size','sha256')) and
                    pack[k]['uri']==main[k]['file'],('pack',k))
        else:
            require(primary in eyes and eyes[k]['eyes']==eyes[primary]['eyes'],('alias',k))
    return eyes.keys() & main.keys(),eyes.keys() & (lookup.keys()-main.keys()),main.keys()


def select(ids,masters):
    if not ids:
        return set(masters)
    normalized=[k if k.startswith('cg:') else 'cg:'+k for k in ids]
    wanted=set(normalized)
    require(len(wanted)==len(normalized),'duplicate ID')
    require(wanted and wanted<=masters,('not packaged primary',sorted(wanted-masters)))
    return wanted



def recompute(ids,base,expected,notes,audit,rev):
    from build import generate,validate,diagnostics
    from edge_guard import detached
    from eligible import read as source,rows
    from curves import fixes
    smallest=[1.,1.,1.]
    worst=0
    negative=None
    eyes=0
    for k in sorted(ids):
        short=k[3:]
        r,c=rows[short]
        item,note,metrics=generate(short)
        require(item==base[k] and note==notes[k] and metrics==audit[k],(k,'baseline replay'))
        if rev and k in CHANGED:
            fixes(short,item['eyes'])
        require(item==expected[k],(k,'effective curves'))
        if not item['eyes']:
            continue
        im=source(short)
        revised=[]
        for e,q in zip(item['eyes'],metrics['alignments'],strict=True):
            n=e['actor']
            radius=validate(short,n,e,r,c['people'][n],c)
            diag=diagnostics(im,e)
            require(diag['ink']>=.70 and diag['rim']>=.70 and diag['pupil']>=.42,(k,diag))
            smallest=[min(a,diag[n]) for a,n in zip(smallest,('ink','rim','pupil'))]
            score=detached(im,e)
            worst=max(worst,score)
            require(score<11,(k,'detached lower stroke',score))
            if short=='mis72' and n==1:
                wrong=dict(e,line=[[*z[:3],min(z[3],28.),z[4]] for z in e['line']])
                negative=detached(im,wrong)
                require(negative>16,'truncation negative control')
            revised.append(dict(diag,actor=n,eye=q['eye'],head_radius=radius,detached=score))
            eyes+=1
        if rev and k in CHANGED:
            require(revised==rev[k]['alignments'],(k,'r5 alignment'))
    print('recomputed primaries',len(ids),'eyes',eyes,'knots',eyes*17,
          'minimum ink/rim/pupil',smallest,'max lower run',worst,'mis72 negative',negative)


def run(args):
    base,notes,audit=frozen()
    if args.frozen:
        if args.archive:
            archived_r3(base,notes)
        return
    require(__debug__,'run without -O')
    sys.path.insert(0,str(BASE))
    from verify import blocked
    from eligible import hashes
    blocked()
    print('5 metadata rejection tests passed')
    live={n:(P/n).read_bytes() for n in (COVER,INDEX,ALLOW)}
    require(hashes[INDEX]==digest(live[INDEX]) and hashes[ALLOW]==digest(live[ALLOW]),'metadata changed')
    archived=archive(4) if args.r4 else None
    chosen=archived or live
    expected=base if args.r4 else overlay(base)
    rev=None if args.r4 else table(HERE/'alignment.jsonl')
    if rev is not None:
        require(rev.keys()==CHANGED,'alignment selection')
    masters,aliases,all_primary=admission(args.selection,base,live,archived)
    ids=select(args.ids,masters)
    cards=json.loads(chosen[INDEX])['items']
    report=records(chosen[COVER])
    if args.compiled:
        require(read(args.compiled)['items']=={k:cards[k] for k in all_primary},'compiled primary index')
    print('r4 archive' if args.r4 else 'live curves','selection',args.selection,
          'primaries',len(masters),'aliases (metadata only)',len(aliases),
          'outside selection',len(base)-len(masters)-len(aliases))
    print('index',digest(chosen[INDEX]),'coverage',digest(chosen[COVER]))
    if args.ids:
        print('requested primary IDs',sorted(ids))
    # Compare all admitted records, but open only the requested primary files.
    totals={}
    for name,keys in [('primary',masters),('alias',aliases)]:
        fringe=sum(bridge(k,expected[k],notes[k],cards[k],report[k]) for k in keys)
        counts=[len(expected[k]['eyes']) for k in keys]
        totals[name]=dict(IDs=len(keys),marked=sum(bool(n) for n in counts),eyes=sum(counts),
               actors=sum(len(notes[k]['actors']) for k in keys),
               blinking=sum(a['eyes']>0 for k in keys for a in notes[k]['actors']),fringe=fringe)
    print('integrated metadata',totals)
    recompute(ids,base,expected,notes,audit,rev)
    if args.captures:
        from sampled import inspect
        require(args.current and not args.ids,'captures need the full current selection')
        inspect(masters,cards)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--frozen',action='store_true')
    mode.add_argument('--r4',action='store_true')
    mode.add_argument('--current',action='store_true')
    parser.add_argument('--selection',help='phase01 for r4, phase03 for current by default, or release')
    parser.add_argument('--archive',action='store_true',help='Also compare the frozen r3 index in the local archive')
    parser.add_argument('--ids',nargs='+',help='Recompute these admitted primary IDs only')
    parser.add_argument('--compiled',type=type(HERE),help='Optional compiled motion/cg/index.json')
    parser.add_argument('--captures',action='store_true')
    args=parser.parse_args()
    if args.selection is None:
        args.selection='phase03' if args.current else 'phase01'
    if args.frozen and (args.ids or args.compiled or args.captures or args.selection!='phase01'):
        parser.error('frozen accepts only --archive')
    if args.archive and not args.frozen:
        parser.error('--archive requires --frozen')
    if args.r4 and args.selection not in ('phase01','phase02'):
        parser.error('r4 requires a phase01 or phase02 snapshot')
    if args.captures and (not args.current or args.ids):
        parser.error('--captures requires a full --current run')
    run(args)


if __name__=='__main__':
    main()
