"""Build immutable local eyelid overlays on E. The installed package is never written by this script."""
from pathlib import Path
import os,sys,re,json,hashlib,stat,shutil,argparse
HERE=Path(__file__).resolve().parent
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and os.name=='nt' and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 on X')
B=HERE.parent
LAST=B.parent/'eyelids-20261222/release'
sys.path.insert(0,str(LAST))
SRC=LAST/'blink_v2.py'
if SRC.resolve(strict=True)!=SRC or hashlib.sha256(SRC.read_bytes()).hexdigest()!='a910b82caea6c42ed9bac2227d78c298fefe83079532013d737515be24a10082':
    raise SystemExit('predecessor source drift')
import blink_v2 as panels
from blink_v2 import v1,g,h,e,require,pinned,digest,sha,canonical,ROOT,GAME,PACK,E
from blink import f,pk,signature,EXE,pub,emit
T=Path('E:/Wingless-Eyelids-20261222b')
OUT=T/'release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-sweep-20261222b'
PRIOR_DIR=ROOT/'临时/Wingless-Eyelids-20261222/release'
PIN='f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f'
BASE='44fdd90a9fc81cdae4a8f0658cc49a04fe3bc7b49eb5a50d5e744fdd65c75150'
PARENT='698bad67bc8131afb15f4228f27df843e6ac7a44f05587453f5a4fbe4de9461c'
PRIOR=json.loads(pinned(PRIOR_DIR/'blink05/delta.json',BASE))
PLAN=json.loads(pinned(PRIOR_DIR/'blink05.plan.json',PARENT))
require(PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT and PRIOR['items']==887 and
        PRIOR['manifest']==PLAN['manifest']=='ea50d6224dd6e93f86c3829d0e64484488ac973095261fee7a067c84e15cff55','predecessor')
BASELINE=v1.BASELINE|{PACK:dict(sha256=PIN,bytes=PRIOR['bytes'])}
BUILDER=digest(HERE/'sweep.py')
x_plain=f.plain
def plain(p,*,directory=False,single=False):
    if not p.is_relative_to(T):return x_plain(p,directory=directory,single=single)
    require(p.is_absolute() and p.resolve(strict=True)==p and '..' not in p.parts and p.drive.upper()=='E:',p)
    node=p
    while True:
        require(not node.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,node)
        if node==T:break
        node=node.parent
    require(p.is_dir() if directory else p.is_file(),p)
    if single:require(p.stat().st_nlink==1,'unexpected linked input '+str(p))
    return p
f.plain=h.plain=v1.plain=plain
for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(plain(OUT,directory=True))
def plan(label,pin,old):
    require(re.fullmatch('sweep[0-9]{2}',label) and label!='sweep00','release label')
    root=B/'integration'/('r'+label[-2:])
    manifest=json.loads(pinned(root/'manifest.json',pin))
    doc=json.loads(pinned(root/'delta.json',manifest['delta_sha256']))
    require(doc['version']==manifest['version']==root.name and doc['base']==manifest['base']==PIN and doc['slots'] and
        manifest['base_manifest']==PRIOR['manifest'] and all(manifest[k]==PRIOR['modes'][k] for k in ('gallery','story')),'integration identity')
    files=manifest['files']
    v1.scope(files,old)
    project=plain(T/'integration'/root.name/'project',directory=True)
    require({p.relative_to(project).as_posix() for p in project.rglob('*') if p.is_file()}==set(files),'delivery tree')
    changes={};overlay={}
    for path,pin2 in sorted(files.items()):
        raw=pinned(project/path,pin2,shared=True)
        require(raw and raw!=old[path],'no-op '+path)
        if not path.endswith('.bin'):
            require(b'\0'not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Eyelids-|static func profile\(',raw.decode('utf8')),'unexpected content')
        changes[path]=raw
        overlay[path]=v1.row(raw,old[path])
    patch=panels.inspect_panels(old,old|changes)
    meta=doc.get('panels',{})
    require(meta.keys()==patch.keys(),'undeclared atlas edits')
    for key,item in patch.items():
        require(item['slot'] in doc['slots'] and key in doc['cards'] and all(meta[key][k]==value for k,value in item.items()),'panel manifest '+key)
    return dict(format='wingless-sweep-plan/1',base=PIN,root=BASE,label=label,builder=BUILDER,manifest=pin,
        integration_delta=manifest['delta_sha256'],overlay=overlay,prior_builder=digest(SRC),panels=patch),changes
original_delta=v1.delta
def delta(before,old,after,new,spec):
    obj=original_delta(before,old,after,new,spec)
    require(new['motion/events.gd']==old['motion/events.gd'],'timing controller change')
    return obj|dict(format='wingless-sweep-delta/1')
def archived(a):
    folder=PRE/f.version(a.label)
    before=pinned(PRE/PACK,PIN)
    after=pinned(GAME/PACK,a.pck)
    raw=pinned(folder/'plan.json',a.plan)
    spec=json.loads(raw)
    require(raw==canonical(spec) and spec['format']=='wingless-sweep-plan/1' and spec['base']==PIN and spec['root']==BASE
            and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
    obj=delta(before,pk.parse(before),after,pk.parse(after),spec)
    require(pinned(folder/'delta.json',a.delta)==canonical(obj),'archive mismatch')
    return obj
v1.B,v1.PRIOR,v1.PLAN,v1.PARENT,v1.BASE,v1.BUILDER=B,PRIOR,PLAN,PARENT,BASE,BUILDER
v1.PIN,v1.OUT,v1.PRE,v1.BASELINE=PIN,OUT,PRE,BASELINE
v1.plan,v1.delta=plan,delta
h.PIN,h.OUT,h.PRE,h.BASELINE,h.archived=PIN,OUT,PRE,BASELINE,archived
def main():
    cli=argparse.ArgumentParser(allow_abbrev=False)
    ops=cli.add_subparsers(dest='action',required=True)
    for op in ('plan','build','check'):
        p=ops.add_parser(op,allow_abbrev=False)
        p.add_argument('label',type=f.version)
        p.add_argument('--manifest' if op=='plan' else '--plan',required=True)
        if op=='check':
            p.add_argument('--pck',required=True)
            p.add_argument('--delta',required=True)
    a=cli.parse_args()
    v1.candidate(a)
if __name__=='__main__':main()
