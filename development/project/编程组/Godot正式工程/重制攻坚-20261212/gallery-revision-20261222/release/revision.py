"""Pinned, cumulative gallery candidates on E. No installation or writes to game data."""
import argparse, csv, io, json, hashlib, os, re, stat, sys
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
B=HERE.parent
D=B.parent
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and os.name=='nt' and HERE.drive.upper()=='X:'):
    raise SystemExit('Run python -I -B -X utf8 on X')
LAST=D/'eyelids-20261222b/release'
sys.path.insert(0,str(LAST))
SRC=LAST/'sweep.py'
if SRC.resolve(strict=True)!=SRC or hashlib.sha256(SRC.read_bytes()).hexdigest()!='01969e8139bf629fd59ac99c3ad51efbb127529d5b8c33fc4f21fedb747e71fe':
    raise SystemExit('predecessor changed')
import sweep as old_builder
from sweep import v1,g,h,e,f,pk,pub,require,pinned,digest,sha,canonical,ROOT,GAME,PACK,EXE,E,emit
T=Path('E:/Wingless-Gallery-20261222')
OUT=T/'release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-gallery-rev-20261222'
PRIOR_DIR=old_builder.OUT
PIN='ca497624e87cacccc6d9f3bd972a7adef0de42ac904d2ba9ad6d78acd8270d7b'
BASE='e16d3d49bb3f5cfc92875d8051db1262012ada35f807d6f3ab80143b59044c2d'
PARENT='1ba5170b369b3e8d8a07daf53d32a74e03a27b48c83ab3561d848361399d98ce'
PRIOR=json.loads(pinned(PRIOR_DIR/'sweep16/delta.json',BASE))
PLAN=json.loads(pinned(PRIOR_DIR/'sweep16.plan.json',PARENT))
require(PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT and PRIOR['items']==887 and PRIOR['builder']==digest(SRC)
        and PRIOR['manifest']==PLAN['manifest']=='eddfa12ad76ca0bac2b3eb5d60a0e55c1f5a9a7ad6decd9266b626b4f6d31cdf','predecessor')
BASELINE=old_builder.BASELINE|{PACK:dict(sha256=PIN,bytes=PRIOR['bytes'])}
BUILDER=digest(HERE/'revision.py')
SCOPE='960aa09980382416e636900bcf46e921402207694d0f6e38dc22bf6bd16fa2df'
MAP='8b46f76bb6457de8444c3d0a2e30783e3dc79fb950d072c7c7ac7ff649f569d7'
MAPPING={m['slot']:m for m in json.loads(pinned(D/'eyelids-20261221/integration/allages-map.json',MAP))}
work={int(r['槽位']):r for r in csv.DictReader(io.StringIO(pinned(B/'用户复查范围.tsv',SCOPE).decode('utf-8-sig')),delimiter='\t')}
for s,r in work.items():
    require(MAPPING[s]['row']['label']==r['原标签'] and MAPPING[s]['title']==r['鉴赏标题'],s)
STATIC={s for s,r in work.items() if r['本轮工作']=='静态'}
TARGET=set(work)-STATIC-{994}
require(len(STATIC)==52 and work[994]['本轮工作']=='保持' and len(MAPPING)==433,'scope size')
def plain(p,*,directory=False,single=False):
    if not p.is_relative_to(T):return old_builder.plain(p,directory=directory,single=single)
    require(p.is_absolute() and p.resolve(strict=True)==p and '..' not in p.parts and p.drive.upper()=='E:',p)
    node=p
    while True:
        require(not node.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,node)
        if node==T:break
        node=node.parent
    require(p.is_dir() if directory else p.is_file(),p)
    if single:require(p.stat().st_nlink==1,'linked input '+str(p))
    return p
f.plain=h.plain=v1.plain=plain
for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(plain(OUT,directory=True))
v1.ALLOWED.update(E+n for n in ('links.json','plain.gdshader','lids.bin'))
def load_card_data(members):
    links=json.loads(members[E+'links.json'])
    parts=[json.loads(members[E+i]) for i in ['index.json','lids.json']]
    require(all(len(members[E+i])<=1048576 for i in ('links.json','index.json','lids.json')),'runtime registry size')
    require(not parts[0]['items'].keys()&parts[1].keys(),'duplicate event cards')
    return links,parts[0]['items']|parts[1]
def membership(links):
    pictures={m['row']['id']:s for s,m in MAPPING.items() if m['row']['id'] in links['gallery']}
    uses={}
    for slot,m in MAPPING.items():
        for call in m['calls']:
            uid=str(call['request']['use_id'])
            if uid not in links['story']:continue
            require(uid not in uses and not call['rated_script'] and call['status']=='admitted_rendition' and
                    links['story'][uid]['request']==call['request'],'unrecognized request '+uid)
            uses[uid]=slot
    require(uses.keys()==links['story'].keys() and pictures.keys()==links['gallery'].keys()==links['gallery_scope'].keys(),'catalogue mismatch')
    return {'gallery':pictures,'story':uses}
def atlas(members,cards,field,name):
    blob=members[E+name]
    intervals=set()
    for key,card in cards.items():
        if field not in card:continue
        ref=card[field]
        start=ref['offset'];end=start+ref['bytes']
        require(0<=start<end<=len(blob) and ref['region'][2]*ref['region'][3]*4==ref['bytes'] and
                sha(blob[start:end])==ref['digest'],field+' '+key)
        intervals.add((start,end))
    cursor=0
    for start,end in sorted(intervals):
        require(start==cursor,'unregistered atlas area '+name)
        cursor=end
    require(cursor==len(blob),'atlas tail '+name)
    return len(intervals)
def signatures(old,new):
    for path,targets in [('contract.gd',{'SURFACE':'surface.gd','SHADER':'paper.gdshader','INDEX':'index.json','LINKS':'links.json','LIDS':'lids.json','SKIN':'/routes/eyes/skin.gdshaderinc'}),
                         ('surface.gd',{'BASIC':'basic.gdshader','CUSTOM':'custom.gdshader','PLAIN':'plain.gdshader'})]:
        for name,entry in targets.items():
            matches=re.findall(rb'(?m)^const '+name.encode()+rb' := "([a-f0-9]{64})"',new[E+path])
            require(matches==[sha(new[entry[1:] if entry.startswith('/') else E+entry]).encode()],'contract '+name)
    for shader in ('soft_lids.gdshader','paired.gdshader'):
        require(sha(new[E+shader]).encode() in new[E+'surface.gd'],'unbound shader '+shader)
    before,was=load_card_data(old)
    links,cards=load_card_data(new)
    groups=membership(before)
    current=membership(links)
    require(links.keys()==before.keys() and links['v']==before['v'],'links schema')
    require(set(re.findall(r'(\d+):true',new[E+'contract.gd'].decode().split('const USES := {')[1].split('}')[0]))==set(links['story']),'story calls')
    for kind,keys in groups.items():
        require({k:s for k,s in keys.items() if s not in STATIC}==current[kind],kind+' static exits')
        for key,slot in current[kind].items():
            entry=links[kind][key];prior=before[kind][key]
            if kind=='gallery':
                require(links['gallery_scope'][key]==before['gallery_scope'][key] and entry['image']==MAPPING[slot]['row']['image'],'gallery identity')
            require(entry['mode'] in ('motion','breath') and entry['id'] in cards,kind+' card')
            card=cards[entry['id']]
            if entry['mode']=='motion':require(any(p.get('eyes') for p in card['people']),kind+' missing eyes '+key)
            if slot not in TARGET:
                require(entry==prior and card==was[prior['id']],'unrequested change '+str(slot))
            else:
                require(all(entry.get(n)==prior[n] for n in prior if n not in ('id','mode','rect')),'identity '+str(slot))
    require(len(current['gallery'])==226 and len(current['story'])==383,'unexpected totals')
    for field,name in [('iris_patch','iris.bin'),('paired','lids.bin')]:atlas(new,cards,field,name)
    return {kind:dict(Counter(e['mode'] for e in links[kind].values())) for kind in current}
def plan(label,pin,old):
    require(re.fullmatch('rev[0-9]{2}',label) and label!='rev00','release label')
    root=B/'integration'/('r'+label[-2:])
    manifest=json.loads(pinned(root/'manifest.json',pin))
    doc=json.loads(pinned(root/'delta.json',manifest['delta_sha256']))
    require(doc['version']==manifest['version']==root.name and doc['base']==manifest['base']==PIN and doc['slots'],'integration identity')
    files=manifest['files']
    v1.scope(files,old)
    project=plain(T/'integration'/root.name/'project',directory=True)
    require({p.relative_to(project).as_posix() for p in project.rglob('*') if p.is_file()}==set(files),'delivery tree')
    changes={};overlay={}
    for path,pin2 in sorted(files.items()):
        raw=pinned(project/path,pin2,shared=True)
        require(raw and raw!=old.get(path),'no-op '+path)
        if not path.endswith('.bin'):
            require(b'\0'not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-(?:Eyelids|Gallery)-|static func profile\(',raw.decode('utf8')),'unexpected content')
        changes[path]=raw
        overlay[path]=v1.row(raw,old.get(path))
    links,cards=load_card_data(old|changes)
    groups=membership(links)
    require(set(doc['static_slots'])==STATIC and set(map(str,doc['removed_uses']))==set(json.loads(old[E+'links.json'])['story'])-set(groups['story']),'static manifest mismatch')
    for kind,keys in groups.items():
        require(len(doc[kind])==len(keys),'call table '+kind)
        seen=set()
        for r in doc[kind]:
            k=str(r['use_id']) if kind=='story' else r['picture_id']
            entry=links[kind][k]
            require(r['slot']==keys[k] and k not in seen and r['mode']==entry['mode'] and r['card']==entry['id'],'table mismatch '+k)
            seen.add(k)
    return dict(format='wingless-revision-plan/1',base=PIN,root=BASE,label=label,builder=BUILDER,manifest=pin,
        integration_delta=manifest['delta_sha256'],overlay=overlay,prior_builder=digest(SRC),scope=SCOPE,mapping=MAP),changes
original_delta=old_builder.original_delta
def delta(before,old,after,new,spec):
    return original_delta(before,old,after,new,spec)|dict(format='wingless-revision-delta/1')
def archived(a):
    folder=PRE/f.version(a.label)
    before=pinned(PRE/PACK,PIN)
    after=pinned(GAME/PACK,a.pck)
    raw=pinned(folder/'plan.json',a.plan)
    spec=json.loads(raw)
    require(raw==canonical(spec) and spec['format']=='wingless-revision-plan/1' and spec['base']==PIN and spec['root']==BASE
            and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
    obj=delta(before,pk.parse(before),after,pk.parse(after),spec)
    require(pinned(folder/'delta.json',a.delta)==canonical(obj),'archive mismatch')
    return obj
v1.B,v1.PRIOR,v1.PLAN,v1.PARENT,v1.BASE,v1.BUILDER=B,PRIOR,PLAN,PARENT,BASE,BUILDER
v1.PIN,v1.OUT,v1.PRE,v1.BASELINE=PIN,OUT,PRE,BASELINE
v1.plan,v1.delta,v1.signatures=plan,delta,signatures
h.PIN,h.OUT,h.PRE,h.BASELINE,h.archived=PIN,OUT,PRE,BASELINE,archived
def main():
    cli=argparse.ArgumentParser(allow_abbrev=False)
    ops=cli.add_subparsers(dest='action',required=True)
    ops.add_parser('baseline')
    for op in ('plan','build','check'):
        p=ops.add_parser(op,allow_abbrev=False)
        p.add_argument('label',type=f.version)
        p.add_argument('--manifest' if op=='plan' else '--plan',required=True)
        if op=='check':
            p.add_argument('--pck',required=True)
            p.add_argument('--delta',required=True)
    a=cli.parse_args()
    if a.action=='baseline':
        _,members=v1.source()
        links,cards=load_card_data(members)
        groups=membership(links)
        print(PIN,len(members),'members',len(cards),'cards',len(TARGET),'targets',len(STATIC),'static')
        print({k:dict(Counter(s in STATIC for s in v.values())) for k,v in groups.items()})
        print('atlases',atlas(members,cards,'iris_patch','iris.bin'),atlas(members,cards,'paired','lids.bin'))
        return
    v1.candidate(a)
if __name__=='__main__':main()
