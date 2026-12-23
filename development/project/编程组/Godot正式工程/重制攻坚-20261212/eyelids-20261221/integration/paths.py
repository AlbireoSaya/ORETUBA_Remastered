"""Read every active ordinary story texture, compare original pose and eye panel registration."""
import sys,csv,io,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
from collections import Counter
load=lambda p:json.loads(p.read_bytes())
version=sys.argv[1]
root=W/version/'project/motion/events'
L=load(root/'links.json');C=load(root/'index.json')['items']|load(root/'lids.json')
Old=load(T/'index.json')['items']|load(P/'cg/r03/project/motion/events/lids.json')
links=L['story']
by={}
for r in data:
 for call in r['calls']:
  use=str(call['request']['use_id'])
  if use not in links:continue
  assert use not in by and not call['rated_script'] and call['status']=='admitted_rendition'
  by[use]=(r,call)
assert by.keys()==links.keys()
textures={};groups=Counter();slots=set()
buf=io.StringIO(newline='')
out=csv.writer(buf,delimiter='\t',lineterminator='\n')
out.writerow(['剧情编号','来源','场次','位点','目录序号','实机标题','内部标签','鉴赏模式','剧情模式','同卡','同裁幅','同纹理','剧情卡','基准画幅','文件尺寸','文件SHA256','原件'])
body=lambda c:[{k:v for k,v in p.items()if k!='eyes'}for p in c['people']]
for use in sorted(links,key=int):
 r,c=by[use];s=links[use];slot=r['slot'];slots.add(slot)
 g=L['gallery'][r['row']['id']]
 req=s['request'];assert req==c['request']
 d=s['sha'];image=F/('media' if use=='82595'else 'image-library/objects')/d[:2]/(d+'.png')
 if use!='82595':assert c['part']==d and c['raster']==s['size']
 if d not in textures:
  assert hashlib.sha256(image.read_bytes()).hexdigest()==d
  with Image.open(image)as im:textures[d]=list(im.size)
 assert textures[d]==s['size']
 actor=C[s['id']]
 if slot==195:
  assert body(actor)==body(Old['cg:cg_asu07a'])
 else:
  assert body(actor)==body(Old[s['id']])
 same=[g['id']==s['id'],g['rect']==s['rect'],g['image']['sha256']==d]
 if same[0] and not same[1]:assert use=='82595' and g['mode']=='breath' and s['rect']==[0,0,800,600] and g['rect']==[-4,-.5,800,600]
 if s['mode']=='motion':
  assert actor['iris_slot']==slot
  if 'iris_patch'in actor:
   panel=actor['iris_patch']
   assert panel['rect']==s['rect'] or (use=='82595' and panel['rect']==g['rect']), (use,slot,panel['rect'],s['rect'])
  else:assert actor.get('paired')
 groups[(s['mode'],*same)]+=1
 out.writerow([use,req['source'],req['scene'],req['site'],slot,r['title'],r['row']['label'],g['mode'],s['mode'],*map(int,same),s['id'],','.join(map(str,s['rect'])),'x'.join(map(str,s['size'])),d,str(image.relative_to(F))])
path=W/version/'普通剧情入口.tsv'
blob=buf.getvalue().encode('utf-8-sig')
print('uses',len(by),'slots',len(slots),'textures',len(textures),'mode,card,rect,texture',groups,hashlib.sha256(blob).hexdigest())
if '--emit'in sys.argv:
 if not path.exists():
  with path.open('xb')as out:out.write(blob)
 assert path.read_bytes()==blob

