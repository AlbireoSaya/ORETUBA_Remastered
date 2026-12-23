"""Construct a two-member delta on the installed rev59; refuse any change besides the requested withdrawals."""
from pathlib import Path
from collections import Counter
import hashlib,sys,os,json,re,copy,stat
HERE=Path(__file__).resolve().parent
B=HERE.parent
D=B.parent
L=D/'lid-follow-20261222'
src=L/'release/follow.py'
if src.resolve(strict=True)!=src or hashlib.sha256(src.read_bytes()).hexdigest()!='de37ba58608a3ee45f9d23e0b22c166bb566d758953f9e112e34bb5309e6f2ae':
    raise SystemExit('prior builder changed')
sys.path.insert(0,str(src.parent))
import follow as prior
from follow import (previous,S,r,ROOT,GAME,PACK,EXE,pinned,emit,g,h,f,pk,pub,e,v1,v2,require,digest,canonical,sha,E,
                    MAPPING,membership,load_card_data)
T=Path('E:/Wingless-Static10-20261222')
OUT=T/'release'
PRE=OUT/'pre-static10'
PIN='f134c23329af59293c735a63660fc35bdba6604e16351d29e6df3ef5fb83b5eb'
BASE='5c6daf39f7b1b262b87c8de6aa4762a6384c7c9df02f7e6269b74068aa915fc4'
PARENT='f0c5c251af3e826ac1922af9905ae2e06bbd7db300d9aad109599e1dad7d9485'
PM='597c4362097eb1e222fa730f07d04f09c05d7379c366eba699d1f06a4fadc00f'
PRIOR=json.loads(pinned(prior.PRE/'rev59/delta.json',BASE))
PLAN=json.loads(pinned(prior.PRE/'rev59/plan.json',PARENT))
require(PLAN['manifest']==PRIOR['manifest']==PM and PLAN['builder']==PRIOR['builder']==prior.BUILDER and
        PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT and PRIOR['items']==897,'prior release')
BASELINE=prior.BASELINE|{PACK:dict(bytes=PRIOR['bytes'],sha256=PIN)}
BUILDER=digest(HERE/'statics.py')
TITLES={'背景-233','京-15','明日香-44','明日香-32','明日香-31','鸣-2','鸣-3','鸣-1','小鸠-4','明日香-6'}
SLOTS={18,19,20,21,550,551,552,553,652,653,654,655,656,797,798,799,984,1111,1143}
require(SLOTS=={s for s,m in MAPPING.items() if m['title'] in TITLES},'title map')
LINKS=E+'links.json';CONTRACT=E+'contract.gd'
ALLOWED={LINKS,CONTRACT}
def plain(p,*,directory=False,single=False):
    if not p.is_relative_to(T):return prior.plain(p,directory=directory,single=single)
    require(p.is_absolute() and p.resolve(strict=True)==p and '..' not in p.parts and p.drive.upper()=='E:',p)
    node=p
    while True:
        require(not node.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,node)
        if node==T:break
        node=node.parent
    require(p.is_dir() if directory else p.is_file(),p)
    if single:require(p.stat().st_nlink==1,'linked private input '+str(p))
    return p
f.plain=h.plain=v1.plain=plain
for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(plain(OUT,directory=True))
def source():
    raw=pinned(GAME/PACK,PIN);old=pk.parse(raw)
    require(len(old)==897 and pk.verify_refs(old)==519 and all(sha(old[n])==v['sha256']for n,v in PRIOR['overlay'].items()),'on-disk release')
    return raw,old
def scope(keys,old):
    require(set(keys)==ALLOWED<=set(old),'two-member correction only')
    for k in keys:
        require(f.relative(k)==k and k not in pk.FIXED and k not in h.fast and not any(k in i['code']for i in h.fast.values()),k)
def selection(links):
    refs=membership(links)|dict(prelude=previous.CUES)
    require(set(refs['prelude'])==set(links['prelude']),'stage requests')
    out={name:{uid:n for uid,n in group.items() if n in SLOTS}for name,group in refs.items()}
    require((len(out['gallery']),len(out['story']),len(out['prelude']))==(19,25,8) and set(out['gallery'].values())==SLOTS,'request count')
    require(set(refs['prelude'])-set(out['prelude'])=={'p03_01d.sob:16908','p04_01c.sob:11092'} and
            all(x==1134 for k,x in refs['prelude'].items() if k not in out['prelude']),'Misaki must stay')
    return out
def validate(old,new):
    links,cards=load_card_data(old)
    expected=copy.deepcopy(links);removed=selection(links)
    for name,keys in removed.items():
        for key in keys:
            del expected[name][key]
            if name=='gallery':del expected['gallery_scope'][key]
    output,other=load_card_data(new)
    require(output==expected and other==cards,'changed unrelated entry')
    require(len(output['gallery'])==206 and len(output['story'])==356 and len(output['prelude'])==2,'counts')
    slots=membership(output)
    require(len({MAPPING[s]['title']for s in slots['gallery'].values()})==117,'remaining gallery groups')
    require(MAPPING[728]['row']['label']==MAPPING[984]['row']['label']=='YY_01' and
            output['gallery'][MAPPING[728]['row']['id']]['id']=='cg:yy_01' and
            links['gallery'][MAPPING[984]['row']['id']]['id']=='cg:ota_yy_01','same-label collision')
    raw=old[CONTRACT].replace(sha(old[LINKS]).encode(),sha(new[LINKS]).encode())
    ids=b','.join((u+':true').encode() for u in sorted(output['story'],key=int))
    cues={k:v['request']['asset_key'] for k,v in output['prelude'].items()}
    raw=re.sub(rb'(?m)^const USES := \{[^\n]+\}$',b'const USES := {'+ids+b'}',raw)
    raw=re.sub(rb'(?m)^const PRELUDE := \{[^\n]+\}$',b'const PRELUDE := '+json.dumps(cues,sort_keys=True,separators=(',',':')).encode(),raw)
    require(new[CONTRACT]==raw and raw.count(sha(new[LINKS]).encode())==1,'contract outside exact link and request lists')
    require(set(re.findall(r'(\d+):true',raw.decode().split('const USES := {')[1].split('}')[0]))==set(output['story']),'uses')
    require(not set(output['story'])&{'81463','81508','81818'} and MAPPING[981]['row']['id'] not in output['gallery'],'previously still')
    return output,other,removed
def signatures(old,new):
    links,cards,removed=validate(old,new)
    for field,name in [('iris_patch','iris.bin'),('paired','lids.bin')]:r.atlas(new,cards,field,name)
    require(prior.folds(new,cards)==178,'retained motion assets')
    before,_=load_card_data(old)
    require(previous.cues(new,before,cards)==10,'original stage bindings')
    perf=v2.performance(new,before,cards)
    require(perf==PRIOR['performance'],'stored animation bytes')
    modes={part:dict(Counter(v['mode']for v in links[part].values()))for part in ['gallery','story']}
    require(modes=={'gallery':{'motion':154,'breath':52},'story':{'motion':278,'breath':78}},'unintended mode')
    return modes,perf,len(links['prelude'])
def plan(label,pin,old):
    require(re.fullmatch('rev[0-9]{2}',label) and label!='rev00','label')
    root=B/'integration'/('r'+label[-2:])
    m=json.loads(pinned(root/'manifest.json',pin))
    d=json.loads(pinned(root/'delta.json',m['delta_sha256']))
    require(d['version']==m['version']==root.name and d['base']==m['base']==PIN and
            set(d['slots'])==SLOTS and len(d['slots'])==19 and d['groups']==117 and set(d['group_names'])==TITLES,'manifest')
    scope(m['files'],old)
    project=plain(T/'integration'/root.name/'project',directory=True)
    require({p.relative_to(project).as_posix()for p in project.rglob('*')if p.is_file()}==ALLOWED,'delivery tree')
    changes={};overlay={}
    for path,pin2 in sorted(m['files'].items()):
        data=pinned(project/path,pin2,shared=True)
        require(data!=old[path] and b'\0'not in data and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Static10-',data.decode()),'unexpected input')
        changes[path]=data;overlay[path]=v1.row(data,old.get(path))
    _,_,removed=validate(old,old|changes)
    require(set(d['removals']['groups'])==TITLES and all(sorted(map(str,d['removals'][k]))==sorted(rows)for k,rows in removed.items()),'withdrawal list')
    return dict(format='wingless-static10-plan/1',base=PIN,root=BASE,label=label,builder=BUILDER,manifest=pin,
       integration_delta=m['delta_sha256'],overlay=overlay,prior_builder=prior.BUILDER,mapping=r.MAP,removed=removed),changes
def delta(before,old,after,new,spec):
    report=v2.delta(before,old,after,new,spec)
    require(report['references']==519 and report['unchanged']==895 and report['added']==0 and
            spec['removed']==selection(load_card_data(old)[0]),'PCK inventory')
    return report|dict(format='wingless-static10-delta/1',groups=117)
def archived(a):
    folder=PRE/f.version(a.label)
    before=pinned(PRE/PACK,PIN);after=pinned(GAME/PACK,a.pck)
    raw=pinned(folder/'plan.json',a.plan);spec=json.loads(raw)
    require(raw==canonical(spec) and spec['format']=='wingless-static10-plan/1' and spec['base']==PIN and spec['root']==BASE
            and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
    obj=delta(before,pk.parse(before),after,pk.parse(after),spec)
    require(pinned(folder/'delta.json',a.delta)==canonical(obj),'archive mismatch')
    return obj
v1.PIN,v1.OUT,v1.PRE,v1.BASELINE=PIN,OUT,PRE,BASELINE
v1.source,v1.plan,v1.delta,v1.scope=source,plan,delta,scope
v2.scope,v2.signatures=scope,signatures
h.PIN,h.OUT,h.PRE,h.BASELINE,h.archived=PIN,OUT,PRE,BASELINE,archived
if __name__=='__main__':r.main()
