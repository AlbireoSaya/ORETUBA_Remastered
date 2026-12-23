"""One audited pack, one overlay manifest, isolated preflight and explicit guarded cutover."""
from pathlib import Path
from collections import Counter
import sys,os,hashlib,re,argparse,json,shutil
HERE=Path(__file__).resolve().parent
B=HERE.parent
D=B.parent/'polish-20261221/release'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):raise SystemExit('use python -B -I -X utf8 on X')
prev=D/'polish_v3.py'
if prev.resolve(strict=True)!=prev or hashlib.sha256(prev.read_bytes()).hexdigest()!='6637c180fd520936ad21ba076ed7cc826bf9c57b1dbf08e4fa64d594cb265486':raise SystemExit('builder drift')
sys.path.insert(0,str(D))
import polish_v3 as g
from polish_v3 import h,require,digest,pinned,sha,plain,facts,canonical,emit,pk,f,pub,ROOT,GAME,PACK,EXE,signature,row
OUT=ROOT/'临时/Wingless-Eyelids-20261221/release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-eyelids-20261221'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='99b4395f9d87953b50d47e4ba94818846b1002738d086edcd49bd54ffe4d249d'
BASE='68a93eecb2da0705709b78fec44ee281e980ead08a99bd66024a1465be6985ba'
PARENT='3fb7a76f628df3c1d7380c4cdf00c6fe6484db494ff694f33219e2c0b5702ca9'
PRIOR=json.loads(pinned(g.OUT/'polish03/delta.json',BASE))
PLAN=json.loads(pinned(g.OUT/'polish03.plan.json',PARENT))
require(PLAN['builder']==g.BUILDER and PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT and PRIOR['items']==886,'predecessor')
BASELINE=g.BASELINE|{PACK:{'sha256':PIN,'bytes':PRIOR['bytes']}}
BUILDER=digest(HERE/'eyelids.py')
E='motion/events/'
ALLOWED={E+n for n in ('index.json','links.json','lids.json','lids.bin','iris.bin','contract.gd','surface.gd','paper.gdshader','basic.gdshader','custom.gdshader','paired.gdshader','soft_lids.gdshader')}
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    require(len(old)==886 and pk.verify_refs(old)==518 and all(sha(old[n])==v['sha256'] for n,v in PRIOR['overlay'].items()),'baseline')
    return raw,old
def scope(keys,old):
    require(keys and set(keys)<=ALLOWED and set(keys)-set(old)<={E+'iris.bin'},'unexpected overlay')
    for k in keys:require(f.relative(k)==k and k not in pk.FIXED and k not in h.fast and not any(k in i['code'] for i in h.fast.values()),'protected')
def plan(label,pin,old):
    require(re.fullmatch('eyelids[0-9]{2}',label),'release name')
    folder=B/'integration'/('r'+label[-2:])
    manifest=json.loads(pinned(folder/'manifest.json',pin))
    require(manifest['base']==PIN and manifest['version']==folder.name,'overlay version')
    files=manifest['files']
    scope(files,old)
    project=plain(folder/'project',directory=True)
    require({x.relative_to(project).as_posix()for x in project.rglob('*')if x.is_file()}==set(files),'delivery tree')
    changes={};overlay={}
    for k,checksum in sorted(files.items()):
        raw=pinned(project/k,checksum,shared=True)
        require(raw and raw!=old.get(k),'empty or unchanged '+k)
        if not k.endswith('.bin'):
            require(b'\0'not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Eyelids-20261221|static func profile\(',raw.decode('utf8')),'unexpected content')
        changes[k]=raw
        overlay[k]=row(raw,old.get(k))
    return {'format':'wingless-eyelids-plan/1','base':PIN,'root':BASE,'label':label,'builder':BUILDER,'manifest':pin,'overlay':overlay},changes
def signatures(old,new):
    for path,targets in [('contract.gd',{'SURFACE':'surface.gd','SHADER':'paper.gdshader','INDEX':'index.json','LINKS':'links.json','LIDS':'lids.json','SKIN':'/routes/eyes/skin.gdshaderinc'}),
                         ('surface.gd',{'BASIC':'basic.gdshader','CUSTOM':'custom.gdshader','PLAIN':'plain.gdshader'})]:
        for name,entry in targets.items():
            matches=re.findall(rb'(?m)^const '+name.encode()+rb' := "([a-f0-9]{64})"',new[E+path])
            require(matches==[sha(new[entry[1:] if entry.startswith('/') else E+entry]).encode()],'contract '+name)
    for shader in ('soft_lids.gdshader','paired.gdshader'):
        require(sha(new[E+shader]).encode() in new[E+'surface.gd'],'shader '+shader)
    links=json.loads(new[E+'links.json']);prior=json.loads(old[E+'links.json'])
    require(set(links)==set(prior) and links['gallery'].keys()==links['gallery_scope'].keys(),'link schema')
    for group in ('gallery','gallery_scope','story'):
        a,b=prior[group],links[group]
        require(set(a)-set(b)==({'9190','15233','15261'} if group=='story' else {k for k in a if k.split(':')[-1][:8] in ('0e4f7251','5e02a307','60d198de')}),'removals')
        require((set(b)-set(a)=={'9285','9290','9297','9302'}) if group=='story' else (len(set(b)-set(a))==1 and next(iter(set(b)-set(a))).startswith('picture:800x600:eb258042')),'additions')
        for k in a.keys()&b.keys():
            if a[k]!=b[k]:require(group=='gallery' and a[k]['mode']=='breath' and b[k]==a[k]|{'mode':'motion'},'changed identity '+k)
    require(set(re.findall(r'(\d+):true',new[E+'contract.gd'].decode().split('const USES := {')[1].split('}')[0]))==set(links['story']),'story calls')
    modes={k:dict(Counter(x['mode'] for x in links[k].values())) for k in ('gallery','story')}
    require(modes=={'gallery':{'motion':189,'breath':89},'story':{'motion':367,'breath':144}},'motion totals')
    reg=json.loads(new[E+'index.json'])['items']|json.loads(new[E+'lids.json'])
    for g in ('story','gallery'):
        for k,v in links[g].items():
            if g=='story':require(str(v['request']['use_id'])==k,'wrong use')
            rec=reg[v['id']]
            if v['mode']=='motion':require(any(p.get('eyes')for p in rec['people']),'missing eyes '+k)
            if v['id'].startswith('ordinary:'):
                require(v['id']=='ordinary:'+rec['sha256'],'wrong key')
                if g=='gallery':require(rec['sha256']==v['image']['sha256'] and rec['size']==v['image']['size'],'image admission')
    return modes
def delta(before,old,after,new,spec):
    overlay=spec['overlay'];scope(overlay,old)
    require(set(new)==set(old)|set(overlay) and {k for k in new if new[k]!=old.get(k)}==set(overlay),'unexpected delta')
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header')
    for k,v in overlay.items():require(row(new[k],old.get(k))==v,'content mismatch '+k)
    for k in h.fast:
        require(old[k].count(signature(old,k))==1 and signature(old,k)==signature(new,k) and new[k]==old[k],'validator '+k)
    refs=pk.verify_refs(new); modes=signatures(old,new)
    require(refs==518 and pk.encode(before,new)==after,'layout')
    return spec|{'format':'wingless-eyelids-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
                 'items':len(new),'unchanged':len(new)-len(overlay),'references':refs,'added':len(new)-len(old),'modes':modes}
def candidate(a):
    before,old=source()
    pp=h.plan_file(a.label)
    mid=a.manifest if a.action=='plan' else json.loads(pinned(pp,a.plan))['manifest']
    spec,changes=plan(a.label,mid,old)
    if a.action=='plan':
        emit(pp,canonical(spec));print('plan',digest(pp),'files',len(changes));return
    require(pinned(pp,a.plan)==canonical(spec),'input drift')
    after=pk.encode(before,old|changes)
    obj=delta(before,old,after,pk.parse(after),spec)
    out=OUT/a.label
    pin=sha(canonical(obj))
    if a.action=='build':
        require(plan(a.label,mid,old)==(spec,changes) and digest(GAME/PACK)==PIN and shutil.disk_usage(OUT).free>4*len(after),'source drift or disk space')
        out.mkdir();emit(out/PACK,after);emit(out/'delta.json',canonical(obj))
    else:require(a.pck==obj['pck'] and a.delta==pin,'pin drift')
    require(pinned(out/'delta.json',pin)==canonical(obj) and pinned(out/PACK,obj['pck'],shared=True)==after,'readback')
    print(a.label,'pck',obj['pck'],'delta',pin,'unchanged',obj['unchanged'])
    return obj
def archived(a):
    folder=PRE/f.version(a.label)
    before=pinned(PRE/PACK,PIN);after=pinned(GAME/PACK,a.pck)
    raw=pinned(folder/'plan.json',a.plan);spec=json.loads(raw)
    require(raw==canonical(spec) and spec['format']=='wingless-eyelids-plan/1' and spec['base']==PIN and
            spec['root']==BASE and spec['builder']==BUILDER and spec['label']==a.label and a.pck!=PIN,'archive identity')
    obj=delta(before,pk.parse(before),after,pk.parse(after),spec)
    require(pinned(folder/'delta.json',a.delta)==canonical(obj),'archive mismatch')
    return obj
h.OUT,h.PRE,h.PIN,h.BASELINE=OUT,PRE,PIN,BASELINE
h.candidate,h.archived,h.scope=candidate,archived,scope
def main():
    cli=argparse.ArgumentParser(allow_abbrev=False)
    ops=cli.add_subparsers(dest='action',required=True)
    ops.add_parser('baseline')
    for op in ('plan','build','check','preflight','install','installed','rollback'):
        p=ops.add_parser(op,allow_abbrev=False)
        p.add_argument('label',type=f.version)
        if op=='plan':p.add_argument('--manifest',required=True)
        else:p.add_argument('--plan',required=True)
        if op not in ('plan','build'):
            p.add_argument('--pck',required=True);p.add_argument('--delta',required=True)
        if op in ('install','rollback'):p.add_argument('--confirm',required=True)
    a=cli.parse_args()
    if a.action=='baseline':
        h.inventory(BASELINE)
        print('baseline',PIN,len(source()[1]),'members')
    elif a.action in ('plan','build','check'):candidate(a)
    else:
        require(re.fullmatch('eyelids[0-9]{2}',a.label) and a.label!='eyelids00','no preview cutover')
        if a.action in ('install','rollback'):require(a.confirm==a.action+'-'+a.label,'explicit cutover only')
        h.release(a)
if __name__=='__main__':main()
