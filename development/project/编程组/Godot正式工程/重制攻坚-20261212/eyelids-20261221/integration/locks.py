from hair import *
rouge=[.351,.174,.168]
rust=[.333,.143,.113]
locks={'464':[
 [[-29.4,-22.1,-23.9,9.,*rouge],[-9.1,-3.5,-4.1,6.1,*rouge],[.1,9.5,5.9,9.7,*rouge],[11.9,22.3,16.5,12.1,*rouge],[34.8,39,38.6,5.1,*rouge]],
 [[-29.6,-23.7,-24.2,7.9,*rouge],[-20.,-11.,-18.3,8.9,*rouge],[28.4,31.,29.,4.5,*rouge]]],
 '537':[
 [[-28.5,-23.7,-23.,7.2,*rust],[-19.8,-10.3,-14.3,9.9,*rust],[-9.2,-5.4,-7.,6.7,*rust],[1.8,14.3,10.1,13.2,*rust],[18.2,25.7,23.8,7.2,*rust]],
 [[-28.,-16.2,-26.7,11.,*rust],[-1.7,4.9,-1.3,8.6,*rust],[30.1,34.,31.2,5.8,*rust]]]}
assert json.loads((W/'locks.json').read_bytes())==locks
if __name__=='__main__':
 out=Image.new('RGB',(1260,560),'#151316')
 for r in at.cases():
  if r['slot'] not in (464,537):continue
  proof=[];at.compile_one(r,proof)
  j=int(r['slot']==537)
  for n,(s,pics)in enumerate(proof):
   for k,im in enumerate(pics):
    im=im.resize((296,245),Image.Resampling.BICUBIC)
    out.paste(im,(10+k*300+n*620,j*270))
 out.save(T/'fringes.png')


