"""Recheck 6 inherited edges and the 5 all-ages live samples without launching Godot."""
from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent
R=next(q for q in P.parents if (q/'Galgame.md').is_file())
O=R/'临时/Wingless-Polish-20261221/jump';S=R/'临时/Wingless-Jump211-20261220/coverage/scope-r03.json'
F=R/'成品/我们没有翅膀 重制版/formal_data/presentation-audio-chapter01.json'
PACK='09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
def js(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert __debug__ and sha(S)=='d8c71f4fef1c52bf1808a4f6b2045d98433ebab2ee8fed20059582d4d96bc6dd'
assert sha(R/'临时/Wingless-PortraitReuse-20261220/release2/portrait02/Wingless.pck')==PACK
views={q['source']:q for q in js(S)['views']if q['owner']=='inherited' and q.get('receipt',{}).get('actual_order_possible')}
assert len(views)==6 and sum(bool(q['missing_prefixes'])for q in views.values())==3
music={}
for row in js(F)['scenes']:
 z=row['scene']
 if z not in views:continue
 a=[q for k in row.get('before',[])for q in k.get('actions',[])if q.get('id','').startswith('native-bgm-')][-3:]
 x,y,w=[q['args']for q in a]
 assert [q['args']['operation']for q in a]==['play','stop','wait'] and x['loop_enabled'] and y['fade_ms']==1200
 q=views[z];assert q['phase_ms']==[600,600] and q['exit_ids'][-6]==a[1]['id'] and q['exit_ids'][-3]==a[2]['id']
 music[z]=[x['track'],a[1]['id'],a[2]['id'],q['target'],q['missing_prefixes']]
assert set(music)==set(views)
results={};status={};receipts={}
for batch,kind in [('first01','first'),('normal01','standard'),('rest02','fast')]:
 d=O/batch;r=js(d/'run.json');c=js(d/'complete.json');v=js(d/kind/'result.json')
 assert c['exit']==0 and c['run']==sha(d/'run.json') and r['runner']==sha(P/'run.py') and r['probe']==sha(d/'probe.gd')
 assert r['pack']==v['pin']==PACK and all(sha(d/kind/n)==h for n,h in c['receipt'].items())
 assert v['all_ages'] and v['ok'] and not v['errors'] and all(v['checks'].values()) and v['profile']=='cleared'
 receipts[batch]=c['receipt']['result.json']
 records=v['records']
 for key,b in records.items():
  if not key.endswith('_before'):continue
  pre=key[:-7];source=b['loc'][1];track,stop,wait,target,missing=music[source]
  entry,first,st=[records[pre+s]for s in ['_entry','_first','_stable']]
  skip=batch=='first01'or pre.endswith('_skip')
  ix=views[source]['receipt']['after_line'][-2]
  while_active=lambda a:b['time']<=a['time']<=first['time']
  inputs=[a for a in v['inputs']if while_active(a)]
  assert [a['effective'] for a in inputs]==([True,False]if skip else [])
  if skip:assert inputs[0]['loc'][2]==ix and inputs[0]['skip']==1 and inputs[0]['recorded']
  steps=[a for a in v['steps']if while_active(a) and a['loc'][1]==source]
  calls={a['loc'][2]:a for a in steps}
  assert calls[stop]['status']=='fading_out' and calls[wait]['status']=='transition_complete' and calls[wait]['fade']==0
  assert all(calls[x]['status']=='ot_stage_approx_complete' for x in views[source]['receipt']['required_ids'])
  assert b['fade_live'] and entry['whole'] and entry['fade']==0
  for a in (first,st):
   assert a['loc'][1]==target and a['enabled'] and a['player_age'] and a['session_age'] and a['fade']==0 and not a['fade_live']
   assert all(a[h]for h in ['bg_visible','whole','host','texture'])
  if missing:assert first['file']==st['file'] and first['bound'] and st['time']>=first['time']+1500
  else:assert first['solid']==(16777215 if '03a' in target else 0) and st['loc'][2]=='line-30'
  assert st['file'] and st['bound'] and st['solid']==-1
  timing=calls[wait]['time']-calls[ix]['time']
  status.setdefault(source,{})['skip' if skip else 'normal']=[st['file'],timing,first['loc'][2],st['loc'][2]]
assert len(status)==5 and all(len(v)==2 and v['skip'][0]==v['normal'][0] for v in status.values())
print(json.dumps(dict(pack=PACK,inputs=receipts,edges=music,live=status),ensure_ascii=False,indent=1))
