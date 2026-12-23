"""Assemble the ordinary-CG delta against the immutable polish03 pack."""
import hashlib, json, sys, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import B,F,W,P,T,data
from collections import Counter
from copy import deepcopy
sys.path.insert(0,str(B/'ui-r40/release'))
from pck40 import parse
Pin='99b4395f9d87953b50d47e4ba94818846b1002738d086edcd49bd54ffe4d249d'
E='motion/events/'
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(p.read_bytes())
payload=lambda x:(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
raw=(T.parents[1]/'Wingless-Polish-20261221/release/polish03/Wingless.pck').read_bytes()
assert sha(raw)==Pin
base=parse(raw)
assert sha((F/'gallery-catalog/index.json').read_bytes())=='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
assert sha((F/'age-rating-r01.json').read_bytes())=='550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf'
allowed=set(load(F/'age-rating-r01.json')['all_ages_gallery_entries'])
blocked=set(load(F/'age-rating-r01.json')['gallery_entries'])
by={r['slot']:r for r in data}
assert len(by)==433
for r in data:
 i=r['row']['id']
 assert i in allowed and i not in blocked
origin=lambda name:json.loads(base[E+name+'.json'])
I=origin('index');L=origin('links');D=origin('lids')
stock=I['items'];gallery=L['gallery'];scope=L['gallery_scope'];story=L['story']
slots={}; retired=set()
for r in data:
 i=r['row']['id'];slot=r['slot']
 assert (gallery.get(i)or{}).get('id')==r['card']
 if r['card']:slots[r['card']]=slot
 for c in r['calls']:
  old=c['active']
  if old:
   assert old==story[str(c['request']['use_id'])] and old['request']==c['request']
   key=old['id']
   assert slots.setdefault(key,slot)==slot
for slot in [194,206,207]:
 r=by[slot];assert r['title']in ['明日香-16','明日香-21']
 i=r['row']['id'];retired.add(gallery.pop(i)['id']);scope.pop(i)
 for c in r['calls']:
  retired.add(story.pop(str(c['request']['use_id']))['id'])
for key in retired:
 (D if key.startswith('ordinary:')else stock).pop(key)
assert len(retired)==4
args=[s for s in sys.argv[1:] if s!='--emit']
assert len(args) in (1,3) and all(re.fullmatch(r'r[0-9]{2}',s) for s in args)
asuka=load(W/('asuka-r03.json' if len(args)==3 and int(args[1][1:])>=2 else 'asuka.json'))
row=by[195]['row'];i=row['id'];im=row['image'];new='ordinary:'+im['sha256']
assert i not in gallery and sha((F/im['file']).read_bytes())==im['sha256']
D[new]=asuka[new];slots[new]=195
gallery[i]=dict(id=new,image=im,kind='cg',mode='motion',rect=[0,0,800,600])
scope[i]={k:row[k]for k in ['gates','label','routes','sources','visits']}
for c in by[195]['calls']:
 req=c['request'];k=str(req['use_id'])
 assert k not in story and not c['rated_script'] and c['status']=='admitted_rendition'
 assert c['part']==im['sha256'] and c['raster']==im['size'] and req['asset_key']=='OT:PIC.LPK/asu07.elg' and req['scene']=='s01_07d.sob'
 story[k]=dict(id=new,mode='motion',rect=[0,0,800,600],request=req,sha=c['part'],size=c['raster'])
for slot in [196,197,464,537]:
 r=by[slot];g=gallery[r['row']['id']]
 assert g['mode']=='breath' and any(c['active'] and c['active']['mode']=='motion' for c in r['calls'])
 g['mode']='motion'
key=by[201]['card'];old=stock[key];stock[key]=asuka[key]
assert stock[key]['people'][1]==old['people'][1] and len(stock[key]['people'][0]['eyes'])==1
assert len(gallery)==278 and len(story)==511 and gallery.keys()==scope.keys()
assert set(story)-set(origin('links')['story'])=={'9285','9290','9297','9302'}
assert set(origin('links')['story'])-set(story)=={'9190','15233','15261'}
cards=stock|D
active={x['id']for x in [*gallery.values(),*story.values()]if x['mode']=='motion'}
for key in active:
 d=cards[key];slot=slots[key]
 d['iris_slot']=slot
 if slot in [546,547,550,552,575,579]:d['iris_fringe']=int(by[slot]['title'].split('-')[1])
 assert any(p.get('eyes') for p in d['people'])
assert not retired.intersection(active)
surface=base[E+'surface.gd'].decode()
insert=(W/'bind.gdpart').read_text(encoding='utf8').strip()
surface=surface.replace('func bind_art(',insert+'\n\nfunc bind_art(').replace('\t_lash_reference(card)\n','\t_lash_reference(card)\n\tif not _bind_iris(card):\n\t\treturn\n')
contract=base[E+'contract.gd'].decode()
contract=contract.split('const USES := ')[0]+'const USES := {'+','.join(str(n)+':true'for n in sorted(map(int,story)))+'}\n'
changes={};atlas=bytearray();applied=set();source_inputs={};offsets={}
def attach(folder,binname,shaders):
 global surface,contract
 src=folder/'project'/E
 for name in shaders:
  path=name+'.gdshader';raw=(src/path).read_bytes()
  assert b'iris_slot' in raw and b'iris_fringe' in raw
  assert sha(base[E+path])in (contract+surface)
  assert raw.split(b'void vertex()')[1].split(b'}',1)[0]==base[E+path].split(b'void vertex()')[1].split(b'}',1)[0]
  changes[path]=raw
  surface=surface.replace(sha(base[E+path]),sha(raw))
  contract=contract.replace(sha(base[E+path]),sha(raw))
 patches_file=folder/'patch.json' if (folder/'patch.json').exists()else folder/'cards.json'
 patches=load(patches_file);source_inputs[str(folder.relative_to(W.parent))]=sha(patches_file.read_bytes())
 if patches_file.name=='cards.json':
  binname='iris3.bin'
  for key,v in patches.items():
   assert key in retired or {k:b for k,b in v.items()if k!='iris_patch'}=={k:b for k,b in cards[key].items() if k not in ('iris_fringe','iris_slot')},key
  patches={k:v['iris_patch']for k,v in patches.items()}
 buf=(src/binname).read_bytes()
 for key,part in sorted(patches.items()):
  if key in retired:continue
  assert key in active and key not in applied,key
  applied.add(key)
  part=deepcopy(part);start=part['offset'];n=part['bytes'];chunk=buf[start:start+n]
  assert sha(chunk)==part['digest'] and n==len(chunk)==4*part['region'][2]*part['region'][3]
  assert len(part['rect'])==4 and len(part['size'])==2 and min(part['size'])>0
  if part['digest'] not in offsets:
   offsets[part['digest']]=len(atlas);atlas.extend(chunk)
  part['offset']=offsets[part['digest']];cards[key]['iris_patch']=part
def finalize(version,skin=None,fringe=None):
 global contract
 if skin:attach(W.parent/'skin'/skin,'iris.bin',['basic','paper','custom'])
 if fringe:attach(W.parent/'fringe'/fringe,'fringe.bin',['soft_lids','paired'])
 if skin and fringe:assert all('paired'in cards[key]for key in active-applied),active-applied
 if atlas:changes['iris.bin']=bytes(atlas)
 for name,record in [('index',I),('lids',D),('links',L)]:
  changes[name+'.json']=payload(record)
  assert len(payload(record))<=1048576
 changes['surface.gd']=surface.encode()
 for path in ['index.json','lids.json','links.json','surface.gd']:
  assert sha(base[E+path])in contract
  contract=contract.replace(sha(base[E+path]),sha(changes[path]))
 changes['contract.gd']=contract.encode()
 files={E+k:sha(v)for k,v in changes.items()}
 assert all(v!=base.get(E+k) for k,v in changes.items())
 manifest=dict(base=Pin,version=version,files=files,sources=source_inputs,gallery=Counter(g['mode']for g in gallery.values()),story=Counter(a['mode'] for a in story.values()),motion_cards=len(active),patched=len(applied),remaining=sorted(active-applied))
 def put(path,blob):
  if not path.exists()and '--emit'in sys.argv:
   path.parent.mkdir(exist_ok=True,parents=True)
   with path.open('xb')as out:out.write(blob)
  assert path.read_bytes()==blob,path
 for k,v in changes.items():put(W/version/'project'/E/k,v)
 put(W/version/'manifest.json',payload(manifest))
 print('overlay',version,sha(payload(manifest)),len(files),'files',manifest['gallery'],manifest['story'],len(active),len(applied))
if __name__=='__main__':
 assert __debug__ and sys.dont_write_bytecode
 finalize(*args)




