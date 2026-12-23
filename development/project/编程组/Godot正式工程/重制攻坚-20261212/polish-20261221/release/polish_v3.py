"""D. Strict conversion of audited portrait02 to a single, byte-pinned performance and CG overlay."""
from pathlib import Path
from collections import Counter
import sys, os, hashlib, json, re, argparse, shutil
HERE=Path(__file__).resolve().parent
B=HERE.parent
C=B.parent/'portrait-reuse-20261220/release2'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):raise SystemExit('Use python -I -B -X utf8 on X')
path=C/'cast_release.py'
if path.resolve(strict=True)!=path or hashlib.sha256(path.read_bytes()).hexdigest()!='7a71ea0b2b792eef13da9b81e4e3c0a1e4bc3c0a3b4173da6d73d66ba715e033':raise SystemExit('wrong predecessor')
sys.path.insert(0,str(C))
import cast_release as c
from cast_release import P,p,J,j,s,h,require,digest,pinned,sha,plain,facts,canonical,emit,pk,f,pub,ROOT,GAME,PACK,EXE,signature,row
OUT=ROOT/'临时/Wingless-Polish-20261221/release'
PRE=ROOT/'备份/我们没有翅膀 重制版/pre-polish-20261221'
for key in ('TEMP','TMP','TMPDIR'):os.environ[key]=str(plain(OUT,directory=True))
PIN='09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
BASE='8dc6637eafbfec948de7cdac25014cc93afba5271f02baaad81c73b5ac954257'
PARENT='7fe16e98e05a27475408d0d9e8ff0d401869bfcead2fe31737b1e7f1eae3ea21'
PRIOR=json.loads(pinned(c.OUT/'portrait02/delta.json',BASE))
PLAN=json.loads(pinned(c.OUT/'portrait02.plan.json',PARENT))
require(PLAN['label']=='portrait02' and PLAN['builder']==c.BUILDER and PRIOR['pck']==PIN and PRIOR['plan_sha256']==PARENT,'portrait02')
BASELINE=c.BASELINE|{PACK:{'sha256':PIN,'bytes':PRIOR['bytes']}}
BUILDER=digest(HERE/'polish_v3.py')
LABEL='polish03'
SEAL='599a12fe0c66f912e53e91034719726f72b14ff093a10d7146c0f655afb1718d'
PERF='formal/portrait_reuse.gd'
REUSE='bcac1fd940b0bc9a207f5531d5e45ba0ec992a00e1ef5c603b6a0dec7673e229'
CG='c14510d35281239669681f357552b87ee08dcc02d7f884a62201c3e8cf921693'
MOTION=B/'cg/r03'
E='motion/events/'
FILES={PERF:REUSE}|{"motion/events.gd":"2b30b49c5d1a7d6150873039a0b936d295df019d6b1ef97f76c0df5ab2c64d48","motion/events/basic.gdshader":"1b039f17cf658d0b490cf73c0a2320e961d168f194a17392f00f85f78541c0c7","motion/events/contract.gd":"191dcffe4ac39b4cbb3e9ff822672df70675c4ec8ca928053f70aa5335448971","motion/events/custom.gdshader":"98965fd3b5b7c9412c2f3659193ae82a813679ee8b1f161f389710c6664592d4","motion/events/lids.bin":"995937c9500e661cbf7dc4e779cc9d9fef073cac36ba40c97d6957d5f0939146","motion/events/lids.json":"d2670ba2f3b7c6909a06553dc320509e5f2a79ddc2ecbe88a63d37e3935562dc","motion/events/links.json":"5e2f1931d5b90ad53f73a60b6f62bb6d107fffbca425f3b6fa07ef1c173cddb8","motion/events/paired.gdshader":"0b57ff3c102b53ad3d60824d50ea6bca6a2cae6699f07274f026c62bbf53bba9","motion/events/paper.gdshader":"be853e80ab5859f20267e4e964fcb9ca93ecbfe817d160de603e21f3c9d7ecab","motion/events/soft_lids.gdshader":"5d4cd85f2647725788ce8f0365dd6cf49d03c5bd20ba28ef3aac91cd2c8dcb7e","motion/events/surface.gd":"189902ac55948f6e224e3a7a1c5198314fbfae4b6c7f5aac8ee78c417a0e91ee"}
RATIO={"gallery":{"breath":94,"motion":186},"story":{"breath":145,"motion":365}}
PLUS=["motion/events/lids.bin","motion/events/lids.json","motion/events/paired.gdshader","motion/events/soft_lids.gdshader"]
def scope(keys,old):
    require(set(keys)==set(FILES) and set(FILES)-set(old)==set(PLUS),'overlay scope')
    for k in keys:
        require(f.relative(k)==k and k not in pk.FIXED and k not in h.fast and all(k not in e['code'] for e in h.fast.values()),'unexpected key '+k)
def validate(raw,old):
    prev=pinned(p.OUT/'portrait01'/PACK,c.PIN,shared=True)
    original=pk.parse(prev)
    c.validate(prev,original)
    require(c.delta(prev,original,raw,old,PLAN)==PRIOR,'baseline chain')
    require(len(old)==882 and pk.verify_refs(old)==518,'source')
def source():
    raw=pinned(GAME/PACK,PIN)
    old=pk.parse(raw)
    validate(raw,old)
    return raw,old
def plan(label,old):
    require(label==LABEL,'invalid label')
    perf=B/'perf/r01'
    speed=json.loads(pinned(perf/'r01.json',SEAL))
    motion=json.loads(pinned(MOTION/'manifest.json',CG))
    require(speed['story']==PIN==motion['base'] and set(speed['scripts'])=={PERF} and set(motion['delta'])==set(FILES)-{PERF},'manifest')
    changes={}
    overlay={}
    for folder,expected in [(perf,{PERF}),(MOTION,set(FILES)-{PERF})]:
        root=plain(folder/'project',directory=True)
        require({k.relative_to(root).as_posix() for k in root.rglob('*') if k.is_file()}==expected,'module list')
        for k in sorted(expected):
            raw=pinned(root/k,FILES[k])
            require(raw and raw!=old.get(k),'empty change '+k)
            if not k.endswith('.bin'):
                require(b'\0' not in raw and not re.search(r'(?i)[a-z]:[\\/](?:ZCode |CodeX_|E盘暂存)|__diagnostic__|res://r40_probe|Wingless-Polish-20261221|static func profile\(',raw.decode('utf8')),'invalid source '+k)
            overlay[k]=row(raw,old.get(k))
            if k==PERF:
                r=speed['scripts'][k]
                require(r['prior']==overlay[k]['before'] and r['result']==FILES[k],'speed pin')
            else:
                r=motion['delta'][k]
                require(r['old']==overlay[k]['before'] and r['new']==FILES[k] and r['size']==len(raw),'CG pin '+k)
            changes[k]=raw
    scope(changes,old)
    return {'format':'wingless-polish-plan/1','base':PIN,'root':BASE,'builder':BUILDER,'label':label,'perf':SEAL,'motion':CG,'overlay':overlay},changes
def signatures(old,new):
    for path,targets in [('contract.gd',{'SURFACE':'surface.gd','SHADER':'paper.gdshader','INDEX':'index.json','LINKS':'links.json','LIDS':'lids.json','SKIN':'/routes/eyes/skin.gdshaderinc'}),
                         ('surface.gd',{'BASIC':'basic.gdshader','CUSTOM':'custom.gdshader','PLAIN':'plain.gdshader'})]:
        for name,entry in targets.items():
            matches=re.findall(rb'(?m)^const '+name.encode()+rb' := "([a-f0-9]{64})"',new[E+path])
            require(matches==[sha(new[entry[1:] if entry.startswith('/') else E+entry]).encode()],'contract '+name)
    links=json.loads(new[E+'links.json'])
    prior=json.loads(old[E+'links.json'])
    require(all(links['gallery_scope'].get(k)==v for k,v in prior['gallery_scope'].items()),'previous eligibility')
    for bucket in ['gallery','story']:
        for k,v in prior[bucket].items():
            dest=links[bucket][k]
            if dest==v:continue
            update={'mode':'motion'}
            if dest['id']!=v['id']:
                require(bool(re.fullmatch('ordinary:[a-f0-9]{64}',dest['id'])),'wrong new key')
                update['id']=dest['id']
            if 'eye_bias' in dest:
                xy=dest['eye_bias']
                require(type(xy) is list and len(xy)==2 and all(type(c) in (float,int) and abs(c)<=0.25 for c in xy),'bad calibration')
                update['eye_bias']=xy
            require(v['mode']=='breath' and (v|update)==dest,'prior image or identity changed '+k)
    require(links['gallery'].keys()==links['gallery_scope'].keys(),'eligibility')
    require({group:dict(Counter(v['mode'] for v in links[group].values())) for group in ('gallery','story')}==RATIO,'map changed')
    lids=json.loads(new[E+'lids.json'])
    require(set(lids)=={x['id'] for x in links['gallery'].values() if x['id'].startswith('ordinary:')},'unreferenced eye record')
    for key,record in lids.items():
        require(key=='ordinary:'+record['sha256'],'same-image qualification')
    for bucket in ('gallery','story'):
        for tag,v in links[bucket].items():
            if tag in prior[bucket] and v==prior[bucket][tag]:continue
            if v['id'] not in lids:
                require(bucket=='story' and int(tag)==v['request']['use_id'] and tag not in prior['story'],'unexpected call '+tag)
                if tag=='77571':
                    chosen=[r for r in prior['gallery'].values() if r['id']=='cg:ota_yy_01']
                    require(len(chosen)==1 and v=={'id':'cg:ota_yy_01','mode':'breath','request':{'use_id':77571,'source':'OTA','scene':'24_1a','site':'tob:15855','asset_key':'ota:pic.lpk:yy_01.elg','role':'background_image'},'rect':chosen[0]['rect'],'size':chosen[0]['image']['size'],'sha':chosen[0]['image']['sha256']},'OTA alignment')
                else:
                    require(any((a|{'request':v['request']})==v for a in prior['story'].values()),'unproved previous alias '+tag)
                continue
            record=lids[v['id']]
            if bucket=='gallery':require(v['image']['sha256']==record['sha256'] and v['image']['size']==record['size'],'picture mismatch')
            if tag in prior[bucket]:require(record.get('legacy')==prior[bucket][tag]['id'],'prior binding '+tag)
            has_eyes=any(actor.get('eyes') for actor in record['people'])
            require(v['mode']==('motion' if has_eyes else 'breath'),'mode '+tag)
    data=new[E+'lids.bin']
    regions=set()
    for img in lids.values():
        if 'paired' in img:
            r=img['paired']
            a,b=r['offset'],r['bytes']
            require(0<=a<a+b<=len(data) and b==r['region'][2]*r['region'][3]*4 and sha(data[a:a+b])==r['digest'],'eye source')
            regions.add((a,b))
    blocks=sorted(regions)
    require(blocks and blocks[0][0]==0 and sum(x[1] for x in blocks)==len(data) and all(x[0]+x[1]==y[0] for x,y in zip(blocks,blocks[1:])),'unexpected paired block')
    for name in ('paired.gdshader','soft_lids.gdshader'):
        require(new[E+'surface.gd'].count(sha(new[E+name]).encode())==1,'shader contract '+name)
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    scope(overlay,old)
    require(spec['perf']==SEAL and spec['motion']==CG,'manifest')
    require(set(new)==set(old)|set(overlay) and {k for k in new if new[k]!=old.get(k)}==set(overlay),'unexpected delta')
    for k,expected in overlay.items():
        measured=row(new[k],old.get(k))
        require(measured==expected and measured['sha256']==FILES[k],'wrong content '+k)
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header drift')
    for k in h.fast:
        left,right=signature(old,k),signature(new,k)
        require(old[k].count(left)==1 and left==right and new[k]==old[k],'validator '+k)
    refs=pk.verify_refs(new)
    signatures(old,new)
    require(refs==518 and pk.encode(before,new)==after,'layout or references')
    return spec|{'format':'wingless-polish-delta/1','pck':sha(after),'bytes':len(after),'plan_sha256':sha(canonical(spec)),
                 'items':len(new),'unchanged':len(new)-len(overlay),'references':refs,'added':len(new)-len(old),'modes':RATIO}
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
    require(record==canonical(spec) and spec['format']=='wingless-polish-plan/1' and spec['base']==PIN and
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
        require(a.label==LABEL and LABEL.startswith('polish') and FILES,'no preview cutover')
        if a.action in ('install','rollback'):require(a.confirm==a.action+'-'+a.label,'explicit cutover only')
        h.release(a)
if __name__=='__main__':main()
