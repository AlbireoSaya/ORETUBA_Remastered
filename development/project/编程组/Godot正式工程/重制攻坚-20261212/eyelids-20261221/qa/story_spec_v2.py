"""Story-card test on authorized all-ages CG textures only. Not story progression."""
import json,sys,hashlib,math
from pathlib import Path
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from spec import P,read,T,OUT,pk,PACK
def build(label,candidate=None,extra=""):
 folder=(T/'release'/candidate if candidate else OUT/'polish03')
 raw=(folder/PACK).read_bytes()
 pin=hashlib.sha256(raw).hexdigest()
 b=pk.parse(raw);e='motion/events/'
 links=json.loads(b[e+'links.json']);profiles=json.loads(b[e+'index.json'])['items']|json.loads(b[e+'lids.json'])
 root=T.parents[1]/'成品/我们没有翅膀 重制版/formal_data'
 scope={r['id']:r for r in map(json.loads,(P.parent/'cg-breath-20261220/census/events.jsonl').read_bytes().splitlines()) if r['grade']=='general' and r['gate']=='all_ages' and not r['positive_h_label']}
 notes=read(Q.parent/'integration/story-qa.json')
 if candidate:
  for uid in ('9285','9290','9297','9302'):
   entry=links['story'][uid]
   key=next(k for k,r in links['gallery'].items()if r['id']==entry['id'])
   if not any(x['use_id']==int(uid)for x in notes):notes.append(dict(label='ASU07',picture=key,use_id=int(uid),reason=['new']))
 if extra:
  requested={int(x)for x in extra.split(',')}
  loaded={x['use_id']for x in notes}
  rows=read(Q.parent/'integration/map.json')
  for row in rows:
   if row['slot']not in requested:continue
   key=row['row']['id']
   assert key in scope and key in links['gallery']
   for call in scope[key]['calls']:
    use=call['request']['use_id']
    if use in loaded or str(use)not in links['story']:continue
    rec=links['story'][str(use)]
    if rec['mode']!='motion' or profiles[rec['id']].get('iris_slot')!=row['slot']:continue
    assert not call['rated_script'] and rec['request']==call['request']
    notes.append(dict(label=row['row']['label'],picture=key,use_id=use,reason=['slot update']))
    loaded.add(use)
 work={};seen={};omitted={};statics=[]
 def eye_box(r,eye):
  x,y,w,h=r['rect'];tw,th=r['size'];vx,vy=eye.get('metric',[1,1]);u,v=eye['origin'];c=math.cos(eye['angle']);s=math.sin(eye['angle']);f=eye['factor']
  knots=eye.get('knots') or [eye['lo']+i*(eye['hi']-eye['lo'])/(len(eye['line'])-1)for i in range(len(eye['line']))]
  coord=[((u+(a*c-b*s)*f/vx-x)*tw/w,(v+(a*s+b*c)*f/vy-y)*th/h)for a,z in zip(knots,eye['line'])for b in z]
  xs,ys=zip(*coord);j=max(0,int(min(xs)-6));k=max(0,int(min(ys)-6));return [j,k,math.ceil(max(xs)+6)-j,math.ceil(max(ys)+6)-k]
 for note in notes:
  key=note['picture'];uid=str(note['use_id'])
  if uid not in links['story']:
   assert candidate and 'retire' in note['reason'];statics.append(uid);continue
  entry=links['story'][uid]
  if entry['mode']!='motion':continue
  called=[v for v in scope[key]['calls']if v['request']==entry['request']]
  assert len(called)==1 and not called[0]['rated_script']
  digest=entry['sha'];texture=root/'image-library/objects'/digest[:2]/(digest+'.png')
  if uid=='82595':
   assert digest=='083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261' and entry['size']==[1934,1450] and digest.encode() in b['formal/ota_original_stage.gd']
   texture=root/'media/08'/(digest+'.png')
  elif called[0]['part']!=digest or called[0]['raster']!=entry['size'] or not texture.exists():
   omitted[uid]=[entry['id'],digest,called[0]['part']];continue
  assert hashlib.sha256(texture.read_bytes()).hexdigest()==digest
  identity=(entry['id'],digest,str(entry['rect']),str(entry.get('eye_bias')))
  if identity in seen:
   work[seen[identity]]['aliases'].append(uid);continue
  seen[identity]=uid
  profile=profiles[entry['id']]
  boxes=[eye_box(entry,eye) for p in profile['people']for eye in p.get('eyes',[])]
  assert boxes
  work[uid]=dict(aliases=[],picture=key,tag=note['label']+'_'+uid,entry=entry,boxes=boxes)
 assert all(v['picture']in links['gallery']for v in work.values())
 print('unique',len(work),'omitted',omitted,'retired',statics)
 common=read(Q/'breath.json')
 ids={v['picture']for v in work.values()}
 src={k:[links['gallery_scope'][k]['label'],g['image']['sha256']]for k,g in links['gallery'].items() if k in ids}
 result=dict(pck=pin,cg_count=len(links['gallery']),cards=src,eyes={u:v['boxes']for u,v in work.items()},tags={u:v['tag']for u,v in work.items()},story=work,targets=common['targets'],full=[],omitted=omitted,retired=statics)
 with (Q/(label+'.json')).open('x',encoding='utf8')as out:json.dump(result,out,ensure_ascii=False,indent=1)
if __name__=='__main__':build(*sys.argv[1:])
