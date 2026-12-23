"""Use only the two isolated QA saves' stage fields. No user saves or script text."""
from assemble import A,F,ROOT,I,D,digest,parse_all
M=ROOT/'成品/我们没有翅膀 重制版/formal_data'
import json,sys,re
from compression import zstd
import struct
def decode(nn):
 q=I/f'regression/handoff07/handoff/roaming/Wingless/Candidate-20261212-RC02/formal-saves-cleared/slot-{nn}.a.save'
 b=q.read_bytes();off=12+struct.unpack_from('<I',b,4)[0];p=zstd.decompress(b[off:])
 import io
 f=io.BytesIO(p)
 def rt(fmt='I'):return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))[0]
 def read():
  t=rt();c=t&0xffff;wide=t>65535
  if c==0:return None
  if c==1:return bool(rt())
  if c==2:return rt('q' if wide else 'i')
  if c==3:return rt('d' if wide else 'f')
  if c in (4,21,29):
   s=rt();v=f.read(s);f.read((-s)%4)
   return v.decode() if c!=29 else ('bytes',s)
  if c==27:return {read():read() for _ in range(rt()&0x7fffffff)}
  if c==28 and wide:assert rt()==27
  if c==28:return [read() for _ in range(rt()&0x7fffffff)]
  if c==5:return [rt('f') for _ in range(2)]
  if c==6:return [rt('i') for _ in range(2)]
  if c==20:return [rt('f') for _ in range(4)]
  raise ValueError((t,f.tell()))
 obj=read();assert f.tell()==len(p)
 return obj

def fragment(number):
 x=decode(number)['bookmark']
 s=x['presentation']['stage'];a=s['ot_approx_stage'];m=a['model']
 # Keep only the tested stage facts. Drop history, script, audio, location and settings.
 head=s['layers'];tail=s['chapter01']['pending']['layers']
 assert all(d['0.0']==head['0.0'] for d in [tail,*a['extra_layers']])
 assert not s['chapter01']['transition'] and not s['chapter01']['prior'] and not a['transition']['active']
 ref=s['ot_stage_scope'].copy()
 assert a['scope']==ref and ref['scene']==x['runtime']['reference']['scene']=='s02_13b.sob'
 ref['visit_id']='qa'
 um={k:m[k] for k in ['visible_index','schema','logical_to_physical','publication_pending','physical']}
 names=[p['slots'][0]['asset_key'] for p in m['physical']]
 up={'schema':a['schema'],'scope':ref,'model':um,'transition':{'active':{}},'extra_layers':a['extra_layers'],'assets':{k:a['assets'][k] for k in names}}
 return dict(layers={k:head[k] for k in ['0.0','0']},ot_stage_scope=ref,ot_approx_stage=up,
             chapter01=dict(prior={},transition={},pending={'layers':{k:tail[k] for k in ['0.0','0']}}))

def cases():
 base=M/'presentation-otr-aya06-r01.json'
 assert digest(base.read_bytes())=='ce2916752a1db21e2ef6c9a2583a15a8c41f27503f51026519fe33a003688dd9'
 scene='s03c_06a.tob'
 program=json.loads(base.read_bytes())['scenes'][scene]
 lookup=json.loads((F/'identity/project/motion/identity/source-OTR.json').read_bytes())
 for line,pc in [('line-76',10972),('line-54',8090)]:
  [render]=[r['render'] for r in program['groups'][line] if r['origin_site']['start']==pc]
  sides=[]
  for x in ['from','to']:
   layer=program['frames'][render[x]]['layers']['0']
   query=layer['asset']['image_selection_request']
   [size]=[lookup['views'][i[3]][2] for i in lookup['scenes'][scene] if i[1]==query['use_id']]
   sides.append(dict(request=query,size=size,rect=layer['rect']))
  yield dict(pc=pc,render=render,sides=sides)

def build():
 t=(A/'tests/turns04d.gd').read_bytes()
 assert digest(t)=='c74686ecc372b12ed8a80cfe303d2905f6f17c056afcad8cae159284ae07d0f2'
 data=t.decode().replace('\t\tgate.remove_meta(&"_wingless_motion_owner")','''\t\tresult["old_alias"]=_aliases()
\t\tresult["slots"]=await _numeric(gate)
\t\tresult["native"]=_native(gate)
\t\tgate.remove_meta(&"_wingless_motion_owner")''')
 assert data.count('await _numeric(gate)')==1
 for name,rows in [('ALIASES',[fragment('09'),fragment('12')]),('OTR_PAGES',list(cases()))]:
  data+='\nconst '+name+' := '+json.dumps(rows,ensure_ascii=False,separators=(',',':'))+'\n'
 body=(data+'\n'+(A/'parts/stage06.gdpart').read_text(encoding='utf8')).encode()
 parse_all({'turns06.gd':body})
 path=A/'tests/turns06.gd'
 if not path.exists():
  with path.open('xb') as stream:stream.write(body)
 assert path.read_bytes()==body
 print(len(body),digest(body))
if __name__=='__main__':build()
