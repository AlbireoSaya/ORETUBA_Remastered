"""S8 offline audit. Explicit product pins, no texture decode, no player data."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import root,P,pack,rt,tp,digest,pck
import json,math,sys
from collections import Counter
def load(path,pin=None):
    b=path.read_bytes()
    if pin:assert digest(b)==pin
    return json.loads(b)
def report(path,obj):
    b=(json.dumps(obj,ensure_ascii=False,indent=1,sort_keys=True)+'\n').encode()
    if '--save' in sys.argv:
        with path.open('xb')as f:f.write(b)
    assert path.read_bytes()==b
    return digest(b)
formal=root/'成品/我们没有翅膀 重制版/formal_data'
rootT=root/'临时/Wingless-Stage210-20261220/firstframe'
scenes=load(formal/'presentation-otr-aya06-r01.json','ce2916752a1db21e2ef6c9a2583a15a8c41f27503f51026519fe33a003688dd9')['scenes']
c=load(formal/'presentation-otr-aya06c-opening-r05.json','251b19238693e569d00d2268c4aa29d574018e5e1a452b6202a853454d45c42e')
scenes[c['scene']]=c['program']
lib=formal/'image-library'
R=load(lib/'pc-native-portraits-r16.json','07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659')
S=json.loads(pack['motion/identity/source-OTR.json'])
catalog=json.loads(pack['motion/identity/profile-asu.json'])
def requestkey(a):
    return tuple(a[k]for k in ('source','scene','site','role','use_id','asset_key'))
accepted={requestkey(r['request']):r for r in R['rows']if r['request'].get('source')=='OTR'}
def admit(asset):
    if asset.get('operation')!='file' or asset.get('asset_key')!=asset.get('image_selection_request',{}).get('asset_key'):return None
    r=accepted.get(requestkey(asset['image_selection_request']))
    if not r or r['native_origin']!=asset['geometry']['native_origin'] or r['native_size']!=asset['geometry']['native_size'] or r['original_sha256']!=Path(asset['files']['main']).stem:return None
    return r
def word(name,frame,entry):
    return entry.get('actor_color_word',6 if name=='s03c_06b.tob' and frame['bg'].get('asset_key')=='OTR:pic.lpk:bg52b.elg' and 'aya06_tone'not in frame['bg']else 0)
summary={};allrows=[];transition=[];admissions=[]
for scene,program in scenes.items():
    count=Counter();by_slot={}
    sites={(site,uid,role):S['views'][idx]for site,uid,role,idx in S['scenes'][scene]}
    for i,frame in enumerate(program['frames']):
        for key,e in frame['layers'].items():
            a=e['asset'];req=a['image_selection_request'];assert req['scene']==scene and req['source']=='OTR'
            row=sites.get((req['site'],req['use_id'],req['role']))
            tone='aya06_tone'in a; w=word(scene,frame,e)
            ap=admit(a)
            kind='pixel_effect' if tone or w else 'r16' if ap else 'ordinary'
            if row:assert row[1]==a['asset_key']
            data={'scene':scene,'frame':i,'slot':key,'request':req,'view':row,'word':w,'tone':tone,'pick':kind,'rect':e['rect']}
            allrows.append(data);by_slot[i,key]=data
            if kind=='r16':
                assert row and row[6]=='pc_r16' and row[12:]==[ap['recipe'],ap['original_sha256']]
                assert [ap['native_origin'],ap['native_size']]==[row[5],row[4]]
                recipe=R['views'][ap['recipe']]
                for part in recipe['parts']:
                    src=lib/part['path'];assert src.stat().st_size==part['bytes']and digest(src.read_bytes())==part['sha256']
                admissions.append(req['use_id'])
            count['frame_layers']+=1;count[kind]+=1
    for line,group in program['groups'].items():
        for source in group:
            if 'render' not in source:continue
            r=source['render']
            if 'from'not in r or 'to'not in r:continue
            left,right=[program['frames'][r[x]]['layers'] for x in ('from','to')]
            if not (left or right):continue
            effect=r['effect']['type'];count['ordinary_dissolve' if effect==-1 else 'other_native']+=1
            slots={}
            for key in sorted(set(left)|set(right)):
                a=by_slot.get((r['from'],key));b=by_slot.get((r['to'],key))
                if effect!=-1:reason='native_effect'
                elif any(x and (x['tone']or not x['view'] or x['view'][11])for x in (a,b)):reason='native_tone_or_view'
                elif not a:reason='entry'
                elif not b:reason='exit'
                elif a['word']!=b['word']:reason='native_color'
                elif a['rect']!=b['rect']:reason='check_geometry_after_cut'
                else:reason='common_track_candidate'
                count['slot_'+reason]+=1
                slots[key]=[reason,a and a['request']['use_id'],b and b['request']['use_id']]
            transition.append({'scene':scene,'line':line,'site':source['origin_site']['start'],'effect':effect,'from':r['from'],'to':r['to'],'ms':r['ms'],'slots':slots})
    summary[scene]=dict(count)
focus=[x for x in transition if x['scene']=='s03c_06a.tob'and x['site']in (9671,10106)]
assert sorted((x['site'],x['ms'],x['from'],x['to'],x['slots']['0'][0],x['slots']['0'][2])for x in focus)==[(9671,300,16,17,'common_track_candidate',699850),(10106,300,17,18,'common_track_candidate',699760)]
assert 699760 in admissions and 699850 not in admissions
target=next(x for x in allrows if x['request']['use_id']==699760)
view=target['view'];assert view[0]=='portrait:asu_b10l' and view[2]==[473,541]
registration=[math.ceil(k/s)for k,s in zip(view[2],view[3])]
assert registration==[1608,1839] and all(a>b for a,b in zip(registration,view[8][2:]))
for k in ('asu02m','asu_b10l'):
    row=catalog['portrait:'+k]
    assert row['eligible']and row['actor_id']=='asu'and row['pose_id']=='asu02'
assert catalog['portrait:asu02m']['camera']!=catalog['portrait:asu_b10l']['camera']
import copy
a=scenes['s03c_06a.tob']['frames'][18]['layers']['0']['asset']
for field in ['source','scene','role','site','use_id','asset_key','native_size','native_origin','hash','asset']:
    bad=copy.deepcopy(a)
    if field=='hash':bad['files']['main']='wrong.png'
    elif field=='asset':bad['asset_key']='other'
    elif field.startswith('native_'):bad['geometry'][field][0]+=1
    else:bad['image_selection_request'][field]='wrong'
    assert not admit(bad)
overlay={k:digest((P/'project'/k).read_bytes())for k in [rt,tp]}
for k in ['formal/otr_06a_haze_rows.gd','formal/otr_06a_haze_preview.gdshader']:
    assert (P.parent/'interlude/project'/k).is_file()
helper=(P/'project'/tp).read_text('utf8');runtime=(P/'project'/rt).read_text('utf8')
assert not any(term in helper for term in ('await ','connect(','call_deferred','load_threaded','699760','699850','asu02','portrait:'))
assert 'if effect == -1' in runtime and 'Hooks.Motion.story_context(stage)'in helper
assert runtime.index('_begin_poses(host,before')<runtime.index('_live_pages.begin(')<runtime.index('_overlay.show()')
assert runtime.index('_live_pages.release(')<runtime.index('viewport.queue_free()')
assert runtime.index('_drop_overlay(true)')<runtime.index('return _install(next,host)')
assert 'if not slot or not slot.is_ready_to_draw()'in helper
assert 'if not valid or not mirror or not _attach' in helper
assert 'Hooks.Pages.cancel(pair.echo)' in helper and 'Hooks.drop(node,commit)' in helper
details=report(rootT/'scope-r01.json',{'frames':allrows,'transitions':transition})
info={'overlay':overlay,'summary':summary,'focus':focus,'admissions':sorted(admissions),'scope_sha256':details,'negative_requests':10,'pck':digest(pck.read_bytes()),'expected_dynamic_size':registration,'r16':R['views']['asu02i'],'limits':'Offline eligibility only. Runtime actor registration and service policy must still pass. Does not launch the game.'}
print(report(rootT/'audit-r01.json',info));print(summary,admissions)