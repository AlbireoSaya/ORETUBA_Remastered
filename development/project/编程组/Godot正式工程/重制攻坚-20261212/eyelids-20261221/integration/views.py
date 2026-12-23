from pathlib import Path
import json
W=Path(__file__).resolve().parent
B=W.parents[1]
R=next(d for d in B.parents if (d/'AGENTS.md').exists())
T=R/'临时/Wingless-Eyelids-20261221/integration'
F=R/'成品/我们没有翅膀 重制版/formal_data'
P=B/'polish-20261221'
from PIL import Image,ImageDraw
data=json.loads((W/'allages-map.json').read_bytes())
def contact(items,name,w,h,cols):
 out=Image.new('RGB',(w*cols,(h+20)*((len(items)+cols-1)//cols)))
 dr=ImageDraw.Draw(out)
 for j,r in enumerate(items):
  row=r['row'];o=(j%cols*w,j//cols*(h+20))
  im=Image.open(F/row['image']['file']);im.thumbnail((w,h))
  out.paste(im,o);dr.text((o[0],o[1]+h),str(r['slot'])+' '+row['label']+' '+str(row['image']['size']))
 out.save(T/(name+'.png'))
if __name__=='__main__':
 contact([r for r in data if r['target']and r['title'].startswith('明日香')],'asu',500,375,2)
 for r in data:
  if r['target']and r['title']in ['明日香-17','明日香-19']:print(r['row'],{k:v for k,v in r['detail'].items() if k!='people'},[{k:v for k,v in p.items() if k!='eyes'}for p in r['detail'].get('people',[])],r['calls'][0])
