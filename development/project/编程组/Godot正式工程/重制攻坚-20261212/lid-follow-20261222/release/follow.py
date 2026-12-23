"""Sealed cumulative eye-only PCK. No copy to the game tree."""
from pathlib import Path
import hashlib,sys,os,re,stat,json,struct,math
from collections import Counter
HERE=Path(__file__).resolve().parent
B=HERE.parent
D=B.parent
S=D/'gallery-revision-20261222'
src=S/'release/events_v3.py'
if src.resolve(strict=True)!=src or hashlib.sha256(src.read_bytes()).hexdigest()!='7997f4c414ca16b8a293feae2f97fc39bc47e97a9041c6b8a2f889fc1d5772cf':
    raise SystemExit('predecessor builder changed')
sys.path.insert(0,str(src.parent))
import events_v3 as previous
from events_v3 import (r,ROOT,GAME,PACK,EXE,pinned,emit,g,h,f,pk,pub,e,v1,require,digest,canonical,sha,E,
                       MAPPING,membership,load_card_data)
v2=previous.v2
T=Path('E:/Wingless-LidFollow-20261222')
OUT=T/'release'
PRE=OUT/'pre-follow-20261222'
PIN='d17decb22c9ae0173ab43535a08c1c777fff613bcf9f6e7dfef1b57f14a2a867'
PM='5c3cd4cd1a076eb69df7a82e44a6c238f2070886b9f6e658126b25270ad53de4'
PARENT='ace5b81bed2c862f1c7fa08aa1f10671e71b5b83d4b9e57ff9b04830326b4122'
BASE='26dccfd2cc745371a7c63a10d4179f3f23944e907e01901b333fd558d0ddf675'
SCOPE='a3e0fb10335beaf5c7511fc301f16bf8b879ec7f79452ae91cf424a617ae386e'
PRIOR=json.loads(pinned(previous.PRE/'rev12/delta.json',BASE))
PLAN=json.loads(pinned(previous.PRE/'rev12/plan.json',PARENT))
require(PLAN['manifest']==PRIOR['manifest']==PM and PLAN['builder']==PRIOR['builder']==previous.BUILDER and
        PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT and PRIOR['items']==896,'prior release')
BASELINE=previous.BASELINE|{PACK:dict(sha256=PIN,bytes=PRIOR['bytes'])}
BUILDER=digest(HERE/'follow.py')
BOOK=json.loads(pinned(B/'integration/baseline.json',SCOPE))
STATIC={981}
TARGET=set(BOOK['active'].values())
require(BOOK['base']==PIN and BOOK['manifest']==PM and len(TARGET)==174 and len(BOOK['active'])==178 and not TARGET&STATIC,'inventory')
FOLDS=E+'folds.bin'
ALLOWED={E+name for name in ['contract.gd','links.json','surface.gd','index.json','lids.json','iris.bin','lids.bin',
        'paper.gdshader','basic.gdshader','custom.gdshader','paired.gdshader','soft_lids.gdshader','live.gdshader','aloft.gdshader']}|{FOLDS}
old_plain=previous.plain
def plain(p,*,directory=False,single=False):
    if not p.is_relative_to(T):return old_plain(p,directory=directory,single=single)
    require(p.is_absolute() and p.resolve(strict=True)==p and '..' not in p.parts and p.drive.upper()=='E:',p)
    node=p
    while True:
        require(not node.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,node)
        if node==T:break
        node=node.parent
    require(p.is_dir() if directory else p.is_file(),p)
    if single:require(p.stat().st_nlink==1,'linked private input '+str(p))
    return p
f.plain=h.plain=v1.plain=plain
for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(plain(OUT,directory=True))
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    require(len(old)==896 and pk.verify_refs(old)==519 and all(sha(old[n])==v['sha256'] for n,v in PRIOR['overlay'].items()),'baseline')
    return raw,old
def scope(keys,old):
    require(keys and set(keys)<=ALLOWED and set(keys)-set(old)<={FOLDS} and {E+'links.json',E+'contract.gd'}<=set(keys),'out of scope')
    for k in keys:
        require(f.relative(k)==k and k not in pk.FIXED and k not in h.fast and not any(k in i['code'] for i in h.fast.values()),k)
def protect_card(key,old,new):
    if old==new:return
    require(key in BOOK['active'],'unrecognized card '+key)
    fixed=lambda card:{k:v for k,v in card.items() if k not in ('lf_guide','people','iris_patch','paired')}
    require(fixed(old)==fixed(new) and len(old['people'])==len(new['people']),'immutable body '+key)
    for a,b in zip(old['people'],new['people']):
        require({k:v for k,v in a.items() if k!='eyes'}=={k:v for k,v in b.items() if k!='eyes'} and
                len(a.get('eyes',[]))==len(b.get('eyes',[])),'actor '+key)
    for n in ['paired','iris_patch']:
        require((n in old)==(n in new),'source mode '+key)
def folds(new,cards):
    blob=new.get(FOLDS,b'')
    parts=[]
    for k,v in cards.items():
        if 'lf_guide' not in v:continue
        info=v['lf_guide'];a=info['offset'];b=a+info['bytes']
        eyes=sum(len(p.get('eyes',[])) for p in v['people'])
        require(k in BOOK['active'] and 0<=a<b<=len(blob) and b-a==65*4*eyes*16 and sha(blob[a:b])==info['digest'],'guide '+k)
        parts.append((a,b))
    end=0
    for a,b in sorted(parts):require(a==end,'guide range');end=b
    require(end==len(blob) and bool(end)==(FOLDS in new) and all(math.isfinite(i) for i, in struct.iter_unpack('<f',blob)),'invalid folds')
    return len(parts)
def signatures(old,new):
    for path,targets in [('contract.gd',{'SURFACE':'surface.gd','SHADER':'paper.gdshader','INDEX':'index.json','LINKS':'links.json','LIDS':'lids.json','SKIN':'/routes/eyes/skin.gdshaderinc'}),
                         ('surface.gd',{'BASIC':'basic.gdshader','CUSTOM':'custom.gdshader','PLAIN':'plain.gdshader'})]:
        for name,entry in targets.items():
            matches=re.findall(rb'(?m)^const '+name.encode()+rb' := "([a-f0-9]{64})"',new[E+path])
            require(matches==[sha(new[entry[1:] if entry.startswith('/') else E+entry]).encode()],'contract '+name)
    for shader in ('soft_lids.gdshader','paired.gdshader'):
        require(sha(new[E+shader]).encode() in new[E+'surface.gd'],'signature '+shader)
    before,was=load_card_data(old)
    links,cards=load_card_data(new)
    id981=MAPPING[981]['row']['id']
    for k in ('gallery','gallery_scope'):del before[k][id981]
    for uid in ['81463','81508']:del before['story'][uid]
    require(links==before and set(cards)==set(was),'only withdraw background 231')
    require(set(re.findall(r'(\d+):true',new[E+'contract.gd'].decode().split('const USES := {')[1].split('}')[0]))==set(links['story']),'calls')
    for k,c in cards.items():protect_card(k,was[k],c)
    current=membership(links)
    for field,name in [('iris_patch','iris.bin'),('paired','lids.bin')]:r.atlas(new,cards,field,name)
    modes={kind:dict(Counter(e['mode'] for e in links[kind].values())) for kind in current}
    require(modes=={'gallery':{'motion':168,'breath':57},'story':{'motion':297,'breath':84}},'modes')
    return modes,v2.performance(new,links,cards),previous.cues(new,links,cards)
def plan(label,pin,old):
    require(re.fullmatch('rev[0-9]{2}',label) and label!='rev00','label')
    root=B/'integration'/('r'+label[-2:])
    m=json.loads(pinned(root/'manifest.json',pin))
    d=json.loads(pinned(root/'delta.json',m['delta_sha256']))
    require(d['version']==m['version']==root.name and d['base']==m['base']==PIN and m['base_manifest']==PM
            and d['static_slots']==[981] and d['removed_uses']==[81463,81508] and d['groups']==m['groups']==127
            and set(d['slots'])<=TARGET|STATIC and set(map(int,d['signatures']))<=TARGET,'identity')
    for kind in ('gallery','story','prelude'):
        require(d[kind]==[q for q in BOOK[kind] if q['slot']!=981],kind+' inventory')
    files=m['files']
    scope(files,old)
    project=plain(T/'integration'/root.name/'project',directory=True)
    require({p.relative_to(project).as_posix() for p in project.rglob('*') if p.is_file()}==set(files),'delivery tree')
    changes={};overlay={}
    for path,pin2 in sorted(files.items()):
        raw=pinned(project/path,pin2,shared=True)
        require(raw and raw!=old.get(path),'no-op '+path)
        if not path.endswith('.bin'):
            require(b'\0'not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-(?:Eyelids|Gallery|LidFollow)-|static func profile\(',raw.decode('utf8')),'unexpected content')
        changes[path]=raw
        overlay[path]=v1.row(raw,old.get(path))
    return dict(format='wingless-lid-follow-plan/1',base=PIN,root=BASE,label=label,builder=BUILDER,manifest=pin,
        integration_delta=m['delta_sha256'],overlay=overlay,prior_builder=previous.BUILDER,scope=SCOPE,mapping=r.MAP),changes
def delta(before,old,after,new,spec):
    report=v2.delta(before,old,after,new,spec)
    require(report['references']>=519,'references')
    return report|dict(format='wingless-lid-follow-delta/1',fold_cards=folds(new,load_card_data(new)[1]))
def archived(a):
    folder=PRE/f.version(a.label)
    before=pinned(PRE/PACK,PIN)
    after=pinned(GAME/PACK,a.pck)
    raw=pinned(folder/'plan.json',a.plan)
    spec=json.loads(raw)
    require(raw==canonical(spec) and spec['format']=='wingless-lid-follow-plan/1' and spec['base']==PIN and spec['root']==BASE
            and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
    obj=delta(before,pk.parse(before),after,pk.parse(after),spec)
    require(pinned(folder/'delta.json',a.delta)==canonical(obj),'archive mismatch')
    return obj
v1.PIN,v1.OUT,v1.PRE,v1.BASELINE=PIN,OUT,PRE,BASELINE
v1.source,v1.plan,v1.delta,v1.scope=source,plan,delta,scope
v2.scope,v2.signatures=scope,signatures
h.PIN,h.OUT,h.PRE,h.BASELINE,h.archived=PIN,OUT,PRE,BASELINE,archived
if __name__=='__main__':r.main()
