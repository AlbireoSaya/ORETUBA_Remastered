"""Bind the actual candidate gallery keys to allowlisted cards, also distinguishing duplicate labels."""
from pathlib import Path
import json,sys,hashlib,math,collections
Q=Path(__file__).resolve().parent
P=Q.parents[1]/'polish-20261221'
sys.path.insert(0,str(P/'qa'))
from instrument import pk,OUT,PACK
T=OUT.parents[1]/'Wingless-Eyelids-20261221'
def read(p):return json.loads(p.read_bytes())
def spec(label,candidate=None):
 path=(T/'release'/candidate if candidate else OUT/'polish03')/PACK
 raw=path.read_bytes()
 pin=hashlib.sha256(raw).hexdigest()
 b=pk.parse(raw)
 e='motion/events/'
 ga=json.loads(b[e+'links.json'])['gallery']
 scope=json.loads(b[e+'links.json'])['gallery_scope']
 stock=json.loads(b[e+'index.json'])['items']
 recipes=json.loads(b[e+'lids.json'])
 old=read(OUT.parent/'qa/binding03.json')['admitted_records']
 names={k:scope[k]['label']for k in ga}
 titles={q['row']['id']:q['title'] for q in read(Q.parent/'integration/allages-map.json') if q['target']}
 tags={}
 boxes={}
 reused={}
 cards={}
 def eye_box(r,eye):
  x,y,w,h=r['rect'];tw,th=r['image']['size'];vx,vy=eye.get('metric',[1,1]);u,v=eye['origin'];c=math.cos(eye['angle']);s=math.sin(eye['angle']);f=eye['factor']
  coord=[((u+(a*c-b*s)*f/vx-x)*tw/w,(v+(a*s+b*c)*f/vy-y)*th/h)for a,z in zip(eye.get('knots') or [eye['lo']+i*(eye['hi']-eye['lo'])/(len(eye['line'])-1) for i in range(len(eye['line']))],eye['line']) for b in z]
  xs,ys=zip(*coord);j=max(0,int(min(xs)-4));k=max(0,int(min(ys)-4));return [j,k,math.ceil(max(xs)+4)-j,math.ceil(max(ys)+4)-k]
 counts=collections.Counter(names.values())
 priority=[546,579,662,663,933,1018,178,718,925,927,1142,187,188,1015,984,195,196,197,201,469,470,476,477,491,492,547,550,552,575,464,537,576,180,181,182,209,210,211,613,1073,783,719,12,42,480,481,658,974,1134,1088,1089,615,618,653,654,656,670,672,861,862,1071,184,201,232,484,485,495,497,720,735,737,798,981,999,1068,1085,782,784,910,911,1076,978]
 slots={q['row']['id']:q['slot']for q in read(Q.parent/'integration/map.json')}
 if label.startswith('breathsample'):
  hist=read(T/'qa/breath/audit.json')['records']
  demos={k for k,v in hist.items() if v['visible']==0 or v['shader'].endswith('/paper.gdshader') and v['mode']=='breath'}
  demos.update(k for k in ga if k in titles or k not in hist or ga[k]['mode']!=hist[k]['mode'] or names[k] in ('AI_07','AI_06','AI_06A','KOB71A','ASU13','MIS75','NAR26','NAR26A','XX_67','ASU64B','KOB13A'))
 selected=sorted(ga,key=lambda k:(k not in titles,0 if names[k]=='KOB02' else 1,priority.index(slots[k]) if slots.get(k) in priority else 999,names[k],k))
 for k in selected:
  r=ga[k]; name=names[k]
  tag=name if counts[name]==1 or k in titles else name+'_'+k.split(':')[-1][:8]
  assert tag not in tags.values()
  tags[k]=tag
  if r['mode']=='motion' and not candidate and k in old:
   assert old[k]['label']==name
   reused[k]=old[k]
   if not label.startswith('breath'):continue
  if r['mode']!='motion' and not label.startswith('breath'):continue
  hot=k in titles or slots.get(k) in priority or name in ('AI_06','AI_06A','AI_06B','MIY05','KOB71A','ASU13','ASU13A','ASU13B','NAR26A','HIY63','HIY63B')
  if label.startswith('focus') and not hot or label.startswith('rest') and hot:continue
  if label.startswith("breathsample") and k not in demos:continue
  cards[k]=[name,r['image']['sha256']]
  profile=recipes.get(r['id'],stock.get(r['id']))
  boxes[k]=read(Q.parent/'skin/boxes.json').get(k) if not candidate else None
  if candidate and r['mode']=='motion':
   prev=read(Q/'breath.json')['eyes'].get(k)
   if prev and len(prev)==sum(len(p.get('eyes',[]))for p in profile['people']):boxes[k]=prev
  if boxes[k] is None:boxes[k]=[eye_box(r,eye) for p in profile['people']for eye in p.get('eyes',[])] if r['mode']=='motion' else []
 assert len(tags)==len(ga)
 print(len(tags),len(cards),len(reused),sum(map(len,boxes.values())))
 dest=Q/(label+'.json')
 result=dict(pck=pin,cg_count=len(ga),cards=cards,eyes=boxes,tags=tags,full=[],reused=reused,targets=titles)
 with dest.open('x',encoding='utf8') as stream:json.dump(result,stream,ensure_ascii=False,indent=1)
 print(pin,hashlib.sha256(dest.read_bytes()).hexdigest())
if __name__=='__main__':spec(*sys.argv[1:])






