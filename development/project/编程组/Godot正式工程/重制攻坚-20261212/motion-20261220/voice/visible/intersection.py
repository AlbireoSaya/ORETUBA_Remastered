"""Formal voice and portrait intersection. Only read admitted metadata, never draw or fetch assets."""
import json
import hashlib
from collections import defaultdict,Counter
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
F=HERE.parents[1]
ROOT=next(x for x in HERE.parents if (x/'Galgame.md').is_file())
I=ROOT/'临时/Wingless-FullMotion-20261219/formal'
A=ROOT/'成品/我们没有翅膀 重制版/formal_data'
J=F/'identity/project/motion/identity'
V=I/'voice/r03'
OUT=I/'voice/visible'
assert ROOT.drive.upper()=='X:' and __debug__ and sys.dont_write_bytecode
OUT.mkdir(parents=True,exist_ok=True)

def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,pin=''):
    b=p.read_bytes()
    if pin:assert sha(b)==pin,p.name
    return json.loads(b)
def rows(p):
    with p.open(encoding='utf8') as f:
        for line in f:
            yield json.loads(line)
def encode(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n'
def write(name,x):
    p=OUT/name
    b=(x if isinstance(x,str)else encode(x)).encode()
    if p.exists():
        assert p.read_bytes()==b,p
    else:
        with p.open('xb')as h:h.write(b)
    return sha(b)

def mm(pins):
    return {str(x.relative_to(ROOT)).replace('\\','/'):sha(x.read_bytes())for x in pins}
def info(p):
    return [read(p/row['file'],row['sha256']) for row in read(p/'manifest.json')['scenes']]

E=A/'执行稿/r07'
apps={(r['source'],r['scene']):r for r in read(E/'manifest.json')['scenes']}
chapters=read(A/'流程图/chapter-directory-r01.json')
selectable=(A/'chapter-entry/chapter-entry-r01.bin').read_bytes()
rated=read(A/'age-rating-r01.json')['scenes']
profile={x['id']:x for x in rows(I/'identity/inventory.jsonl') if x['status']=='whole'}
people={x['id']:x['character_id'] for x in profile.values()}
curves=(F/'voice/project/motion/voice/curves.bin').read_bytes()
assert sha(curves)==read(V/'summary.json')['sha256']==read(V/'audit-final.json')['data']
meta={r['key']:r for r in rows(V/'measurements.jsonl')}
voice=defaultdict(dict)
dupes=defaultdict(list)
for x in rows(V/'admitted.jsonl'):
    src,s=x['source'],x['scene']
    assert src+':'+s not in rated
    if not meta[x['key']]['nonzero']:continue
    step=x.get('story',x['step'])
    dupes[x['key']].append((src,s,step,x['actor']))
    prev=voice[src,s].get(step)
    if prev:
        assert prev['actor']==x['actor']
        if prev['key']!=x['key']:
            assert (src,s,step)==('OTA','12_1c','line-3')
            del voice[src,s][step]
            continue
        if x['route']=='catalog':continue
    voice[src,s][step]=x

def measure(k):
    r=meta[k]
    duration=r['samples_16k']/16000
    b=curves[r['offset']:r['offset']+r['bytes']]
    points=[p for v in b for p in (v&15,v>>4)]
    peak=max(points)
    def windows(req,m):
        periods=[]
        start=None
        for i,v in enumerate(points):
            if i/50<duration and req(v):
                if start is None:start=i
            elif start is not None:
                if i-start>=m:
                    periods.append([start/50,(i-1)/50])
                start=None
        return sorted(periods,key=lambda a:a[0])
    return dict(duration=duration,peak=peak,peak_s=points.index(peak)/50,
                opened=windows(lambda x:x>=8,4)[:5],closed=windows(lambda x:x==0,5)[:5])

vis=[]
def save(x,pose,request,basis,prior='',next_step='',others=(),**details):
    src,s=x['source'],x['scene']
    node=src+':'+s
    p=chapters['chapters'].get(node)
    if not p:return
    if node.encode()not in selectable:
        if node!='Prelude:buru01.sob':return
        frame=chapters['prelude_native_frames'][node]
        assert frame['proof']['when']=='fresh G63==0' and details['source_sha256']==frame['child_source_sha256']
        details.update(parent=frame['framework_owner'],when=frame['proof']['when'],main_pc=frame['proof']['main_call_pc'])
        p=dict(p,title=frame['source_title'])
    if people.get(pose)!=x['actor']:return
    assert request and pose.startswith('portrait:')
    rec=dict(source=src,scene=s,step=x.get('story',x['step']),seq=x['seq'],name=x['name'],voice_key=x['key'],
             person=x['actor'],speaker=x['speaker'],speaker_asset=x['asset'],id=pose,
             page=p['page'],title=p['title'],entry=p['entry_step'],previous=prior,following=next_step,
             method=basis,request=request,stage=details,others=list(others),
             line_dispatch=x['step'],file_sites=len(set(dupes[x['key']])))
    vis.append(rec)

def identity(src):
    t=read(J/('source-'+src+'.json'))
    by_site={}
    for s,ls in t['scenes'].items():
        for site,use,role,i in ls:
            if role=='synchronized_face_crop':continue
            key=site['pc'] if src=='Prelude' else site['offset']if src=='NP' else site
            pose,asset=t['views'][i][:2]
            by_site[s,key,asset.lower()]=(pose,use,role)
    return t,by_site

def prelude():
    _,ident=identity('Prelude')
    directory=A/'prelude-image-admission'
    book=read(A/'manuscript-r01/index.json')['scenes']['Prelude']
    for item in read(directory/'index.json')['scenes']:
        s=item['scene']
        if not ('Prelude',s) in voice:continue
        call=read(directory/item['file'],item['sha256'])['calls']
        lines=read(A/'manuscript-r01'/book[s]['file'],book[s]['sha256'])['steps']
        steps=sorted(lines,key=lambda t:lines[t]['seq'])
        for step,x in voice['Prelude',s].items():
            if not re.fullmatch(r'prelude:[^:]+:text:\d+:0',step):continue
            seq=steps.index(step)
            pc=int(step.split(':')[-2])
            start=pc-40
            act=call.get(str(start),{})
            if not act or act.get('held') or len(act['rows'])!=1:continue
            if act['method']!='actor_pose_cross':continue
            if any(start<int(t)<pc for t in call):continue
            row=act['rows'][0]
            req=row['request']
            assert req['scene']==s and req['source']=='Prelude' and req['site']['pc']==start
            hit=ident.get((s,start,req['asset_key'].lower()))
            if not hit or hit[1]!=req['use_id'] or hit[2]!=req['role']:continue
            save(x,hit[0],req['asset_key'],'prelude_pose_cross',steps[seq-1] if seq else '',
                steps[seq+1]if seq+1<len(steps)else '',pc=start,site_role=hit[2],callee=act['callee'],
                next_image_pc=min((int(t)for t in call if int(t)>pc),default=None),source_sha256=item['source_sha256'],
                proof=row['proof'])

def ota():
    t,ident=identity('OTA')
    directory=A/'ota-compiled-r01'
    for item in read(directory/'manifest.json')['scenes']:
        s=item['scene']
        if not ('OTA',s)in voice:continue
        steps=read(directory/item['file'],item['sha256'])['steps']
        lines=[r['id']for r in steps if r['kind']=='line']
        images=[]
        count=0
        for r in steps:
            if r['kind']=='choice':break
            for img in r.get('args',{}).get('resources',[]):
                if img.get('kind')=='image':
                    images.append((r,img))
            if r['kind']!='line':continue
            count+=1
            x=voice['OTA',s].get(r['id'])
            if x and x['route']=='ota_native' and len(images)==1:
                a,img=images[0]
                hit=ident.get((s,img.get('site'),img.get('asset_key','').lower()))
                site=a['origin']['site']
                if (hit and hit[1]==img.get('use_id') and hit[2]==img.get('role')=='portrait_image'
                    and img.get('resolved') and img['status']=='direct' and site['opcode']==102):
                    save(x,hit[0],img['asset_key'],'ota_native_op102',lines[count-2]if count>1 else '',
                         lines[count] if count<len(lines)else '',pc=site['offset'],voice_pc=r['ota_page']['voice_site'],use=hit[1])
            images=[]

def ot_native():
    result=defaultdict(list)
    for scene in read(A/'presentation-ot-source-visual-program-v1.json')['scenes']:
        if ('OT',scene['scene'])not in voice:continue
        for act in scene['actions']:
            for o in act['operations']:
                if o['method'] in ['actor','transition','stage_visual','actor_clear','remove']:
                    result[scene['scene'],act['anchor']].append((act,o))
    return result

def main_stages(src,ot):
    table,ident=identity(src)
    for (source,s),source_voices in sorted(voice.items()):
        if source!=src or (src,s)not in apps or not s in table['media']:continue
        item=apps[src,s]
        steps=read(E/item['file'],item['sha256'])['steps']
        lines=[x['id'] for x in steps if x['kind']=='line']
        active={}
        count=0
        plans={}
        if src=='OTR':
            path=A/'presentation-otr-aya-native-visual-r01'/(s+'.json')
            if path.exists():
                for p in read(path)['programs']:
                    for r in p['source_records']:
                        if r.get('source_condition',{}).get('kind')=='always' and 'portrait_recipe'in r:
                            plans[p['host_anchor'],p['before_line']]=r
        for n,r in enumerate(steps):
            if r['kind']=='choice':break
            cmd=r.get('command','')
            if cmd=='stage.background':
                active={}
            if cmd=='stage.sprite_show':
                flag=r.get('media',{}).get('product_asset','').lower()
                pose='portrait:'+flag.split('chr__')[-1].split('.png')[0]
                slot=r['args']['slot']
                active[slot]=pose
            if cmd=='stage.sprite_remove':active.pop(r.get('args',{}).get('slot'),None)
            if r['kind']!='line':continue
            count+=1
            step=r['id']
            x=source_voices.get(step)
            if n==0 or not x or steps[n-1].get('command')!='stage.sprite_show':continue
            before=steps[n-1]
            if pose not in table['media'].get(s,[]) or people.get(pose)!=x['actor']:continue
            same=[k for k,v in active.items() if people.get(v)==x['actor']]
            if len(same)!=1:continue
            prior=lines[count-2]if count>1 else ''
            following=lines[count]if count<len(lines)else ''
            others=[v for k,v in active.items() if k!=slot and v in people]
            request=before['media']['product_asset']
            how='immediate_formal_sprite'
            extra=dict(anchor=before['id'],legacy_slot=slot,ordinal=count)
            if src=='OT':
                entries=ot.get((s,before['id']),[])
                proof=None
                for j,(a,op) in enumerate(entries):
                    if op['method']!='actor':continue
                    args=op['args']
                    k=args.get('key','')
                    if k not in op.get('bindings',{}):continue
                    key='OT:CHR.LPK/'+k.lower()+'.elg'
                    off=a['origin_site']['offset']
                    hit=ident.get((s,off,key.lower()))
                    if not hit or hit[0]!=pose or a.get('blockers'):continue
                    if a.get('approx_source_predecessor') not in ('',None,prior):continue
                    if args.get('group')==1 and not any(o['method']=='transition' for _,o in entries[j+1:]):continue
                    if any(o['method']=='actor'and o['args'].get('slot')==args.get('slot') for _,o in entries[j+1:]):continue
                    proof=dict(pc=off,use=hit[1],role=hit[2],native_slot=args.get('slot'),group=args.get('group'))
                    request=key
                if proof:
                    how='ot_source_and_formal'
                    extra.update(proof)
            if src=='OTR':
                r=plans.get((before['id'],step))
                if r:
                    pc=r['origin_site']['start']
                    asset=r['portrait_recipe'].get('asset',{}).get('asset_key','')
                    hit=ident.get((s,s+'@'+str(pc),asset.lower()))
                    if hit and hit[0]==pose:
                        how='otr_aya_native'
                        request=asset
                        extra.update(pc=pc,use=hit[1],role=hit[2],native_slot=r['portrait_recipe']['slot'])
            save(x,pose,request,how,prior,following,others,**extra)

pins={('OT','s03_03e.sob','line-424'):'portrait:ban01',
      ('OT','s03_15a.sob','line-156'):'portrait:bok01',
      ('Prelude','p03_01c.sob','prelude:p03_01c.sob:text:9348:0'):'portrait:hiy07c'}
def score(r):
    marker=(r['source'],r['scene'],r['step'])
    bias=0 if pins.get(marker)==r['id'] else 1
    t=meta[r['voice_key']]
    d=t['samples_16k']/16000
    return (bias, r['method']=='immediate_formal_sprite',r['source']!='OT',not(2.5<=d<=8 and t['peak']>=13),
            len(r['others']),r['seq']>65,abs(4-d)*.1+r['seq']*.01,r['name'],r['scene'])

def build():
    prelude()
    ota()
    native=ot_native()
    for src in ['OT','OTV','OTR','NP']:
        main_stages(src,native)
    vis.sort(key=score)
    best={}
    by_source={}
    for v in vis:
        name=v['person']
        if name not in best or v['source']not in by_source:
            v['curve']=measure(v['voice_key'])
        best.setdefault(name,v)
        by_source.setdefault(v['source'],v)
    print('Methods',Counter(v['method']for v in vis))
    print('People',len(best),[v for v in set(x[3]for sites in dupes.values()for x in sites) if v not in best])
    for name,v in sorted(best.items()): print(name,v['source'],v['scene'],v['step'],v['id'],v['name'],v['method'],v['seq'])
    print('Six',sorted(by_source))
    return best,by_source

if __name__=='__main__':
    best,by_source=build()
    assert len(best)==34 and set(by_source)=={'OT','OTA','OTR','OTV','NP','Prelude'}
    assert all(x['method']!='immediate_formal_sprite' for x in best.values())
    assert all((x['source'],x['scene'],x['step']) in pins and pins[x['source'],x['scene'],x['step']]==x['id']
               for x in (best[k] for k in ('hiy','ban','bok')))
    mixed=Counter(len({a for _,_,_,a in v})for v in dupes.values())
    assert set(mixed)=={1}
    shared={k:sorted(set(v))for k,v in dupes.items() if len(set(v))>1}
    gates=read(V/'audit-final.json')
    by_actor=defaultdict(Counter)
    for row in vis:by_actor[row['person']][row['method']]+=1
    # Directed counterexamples from the formal settings02 test, stripped of user data and text.
    evidence={}
    for label in ['event01','event02']:
        result=I/'regression'/label/'event/result.json'
        d=read(result)
        before=d['static_reference']
        target=d['event_frames'][0]
        cards={r['tag']:r for r in d['cards']}
        assert cards['before81']['position']==['OT','s04_13b.sob','line-81']
        assert cards['target89']['position']==['OT','s04_13b.sob','line-89']
        evidence[label]=dict(delta_ms=target['ms']-before['ms'],frames=target['frame']-before['frame'],
             at89=cards['target89']['audio_keys'],body_sha256=cards['target89']['body'],receipt=sha(result.read_bytes()))
    assert evidence['event01']['body_sha256']==evidence['event02']['body_sha256']
    q=next(s for s in read(A/'presentation-audio-chapter01.json')['scenes'] if s['scene']=='s04_13b.sob')
    a=next(a for b in q['before'] if b['anchor']=='line-89' for a in b['actions']if a['id']=='native-bgm-4244')['args']
    assert a['intro']==evidence['event01']['at89']['bgm'] and a['loop']==evidence['event02']['at89']['bgm']
    evidence['actual']=dict(track=a['track'],intro=a['intro_asset_key'],loop=a['loop_asset_key'],
      voice=voice['OT','s04_13b.sob']['line-89']['name'],
      duration=measure(voice['OT','s04_13b.sob']['line-89']['key'])['duration'])
    flags={'actors_with_nonzero':len(best),'no_assigned_voice':'y0301','candidate_counts_by_actor':by_actor,
           'qualification':'metadata_only_not_an_engine_receipt',
           'active_digests':len(dupes),'multiple_pages_or_sources':len(shared),'mixed_identity_digests':0,
           'ambiguous_files_same_page':[dict(node='OTA:12_1c',step='line-3',operand='ERI1015',action='omit_this_page')],
           'same_voice_multiple_sources':sum(len({r[0]for r in v})>1 for v in shared.values()),
           'same_source_multiple_scenes':sum(any(len({x[1]for x in v if x[0]==src})>1 for src in {i[0]for i in v})for v in shared.values()),
           'muted_digests':gates['without_energy'],'risk_page_transition':evidence,
           'safety_notes':['one admitted display request directly preceding line only','requires legal current chapter access',
             'legacy slot neighbours are hints only','dynamic filtering, route and final visibility require player verification']}
    registry=[F/'voice/seals/r01.json',F/'voice/project/motion/voice/curves.bin',V/'measurements.jsonl',V/'admitted.jsonl',
              V/'audit-final.json',A/'age-rating-r01.json',A/'流程图/chapter-directory-r01.json',A/'chapter-entry/chapter-entry-r01.bin',
              A/'prelude-image-admission/index.json',A/'presentation-ot-source-visual-program-v1.json',E/'manifest.json',
              A/'ota-compiled-r01/manifest.json',A/'manuscript-r01/index.json',A/'presentation-audio-chapter01.json',
              I/'identity/inventory.jsonl',*(J.glob('source-*.json'))]
    for r in best.values():
        if r['method']=='otr_aya_native':registry.append(A/'presentation-otr-aya-native-visual-r01'/(r['scene']+'.json'))
    files={'best.json':write('best.json',best),'sources.json':write('sources.json',by_source),
           'risk.json':write('risk.json',flags),'shared.json':write('shared.json',shared),
           'hits.jsonl':write('hits.jsonl',''.join(encode(r)for r in vis))}
    slug=write('evidence.json',dict(schema='voice.visible.v1',inputs=mm(registry+[Path(__file__)]),outputs=files))
    print('Evidence SHA256',slug)
