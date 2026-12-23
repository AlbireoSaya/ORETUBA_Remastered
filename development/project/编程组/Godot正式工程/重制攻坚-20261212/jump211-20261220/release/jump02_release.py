"""Pinned minimal overlays on stage01. No live launch. Guarded single-file release."""
import argparse, hashlib, json, os, re, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
B=HERE.parent
S=B.parent/'stage210-20261220/release'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 on X')
path=S/'stage_release.py'
if path.resolve(strict=True)!=path or hashlib.sha256(path.read_bytes()).hexdigest()!='c4387cdfcb6d9fedaf9482fb3df95f8aea73efb42a998bc8a48006fcf7e6f7cf':
    raise SystemExit('missing pinned predecessor')
sys.path.insert(0,str(S))
import stage_release as s
from stage_release import h,require,digest,pinned,sha,plain,facts,canonical,emit,pk,f,pub,ROOT,GAME,PACK,EXE
OUT=ROOT/'临时/Wingless-Jump211-20261220/release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-jump211-20261220'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
BASE='7a3bb0f3a56e4944c7658c6ebfa24302d371449b7be3adf31b1a909338d2d8a0'
PARENT='cfa6c83d123e9aaf74dc41e5fbf72e6a8d16828a5902fff443d4e5fadb385618'
PRIOR=json.loads(pinned(s.OUT/'stage01/delta.json',BASE))
PLAN=json.loads(pinned(s.OUT/'stage01.plan.json',PARENT))
require(PLAN['label']=='stage01' and PLAN['builder']==s.BUILDER and PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT,'stage01')
BASELINE=s.BASELINE|{PACK:{'sha256':PIN,'bytes':PRIOR['bytes']}}
BUILDER=digest(HERE/'jump02_release.py')
LABEL='jump02'
MODULES={
'ending':{'formal/ui/ending/film.gd':'f5f716d977b3361df65b5ba687890d889a463164b2d58007a6ec5d7c48050d46','formal/ui/story_completion.gd':'01ad1f225eb65c034299bb1f3ec6c4f52cccf137e15ae09b8b00f1581ef34b2d'},
"story/slot03":{"formal/presentation_optional_inputs.gd":"7874c3511ba245e19a4196874a456f83066a412adac125dbd46fc49e2762643f","formal/session.gd":"e87112d2fbacbca2e1ceb874e48e165b5fdb83e37f9201920adda62067d4fad9","formal/session_cue_catalog.gd":"056f4c766b7da79ac654bc6d6d53805ce9bcc95e1cd0fc73121fd7993c2e89e1","formal/session_cues.gd":"3d1cb4ffb3383ceca9d574599d8b5c156dbf4dbd4656d245d6ac10ef04ae64b5","formal/presentation.gd":"95b0f1fa0d70f7a9e85993a0f46cc237efaea16bd791363e4d3eb990881f1ca1"}}
FILES={key:pin for files in MODULES.values() for key,pin in files.items()}
def scope(keys,old):
    require(set(keys)==set(FILES) and len(keys)==len(FILES)==sum(map(len,MODULES.values())),'scope')
    for key in keys:
        require(f.relative(key)==key and key in old and key not in pk.FIXED and (key in ('formal/session_cues.gd','formal/session_cue_catalog.gd','formal/presentation_optional_inputs.gd') or key not in h.fast and all(key not in row['code'] for row in h.fast.values())),key)
def validate(raw,old):
    breath=pinned(s.OUT.parent.parent/'Wingless-CGBreath-20261220/release/breath01'/PACK,s.PIN,shared=True)
    require(s.delta(breath,pk.parse(breath),raw,old,PLAN)==PRIOR,'predecessor chain')
    require(len(old)==784 and pk.encode(raw,old)==raw and pk.verify_refs(old)==517,'source')
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    validate(raw,old)
    return raw,old
def plan(label,old):
    require(label==LABEL,'label')
    paths={}
    for owner,files in MODULES.items():
        root=plain(B/owner/'project',directory=True)
        require({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}==set(files),'unexpected module files')
        paths.update({k:root/k for k in files})
    scope(paths,old)
    changes={}
    for k in sorted(paths):
        raw=pinned(paths[k],FILES[k])
        require(raw!=old[k] and raw and b'\x00' not in raw and not re.search(
            r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Jump211-20261220',raw.decode('utf8')),'invalid source '+k)
        changes[k]=raw
    overlay={k:{'bytes':len(v),'sha256':sha(v),'before':sha(old[k])} for k,v in changes.items()}
    return {'format':'wingless-jump211-plan/1','base':PIN,'root':BASE,'builder':BUILDER,'label':label,'overlay':overlay},changes
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    scope(overlay,old)
    require(set(new)==set(old) and {k for k in old if old[k]!=new[k]}==set(overlay),'unexpected delta')
    for k,row in overlay.items():
        require(row=={'before':sha(old[k]),'sha256':sha(new[k]),'bytes':len(new[k])} and sha(new[k])==FILES[k],'wrong script '+k)
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header drift')
    validators=set()
    for k,row in h.fast.items():
        def raw(entries):return sha('\n'.join(sha(entries[name]) for name in row['code']).encode()).encode()
        left,right=raw(old),raw(new)
        require(old[k].count(left)==1,'expected validator '+k)
        if left!=right:
            validators.add(k)
            require(new[k]==old[k].replace(left,right),'changed validator '+k)
        else:require(old[k]==new[k],'unrelated validator '+k)
    require(validators=={'formal/session_cue_catalog.gd','formal/presentation_optional_inputs.gd'},'validator scope')
    require(sha(after)=='ab4caa62f2e08166f6b57152d7abea72d6a90f2615fbc41f129547adf6c2b8a9','different from preview06')
    refs=pk.verify_refs(new)
    s.signatures(new)
    require(refs==517 and len(new)==784 and pk.encode(before,new)==after,'layout or references')
    return spec|{'format':'wingless-jump211-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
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
    require(record==canonical(spec) and spec['format']=='wingless-jump211-plan/1' and spec['base']==PIN and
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
        require(a.label==LABEL and FILES,'no preview cutover')
        if a.action in ('install','rollback'):require(a.confirm==a.action+'-'+a.label,'explicit cutover only')
        h.release(a)
if __name__=='__main__':main()
