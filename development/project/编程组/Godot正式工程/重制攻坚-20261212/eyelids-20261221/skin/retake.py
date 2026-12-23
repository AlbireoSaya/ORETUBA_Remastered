"""Native game captures only. Do not infer hidden drawing or missing events."""
from atlas import *
from observe import load
from PIL import ImageDraw

qa=U.parent/'qa'
side={654,656,677,999,1089}
locks={546,547,550,552,1071}

def chart(job):
 return json.loads((D.parent/'qa'/f'{job}.json').read_bytes())

def left_strand():
 results=[]
 for s in [654,656]:
  for job in ['delta05','delta06']:
   n=label(lookup[s]);a=qa/f'{job}/lids/{n}-eye01.png'
   im=np.asarray(Image.open(a))[:,:,:3].astype(int)
   h,w=im.shape[0]//3,im.shape[1]//4
   assert (w,h)==((210,189) if s==654 else (212,209))
   m,k=((132,40)if s==654 else (144,43))
   coords=[]
   for row in range(m,m+29):
    off=round(.58*(row-m)+k)
    col=im[row,off-4:off+5,0].argmin()+off-4
    assert im[row,col,0]<128
    coords.append((row,int(col)))
   counts=[];maxima=[]
   for step in range(12):
    x,y=step%4,step//4
    crop=im[y*h:(y+1)*h,x*w:(x+1)*w]
    samples=[int(crop[v,pen,0]-im[v,pen,0])for v,pen in coords]
    counts.append(sum(t>60 for t in samples))
    maxima.append(max(samples))
   results.append(dict(slot=s,job=job,pck=chart(job)['pck'],rc=coords,red_gain_max=maxima,red_gain_over60_count=counts))
 return results

def changes(job0,job1):
 before={(s,i):f for s,i,f in load(job0)if s in locks}
 after={(s,i):f for s,i,f in load(job1)if s in locks}
 assert set(before)==set(after) and len(after)==10,(job0,job1,set(before),set(after))
 rows=[]
 for (s,i),frames in after.items():
  report=[]
  for k,(a,b) in enumerate(zip(before[s,i],frames,strict=True)):
   d=np.abs(np.asarray(b).astype(int)-np.asarray(a)).max(-1)
   m=d>0
   if k==0:assert not np.any(m)
   report.append(dict(frame=k,maximum=int(d.max()),nonzero=int(m.sum()),over10=int(np.sum(d>10)),over24=int(np.sum(d>24)),pixels=int(d.size)))
  rows.append(dict(slot=s,eye=i+1,frames=report))
 return dict(reference=chart(job0)['pck'],test=chart(job1)['pck'],entries=rows)

def plate(job,selection,at=(0,3,6,9)):
 data=[(s,i,[f[k]for k in at]) for s,i,f in load(job)if s in selection]
 width=max(sum(q.width for q in f)for s,i,f in data)+55
 height=sum(f[0].height for s,i,f in data)
 out=Image.new("RGB",(width,height),(39,46,53))
 labeler=ImageDraw.Draw(out)
 y=0
 for s,i,frames in data:
  x=55
  labeler.text((2,y+5),str(s)+'.'+str(i+1),'white')
  for q in frames:
   out.paste(q,(x,y));x+=q.width
  y+=q.height
 out.save(U/(job+'-raw.png'))

def freeze(name,d):
 p=D/name;data=json.dumps(d,ensure_ascii=False,indent=1)
 if p.exists():assert data==p.read_text('utf8')
 else:p.write_text(data,encoding='utf8')

if __name__=='__main__':
 if '06'in sys.argv:
  freeze('strand-r06.json',left_strand())
  plate('plot06',side)
 if '07'in sys.argv:
  data={}
  for group in ['delta','plot']:
   result=changes(group+'06',group+'07')
   data[group]=result
   plate(group+'07',locks,(1,3,5,9))
   values=[p for e in result['entries']for p in e['frames']]
   print(group,len(values),max(p['maximum']for p in values),[sum(p[n]for p in values)for n in ['pixels','nonzero','over10','over24']])
  freeze('locks-r07.json',data)
