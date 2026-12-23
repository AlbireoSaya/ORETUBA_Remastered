"""Single read-only entry point for frozen tables and selected eye replays."""
from __future__ import annotations
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import argparse
import json
import sys

D=Path(__file__).resolve().parent
R5=D.parent/'r5'
R5_MANIFEST='ff0612fdd9975390504132b794cdd877fbc05bfd7c90d6020a2acf3f08fb060e'
R5_ARCHIVE='75a690ded099a441db6d95088246fb2516994093bd0b66d92c0fc5bf7fef9061'
R5_INDEX='52fff99bc3103bf4c5c6a813ca561666cf1b4a3da6218037acd9f71e45966986'
R6_INDEX='7e6370d6c03b6cc27ba12ebe30fff3663c46972b94f399a6061aeadb3893258b'
K='cg:mis72'


def verify_lock():
    raw=(D/'base-r5.sha256').read_bytes()
    if sha256(raw).hexdigest()!=R5_MANIFEST:
        raise ValueError('r5 inventory')
    for line in raw.decode().splitlines():
        expected,name=line.split('  ')
        if sha256((R5/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('r5 changed: '+name)


verify_lock()
sys.path.insert(0,str(R5))
import check
from frozen import (BASE,P,TEMP,INDEX,ALLOW,COVER,read,table,records,digest,require,
                    frozen,overlay,bridge,archived_r3)


def historical():
    path=TEMP/'cg/cg-r5-source-review.zip'
    require(digest(path.read_bytes())==R5_ARCHIVE,'r5 archive')
    with ZipFile(path) as archive:
        result={p:archive.read(p) for p in (INDEX,COVER,ALLOW)}
    require(digest(result[INDEX])==R5_INDEX and digest(result[COVER])==check.R4_COVER,'r5 baseline')
    return result


def changed_and_selected(args,base):
    """Use the phase's signed grant; distinguish r5's selection from r6's one-card delta."""
    from eligible import hashes
    live={n:(P/n).read_bytes() for n in (INDEX,COVER,ALLOW)}
    for p in (INDEX,ALLOW):
        require(digest(live[p])==hashes[p],p)
    prev=historical()
    require(prev[COVER]==live[COVER] and prev[ALLOW]==live[ALLOW],'coverage or allowlist changed')
    if args.current:
        require(digest(live[INDEX])==R6_INDEX,'current motion index is not the frozen r6')
    stage=args.selection
    if args.r5:
        require(stage=='phase03','r5 is bound to phase03')
    selection=prev if stage=='phase03' else None
    primary,aliases,all_main=check.admission(stage,base,live,selection)
    require(K in primary and len(all_main)==242,'approved primary membership')
    chosen=check.select(args.ids,primary)
    # These failures are evaluated before any admission to artwork replay.
    for test in [[K,K],['cg:unknown'],[sorted(aliases)[0]],[sorted(set(base)-primary-aliases)[0]]]:
        try:
            check.select(test,primary)
        except ValueError:
            continue
        raise ValueError(('unexpected selection',test))
    prior=json.loads(prev[INDEX])['items']
    charts=json.loads((prev if args.r5 else live)[INDEX])['items']
    if args.current:
        require({k for k in all_main if charts[k]!=prior[k]}=={K},'packaged delta')
    if args.compiled:
        require(read(args.compiled)['items']=={k:charts[k] for k in all_main},'compiled runtime index')
    print('selection',stage,'primary',len(primary),'alias metadata',len(aliases),
          'not selected',len(base)-len(primary)-len(aliases),'image replays',len(chosen))
    if args.current and stage=='phase03':
        print('phase03 pins r5; verify the one-card r6 difference separately against its signed membership')
    print('index',digest((prev if args.r5 else live)[INDEX]),'coverage',digest(live[COVER]))
    return chosen,primary,aliases,prior,charts,records(live[COVER])


def run(args):
    if args.frozen or args.r4:
        check.run(args)
        return
    require(__debug__,'run without -O')
    base,notes,audit=frozen()
    sys.path.insert(0,str(BASE))
    from verify import blocked
    from eligible import rows
    blocked()
    chosen,masters,aliases,prior,charts,report=changed_and_selected(args,base)
    print('5 metadata and 4 selection rejection tests passed')
    r5=overlay(base)
    rev=table(R5/'alignment.jsonl')
    require(rev.keys()==check.CHANGED,'r5 alignments')
    expected=r5
    if args.current:
        from front import revision
        expected=revision(r5,prior,charts)
        print('only one actor eye changed, 241 other packaged items equal, all 274 other candidate items equal')
    for mode,group in [('primary',masters),('alias',aliases)]:
        fringe=sum(bridge(k,expected[k],notes[k],charts[k],report[k]) for k in group)
        counts=[len(expected[k]['eyes']) for k in group]
        print(mode,'marked',sum(n>0 for n in counts),'eyes',sum(counts),'actors',
              sum(len(notes[k]['actors']) for k in group),'blinking',
              sum(a['eyes']>0 for k in group for a in notes[k]['actors']),'fringe',fringe)
    # The effective r6 replay starts with a full reconstruction of the r3
    # and r5 layers for exactly these admitted primary IDs.
    if args.ids:
        print('requested primary IDs',sorted(chosen))
    check.recompute(chosen,base,r5,notes,audit,rev)
    if args.current and K in chosen:
        from front import geometry
        r,c=rows['mis72']
        g=geometry(r,c,expected[K])
        require(g==read(D/'geometry.json'),'MIS72 geometry changed')
        print('r6 MIS72 exact three-state geometry, source ink/rim/pupil',
              [g[0][n] for n in ('ink','rim','pupil')])
    if args.captures and not args.ids:
        from sampled import inspect
        inspect(masters,prior)
    if args.captures and args.current:
        from front import samples
        evidence=samples(charts[K])
        require(evidence==read(D/'observed.json'),'MIS72 sample pin changed')
        for tag,v in evidence.items():
            half,closed=v['frames']['half'],v['frames']['shut']
            print(tag,'brown half/shut',half['brown'],closed['brown'],
                  'bright over dark',closed['light_over_dark'],'seam y339',closed['cross'])
        print('event04 normal unchanged; half/shut delta pixels vs event03',
              half['delta_pixels'],closed['delta_pixels'])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    for arg in ('frozen','r4','r5','current'):
        mode.add_argument('--'+arg,action='store_true')
    ap.add_argument('--archive',action='store_true',help='Optional r3 archive, only with --frozen')
    ap.add_argument('--selection',help='r4 defaults to phase01, r5/r6 to phase03, or use the exact r6 phase or release')
    ap.add_argument('--ids',nargs='+',help='Explicit primary IDs, with or without the cg: prefix')
    ap.add_argument('--captures',action='store_true',help='Check original operator captures without running the game')
    ap.add_argument('--compiled',type=Path,help='Optional complete packaged motion/cg/index.json')
    args=ap.parse_args()
    if args.frozen and any((args.ids,args.captures,args.compiled,args.selection)):
        ap.error('--frozen only accepts --archive')
    if not args.frozen and args.archive:
        ap.error('--archive requires --frozen')
    if args.captures and (args.r4 or args.ids and not (args.current and args.ids in (['mis72'],[K]))):
        ap.error('--captures supports full r5/r6 runs or --current --ids mis72')
    if args.selection is None:
        args.selection='phase01' if args.r4 or args.frozen else 'phase03'
    if args.r4 and args.selection not in ('phase01','phase02'):
        ap.error('r4 only accepts phase01 or phase02')
    run(args)


if __name__=='__main__':
    main()
