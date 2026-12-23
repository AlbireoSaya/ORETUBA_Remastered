"""CUT-v1: preserve the A-v2 harness, encoder, capture clock and private-seat guard."""
from pathlib import Path
import sys, json, re, argparse
sys.dont_write_bytecode=True
import 立绘实机 as previous
from 立绘实机 import guard, ROOT, STUDY, PROJECT, PACKAGE, TOOLS, digest, check, read, write, source, receipt, WAV
E=STUDY/'证据/明日香直切'
PRIOR=STUDY/'证据/明日香分层'
T=ROOT/'临时/Wingless-15-Actor-Cut/release'
M=PRIOR/'冻结清单.sha256'
DRIVER=TOOLS/'直切采样.gd'
RUN=Path(__file__)
check(digest(M)=='6976c0fd9a95fde0f142e6399d626a3d8895e2b9324e60562df12c2645d58bbe','Bad A-v2 baseline')
check(digest(PRIOR/'配套清单.sha256')=='daac824253da43b0427fc014bac3e7af215f2fdf3bfccf1ced94a5b3a0409f17','Bad prior evidence')
BASE={k:v for v,k in (s.split('  ',1) for s in M.read_text('utf8').splitlines())}
OLD={k[8:]:v for k,v in BASE.items() if k.startswith('project/')}
AUX={k:v for v,k in (s.split('  ',1) for s in (PRIOR/'配套清单.sha256').read_text('utf8').splitlines())}
check(len(BASE)==192 and len(OLD)==187,'Missing baseline item')
for name,h in AUX.items():
    if name.startswith('工具/'):check(digest(STUDY/name)==h,name)
previous.E,previous.T,previous.DRIVER,previous.BASE,previous.OLD=E,T,DRIVER,BASE,OLD
guard.TEMP,guard.HOST,guard.BASELINE=T,T/'sdk',BASE
CORE={'actor/studio.gd','actor/rig/rig.gd','actor/rig/sleeves.gdshader'}
guard.MUTABLE=CORE|{'actor/rig/sheet.gd'}
PACK=PACKAGE/'AsukaMotion.pck'
def backup():
    folder=E/'更新前文本'
    check(digest(folder/'清单.sha256')=='b2f7d64826036fb30c43d77ca9f5893a3356432b85634f3cb8e89abbeb911a27','Changed text backup')
    check(digest(E/'替换前数据包.zip')=='55faa8795beda6e384771d601f8868617de4d58d16a6ddc5a7315854309aacae','Changed package backup')
    for row in (folder/'清单.sha256').read_text('utf8').splitlines():
        h,f=row.split('  ',1)
        check(digest(folder/f)==h and h==(BASE|AUX)[f.removesuffix('.txt')],f)
    check(PACK.resolve()==PACK and PACK.stat().st_nlink==1,'PCK link')
    for k in guard.MUTABLE:check((PROJECT/k).stat().st_nlink==1,k)

def changes():
    now=source()
    check(now.keys()==OLD.keys(),'File list changed')
    delta={k for k in now if now[k]!=OLD[k]}
    check(CORE<=delta<=guard.MUTABLE,delta)
    return delta

def validate(mode):
    check(mode in ('sample','movie','controls','native','export','perf'),mode)
    previous.original_validator(mode)
    backup()
    changes()
    check({p.name for p in PACKAGE.iterdir()}=={k[8:] for k in BASE if k.startswith('Windows/')},'Windows contents changed')
    check(guard.app_idle(),'Existing AsukaMotion instance')
    if mode=='native':
        dep=read(T/read(T/'deployment.json')['label']/'result.json')
        check(dep['after']==source() and dep['deployment']['current']==digest(PACK),'Wrong deployed package')
    else:
        check(digest(PACK)==BASE['Windows/AsukaMotion.pck'],'Prior package changed')

def inspect_pack(path,before):
    previous.original_verify(path,before)
    backup()
    old=guard.inventory(PACK)
    new=guard.inventory(path)
    check(old.keys()==new.keys() and len(new)==170,'Pack manifest mismatch')
    modified={k for k in new if new[k]!=old[k]}
    expected={k+'c' if k.endswith('.gd') else k for k in changes()}
    check(expected<=modified<=expected|{'project.binary','.godot/uid_cache.bin','.godot/global_script_class_cache.cfg'},sorted(modified))
    sound=read(PRIOR/'语音导入.json')
    check(new[sound['path']]['sha256']==sound['sha256'],'Audio sample changed')
    check(source()==before and digest(PACK)==BASE['Windows/AsukaMotion.pck'],'Race during export')
    write(T/path.stem.removeprefix('.pending-')/'pack-delta.json',{k:[old[k],new[k]] for k in sorted(modified)})
guard.validate_base=validate
guard.verify_pack=inspect_pack
def invoke(mode,label,verified='',actions=()):
    check(bool(re.fullmatch('[a-z][a-z0-9_-]{1,36}',label)),label)
    if mode=='export':
        check(digest(RUN)==read(E/'预检.json')['cut_runner'],'Runner changed')
        check(digest(DRIVER)==read(E/'预检.json')['cut_probe'],'Probe changed')
    previous.invoke(mode,label,cases='quick' if mode=='sample' else 'cut',verified=verified,actions=actions)
    write(T/label/'cut-input.json',dict(runner=digest(RUN),driver=digest(DRIVER),base=digest(M)))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['sample','movie','controls','native','export','perf'])
    parser.add_argument('label')
    parser.add_argument('actions',nargs='*')
    parser.add_argument('--verified',default='')
    invoke(**vars(parser.parse_args()))

