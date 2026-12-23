"""Build and verify the two gallery controls. Default operations never install or start a game."""
from pathlib import Path
import argparse, hashlib, json, os, re, sys
HERE = Path(__file__).resolve().parent
G = HERE.parent
H = G.parent/'hotfix-20261220'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and G.drive.upper()=='X:'):
    raise SystemExit('use python -B -I -X utf8 on X')
base_script = H/'release/hotfix.py'
if base_script.resolve(strict=True)!=base_script or hashlib.sha256(base_script.read_bytes()).hexdigest()!='85053d46823b0ba3bbd91f3e3d89d74fd4ee8a143acecdbad3ea86d22bd75105':
    raise SystemExit('hotfix builder changed')
sys.path.insert(0,str(base_script.parent))
import hotfix as h
from hotfix import ROOT, PIN, BASELINE, GAME, PACK, EXE, f, pk, pub, require, sha, pinned, facts, canonical, emit, digest, plain
from foundation import DOC, relative, version
OUT = ROOT/'临时/Wingless-Gallery-20261220/release'
PRE = ROOT/'备份/我们没有翅膀 重制版/pre-gallery-20261220'
for key in ('TEMP','TMP','TMPDIR'):
    os.environ[key]=str(plain(OUT,directory=True))
# Use the unmodified, fault-reverting two-control transaction only in this invocation.
pub.RUNS=OUT
BUILDER = digest(HERE/'gallery.py')
HOT = '35ac49a10cc0cc1b7297f43c97ccc4238035d1cc97320c8f460c1bae467c6a2d'
LINKS='motion/events/links.json'
CONTRACT='motion/events/contract.gd'
INDEX='motion/events/index.json'
UI={'gallery/gallery.gd','gallery/viewer.gd','gallery/listen.gd'}
MAPPING={'motion/events.gd',LINKS,CONTRACT}
RECALL={'formal/player.gd','formal/session.gd','formal/presentation.gd','formal/gallery_recall.gd'}
HOTFILES={'formal/flow_guide_state.gd','formal/player.gd','formal/ui/h12_reader.gd'}
PLANS='wingless-gallery-plan/1'
FORMAT='wingless-gallery-delta/1'
def meta(raw):
    return {'sha256':sha(raw),'bytes':len(raw)}
def doc():
    text=pinned(GAME/DOC,BASELINE[DOC]['sha256']).decode('utf8')
    note=plain(HERE/'鉴赏更新说明.md',single=True).read_text('utf8').strip()
    old='首次走完第 166 章后，七个个人页会把此前的共通章节折成一张卡片。各页可分别展开和收起，搜索定位到其中的章节时会自动展开。'
    new='「全通关进度」默认把共通线前段折成一张卡片。「我的进度」首次走完第 166 章后才会折叠。共通页和七个个人页可分别展开和收起，搜索定位到其中的章节时会自动展开。'
    anchor='「场景回想」共 27 项'
    require(text.count(old)==text.count(anchor)==1 and note and not re.search(r'(?i)[A-Z]:[\\/]|file:',note),'unexpected guide')
    return text.replace(old,new).replace(anchor,note+'\n\n'+anchor).encode()
def scope(label,keys,old):
    require(re.fullmatch(r'(?:preview|gallery)[0-9]{2}',label),'invalid batch')
    require(HOTFILES<=set(keys)<=HOTFILES|MAPPING|UI|RECALL and set(keys)<=old.keys(),'unexpected members')
    for group in (MAPPING,UI):
        require(not group.intersection(keys) or group<=set(keys),'partial module')
    if label.startswith('gallery'):
        require(UI|MAPPING<=set(keys),'incomplete gallery package')
    h.scope([key for key in keys if key!=LINKS],old)
def create(label,modules,recall,old):
    require(set(modules)<={'mapping','ui'} and len(modules)==len(set(modules)),'module list')
    require(set(recall)<=RECALL and len(recall)==len(set(recall)),'recall list')
    hot=json.loads(pinned(h.OUT/'hotfix01.plan.json',HOT))
    require(set(hot['overlay'])==HOTFILES and hot['base']==PIN and hot['builder']==h.BUILDER,'hotfix source')
    owners={k:'hotfix' for k in HOTFILES}
    for module,paths in [('mapping',MAPPING),('ui',UI),('recall',set(recall))]:
        if module in modules or module=='recall':
            owners.update({k:module for k in paths})
    scope(label,owners,old)
    changes={}; overlay={}
    for key,owner in sorted(owners.items()):
        base=old[key]
        if key!=LINKS:require(pinned(h.Z/'base'/key,sha(base))==base,'extracted source changed')
        if key in HOTFILES:
            rec=hot['overlay'][key]
            saved=pinned(H/'project'/key,rec['sha256'])
            require(rec==meta(saved)|{'before':sha(base)},'hotfix plan')
        raw=plain((H if owner=='hotfix' else G/owner)/'project'/key,single=True).read_bytes()
        require(raw!=base and raw and b'\x00' not in raw and not re.search(
            r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Gallery-20261220',raw.decode('utf8')),'invalid input '+key)
        if owner=='hotfix':require(raw==saved,'hotfix changed')
        changes[key]=raw
        overlay[key]=meta(raw)|{'before':sha(base),'owner':owner}
    guide=doc()
    return {'format':PLANS,'builder':BUILDER,'base':PIN,'root':h.BASE,'hotfix':HOT,'label':label,
            'overlay':overlay,'guide':meta(guide),'modules':sorted(modules),'recall':sorted(recall)},changes,guide
def verify_links(old,new):
    before=json.loads(old[LINKS]); after=json.loads(new[LINKS])
    extra={'gallery_scope'} if new[LINKS]!=old[LINKS] else set()
    require(set(after)==set(before)|extra and after['v']==1 and after['story']==before['story'] and len(after['story'])==440,'story mappings changed')
    require(len(before['gallery'])==74 and all(after['gallery'].get(k)==v for k,v in before['gallery'].items()),'existing mappings changed')
    for key,path in [('LINKS',LINKS),('INDEX',INDEX)]:
        value=re.findall(rb'(?m)^const '+key.encode()+rb' := "([a-f0-9]{64})"',new[CONTRACT])
        require(value==[sha(new[path]).encode()] and 0<len(new[path])<=1048576,'lookup digest '+path)
    def data(name):
        return json.loads(pinned(GAME/name,h.meta['registered'][name]['sha256'],shared=True))
    rules=data('formal_data/age-rating-r01.json')
    catalog=data('formal_data/gallery-catalog/index.json')
    rows={r['id']:r for r in catalog['pictures']}
    permitted=set(rules['all_ages_gallery_entries'])-set(rules['gallery_entries'])
    cards=json.loads(new[INDEX])['items']
    if extra:require(set(after['gallery_scope'])==set(after['gallery']),'incomplete gallery scope')
    for key,value in after['gallery'].items():
        if extra:
            scope={k:v for k,v in rows[key].items() if k not in ('id','image','kind')}
            require(len(scope)==5 and after['gallery_scope'][key]==scope,'bad source identity '+key)
        require(key in permitted and key in rows and value['kind']==rows[key]['kind'] and value['image']==rows[key]['image'],'mismatched gallery row '+key)
        require(value['mode'] in ('motion','breath') and cards[value['id']]['mode']=='motion','unknown motion '+key)
    return {'story':len(after['story']),'previous':74,'gallery':len(after['gallery'])}
def validate(prior,old,blob,new,plan):
    changes=plan['overlay']
    scope(plan['label'],changes,old)
    require(list(old)==list(new) and {k for k in old if old[k]!=new[k]}==set(changes),'unplanned change')
    for key,row in changes.items():
        require(row==meta(new[key])|{'before':sha(old[key]),'owner':row['owner']},'member drift '+key)
    require(prior[:32]==blob[:32] and prior[40:112]==blob[40:112] and pk.encode(prior,new)==blob,'PCK layout')
    h.fast_check(new)
    return {'format':FORMAT,'label':plan['label'],'builder':BUILDER,'base':PIN,'plan_sha256':sha(canonical(plan)),
            'controls':{PACK:meta(blob),DOC:plan['guide']},'pck':sha(blob),'bytes':len(blob),'members':len(new),
            'unchanged':len(new)-len(changes),'references':pk.verify_refs(new),'mapping':verify_links(old,new),'overlay':changes}
def paths(label):
    name=version(label)
    return OUT/(name+'.plan.json'),OUT/name
def candidate(a):
    prior,old=h.source()
    planfile,out=paths(a.label)
    if a.action=='plan':
        plan,_,_=create(a.label,a.module,a.recall,old)
        raw=canonical(plan)
        emit(planfile,raw)
        print('plan',sha(raw),len(plan['overlay']),'changes')
        return
    raw=pinned(planfile,a.plan)
    request=json.loads(raw)
    def load():
        plan,changes,guide=create(a.label,request['modules'],request['recall'],old)
        require(raw==canonical(plan),'input drift, freeze a new batch')
        return plan,changes,guide
    plan,changes,guide=load()
    blob=pk.encode(prior,old|changes)
    delta=validate(prior,old,blob,pk.parse(blob),plan)
    pin=sha(canonical(delta))
    if a.action=='build':
        load()
        require(digest(GAME/PACK)==PIN,'installed base drift')
        out.mkdir()
        emit(out/PACK,blob)
        emit(out/DOC,guide)
        emit(out/'delta.json',canonical(delta))
    else:
        require(a.pck==delta['pck'] and a.delta==pin,'wrong pck or delta')
    require(pinned(out/'delta.json',pin)==canonical(delta) and pinned(out/PACK,delta['pck'],shared=True)==blob
            and pinned(out/DOC,plan['guide']['sha256'])==guide,'readback mismatch')
    print('pck',delta['pck'],'delta',pin,'guide',plan['guide']['sha256'],delta['unchanged'],'unchanged',delta['mapping'])
    return delta
def reserve(a):
    planfile,out=paths(a.label)
    folder=f.subdirectory(PRE.parent,PRE.name)
    for k in (PACK,DOC):
        if not os.path.lexists(folder/k):
            pub.durable_copy(GAME/k,folder/k,BASELINE[k])
        pinned(folder/k,BASELINE[k]['sha256'])
        require(not (folder/k).samefile(GAME/k),'backup alias')
    part=f.subdirectory(folder,a.label)
    for p,k,pin in [(planfile,'plan.json',a.plan),(out/'delta.json','delta.json',a.delta)]:
        data=pinned(p,pin)
        if not os.path.lexists(part/k):emit(part/k,data)
        require(pinned(part/k,pin)==data,'archive drift')
def archived(a):
    folder=PRE/version(a.label)
    raw=pinned(folder/'delta.json',a.delta)
    plan=pinned(folder/'plan.json',a.plan)
    obj=json.loads(raw); spec=json.loads(plan)
    require(raw==canonical(obj) and plan==canonical(spec) and spec['label']==obj['label']==a.label and
            spec['format']==PLANS and obj['format']==FORMAT and spec['builder']==obj['builder']==BUILDER and
            spec['root']==h.BASE and spec['base']==obj['base']==PIN and spec['hotfix']==HOT and
            obj['pck']==a.pck!=PIN and obj['plan_sha256']==a.plan and obj['overlay']==spec['overlay']
            and obj['controls']=={PACK:{'bytes':obj['bytes'],'sha256':a.pck},DOC:spec['guide']},'archive identity')
    for k in (PACK,DOC):pinned(PRE/k,BASELINE[k]['sha256'])
    scope(a.label,spec['overlay'],pk.parse(pinned(PRE/PACK,PIN)))
    return obj
def inventory(game,exe=None):
    result=pub.inventory(game,exe)
    for k in (DOC,PACK):plain(game/k,single=True)
    for key,rec in h.meta['registered'].items():require(facts(game/key)==rec,'registered data '+key)
    return result
def release(a):
    require(re.fullmatch(r'gallery[0-9]{2}',a.label),'preview cannot be installed')
    forward=a.action in ('preflight','install')
    obj=candidate(a) if forward else archived(a)
    after=BASELINE|obj['controls']
    pub.stopped(GAME)
    with pub.locked(GAME/EXE,BASELINE[EXE]) as exe:
        pub.stopped(GAME)
        current=inventory(GAME,exe)
        pub.assert_state(current,BASELINE,after,a.action)
        for k in (PACK,DOC):pub.exclusive_or_absent(GAME/k,current[k])
        require(plain(PRE.parent,directory=True).stat().st_dev==OUT.stat().st_dev==GAME.stat().st_dev,'volume mismatch')
        if forward and os.path.lexists(PRE):
            plain(PRE,directory=True)
            for k in (PACK,DOC):
                if os.path.lexists(PRE/k):pinned(PRE/k,BASELINE[k]['sha256'])
            if os.path.lexists(PRE/a.label):require(archived(a)==obj,'archive conflict')
        if a.action=='installed':
            prior=pinned(PRE/PACK,PIN)
            live=pinned(GAME/PACK,a.pck)
            spec=json.loads(pinned(PRE/a.label/'plan.json',a.plan))
            require(validate(prior,pk.parse(prior),live,pk.parse(live),spec)==obj,'installed delta mismatch')
        if forward:
            pub.capacity(BASELINE,after,[PACK,DOC])
            require(h.shutil.disk_usage(OUT).free>4*max(obj['bytes'],BASELINE[PACK]['bytes']),'reserve capacity')
        if a.action in ('preflight','installed'):
            print(a.action,a.label,a.pck,obj['controls'][DOC]['sha256'])
            return
        require(a.confirm==a.action+'-'+a.label,'explicit cutover required')
        if forward:
            reserve(a)
            require(archived(a)==obj,'archive drift')
        target=after if forward else BASELINE
        sources={k:(OUT/a.label if forward else PRE)/k for k in (PACK,DOC)}
        order=[DOC,PACK] if forward else [PACK,DOC]
        tx=f.subdirectory(OUT,'tx-'+a.label+'-'+a.action+'-'+h.uuid.uuid4().hex)
        pub.transition(GAME,current,target,sources,order,tx,exe,inspect=inventory)
        print(a.action,tx.name,target[PACK]['sha256'],target[DOC]['sha256'])
def main():
    cli=argparse.ArgumentParser(allow_abbrev=False)
    ops=cli.add_subparsers(dest='action',required=True)
    ops.add_parser('baseline')
    for op in ('plan','build','check','preflight','install','installed','rollback','recover'):
        sub=ops.add_parser(op,allow_abbrev=False)
        sub.add_argument('label',type=version)
        if op=='plan':
            sub.add_argument('--module',action='append',choices=['mapping','ui'],default=[])
            sub.add_argument('--recall',action='append',default=[])
        else:
            sub.add_argument('--plan',required=True)
            if op!='build':
                sub.add_argument('--pck',required=True)
                sub.add_argument('--delta',required=True)
        if op in ('install','rollback','recover'):sub.add_argument('--confirm',required=True)
    a=cli.parse_args()
    if a.action=='baseline':
        h.audit_base()
        prior,old=h.source()
        pub.compare(BASELINE,inventory(GAME))
        print('verified',verify_links(old,old),'guide bytes',len(doc()))
    elif a.action in ('plan','build','check'):candidate(a)
    else:release(a)
if __name__=='__main__':main()
