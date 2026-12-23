"""Build and stage a script-only overlay. Reuse the audited single-file transaction and verify the previous release chain."""
from pathlib import Path
import sys, os, hashlib, json, re, argparse
HERE=Path(__file__).resolve().parent
B=HERE.parent
J=B.parent/'jump211-20261220/release'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):raise SystemExit('Use python -I -B -X utf8 on X')
path=J/'jump02_release.py'
if path.resolve(strict=True)!=path or hashlib.sha256(path.read_bytes()).hexdigest()!='8e2dc2e0b1f3ac50e288ebeb9311b3ac9d6e34fb0b6e35d534a74fad408125b6':raise SystemExit('wrong predecessor')
sys.path.insert(0,str(J))
import jump02_release as j
from jump02_release import s,h,require,digest,pinned,sha,plain,facts,canonical,emit,pk,f,pub,ROOT,GAME,PACK,EXE
OUT=ROOT/'临时/Wingless-PortraitReuse-20261220/release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-portraitreuse-20261220'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='ab4caa62f2e08166f6b57152d7abea72d6a90f2615fbc41f129547adf6c2b8a9'
BASE='49c61980a1890ccd7574b3b4b6b182ca22fd3f0e2fc89a56b9706c5f5e6f44d9'
PARENT='374738245f7220e5f86bf1dec526874b9b62515edbccd4339272f4a07d0cd7f8'
PRIOR=json.loads(pinned(j.OUT/'jump02/delta.json',BASE))
PLAN=json.loads(pinned(j.OUT/'jump02.plan.json',PARENT))
require(PLAN['label']=='jump02' and PLAN['builder']==j.BUILDER and PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT,'jump02')
BASELINE=j.BASELINE|{PACK:{'sha256':PIN,'bytes':PRIOR['bytes']}}
BUILDER=digest(HERE/'preview01.py')
LABEL='preview01'
OWNER=OUT.parent/'runtime/candidate'
VALIDATOR='formal/main_opening_stage_witness.gd'
COVERED='formal/pc_native_portrait_texture.gd'
FILES={"formal/ota_original_stage.gd": "48c1ff0c0c19b932161c0f305028c8182f88b739809f986434a89451f6d73e31", "formal/ot_approx_transition_adapter.gd": "2f9e8bd52d1727c8045b777402041e18ce653cc09c56650720a3aa69361cb726", "formal/pc_native_portrait_texture.gd": "b94ad6be03c1f921129b385f949dfb69f9c6f6bd3d543d67ea8f72f800ffae30", "formal/presentation_catalog.gd": "82b0803239c942703bc588f6f992efbb5bfedb63aa4d97539310b5fb27d70cd0", "formal/presentation_stage.gd": "e6c24e55efa56a35d47bfc62523002c2378fa374faf40bf486f3e5599d34d107", "motion/actors/drawing.gd": "bb4cf86052ad29650b3ca8df26449b325f311c13793d029f552df89cc04103b2"}
SEAL='a622c3658249bd82627edd012ec9f17445ae2c4c98963b6903c1a31e03a70a37'
def scope(keys,old):
    require(set(keys)==set(FILES)|{VALIDATOR} and len(keys)==len(FILES)+1,'scope')
    for key in keys:
        require(f.relative(key)==key and key in old and key not in pk.FIXED,key)
        for validator,entry in h.fast.items():
            if key==validator or key in entry['code']:
                require(validator==VALIDATOR and key in (COVERED,VALIDATOR),'unexpected dependency '+key)
def validate(raw,old):
    stage=pinned(s.OUT/'stage01'/PACK,j.PIN,shared=True)
    source=pk.parse(stage)
    j.validate(stage,source)
    require(j.delta(stage,source,raw,old,PLAN)==PRIOR,'baseline chain')
    require(len(old)==784 and pk.encode(raw,old)==raw and pk.verify_refs(old)==517,'source')
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    validate(raw,old)
    return raw,old
def signature(parts,validator):
    return sha('\n'.join(sha(parts[name]) for name in h.fast[validator]['code']).encode()).encode()
def plan(label,old):
    require(label==LABEL,'label')
    pinned(OWNER/'r01.json',SEAL)
    root=plain(OWNER/'project',directory=True)
    require({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}==set(FILES),'module list')
    scope(set(FILES)|{VALIDATOR},old)
    changes={}
    for k in sorted(FILES):
        raw=pinned(root/k,FILES[k])
        require(raw and raw!=old[k] and k.endswith('.gd') and b'\0' not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-PortraitReuse-20261220',raw.decode('utf8')),'invalid source '+k)
        changes[k]=raw
    left=signature(old,VALIDATOR)
    right=signature(old|changes,VALIDATOR)
    require(left!=right and old[VALIDATOR].count(left)==1 and h.fast[VALIDATOR]['code'].count(COVERED)==1,'binding')
    changes[VALIDATOR]=old[VALIDATOR].replace(left,right)
    overlay={k:{'bytes':len(v),'sha256':sha(v),'before':sha(old[k])} for k,v in changes.items()}
    return {'format':'wingless-portrait-plan/1','base':PIN,'root':BASE,'builder':BUILDER,'label':label,'seal':SEAL,'overlay':overlay},changes
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    scope(overlay,old)
    require(spec['seal']==SEAL and set(new)==set(old) and {k for k in old if new[k]!=old[k]}==set(overlay),'unexpected delta')
    for k,row in overlay.items():
        require(row=={'before':sha(old[k]),'sha256':sha(new[k]),'bytes':len(new[k])} and (k==VALIDATOR or sha(new[k])==FILES[k]),'wrong script '+k)
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header drift')
    for k in h.fast:
        left,right=signature(old,k),signature(new,k)
        require(old[k].count(left)==1 and (left!=right)==(k==VALIDATOR) and new[k]==old[k].replace(left,right),'validator '+k)
    refs=pk.verify_refs(new)
    s.signatures(new)
    require(refs==517 and len(new)==784 and pk.encode(before,new)==after,'layout or references')
    return spec|{'format':'wingless-portrait-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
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
h.OUT=OUT
if __name__=='__main__':
    candidate(argparse.Namespace(action='plan',label=LABEL))
    candidate(argparse.Namespace(action='build',label=LABEL,plan=digest(h.plan_file(LABEL))))
