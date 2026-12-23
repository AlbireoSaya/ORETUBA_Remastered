from hair import *
blue=[.095,.087,.133]
e1=[[-24.8,-18.9,-20.7,8.5,*blue],[-14.4,-3.1,-6.1,11,*blue],[-.3,6.8,2.9,9.7,*blue],[10.4,17.4,12,9.8,*blue],[21.4,28.6,24.1,11,*blue]]
entries={str(s):e1 for s in [195,196,197]}
if __name__=='__main__':
 out=Image.new('RGB',(1100,3*190),'#f0f0f0')
 for r in at.cases():
  if r['slot'] not in (195,196,197):continue
  proof=[]
  r['detail']['people'][1]['eyes'][0]['fringe']=e1
  at.compile_one(r,proof)
  j=r['slot']-195
  for n,(s,pics)in enumerate(proof[2:]):
   for k,im in enumerate(pics):
    im=im.resize((248,185),Image.Resampling.BICUBIC)
    out.paste(im,(10+k*255+n*545,j*190))
 out.save(T/'takashi.png')
 if '--emit'in sys.argv:
  (W/'takashi.json').write_text(json.dumps(entries,indent=1),encoding='utf8')
