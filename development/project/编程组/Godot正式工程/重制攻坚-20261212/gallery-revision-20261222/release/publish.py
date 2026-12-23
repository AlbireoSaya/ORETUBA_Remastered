"""Cross-volume delivery. Copy to an independent X: staging file before one local atomic exchange."""
from pathlib import Path
import argparse,hashlib,os,re,shutil,sys,uuid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
source=HERE/'events_v3.py'
if source.resolve(strict=True)!=source or hashlib.sha256(source.read_bytes()).hexdigest()!='7997f4c414ca16b8a293feae2f97fc39bc47e97a9041c6b8a2f889fc1d5772cf':
    raise SystemExit('builder drift')
import events_v3 as b
from events_v3 import ROOT,OUT,BASELINE,PIN,PACK,EXE,GAME,plain,pinned,pub,h,f,emit,canonical,require
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-gallery-rev-20261222'
b.PRE=b.v1.PRE=h.PRE=PRE
def copy_exact(src,dst,expected):
    plain(dst.parent,directory=True)
    require(not os.path.lexists(dst),'occupied '+str(dst))
    require(f.facts(plain(src))==expected,'input changed')
    with src.open('rb') as before,dst.open('xb') as after:
        shutil.copyfileobj(before,after,length=4*1024*1024)
        after.flush()
        os.fsync(after.fileno())
    require(f.facts(plain(dst,single=True))==expected,'staging validation')
def exchange(tx,current,target,src,undo,exe):
    ready=HERE/(tx.name+'-new.pck')
    copy_exact(src,ready,target[PACK])
    h.inventory(current,exe)
    pub.move_one(GAME/PACK,current[PACK],target[PACK],ready,None)
    try:
        h.inventory(target,exe)
        emit(tx/'verified.json',canonical(target))
    except BaseException:
        revert=HERE/(tx.name+'-revert.pck')
        copy_exact(undo,revert,current[PACK])
        pub.move_one(GAME/PACK,target[PACK],current[PACK],revert,None)
        h.inventory(current,exe)
        raise
def run(args):
    require(re.fullmatch('rev[0-9]{2}',args.label) and args.label!='rev00' and
            all(re.fullmatch('[a-f0-9]{64}',x) for x in [args.pck,args.delta,args.plan]),'identity')
    if args.action in ('install','rollback'):
        require(args.confirm==args.action+'-'+args.label,'specific approval required')
    forward=args.action in ('preflight','install')
    if forward:
        d=b.v1.candidate(argparse.Namespace(**(vars(args)|dict(action='check'))))
    else:d=b.archived(args)
    changed=BASELINE|{PACK:dict(bytes=d['bytes'],sha256=args.pck)}
    current,target=(BASELINE,changed) if forward else (changed,BASELINE)
    pub.stopped(GAME)
    with pub.locked(GAME/EXE,BASELINE[EXE]) as exe:
        pub.stopped(GAME)
        h.inventory(current,exe)
        pub.exclusive_or_absent(GAME/PACK,current[PACK])
        if args.action=='installed':
            print('installed',args.pck)
            return
        plain(PRE.parent,directory=True)
        if forward and os.path.lexists(PRE):
            plain(PRE,directory=True)
            if os.path.lexists(PRE/PACK):pinned(PRE/PACK,PIN)
            if os.path.lexists(PRE/args.label):
                pinned(PRE/args.label/'delta.json',args.delta)
                pinned(PRE/args.label/'plan.json',args.plan)
        plain(OUT,directory=True)
        plain(HERE,directory=True)
        size=max(d['bytes'],BASELINE[PACK]['bytes'])
        require(GAME.stat().st_dev==PRE.parent.stat().st_dev==HERE.stat().st_dev!=OUT.stat().st_dev and
                shutil.disk_usage(HERE).free>3*size and shutil.disk_usage(OUT).free>3*size,'cross-volume space')
        if args.action=='preflight':
            print('preflight',args.pck,'ready, no installation',shutil.disk_usage(HERE).free,shutil.disk_usage(OUT).free)
            return
        tx=f.subdirectory(OUT,'tx-'+args.label+'-'+args.action+'-'+uuid.uuid4().hex)
        emit(tx/'intent.json',canonical(dict(operation=args.action,delta=args.delta,
            **{'from':current[PACK],'to':target[PACK]},runner=b.digest(HERE/'publish.py'))))
        if forward:
            undo=h.reserve(args)
            src=OUT/args.label/PACK
        else:
            src=PRE/PACK
            undo=tx/'withdrawn.pck'
            copy_exact(GAME/PACK,undo,current[PACK])
        exchange(tx,current,target,src,undo,exe)
        print(args.action,args.pck,tx.name)
def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('action',choices=['preflight','install','installed','rollback'])
    parser.add_argument('label',type=f.version)
    for k in ['plan','pck','delta']:parser.add_argument('--'+k,required=True)
    parser.add_argument('--confirm')
    run(parser.parse_args())
if __name__=='__main__':main()
