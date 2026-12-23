"""Overlay the reviewed motion sources and staged corrections on breath01. Single-control transaction; no game launch."""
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
OUT=ROOT/'临时/Wingless-Stage210-20261220/release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-stage210-20261220'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
GALLERY='742653757d52630616a214dd73d4d33d2ba5c362202e6ecfaf5a719eef1f64d6'
BASE='e8342850afa4a9914772f95155df63fa2a7fafd57083b759c09cc415f5a3dccb'
GALLERY_PATH=ROOT/'临时/Wingless-Gallery-20261220/release/gallery02'
BASE_PATH=ROOT/'临时/Wingless-CGBreath-20261220/release/breath01'
PRIOR=json.loads(pinned(BASE_PATH/'delta.json',BASE))
OLDER=json.loads(pinned(GALLERY_PATH/'delta.json',GALLERY))
BASELINE=h.BASELINE|OLDER['controls']|{PACK:{'sha256':PIN,'bytes':PRIOR['bytes']}}
require(OLDER['label']=='gallery02' and OLDER['base']==h.PIN and OLDER['pck']==PRIOR['base'] and PRIOR['label']=='breath01'
        and PRIOR['pck']==PIN and PRIOR['root']==GALLERY and
        BASELINE[f.DOC]['sha256']=='8803fedabc294590b4c8777bb0f7b6b9b1d49177f43c5f016447b928c37afa6a','base')
BUILDER=digest(HERE/'integrate.py')
MOTION_SEAL='f1bcaef614eb7b5b4ccf5cb0099f8a9791517e5b47d1a20ecbb48e58514a8441'
S1={"formal/presentation.gd":"b2627328d47bce2e2ffeba38892f0cfb10b86a4932d720d77e7dda941a995d0c","formal/session_cues.gd":"544f53854d4132ed0edf012e99e880628d0339f7dfeb366b3d5e04d2b84bda84","formal/session_cue_catalog.gd":"646173e8223406fae57b0e0af7063889609cd6d65bc3574145e0c925d1245ba0","formal/presentation_optional_inputs.gd":"afffda36563cb40941e2466870f35fb15faba2ee67a23ac49a28683605cf1323"}
EXTRA={k:(B/'stage/project'/k,p) for k,p in S1.items()}
PATH='motion/events/'
FILES={'motion/events.gd'}|{PATH+x for x in ('surface.gd','contract.gd','paper.gdshader','basic.gdshader','custom.gdshader','plain.gdshader')}
def scope(keys,old):
    require(set(keys)==FILES|set(EXTRA) and len(keys)==len(FILES)+len(EXTRA),'scope')
    for key in keys:
        require(f.relative(key) in old and key not in pk.FIXED and (key in S1 or key not in h.fast and all(key not in v['code'] for v in h.fast.values())),key)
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
    require(re.fullmatch('(?:preview|stage)[0-9]{2}',label),'label')
    require(label.startswith('preview') or EXTRA,'incomplete stage package')
    motion=json.loads(pinned(B/'motion/r01.json',MOTION_SEAL))
    require(motion['base']==PIN and motion['reference']==OLDER['pck'] and motion['factor']==.15 and set(motion['files'])==FILES,'motion source')
    root=plain(B/'motion/project',directory=True)
    scope([p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()]+list(EXTRA),old)
    changes={}
    for k in sorted(FILES|set(EXTRA)):
        raw=plain(EXTRA[k][0] if k in EXTRA else root/k,single=True).read_bytes()
        require(sha(raw)==(EXTRA[k][1] if k in EXTRA else motion['files'][k]['sha256']),'source drift '+k)
        if k in FILES:
            require(motion['files'][k]['base']==sha(old[k]) and motion['files'][k]['bytes']==len(raw),'baseline drift '+k)
        require(raw!=old[k] and raw and b'\x00' not in raw and not re.search(
            r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Stage210-20261220',raw.decode('utf8')),'invalid source '+k)
        changes[k]=raw
    signatures(old|changes)
    overlay={k:{'bytes':len(v),'sha256':sha(v),'before':sha(old[k])} for k,v in changes.items()}
    return {'format':'wingless-stage210-plan/1','base':PIN,'root':BASE,'builder':BUILDER,'label':label,'overlay':overlay},changes
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    scope(overlay,old)
    require(list(old)==list(new) and {k for k in old if new[k]!=old[k]}==set(overlay),'unexpected delta')
    for k,row in overlay.items():
        require(row=={'before':sha(old[k]),'sha256':sha(new[k]),'bytes':len(new[k])},'wrong script '+k)
        if k in EXTRA:require(sha(new[k])==EXTRA[k][1],'source identity')
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header drift')
    h.fast_check(old)
    for k,row in h.fast.items():
        pin=sha('\n'.join(sha(new[path]) for path in row['code']).encode()).encode()
        prev=row['expected_raw'].encode()
        if pin!=prev:
            require(k in ('formal/session_cue_catalog.gd','formal/presentation_optional_inputs.gd') and old[k].count(prev)==1 and new[k]==old[k].replace(prev,pin),'raw bindings '+k)
        else:require(old[k]==new[k],'unrelated validator '+k)
    refs=pk.verify_refs(new)
    signatures(new)
    require(refs==515 and len(new)==782 and pk.encode(before,new)==after,'unexpected layout or references')
    return spec|{'format':'wingless-stage210-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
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
    require(record==canonical(spec) and spec['format']=='wingless-stage210-plan/1' and spec['base']==PIN and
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
        require(re.fullmatch('stage[0-9]{2}',a.label) and EXTRA,'no preview cutover')
        if a.action in ('install','rollback'):require(a.confirm==a.action+'-'+a.label,'explicit cutover only')
        h.release(a)
if __name__=='__main__':main()
