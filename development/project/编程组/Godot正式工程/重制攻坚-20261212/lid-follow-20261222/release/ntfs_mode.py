"""Optional NTFS publication. Same archive, full inventory, single-file atomic swap and strict release confirmation."""
from pathlib import Path
import os,sys,re,hashlib,json,argparse,shutil,stat
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for module,pin in [('publish.py','4a5fa62fe759d3872f54c34d4a23989ade82d9b735b092f79a8c4bf4c775cd42'),
                   ('staging.py','f73506a2cffdac359c383da84f0f6db63ec8e438b62f6b12ca09977aa51ffefe'),
                   ('trial.py','cb97c1660cc440ae3689442399e6cab3f2787699a9ef4a322ac7368e0047941d')]:
    source=HERE/module
    if source.resolve(strict=True)!=source or hashlib.sha256(source.read_bytes()).hexdigest()!=pin:raise SystemExit('dependency drift')
import publish as release,staging as w
from publish import b,plain,require,pinned,BASELINE,PACK,GAME,PRE,OUT,h,pub,emit,canonical
from contextlib import contextmanager
from follow import digest
RESERVE=64*1024**2
EXTRA=4*1024**2
ORIGINAL=release.reserve
def rounded(value):
    return ((value+4095)//4096)*4096
def controls(a):
    return dict(label=a.label,pck=a.pck,delta=a.delta,plan=a.plan,trial=a.trial,proof=a.proof,
                script=digest(HERE/'ntfs_mode.py'),guard=digest(HERE/'publish.py'),writer=digest(HERE/'staging.py'))
def validated_trial(a):
    # Never project measurements across releases. Validate the retained compressed bytes and the reverse transaction.
    t=plain(OUT/a.trial,directory=True)
    q=plain(b.T/'qa'/a.trial,directory=True)
    result=json.loads(pinned(t/'restored.json',a.proof))
    moved=json.loads(pinned(t/'switched.json',result['verified']))
    plan=json.loads(pinned(t/'intent.json',moved['intent']))
    smoke=json.loads(pinned(q/'complete.json',result['smoke']))
    record=json.loads(pinned(q/'run.json',smoke['run']))
    app=json.loads(pinned(q/'lids/result.json',smoke['receipt']['result.json']))
    terminal=json.loads(pinned(q/'lids/seat.json',smoke['receipt']['seat.json']))['terminal']
    require(terminal['desktop_mode']=='private' and terminal['desktop_closed'] and terminal['cleanup_ok'] and not terminal['timed_out']
            and terminal['returncode']==smoke['exit']==0 and app['ok'] and app['all_ages'] and app['pin']==record['pack']==a.pck,'compressed launch')
    require(plan['version']==a.label and plan['case']==result['trial']==a.trial and plan['pck']==a.pck and
            plan['delta']==a.delta and plan['script']==digest(HERE/'trial.py') and plan['staging']==digest(HERE/'staging.py'),'trial scope')
    live=w.report(GAME/PACK,BASELINE[PACK],False)
    require(plan['formal_before']==moved['real_before']==result['formal_unchanged']==live,'live identity')
    for k,r in [('volume_test',OUT),('volume_target',HERE)]:
        now=w.volume(r)
        require(all(plan[k][i]==now[i] for i in ['root','serial','fs','cluster']),'volume changed')
    require(w.report(t/PACK,BASELINE[PACK],False)==result['restored'],'reverse test')
    retained=q/'host'/PACK
    expected=dict(sha256=a.pck,bytes=plan['stage']['bytes'])
    compressed=w.report(retained,expected,True)
    require(result['retained']==compressed and not retained.samefile(OUT/a.label/PACK) and
            all(compressed[k]==plan['stage'][k]==moved['current'][k] for k in ('allocated','bytes','sha256','file','mode','volume')),'retained copy')
    peak=plan['stage']['peak_file']
    require(compressed['allocated']<=peak<rounded(expected['bytes']) and plan['stage']['min_free']>RESERVE,'trial allocation')
    return controls(a)|dict(peak=peak,compressed=compressed['allocated'],plain=rounded(expected['bytes']),old=live['allocated'],
                            current=BASELINE[PACK],target=expected,reserve=RESERVE,extra=EXTRA,trial_launch=result['smoke'])
def load_proof(a):
    if a.action in ('preflight','install'):return validated_trial(a)
    # The independent backup contains the control record needed for a later restoration.
    note=PRE/a.label/'ntfs.json'
    release.sealed(note,b.f.facts(note))
    guide=json.loads(note.read_bytes())
    require(all(guide[k]==v for k,v in controls(a).items()) and guide['reserve']==RESERVE and guide['extra']==EXTRA,'backup controls')
    return guide
def message(a):
    return f"""# NTFS 版本回退时先读本文

本次旧正式主包独立保存在 {PRE/PACK}。压缩只用于新主包。请保留全部只读备份及 {a.label} 目录。
旧主包 SHA-256 为 {b.PIN}，压缩后的新主包按解压后的内容核验 SHA-256 为 {a.pck}。
ntfs.json 记录实测分配、写入峰值、独立试装回执和保护脚本。此版本有专门的空间复核，请在获授权后用下列入口，替代普通包的示例回退命令。

    python -I -B -X utf8 "{HERE/'ntfs_mode.py'}" rollback {a.label} --trial {a.trial} --proof {a.proof} --plan {a.plan} --delta {a.delta} --pck {a.pck} --confirm rollback-{a.label}

本流程独立保留撤下的新包。先把旧包按普通文件完整写入 X 盘同卷暂存，再核验并原子换回。
如只能手工恢复，可按随附普通备份说明核实对象、退出与独占、独立存下在位包和同卷原子替换。请先确认 X 空间能容纳一个未压缩包，另预留 64 MiB。需同时计入替换后被释放的文件实际分配值和反向写入峰值。禁止先删除正式包。"""
def reserve(a,create):
    path=ORIGINAL(a,create)
    release.reference(PRE/a.label/'ntfs.json',canonical(PROOF),create)
    release.reference(PRE/'先读-NTFS回退说明.md',message(a).encode('utf-8-sig'),create)
    return path
def room(current,target,forward,staged=False):
    actual=w.report(GAME/PACK,current[PACK],not forward)
    require(actual['allocated']==PROOF['old' if forward else 'compressed'],'file allocation drift')
    x=w.volume(HERE)['free'];e=w.volume(OUT)['free']
    require(GAME.stat().st_dev==HERE.stat().st_dev!=OUT.stat().st_dev==PRE.parent.stat().st_dev,'volumes')
    required=PROOF['peak'] if forward else PROOF['old']
    consumed=PROOF['compressed'] if forward else PROOF['old']
    fallback=PROOF['old'] if forward else PROOF['peak']
    need=RESERVE+EXTRA+max(required,consumed+fallback-actual['allocated'])
    if staged:need=RESERVE+max(0,fallback-actual['allocated'])
    require(e>3*max(current[PACK]['bytes'],target[PACK]['bytes']),'E reserve')
    print('X bytes free',x,'minimum exclusive',need,'staged',staged,'forward',forward,'ordinary case threshold',RESERVE+PROOF['plain'])
    require(x>need,'insufficient NTFS headroom')
    return x,e
def capacity(current,target,staged=False):
    forward=ARGS.action in ('preflight','install')
    require((current[PACK],target[PACK])==((PROOF['current'],PROOF['target']) if forward else (PROOF['target'],PROOF['current'])),'wrong identities')
    if ARGS.action=='installed':return None
    available=room(current,target,forward,staged)
    if ARGS.action=='install' and not staged:
        require(available[0]<=RESERVE+PROOF['plain'],'ordinary installer preferred and available')
    return available
@contextmanager
def temporary(tx,suffix,source,expected,compressed):
    # Only a fresh file in this transaction can be released. Never touch any earlier pathname.
    require(tx.parent==OUT and tx.resolve(strict=True)==tx and re.fullmatch('tx-rev[0-9]{2}-(?:install|rollback)-[a-f0-9]{32}',tx.name),'transaction root')
    candidate=HERE/(tx.name+suffix+'.pck')
    require(candidate.parent==HERE and not os.path.lexists(candidate),'occupied staging')
    owner=[]
    class Owned(type(candidate)):
        def open(self,mode='r',*args,**kwargs):
            stream=super().open(mode,*args,**kwargs)
            if mode=='xb+':
                current=os.fstat(stream.fileno())
                owner.append((current.st_dev,current.st_ino))
            return stream
    try:
        stats=w.write_new(source,Owned(candidate),expected,compressed,margin=RESERVE)
        require(len(owner)==1 and stats['allocated']==PROOF['compressed' if compressed else 'old'] and
                stats['peak_file']<=(PROOF['peak']+EXTRA if compressed else PROOF['old']) and stats['min_free']>RESERVE,'staging verification')
        emit(tx/(suffix[1:]+'.json'),canonical(stats))
        yield candidate
    finally:
        if owner and os.path.lexists(candidate):
            s=plain(candidate,single=True).stat()
            require(owner==[(s.st_dev,s.st_ino)] and candidate.parent==HERE,'private staging identity')
            candidate.unlink()
def exchange(tx,current,target,src,undo,exe,a,forward):
    require(PROOF==load_proof(a),'premise drift')
    emit(tx/'ntfs.json',canonical(PROOF))
    capacity(current,target)
    with temporary(tx,'-stage',src,target[PACK],forward)as ready:
        capacity(current,target,True)
        h.inventory(current,exe)
        release.sealed(undo,current[PACK])
        release.guard()
        pub.move_one(GAME/PACK,current[PACK],target[PACK],ready,None)
    try:
        h.inventory(target,exe)
        changed=w.report(GAME/PACK,target[PACK],forward)
        require(changed['allocated']==PROOF['compressed' if forward else 'old'],'renamed allocation')
        require(w.volume(HERE)['free']>RESERVE+(PROOF['old'] if forward else PROOF['peak']),'recovery headroom')
        release.sealed(undo,current[PACK])
        if forward:
            require(b.archived(a)==json.loads(pinned(OUT/a.label/'delta.json',a.delta)),'archive')
            reserve(a,False)
        emit(tx/'verified.json',canonical(dict(files=target,backup=(PRE/PACK).as_posix(),undo=undo.as_posix(),physical=changed,ntfs=digest(tx/'ntfs.json'))))
    except BaseException:
        release.sealed(undo,current[PACK])
        with temporary(tx,'-revert',undo,current[PACK],not forward)as restored:
            pub.move_one(GAME/PACK,target[PACK],current[PACK],restored,None)
        h.inventory(current,exe)
        w.report(GAME/PACK,current[PACK],not forward)
        emit(tx/'restored.json',canonical(current))
        raise
def main():
    global PROOF,ARGS
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('action',choices=['preflight','install','installed','rollback'])
    parser.add_argument('label',type=b.f.version)
    for k in ('plan','pck','delta','proof','trial'):parser.add_argument('--'+k,required=True)
    parser.add_argument('--confirm')
    ARGS=parser.parse_args()
    a=ARGS
    require(re.fullmatch('rev[0-9]{2}',a.label) and re.fullmatch('trial'+a.label[-2:]+'[a-z]?',a.trial) and
            all(re.fullmatch('[a-f0-9]{64}',x)for x in [a.proof,a.pck,a.delta,a.plan]),'specific version')
    PROOF=load_proof(a)
    release.reserve=reserve
    release.capacity=capacity
    release.exchange=exchange
    release.run(a)
    if a.action in ('installed','install'):
        now=w.report(GAME/PACK,PROOF['target'],True)
        require(now['allocated']==PROOF['compressed'],'installed format')
        print('NTFS verified',now)
if __name__=='__main__':main()
