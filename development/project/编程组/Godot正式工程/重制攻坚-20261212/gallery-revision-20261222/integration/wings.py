"""Keep vertical temple hair stationary through a paired blink."""
import numpy as np
import source as b
from donors import gallery
from profiles import step

SLOTS={769,771,772,912,914,915}

def apply(out,cards,links,sources):
    sources['integration/wings.py']=b.sha((b.HERE/'wings.py').read_bytes())
    target=b.PREFIX+'lids.bin'
    payload=bytearray(out[target])
    src=np.asarray(gallery(913))
    # The outer tip of the open eyelash is actually on the side hair.
    # Include all of that tip in the photograph of the paired closed pose.
    for slot in [912,914,915]:
        c=cards[links['gallery'][b.picture[slot]]['id']]
        tile=c['paired']
        x,y,w,h=tile['region']
        offset=tile['offset']
        length=tile['bytes']
        arr=np.frombuffer(payload,dtype=np.uint8,count=length,offset=offset).reshape(h,w,4)
        yy,xx=np.mgrid[y:y+h,x:x+w]+.5
        start={912:181.5,914:190.7,915:184.1}[slot]
        begin=np.interp(xx,[681.,687.,691.,695.],[start-5.3,start-2.8,start,start+3.2])
        finish=(195.8 if slot==912 else 205.)-.28*(xx-687.)
        alpha=step(begin-1.,begin+1.5,yy)*(1.-step(finish-.4,finish+1.35,yy))
        alpha*=step(681.4,686.,xx)*(1.-step(x+w-1.74,x+w-.11,xx))
        patch=alpha>0
        arr[patch,:3]=src[y:y+h,x:x+w][patch]
        arr[:,:,3]=np.maximum(arr[:,:,3],np.rint(255*alpha).astype('uint8'))
        tile['digest']=b.sha(arr.tobytes())
    out[target]=bytes(payload)
    key=b.PREFIX+'paired.gdshader'
    ink=out[key].decode()
    replacements=[
      ('if(x<bounds.x || x>bounds.y || abs(y)>1.35*(bounds.y-bounds.x)) {return base;}',
       '''bool right_wing=(iris_slot==912 || iris_slot==914 || iris_slot==915) && i==1 && px.x>681.;
 if(x<bounds.x || x>bounds.y+(right_wing?7.3:0.) || abs(y)>1.35*(bounds.y-bounds.x)) {return base;}'''),
      ('float side=i==0?smoothstep(573.9,579.1,sample_at.x):1.-smoothstep(676.9,681.4,sample_at.x);',
       '''float side=i==0?smoothstep(572.82,575.2,sample_at.x):1.-smoothstep(676.9,681.4,sample_at.x);
  if(i==0) {
   // Sample the lash just past the intersection with the fringe. Keep
   // the tip of the temple lock underneath it at its actual image UV.
   float crossfade=1.-smoothstep(.716,.887,t);
   float reach_tip=(1.-smoothstep(574.,580.7,sample_at.x))*crossfade;
   vec2 clean_at=vec2(max(577.6,sample_at.x),sample_at.y);
   vec4 clean_rim=from_patch(clean_at);
   swept=mix(swept,clean_rim,reach_tip);
   detail=max(detail,sweep_band*reach_tip*clean_rim.a*smoothstep(571.3,575.2,px.x));
  }'''),
      ('float tip_x=576.32-.072*(px.y-154.);','float tip_x=574.93-.044*(px.y-154.);'),
      ('float cap=1.-smoothstep(162.68,165.32,px.y);','float cap=1.-smoothstep(163.76,165.45,px.y);'),
      ('float strand=smoothstep(.042,.48,t)*side*cap;','float strand=smoothstep(.039,.385,t)*side*cap;'),
      ('float glint=1.-smoothstep(1.57,3.28,length(px-vec2(587.,180.8)));',
       '''float glint=1.-smoothstep(1.69,2.84,length(px-vec2(592.94,181.46)));
    glint*=smoothstep(.713,.858,result.r)*smoothstep(1.32,4.42,y-lower);'''),
      ('vec3 tone=from_patch(vec2(582.4,179.8)).rgb;','vec3 tone=from_patch(vec2(590.26,182.5)).rgb;'),
      ('result=mix(result,tone,glint*smoothstep(.298,.74,t));','result=mix(result,tone,glint*smoothstep(.287,.61,t));')]
    for a,z in replacements:
        assert ink.count(a)==1,a
        ink=ink.replace(a,z)
    out[key]=ink.encode()
