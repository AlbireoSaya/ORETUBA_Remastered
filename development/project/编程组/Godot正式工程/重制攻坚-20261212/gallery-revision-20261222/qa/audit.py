"""Recheck isolated Windows receipts, per-ID qualification, geometry, endpoints and blink ownership."""
from pathlib import Path
from collections import Counter
import sys,json,hashlib,re
from PIL import Image
import numpy as np
Q=Path(__file__).resolve().parent
R=next(d for d in Q.parents if (d/'Galgame.md').is_file())
T=Path('E:/Wingless-Gallery-20261222/qa')
O=R/'临时/Wingless-Polish-20261221/qa'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(label):
 assert re.fullmatch(r'[a-z0-9_-]+',label)
 case=T/label; spec=read(T/'spec'/(label+'.json'))
 run=read(case/'run.json'); receipt=read(case/'complete.json');out=case/run['case']
 assert run['label']==label and run['witness']==sha(T/'spec'/(label+'.json')) and sha(case/'run.json')==receipt['run'] and receipt['exit']==0
 assert sha(case/'probe.gd')==run['probe']
 for f,v in receipt['receipt'].items():assert sha(out/f)==v
 z=read(out/'result.json')
 assert z['pin']==spec['pck']==run['pack'] and z['all_ages'] and z['profile']=='cleared' and z['ok'] and not z['errors'] and all(z['checks'].values())
 assert z['index']['count']==z['index']['display']==spec['cg_count']==226 and z['index']['groups']==128
 assert set(spec['cards'])==set(z['index']['targets'])=={v['id'] for v in z['samples'].values()}
 for k,t in spec['titles'].items():assert z['titles'][k]==t
 metrics=Counter(); flags=[]; rows={}
 for tag,v in z['samples'].items():
  k=v.get('uid',v['id'])
  if 'story'in spec:
   card=spec['story'][k]
   assert card['entry']['sha']==v['source'] and card['picture']==v['id'] and card['entry']['id']==v['name']
  else:assert spec['cards'][k][1]==v['source']
  assert spec['tags'][k]==tag and v['name']==spec['targets'][k]['id'] and v['mode']==spec['targets'][k]['mode']
  metrics[v['mode']]+=1
  row={'label':spec['cards'][v['id']][0],'title':z['titles'].get(v['id'],v['title']),'tag':tag,'mode':v['mode'],'shader':v['shader'],'sha':v['source']}
  rows[k]=row
  if 'frames' in v:
   assert v['changed']==(v['frames'][0]['digest']!=v['frames'][1]['digest'])
   if not v['changed']:flags.append([tag,'unchanged-endpoints'])
   if v['mode']=='breath':assert v['fixed'] and v['lock0']==v['lock1'] and v['state']['closure']==0
   for i,frame in enumerate(v['frames']):
    assert frame['channels'] and all(c['closure']==0 and c['arm']==c['neck']==c['shoulder']==i*2-1 for c in frame['channels'])
   im=np.array(Image.open(out/(tag+'-breath.png')).convert('RGB'),dtype=np.int16)
   assert im.shape==(360,1280,3)
   diff=np.abs(im[:,:640]-im[:,640:]).max(2)
   y,x=np.nonzero(diff>=12)
   row.update(near=int((diff>=3).sum()),visible=len(x),strong=int((diff>=48).sum()),peak=int(diff.max()),bounds=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)] if len(x) else [],grid=diff.reshape(9,40,16,40).mean((1,3)).round(2).tolist())
   if len(x)<100 or len(x)>100000:flags.append([tag,'endpoint-count',len(x)])
   continue
  assert v['open']==v['return'] and v['open']!=v['half']!=v['closed']!=v['open']
  steps=[q[1] for q in v['phases_expected']]
  assert steps==[0,.08,.17,.32,.5,.68,.8,.89,.95,1,.68,.17,0]
  row['eyes']=len(v['eyes']);row['owners']=v['owners']
  assert len(v['eyes'])==len(spec['eyes'][k])==len(v['owners'])
  for i,ch in enumerate(v['phases']):
   assert all(abs(ch[n]['closure']-steps[i])<.002 for n in set(v['owners']))
  for i,a in enumerate(v['eyes']):
   metrics['eyes']+=1
   x,y,w,h=a['box']
   assert 0<=x<x+w<=1920 and 0<=y<y+h<=1080
   im=Image.open(out/(tag+f'-eye{i+1:02d}.png'))
   assert im.size==(w*4,h*3)
   a=a['sha']
   if a[0]==a[9] or a[4]in [a[0],a[9]]:flags.append([tag,i,'unchanged'])
   if a[10]!=a[5] or a[11]!=a[2]:flags.append([tag,i,'return'])
  if len(set(v['owners']))>1:
   metrics['multi']+=1
   if v.get('incomplete_solo') or {s['actor'] for s in v['solo']}!=set(v['owners']):flags.append([tag,'solo'])
   for s in v['solo']:
    for n,z1 in enumerate(s['sha']):
     metrics['solo']+=1
     if z1!=v['eyes'][n]['sha'][9 if v['owners'][n]==s['actor'] else 0]:flags.append([tag,n,'solo-difference',s['actor']])
 obj=dict(label=label,pack=spec['pck'],complete=sha(case/'complete.json'),counts=dict(metrics),review=flags,records=rows)
 target=case/'audit.json'
 if target.exists():assert read(target)==obj
 else:
  with target.open('x',encoding='utf8')as f:json.dump(obj,f,ensure_ascii=False)
 print(label,sha(target),metrics,flags)
 return obj
if __name__=='__main__':
 if not (__debug__ and sys.dont_write_bytecode and sys.flags.isolated):raise SystemExit('use python -B -I -X utf8')
 for name in sys.argv[1:]:check(name)


