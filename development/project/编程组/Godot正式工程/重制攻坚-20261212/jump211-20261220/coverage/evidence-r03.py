"""J3. Metadata-only cross-entry census. Python 3.14+, no image, audio, manuscript or player-profile I/O."""
from pathlib import Path
import sys,json,struct,hashlib,collections,re
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212/stage210-20261220'
T=ROOT/'临时/Wingless-Stage210-20261220'
J=C.parent/'jump211-20261220';U=ROOT/'临时/Wingless-Jump211-20261220';R=U/'coverage';OUT=J/'coverage'
PRE=T/'release'
G=ROOT/'成品/我们没有翅膀 重制版'
read=lambda p:json.loads(p.read_bytes())
rh=lambda b:hashlib.sha256(b).hexdigest()
sha=lambda p:rh(p.read_bytes())

def pack(file):
 b=file.read_bytes()
 assert b[:4]==b'GDPC' and struct.unpack_from('<5IQ',b,4)==(4,4,7,2,2,112)
 i=struct.unpack_from('<Q',b,32)[0]
 n=struct.unpack_from('<I',b,i)[0];pos=i+4;index={};con=112
 for k in range(n):
  s=struct.unpack_from('<I',b,pos)[0];pos+=4
  key=b[pos:pos+s].rstrip(b'\x00').decode();pos+=s
  off,size,md,flags=struct.unpack_from('<QQ16sI',b,pos);pos+=36
  assert 0<s<4096 and s%4==0 and off+112==con and not flags and key not in index and not key.startswith('/') and '..' not in key.split('/')
  end=con+size;payload=b[con:end]
  assert hashlib.md5(payload).digest()==md
  index[key]=payload;con=((end+15)//16)*16
  assert b[end:con]==bytes(con-end)
 assert con==i and pos==len(b) and sorted(index)==list(index)
 return index

fd=G/'formal_data';flow=fd/'流程图';now=pack(PRE/'stage01/Wingless.pck')
def src(s):return now['formal/'+s+'.gd'].decode()
chap=read(flow/'chapter-directory-r01.json')
execdir=fd/'执行稿/r07';man=read(execdir/'manifest.json');mm={s['source']+':'+s['scene']:s for s in man['scenes']};meta=read(fd/'age-rating-r01.json')
def steps(name):return read(execdir/mm[name]['file'])['steps']
def ot(tag):return read(fd/f'presentation-ot-{tag}-v1.json')
def shot(name):return {r['scene']:r for r in ot(name)['scenes']}
def only(r,names):return {k:r.get(k)for k in names}

def frozen(path,obj):
 raw=(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
 if '--freeze' in sys.argv and not path.exists():path.open('xb').write(raw)
 assert path.read_bytes()==raw,path
 return rh(raw)

result={'packs':{},'cases':{}}
base=sha(PRE/'stage01/Wingless.pck')
assert base=='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
for label,version in [('preview02','tail01'),('preview03','tail02')]:
 p=U/'release'/label;d=read(p/'delta.json');b=read(J/f'story/{version}.json')
 assert d['pck']==sha(p/'Wingless.pck') and d['base']==base==b['base']
 assert d['plan_sha256']==sha(U/f'release/{label}.plan.json')
 payload=pack(p/'Wingless.pck')
 assert set(payload)==set(now) and {k for k in now if now[k]!=payload[k]}==set(d['overlay'])
 for k,row in b['files'].items():
  assert row['before']==rh(now[k]) and row['after']==rh(payload[k])==d['overlay'][k]['sha256']
 assert len(b['files'])==5
 result['packs'][label]=dict(pck=d['pck'],delta=sha(p/'delta.json'),plan=d['plan_sha256'],version=version,version_sha=sha(J/f'story/{version}.json'))
before='OT:s01_14j1.sob';after='OT:s01_14k.sob'
for tag in ('origin01','origin02','direct01','direct02','age02','oldbook01','jump01','jump02'):
 p=U/'qa'/tag;r=read(p/'run.json');c=read(p/'complete.json');f=p/r['case']/'result.json';a=read(f)
 label={'jump01':'preview02','jump02':'preview03'}.get(tag,'stage01')
 assert a['ok'] and c['exit']==0 and c['run']==sha(p/'run.json') and c['receipt']['result.json']==sha(f)
 assert r['probe']==sha(p/'probe.gd') and a['pin']==r['pack']==result['packs'].get(label,{}).get('pck',base)
 assert r['delta']==result['packs'].get(label,{}).get('delta')
 visible=('loc','kind','player_age','session_age','fade','whole_live','host','scope_matches','bg_file','masked','solid')
 snapshots={k:{t:v[t]for t in visible if t in v}for k,v in a['records'].items()}
 assert all(v['player_age']==v['session_age']==a['all_ages']for v in snapshots.values())
 order=[]
 for t in a.get('receipts',[]):
  sid=t['step']
  if t['scene']==before and any(':'+k in sid for k in ('13036','13088','21940','21992','22884','22936','24564','24616','27072','27124','stage[36]','stage[37]','stage[38]','stage[39]')) or t['scene']==after and sid in ['ot-approx:s01_14k.sob:'+n for n in ('724','788','840')]:
   order.append([sid,t['reply'].get('status',''),t['reply'].get('reason','')])
 if tag.startswith('origin'):
  assert sum(v[1]=='visual_unavailable'for v in order)==4 and sum(v[2]=='stage_span_existing_scope'for v in order)==3
 if tag.startswith('jump'):
  assert [int(k.rsplit(':',1)[1])for k,x,y in order if x=='ot_stage_approx_complete'][:13]==[13036,13088,21940,21992,22884,22936,24564,24616,27072,27124,724,788,840]
  for k1,k2 in [('opening','initial_bookmark_restored'),('middle','middle_bookmark_restored')]:
   assert snapshots[k1]['bg_file']==snapshots[k2]['bg_file'] and snapshots[k2]['scope_matches'] and snapshots[k2]['whole_live']
 if tag in ('origin02','oldbook01','jump01','jump02'):assert snapshots['before']['fade']>0
 if tag=='origin01':assert snapshots['before']['fade']==0
 if tag=='age02':
  assert a['all_ages'] and snapshots['edge']['kind']=='age_intermission' and snapshots['resumed']['loc']==['OT','s01_14l.sob','line-8']
 else:
  assert not a['all_ages']
  ok=tag not in ('origin02','oldbook01')
  for slot in ['opening','settled']:
   v=snapshots[slot]
   assert v['loc']==['OT','s01_14k.sob','line-11'] and v['scope_matches']==v['whole_live']==ok and v['bg_file']==('9c6fefa2a378'if ok else '')
 result['cases'][tag]=dict(label=label,probe=r['probe'],result=sha(f),complete=sha(p/'complete.json'),case=r['case'],receipts=order,records=snapshots)
print(frozen(R/'evidence-r03.json',result))
