"""Blend the exposed tip into its own clean cheek or hair, per endpoint."""
import numpy as np
from continuity import FIXED, continuous_rows, correct, insert, ATLAS, MIY54
from points import publish,ease

NEXT=FIXED.copy()
NEXT[495]=NEXT[495]+[('s',4,22,65,4.3,6.7,26,64,.93,'light')]
NEXT[497]=NEXT[497]+[('s',4,26,65,4.3,6.7,30,64,.93,'light')]
NEXT[1090]=[('s',1,70,26,5.54,4.1,68,29,.97,'light'),
            ('s',1,73,29,4.32,4.31,73,34,.97,'light'),
            ('s',2,96,35,4.38,6.72,92,34,.98,'light'),
            ('s',2,98,38,2.9,5.3,94,36,.97,'light')]

ASU05="""
 if(iris_slot==192 && i==2) {
  float patch_gate=smoothstep(662.5,664.44,p.x)*(1.-smoothstep(668.03,670.48,p.x));
  patch_gate*=smoothstep(57.91,59.41,p.y)*(1.-smoothstep(61.95,63.27,p.y));
  vec3 clean=textureLod(plate,(vec2(669.51,63.41)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  fill.a=max(fill.a,patch_gate);
  fill.rgb=mix(fill.rgb,clean,patch_gate/max(.0001,fill.a));
 }"""
ASU64A="""
 if(iris_slot==783 && i==0) {
  float tail=smoothstep(175.24,176.93,p.x)*(1.-smoothstep(177.82,178.89,p.x));
  tail*=smoothstep(355.18,356.94,p.y)*(1.-smoothstep(358.68,360.31,p.y));
  vec3 clean=textureLod(plate,(vec2(179.66,p.y)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  fill.a=max(fill.a,tail);
  fill.rgb=mix(fill.rgb,clean,tail/max(.0001,fill.a));
 }"""
NAR="""
 if(iris_slot==948 && i==1) {
  float from_side=p.x-(311.55-.87*(p.y-169.));
  float patch_gate=smoothstep(162.97,165.86,p.y)*(1.-smoothstep(170.81,173.98,p.y));
  patch_gate*=smoothstep(-3.67,-2.19,from_side)*(1.-smoothstep(314.9,317.25,p.x));
  vec2 lock_uv=(vec2(305.83+max(.0,from_side),177.15)-cg_sheet.xy)/cg_sheet.zw;
  vec3 strand=textureLod(plate,lock_uv,0.).rgb;
  vec3 soft_skin=textureLod(iris_patch,(vec2(306.46,168.69)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  vec3 resolved=mix(soft_skin,strand,smoothstep(-.72,.63,from_side));
  fill.a=max(fill.a,patch_gate);
  fill.rgb=mix(fill.rgb,resolved,patch_gate/max(.0001,fill.a));
 }"""

def speck_rows():
    rows=continuous_rows()
    soft=next(e for e in rows if MIY54 in e['after'])
    soft['after']+=ASU05+ASU64A+NAR
    soft['slots'] += [192,783,948]
    insert(rows,'basic',ATLAS,[192],ASU05.replace('fill','pigment')+'\n')
    return rows


def finished(spec=NEXT):
    for p in correct(spec):
        if p.slot in (1085,1088):
            x,y=p.xy(2)
            yy=y+(1 if p.slot==1088 else 0)
            region=ease(100,104,x)*(1.-ease(120,124,x))*np.maximum(
                1.-ease(.7,4.5,abs(yy-60.)),1.-ease(.6,4.7,abs(yy-94.)))
            # Take adjacent values along the lock; exclude the eye, bright
            # rim and hairline so none of them can bleed into the other.
            a=np.roll(p.work,(1,-1),axis=(0,1))
            b=np.roll(p.work,(-1,1),axis=(0,1))
            good=(np.maximum(np.maximum(a[:,:,0],b[:,:,0]),p.work[:,:,0])<166.)
            good&=(np.minimum(np.minimum(a[:,:,0],b[:,:,0]),p.work[:,:,0])>45.)
            good&=(np.abs(a-b).max(axis=2)<58.)
            p.apply(2,region*good*.58,(a+b)*.5,'transition',(60.,94.))
        yield p


if __name__=='__main__':
    publish('r11',speck_rows(),finished())
