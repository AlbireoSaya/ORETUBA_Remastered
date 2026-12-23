"""Cross-volume delivery. Copy to an independent X: staging file before one local atomic exchange."""
from pathlib import Path
import argparse,hashlib,os,re,shutil,sys,uuid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
source=HERE/'statics.py'
if source.resolve(strict=True)!=source or hashlib.sha256(source.read_bytes()).hexdigest()!='3a29cd526843f5a6d0129b44329c7e24d84b79e6c49dd83c7dec07ec08dcf575':
    raise SystemExit('builder drift')
import statics as b
from statics import ROOT,OUT,BASELINE,PIN,PACK,EXE,GAME,plain,pinned,pub,h,f,emit,canonical,require
import stat,json
PRE=b.PRE
if not (sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.name=='nt' and HERE.drive.upper()=='X:'):
    raise SystemExit('use python -I -B -X utf8 from X')
def guard():
    import psutil
    require(not [p.pid for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower()=='wingless.exe'],'Exit Wingless first')
    pub.stopped(GAME)
def capacity(current,target,staged=False):
    # Keep a 64 MiB margin in addition to *either* file. Source allocation returns on os.replace.
    x=shutil.disk_usage(HERE).free
    e=shutil.disk_usage(OUT).free
    old,new=current[PACK]['bytes'],target[PACK]['bytes']
    margin=64*1024**2
    require(GAME.stat().st_dev==HERE.stat().st_dev!=OUT.stat().st_dev==PRE.parent.stat().st_dev,'wrong volume')
    require(e>3*max(old,new) and x>margin+(0 if staged else max(old,new)) and
            x+old-(0 if staged else new)>margin+old,'insufficient staging or recovery space')
    return x,e
def copy_exact(src,dst,expected):
    plain(dst.parent,directory=True)
    require(not os.path.lexists(dst),'occupied '+str(dst))
    require(f.facts(plain(src))==expected,'input changed')
    with src.open('rb') as before,dst.open('xb') as after:
        shutil.copyfileobj(before,after,length=4*1024*1024)
        after.flush()
        os.fsync(after.fileno())
    require(f.facts(plain(dst,single=True))==expected,'staging validation')
def sealed(path,expected):
    plain(path,single=True)
    a=path.stat().st_file_attributes
    reject=stat.FILE_ATTRIBUTE_REPARSE_POINT|stat.FILE_ATTRIBUTE_OFFLINE|stat.FILE_ATTRIBUTE_SPARSE_FILE
    require(a&stat.FILE_ATTRIBUTE_READONLY and not a&reject and f.facts(path)==expected,'unsealed '+str(path))
def seal_new(path):
    plain(path,single=True)
    os.chmod(path,stat.S_IREAD)
    require(path.stat().st_file_attributes&stat.FILE_ATTRIBUTE_READONLY,'read-only attribute')
def reference(path,data,create):
    if create and not os.path.lexists(path):
        emit(path,data)
        seal_new(path)
    sealed(path,dict(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data)))
def reserve(a,create):
    folder=f.subdirectory(PRE.parent,PRE.name) if create else plain(PRE,directory=True)
    backup=folder/PACK
    if create and not os.path.lexists(backup):
        copy_exact(GAME/PACK,backup,BASELINE[PACK])
        seal_new(backup)
    sealed(backup,BASELINE[PACK])
    require(not backup.samefile(GAME/PACK) and backup.stat().st_dev!=GAME.stat().st_dev,'backup must be independent')
    if create:require(f.facts(plain(GAME/PACK,single=True))==BASELINE[PACK],'live changed before copy')
    child=f.subdirectory(folder,a.label) if create else plain(folder/a.label,directory=True)
    for name,prior,pin in [('plan.json',h.plan_file(a.label),a.plan),('delta.json',OUT/a.label/'delta.json',a.delta)]:
        data=pinned(prior if create else child/name,pin)
        reference(child/name,data,create)
    journal=dict(base=BASELINE[PACK],archived=backup.as_posix(),root=GAME.as_posix(),target=a.pck,label=a.label,delta=a.delta,plan=a.plan,
                 builder=b.BUILDER,runner=b.digest(HERE/'publish.py'),manifest=json.loads(pinned(child/'plan.json',a.plan))['manifest'])
    reference(child/'backup.json',canonical(journal),create)
    note=f"""# 《我们没有翅膀 重制版》十组鉴赏恢复静态前独立备份

此目录供长期保留。上一级 Wingless.pck 是完整的旧正式包，已独立落盘并逐字节摘要核验。该文件硬链接数为 1。
旧文件有 {BASELINE[PACK]['bytes']} 字节，SHA-256 为 {PIN}。
新正式包 SHA-256 为 {a.pck}。
同目录 plan.json 和 delta.json 的摘要分别为 {a.plan} 和 {a.delta}。

从原项目目录获得明确回退授权后，可用以下命令恢复。它保留被撤下的新版并校验正式目录。

    python -I -B -X utf8 "{HERE/'publish.py'}" rollback {a.label} --plan {a.plan} --delta {a.delta} --pck {a.pck} --confirm rollback-{a.label}

若其他临时目录已离线，完整旧包即可独立用于恢复，不需要重新打包或读取原资产。
1. 正常退出游戏，核实没有运行中的 Wingless.exe，独占锁定正式 EXE，不操作用户存档。
2. 对照以上两个 SHA-256 和 backup.json 中的正式目录确认对象。遇到未识别版本或链接立即停止。
3. 先将当前正式包独立复制到另一处并校验。确认 X 盘可用空间可容纳一个旧包并另留 64 MiB。
4. 在正式目录同卷的单独临时目录新建普通文件，将旧包内容复制到该文件，刷新磁盘并复算旧摘要。保留这里的只读备份。
5. 重核 EXE 锁及正式包摘要，用 Windows 同卷原子替换仅切换 {GAME/PACK}，确认摘要与备份一致。不得先删除现有主包。
6. 若切换后核验失败，按相同流程从已验证的另一份新版副本恢复。打开游戏和正常退出复核需使用隔离的测试档。
"""
    reference(child/'回退说明.md',note.encode('utf-8-sig'),create)
    return backup
def exchange(tx,current,target,src,undo,exe,a,forward):
    ready=HERE/(tx.name+'-new.pck')
    copy_exact(src,ready,target[PACK])
    capacity(current,target,True)
    h.inventory(current,exe)
    sealed(undo,current[PACK])
    guard()
    pub.move_one(GAME/PACK,current[PACK],target[PACK],ready,None)
    try:
        h.inventory(target,exe)
        sealed(undo,current[PACK])
        if forward:
            require(b.archived(a)==json.loads(pinned(OUT/a.label/'delta.json',a.delta)),'post-switch archive proof')
            reserve(a,False)
        emit(tx/'verified.json',canonical(dict(files=target,backup=(PRE/PACK).as_posix(),undo=undo.as_posix())))
    except BaseException:
        sealed(undo,current[PACK])
        revert=HERE/(tx.name+'-revert.pck')
        copy_exact(undo,revert,current[PACK])
        pub.move_one(GAME/PACK,target[PACK],current[PACK],revert,None)
        h.inventory(current,exe)
        emit(tx/'restored.json',canonical(current))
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
    guard()
    with pub.locked(GAME/EXE,BASELINE[EXE]) as exe:
        guard()
        h.inventory(current,exe)
        pub.exclusive_or_absent(GAME/PACK,current[PACK])
        if not forward:reserve(args,False)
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
        available=capacity(current,target)
        if args.action=='preflight':
            print('preflight',args.pck,'ready, no installation',shutil.disk_usage(HERE).free,shutil.disk_usage(OUT).free)
            return
        tx=f.subdirectory(OUT,'tx-'+args.label+'-'+args.action+'-'+uuid.uuid4().hex)
        emit(tx/'intent.json',canonical(dict(operation=args.action,delta=args.delta,plan=args.plan,backup=(PRE/PACK).as_posix(),available=available,
            **{'from':current[PACK],'to':target[PACK]},runner=b.digest(HERE/'publish.py'))))
        if forward:
            undo=reserve(args,True)
            src=OUT/args.label/PACK
        else:
            src=PRE/PACK
            undo=tx/'withdrawn.pck'
            copy_exact(GAME/PACK,undo,current[PACK])
            seal_new(undo)
        exchange(tx,current,target,src,undo,exe,args,forward)
        print(args.action,target[PACK]['sha256'],tx.name,'backup',PRE/PACK)
def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('action',choices=['preflight','install','installed','rollback'])
    parser.add_argument('label',type=f.version)
    for k in ['plan','pck','delta']:parser.add_argument('--'+k,required=True)
    parser.add_argument('--confirm')
    run(parser.parse_args())
if __name__=='__main__':main()
