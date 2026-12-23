"""Overlay the reviewed motion sources on gallery02. Single-control transaction; no game launch."""
import argparse, hashlib, os, sys, re, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
B=HERE.parent
H=B.parent/'hotfix-20261220/release'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 on X')
if (H/'hotfix.py').resolve(strict=True)!=H/'hotfix.py' or hashlib.sha256((H/'hotfix.py').read_bytes()).hexdigest()!='85053d46823b0ba3bbd91f3e3d89d74fd4ee8a143acecdbad3ea86d22bd75105':
    raise SystemExit('unexpected single-control helper')
sys.path.insert(0,str(H))
import hotfix as h
from hotfix import require, digest, pinned, sha, plain, facts, canonical, emit, pk, f, pub, ROOT, GAME, PACK, EXE
OUT=ROOT/'临时/Wingless-CGBreath-20261220/release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-cgbreath-20261220'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='ee3da3d4bde423151a3f83be020f01bd94bb0460a60d211aab50b6692a32d5de'
BASE='742653757d52630616a214dd73d4d33d2ba5c362202e6ecfaf5a719eef1f64d6'
BASE_PATH=ROOT/'临时/Wingless-Gallery-20261220/release/gallery02'
PRIOR=json.loads(pinned(BASE_PATH/'delta.json',BASE))
BASELINE=h.BASELINE|PRIOR['controls']
require(PRIOR['label']=='gallery02' and PRIOR['base']==h.PIN and BASELINE[PACK]['sha256']==PIN and
        BASELINE[f.DOC]['sha256']=='8803fedabc294590b4c8777bb0f7b6b9b1d49177f43c5f016447b928c37afa6a','base')
BUILDER=digest(HERE/'breath.py')
PATH='motion/events/'
FILES={'motion/events.gd'}|{PATH+x for x in ('surface.gd','contract.gd','paper.gdshader','basic.gdshader','custom.gdshader','plain.gdshader')}
def scope(keys,old):
    require(set(keys)==FILES and len(keys)==len(FILES),'scope')
    for key in keys:
        require(f.relative(key) in old and key not in pk.FIXED and key not in h.fast and all(key not in v['code'] for v in h.fast.values()),key)
def signatures(parts):
    for path,targets in [('contract.gd',{'SURFACE':'surface.gd','SHADER':'paper.gdshader','INDEX':'index.json','LINKS':'links.json'}),
                         ('surface.gd',{'BASIC':'basic.gdshader','CUSTOM':'custom.gdshader','PLAIN':'plain.gdshader'})]:
        for name,entry in targets.items():
            values=re.findall(rb'(?m)^const '+name.encode()+rb' := "([a-f0-9]{64})"',parts[PATH+path])
            require(values==[sha(parts[PATH+entry]).encode()],'contract '+name)
    links=json.loads(parts[PATH+'links.json'])
    require(len(links['gallery'])==229 and len(links['story'])==440,'mapping')
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    require(len(old)==782 and pk.encode(raw,old)==raw and pk.verify_refs(old)==515,'source')
    signatures(old)
    h.fast_check(old)
    return raw,old
def plan(label,old):
    require(re.fullmatch('(?:preview|breath)[0-9]{2}',label),'label')
    root=plain(B/'motion/project',directory=True)
    scope([p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()],old)
    changes={}
    for k in sorted(FILES):
        raw=plain(root/k,single=True).read_bytes()
        require(raw!=old[k] and raw and b'\x00' not in raw and not re.search(
            r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-CGBreath-20261220',raw.decode('utf8')),'invalid source '+k)
        changes[k]=raw
    signatures(old|changes)
    overlay={k:{'bytes':len(v),'sha256':sha(v),'before':sha(old[k])} for k,v in changes.items()}
    return {'format':'wingless-cgbreath-plan/1','base':PIN,'root':BASE,'builder':BUILDER,'label':label,'overlay':overlay},changes
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    refs=h.validate(before,old,after,new,overlay)
    signatures(new)
    require(refs==515 and len(new)==782 and pk.encode(before,new)==after,'unexpected layout or references')
    return spec|{'format':'wingless-cgbreath-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
                 'items':len(new),'unchanged':len(new)-len(overlay),'references':refs}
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
        require(plan(a.label,old)==(spec,changes) and digest(GAME/PACK)==PIN,'source drift')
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
    require(record==canonical(spec) and spec['format']=='wingless-cgbreath-plan/1' and spec['base']==PIN and
            spec['root']==BASE and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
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
        require(re.fullmatch('breath[0-9]{2}',a.label),'no preview cutover')
        if a.action in ('install','rollback'):require(a.confirm==a.action+'-'+a.label,'explicit cutover only')
        h.release(a)
if __name__=='__main__':main()
