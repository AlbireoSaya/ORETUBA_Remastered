"""Extend revision.py with exactly four performance programs, their maps and Prelude cues."""
from pathlib import Path
import sys,hashlib,json,re,zlib
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
check=HERE/'revision.py'
if check.resolve(strict=True)!=check or hashlib.sha256(check.read_bytes()).hexdigest()!='a0499677be93e1ebb9b167edbda66f53ee96621b14c0bc21a0f56ebb7315719c':
    raise SystemExit('revision builder drift')
import revision as r
from revision import (B,D,ROOT,T,OUT,GAME,PRE,PACK,EXE,PIN,PARENT,BASE,PRIOR,PLAN,BASELINE,pinned,plain,emit,
                      g,h,f,pk,pub,e,v1,require,digest,canonical,sha,E,STATIC,TARGET,MAPPING,membership,load_card_data)
BUILDER=digest(HERE/'events_v2.py')
PERF={624:'stance',625:'stance',626:'stance',984:'aloft',1097:'rise',1143:'live'}
CUES={'p01_01d.sob:13560':1111,'p03_01d.sob:14756':1111,
      'p02_01a.sob:4856':1143,'p02_01a.sob:5516':1143,'p02_01e.sob:6256':1143,'p02_01e.sob:7204':1143}
FRESH={E+name+ext for name in set(PERF.values()) for ext in ('.bin','.gdshader')}
STAGE={'candidate_stage_p020304.gd','candidate_stage_p01.gd','motion/events.gd',E+'hooks.gd'}
ALLOWED=v1.ALLOWED|FRESH|{E+'beat.gd'}|STAGE
def scope(keys,old):
    require(keys and set(keys)<=ALLOWED and set(keys)-set(old)<=FRESH|{E+'beat.gd'},'unexpected overlay')
    for key in keys:
        require(f.relative(key)==key and key not in pk.FIXED and key not in h.fast
                and not any(key in i['code'] for i in h.fast.values()),'protected '+key)
def read_map(raw,name):
    matches=re.findall('(?m)^const '+name+r' := (\{.*\})$',raw.decode())
    require(len(matches)==1,name)
    return json.loads(matches[0])
def performance(new,links,cards):
    if not FRESH&new.keys():
        require(b'const PERF_CARD :=' not in new[E+'surface.gd'],'missing action resources')
        return {}
    require(FRESH<=new.keys(),'partially registered performance')
    view=new[E+'surface.gd']
    spec=read_map(view,'PERF')
    program=read_map(view,'PERF_CARD')
    require(spec.keys()==set(PERF.values()),'program keys')
    hashes={cards[links['gallery'][MAPPING[s]['row']['id']]['id']]['sha256']:name for s,name in PERF.items()}
    require(program==hashes and len(program)==6,'performance assignments')
    result={}
    for name,(shader,w,h,proof,n) in spec.items():
        buf=new[E+name+'.bin']
        require(len(buf)==n and sha(buf)==proof and sha(new[E+name+'.gdshader'])==shader and
                0<w<=4096 and 0<h<=4096,'action registration '+name)
        reader=zlib.decompressobj()
        data=reader.decompress(buf,4*w*h+1)
        require(len(data)==4*w*h and reader.eof and not reader.unused_data and not reader.unconsumed_tail,'invalid deflate '+name)
        result[name]=dict(width=w,height=h,bytes=n,expanded=sha(data))
    return result
def cues(new,links,cards):
    rows=links.get('prelude',{})
    if 'prelude' not in links:return 0
    require(rows.keys()==CUES.keys(),'Prelude cue set')
    for key,slot in CUES.items():
        scene,pc=key.split(':');pc=int(pc)
        entry=rows[key];req=entry['request'];picture=MAPPING[slot]['row']
        require(req['scene']==scene and req['source']=='Prelude' and req['use_id'] is None and req['site']=={'coordinate':'CODE','pc':pc} and
                req['role']=='named_picture' and req['asset_key'].lower()=='prelude:pic.lpk/'+picture['label'].lower()+'.elg','wrong source '+key)
        require(entry['id'] in cards and entry['mode']=='motion' and entry['processing_word']==int(pc in (5516,7204)),'wrong mode '+key)
        require(all(re.fullmatch(r'[a-f0-9]{64}',entry[k]) for k in ['source_sha256','raw_sha256','sha','admission_index_sha256']),'cue hash '+key)
        require(entry['id']==links['gallery'][picture['id']]['id'] and entry['size'] in ([800,600],[1600,1200]),'prelude calibration '+key)
    require(all(k in new for k in STAGE),'stage adapter')
    return len(rows)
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
    require(links.keys()-{'prelude'}==before.keys() and links['v']==before['v'],'link schema')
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
    for field,name in [('iris_patch','iris.bin'),('paired','lids.bin')]:r.atlas(new,cards,field,name)
    modes={kind:dict(Counter(e['mode'] for e in links[kind].values())) for kind in current}
    return modes,performance(new,links,cards),cues(new,links,cards)
def delta(before,old,after,new,spec):
    overlay=spec['overlay']
    scope(overlay,old)
    require(set(new)==set(old)|set(overlay) and {k for k in new if new[k]!=old.get(k)}==set(overlay),'unexpected change')
    require(before[:32]==after[:32] and before[40:112]==after[40:112],'header')
    for k,v in overlay.items():require(v1.row(new[k],old.get(k))==v,'content mismatch '+k)
    for k in h.fast:
        require(old[k].count(r.old_builder.signature(old,k))==1 and r.old_builder.signature(old,k)==r.old_builder.signature(new,k)
                and new[k]==old[k],'validator '+k)
    refs=pk.verify_refs(new)
    modes,animations,prelude=signatures(old,new)
    require(refs>=518 and pk.encode(before,new)==after,'pack layout')
    return spec|dict(format='wingless-revision-delta/1',pck=sha(after),bytes=len(after),plan_sha256=sha(canonical(spec)),
                     items=len(new),unchanged=len(new)-len(overlay),references=refs,added=len(new)-len(old),
                     modes=modes,performance=animations,prelude=prelude)
r.BUILDER=v1.BUILDER=BUILDER
r.delta=v1.delta=delta
v1.scope=scope
archived=r.archived
if __name__=='__main__':r.main()
