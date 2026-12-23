"""Restore the short locks that terminate underneath the open lash."""
from views import *
import sys,os
sys.path.insert(0,str(W.parent/'skin'))
import atlas as at
import numpy as np
from copy import deepcopy
brown=[.18,.11,.12]
cocoa=[.157,.103,.12]
violet=[.235,.133,.227]
inputs={195:[
 [[-28,-23,-23,9,*brown],[-4,2,1.5,9,*cocoa],[27,30,25,8,*brown]],
 [[-39,-29,-37,12,*brown],[-18,-14,-16,9,*brown],[-5,1,1,9,*cocoa],[4,14,10,12,*cocoa],[25,30,28,8,*cocoa]]],
 201:[[[-18,-13,-16,6,*violet],[-12,3,-7,13,*violet],[6,13,7,9,*violet],[24,29,28,6,*violet]]]}
if __name__=='__main__':
 a=deepcopy(json.loads((W/'asuka.json').read_bytes()))
 proof=[]
 for r in at.cases():
  if r['slot'] not in inputs:continue
  for e,l in zip(r['detail']['people'][0]['eyes'],inputs[r['slot']]):
   e['fringe']=l
  if r['slot']==195: r['detail']['finish']['1']['left']=[-20,-40,-4,-44,13,-40,32,-34]
  if r['slot']==195:r['detail']['finish']['1']['pad']=[2,0]
  if r['slot']==201:
   r['detail']['finish']['0']['left']=[-20,-31,-7,-31,13,-30,30,-29]
   r['detail']['finish']['0']['floor']={'1':6,'2':29,'3':31,'4':32,'5':32,'6':32,'7':32,'8':32}
  if r['slot']==195:
   r['detail']['finish']['1']['floor']={'0':2,'1':7,'2':21}
  a[r['card']]=r['detail']
  at.compile_one(r,proof)
 out=Image.new('RGB',(720,5*182),'#f0f0f0')
 for j,(s,views)in enumerate(proof):
  if j not in [0,1,4,5]:continue
  for k,v in enumerate(views):
   v=v.resize((264,210),Image.Resampling.BICUBIC)
   out.paste(v,(60+k*300,[0,1,4,5].index(j)*225))
 out.save(T/'hair.png')
 if '--emit' in sys.argv:
  (W/'asuka-r03.json').write_text(json.dumps(a,ensure_ascii=False,indent=1),encoding='utf8')



