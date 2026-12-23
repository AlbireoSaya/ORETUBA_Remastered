"""P2. Prior portrait01 PCK plus an exact list of original PNG bytes and runtime scripts."""
from pathlib import Path
import sys, os, hashlib, json, re, argparse, struct, shutil
HERE=Path(__file__).resolve().parent
B=HERE.parent
P=B/'release'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):raise SystemExit('Use python -I -B -X utf8 on X')
path=P/'portrait_release.py'
if path.resolve(strict=True)!=path or hashlib.sha256(path.read_bytes()).hexdigest()!='d1d31a2a411f91ff10e49af54464638b19c93e209c25def5849529adcfab2a86':raise SystemExit('wrong predecessor')
sys.path.insert(0,str(P))
import portrait_release as p
from portrait_release import J,j,s,h,require,digest,pinned,sha,plain,facts,canonical,emit,pk,f,pub,ROOT,GAME,PACK,EXE,signature,VALIDATOR,COVERED
OUT=ROOT/'临时/Wingless-PortraitReuse-20261220/release2'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-portrait02-20261221'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='e2674b022f75483ef93c16bca0c667adc0f7d7146270275869612dfe00765c0a'
BASE='a438e112c3fe53d67d23b4a3e512fee2d615826cd32db3aafd0a87ee24643cad'
PARENT='38510c4b67acba16a0c2ad2186d0db402c92f062f0928e5dc5974ce7963ba89c'
PRIOR=json.loads(pinned(p.OUT/'portrait01/delta.json',BASE))
PLAN=json.loads(pinned(p.OUT/'portrait01.plan.json',PARENT))
require(PLAN['label']=='portrait01' and PLAN['builder']==p.BUILDER and PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT,'portrait01')
BASELINE=p.BASELINE|{PACK:{'sha256':PIN,'bytes':PRIOR['bytes']}}
BUILDER=digest(HERE/'cast_release.py')
LABEL='portrait02'
OWNER=B/'runtime/r02'
FILES={"formal/portrait_reuse.gd":"997e2a1ded769d6c8948c84128231ee9520ee0af29c0e29d68069c7b6af271f0","formal/np_r10_media_access.gd":"584052f40c0f8615c1998d3da58d46d07923b90bd0c6ad574769fe49aae50e36","formal/np_original_expression.gd":"97e15b618870d6c7977fa9892c55e990ccf75deb9236221ed1fa3157805e8794","formal/unified_picture_store.gd":"fb7e8b4a79410c5960916464f3cd6047331e5581cacbf0de99d1f1cf8c17e539","formal/presentation_catalog.gd":"f74b6a19b95b6a213022bed16396f3180637bc86720e446635924efad0b766cf","formal/pc_native_portrait_texture.gd":"b235db210f5360da9ebac9545795014c77f54e598eebc05254b8f4a78e6bb541","motion/actors/drawing.gd":"d919a8b5213abab9f96178c83844e4c3c04615edf5cc5170e4b4506d314b044b"}
SEAL='de04a8ed2dbaf2c45cfcc002223abfcd8daa9812343b5ba168ba47a894f691ac'
ASSETS='559d20010bd40fc5ea74e4eb90399e087c5ed1ca5fbee8557848dcad049cec5c'
ART_SHA='f2b123ddbe3ce4443442aacc5cae2b45fb1ddf819a0b255f74b8152f7c02231b'
ADD=["formal/portrait_reuse.gd"]
PHOTO=re.compile(r'portrait-reuse/([a-f0-9]{64})\.png')
def scope(keys,old):
    keys=set(keys)
    code=set(FILES)
    require(code<=keys and code-old.keys()==set(ADD) and VALIDATOR not in code,'script scope')
    for k in keys:
        require(f.relative(k)==k and k not in pk.FIXED,'unexpected key')
        if k in code:
            require(k.endswith('.gd') and k not in h.fast,k)
            for seal,entry in h.fast.items():
                if k in entry['code']:require(seal==VALIDATOR and k==COVERED,'unexpected code dependency '+k)
        elif k!=VALIDATOR:require(k not in old and PHOTO.fullmatch(k),'unexpected addition '+k)
    require((COVERED in code)==(VALIDATOR in keys),'incomplete witness')
def validate(raw,old):
    jump=pinned(j.OUT/'jump02'/PACK,p.PIN,shared=True)
    original=pk.parse(jump)
    p.validate(jump,original)
    require(p.delta(jump,original,raw,old,PLAN)==PRIOR,'baseline chain')
    require(len(old)==784 and pk.verify_refs(old)==517,'source')
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    validate(raw,old)
    return raw,old
def photo(raw):
    require(raw[:16]==b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' and raw[-12:]==b'\0\0\0\0IEND\xaeB\x60\x82','image format')
    return list(struct.unpack_from('>II',raw,16))
def row(raw,prior=None):
    return {'bytes':len(raw),'sha256':sha(raw),'before':sha(prior) if prior is not None else None}
def art_index(overlay):
    return sha(canonical({k:v for k,v in overlay.items() if PHOTO.fullmatch(k)}))
def plan(label,old):
    require(label==LABEL,'label')
    receipt=json.loads(pinned(OWNER/'r02.json',SEAL))
    assets=json.loads(pinned(OWNER/'assets.json',ASSETS))
    require(receipt['story']==PIN and set(receipt['scripts'])==set(FILES) and isinstance(assets,list),'wrong runtime manifest')
    root=plain(OWNER/'project',directory=True)
    require({k.relative_to(root).as_posix() for k in root.rglob('*') if k.is_file()}==set(FILES),'module list')
    changes={}
    overlay={}
    for k in sorted(FILES):
        raw=pinned(root/k,FILES[k])
        require(raw and raw!=old.get(k) and k.endswith('.gd') and b'\0' not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-PortraitReuse-20261220',raw.decode('utf8')),'invalid source '+k)
        code=receipt['scripts'][k]
        overlay[k]=row(raw,old.get(k))
        require(code['prior']==overlay[k]['before'] and code['result']==FILES[k],'runtime pin '+k)
        changes[k]=raw
    if COVERED in changes:
        left=signature(old,VALIDATOR)
        right=signature(old|changes,VALIDATOR)
        require(left!=right and old[VALIDATOR].count(left)==1 and h.fast[VALIDATOR]['code'].count(COVERED)==1,'binding')
        changes[VALIDATOR]=old[VALIDATOR].replace(left,right)
        overlay[VALIDATOR]=row(changes[VALIDATOR],old[VALIDATOR])
    for a in assets:
        k=a['target']
        match=PHOTO.fullmatch(k)
        require(match and match[1]==a['sha256'] and k not in old and k not in changes,'art target')
        name=f.relative(a['path'].replace('\\','/'))
        require(name.startswith(tuple(["工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/游戏资源库/","工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/美术统一_超分/"])) and name.lower().endswith('.png'),'unexpected asset root')
        raw=pinned(ROOT/name,match[1],shared=True)
        size=photo(raw)
        require(size==a['size'] and all(0<v<=16384 for v in size),'image dimensions')
        changes[k]=raw
        overlay[k]=row(raw)|{'pixels':size}
    scope(changes,old)
    require(art_index(overlay)==ART_SHA,'art set changed')
    return {'format':'wingless-cast-plan/1','base':PIN,'root':BASE,'builder':BUILDER,'label':label,'seal':SEAL,'assets':ASSETS,'overlay':overlay},changes
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    scope(overlay,old)
    require(spec['seal']==SEAL and spec['assets']==ASSETS and art_index(overlay)==ART_SHA,'manifest')
    require(set(new)==set(old)|set(overlay) and {k for k in new if new[k]!=old.get(k)}==set(overlay),'unexpected delta')
    for k,expected in overlay.items():
        measured=row(new[k],old.get(k))
        match=PHOTO.fullmatch(k)
        if match:
            require(measured['sha256']==match[1],'unexpected art')
            measured['pixels']=photo(new[k])
        else:require(k==VALIDATOR or measured['sha256']==FILES[k],'wrong script '+k)
        require(measured==expected,'wrong content '+k)
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header drift')
    for k in h.fast:
        left,right=signature(old,k),signature(new,k)
        require(old[k].count(left)==1 and (left!=right)==(k in overlay) and new[k]==old[k].replace(left,right),'validator '+k)
    refs=pk.verify_refs(new)
    s.signatures(new)
    require(refs==518 and pk.encode(before,new)==after,'layout or references')
    return spec|{'format':'wingless-cast-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
                 'items':len(new),'unchanged':len(new)-len(overlay),'references':refs,'added':len(new)-len(old)}
def candidate(a):
    before,old=source()
    spec,changes=plan(a.label,old)
    pp=h.plan_file(a.label)
    if a.action=='plan':
        emit(pp,canonical(spec))
        print('plan',digest(pp),'files',len(changes))
        return
    require(pinned(pp,a.plan)==canonical(spec),'input drift')
    after=pk.encode(before,old|changes)
    obj=delta(before,old,after,pk.parse(after),spec)
    out=OUT/a.label
    pin=sha(canonical(obj))
    if a.action=='build':
        require(plan(a.label,old)==(spec,changes) and digest(GAME/PACK)==PIN and shutil.disk_usage(OUT).free>4*len(after),'source drift')
        out.mkdir()
        emit(out/PACK,after)
        emit(out/'delta.json',canonical(obj))
    else:require(a.pck==obj['pck'] and a.delta==pin,'pin drift')
    require(pinned(out/'delta.json',pin)==canonical(obj) and pinned(out/PACK,obj['pck'],shared=True)==after,'readback')
    print(a.label,'pck',obj['pck'],'delta',pin,'unchanged',obj['unchanged'])
    return obj
def archived(a):
    folder=PRE/f.version(a.label)
    before=pinned(PRE/PACK,PIN)
    after=pinned(GAME/PACK,a.pck)
    record=pinned(folder/'plan.json',a.plan)
    spec=json.loads(record)
    require(record==canonical(spec) and spec['format']=='wingless-cast-plan/1' and spec['base']==PIN and
            spec['root']==BASE and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
    validate(before,pk.parse(before))
    obj=delta(before,pk.parse(before),after,pk.parse(after),spec)
    require(pinned(folder/'delta.json',a.delta)==canonical(obj),'archive mismatch')
    return obj
# Bind the pinned single-member replacement routine, keeping its process locks, inventory and rollback guards.
h.OUT,h.PRE,h.PIN,h.BASELINE=OUT,PRE,PIN,BASELINE
h.candidate,h.archived,h.scope=candidate,archived,scope
def main():
    cli=argparse.ArgumentParser(allow_abbrev=False)
    ops=cli.add_subparsers(dest='action',required=True)
    ops.add_parser('baseline')
    for op in ('plan','build','check','preflight','install','installed','rollback'):
        p=ops.add_parser(op,allow_abbrev=False)
        p.add_argument('label',type=f.version)
        if op!='plan':p.add_argument('--plan',required=True)
        if op not in ('plan','build'):
            p.add_argument('--pck',required=True)
            p.add_argument('--delta',required=True)
        if op in ('install','rollback'):p.add_argument('--confirm',required=True)
    a=cli.parse_args()
    if a.action=='baseline':
        h.inventory(BASELINE)
        print('baseline',PIN,len(source()[1]),'members')
    elif a.action in ('plan','build','check'):candidate(a)
    else:
        require(a.label==LABEL and LABEL.startswith('portrait') and FILES,'no preview cutover')
        if a.action in ('install','rollback'):require(a.confirm==a.action+'-'+a.label,'explicit cutover only')
        h.release(a)
if __name__=='__main__':main()
