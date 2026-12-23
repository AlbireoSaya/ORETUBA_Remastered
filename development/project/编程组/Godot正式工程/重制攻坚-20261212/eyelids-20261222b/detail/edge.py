"""Remove orphaned ink just outside the old atlas, keep the side lock."""
from end import FIRST,MID,GROUP,LAST,end_rows,calibrated,NIB,BRIDGE,ATLAS,RETURN
from points import publish,ease
from base import edit
import numpy as np

# The lower red wedge in NAR04 belongs to the old eyelash, while the
# neighbouring warm strip continues beyond it and belongs to the skin.
# Follow the rising lower edge from the two surviving blue runs.
NAR04="""
 if(iris_slot==658 && i==0) {
  float split_y=255.07+.548*(p.x-259.);
  float dy_side=p.y-split_y;
  float patch_span=smoothstep(249.43,252.57,p.x)*(1.-smoothstep(266.6,269.12,p.x));
  patch_span*=smoothstep(-5.4,-3.95,dy_side)*(1.-smoothstep(1.86,3.4,dy_side));
  float warmth=smoothstep(-.009,.108,source.r-source.b)*(1.-smoothstep(.59,.84,source.r));
  float weight_side=patch_span*warmth*smoothstep(.015,.50,shut);
  vec2 bank_uv=(p+vec2(-1.7,5.85)-cg_sheet.xy)/cg_sheet.zw;
  vec3 bank=textureLod(plate,bank_uv,0.).rgb;
  vec3 ground=textureLod(iris_patch,(vec2(262.45,252.3)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  float tint=smoothstep(251.,261.4,p.x);
  ground-=vec3(.003,.052,.035)*(1.-tint);
  vec3 match_side=mix(ground,bank,smoothstep(-.83,.76,dy_side));
  fill.a=max(fill.a,weight_side);
  fill.rgb=mix(fill.rgb,match_side,weight_side/max(.0001,fill.a));
 }"""

KOB67="""
 if(iris_slot==910 && i==1) {
  float across_y=158.31+.511*(p.x-275.);
  float gate_side=smoothstep(270.66,272.51,p.x)*(1.-smoothstep(281.85,283.33,p.x));
  gate_side*=smoothstep(-2.86,-1.63,p.y-across_y)*(1.-smoothstep(.42,1.47,p.y-across_y));
  float old_tip=smoothstep(.024,.086,source.r-source.b)*(1.-smoothstep(.39,.61,source.r));
  float expose=old_tip*gate_side*smoothstep(.035,.60,shut);
  vec2 lift_to=vec2(273.74+.06*(p.x-274.),155.12+.184*(p.x-274.));
  vec3 at_lock=textureLod(plate,(lift_to-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  vec3 under=textureLod(iris_patch,(vec2(273.86,162.37)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  vec3 strand_tip=mix(at_lock,under,smoothstep(-.32,.86,p.y-across_y));
  fill.a=max(fill.a,expose);
  fill.rgb=mix(fill.rgb,strand_tip,expose/max(.0001,fill.a));
 }"""

# The red pixels on NAR10 and NAR10B are not at the same point along
# the same lock. Intersect the two measured strips with their old ink hue.
# Follow the strand down and left to source an unoccluded colour.
NAR10="""    if(iris_slot==670 && i==1) {
        float side=633.3-.599*(p.y-247.5);
        float cut=smoothstep(238.6,242.2,p.y)*(1.-smoothstep(251.5,254.19,p.y));
        cut*=smoothstep(side-.76,side+.59,p.x)*(1.-smoothstep(639.69,641.22,p.x));
        vec2 shade_uv=(p+vec2(-7.15,11.72)-cg_sheet.xy)/cg_sheet.zw;
        vec3 follow=textureLod(plate,shade_uv,0.).rgb;
        vec3 present=mix(source,pigment.rgb,pigment.a);
        float old_hue=smoothstep(.019,.078,present.r-present.g)*(1.-smoothstep(.55,.71,present.r));
        float washed=cut*old_hue;
        pigment.a=max(pigment.a,washed);
        pigment.rgb=mix(pigment.rgb,follow,washed/max(.0001,pigment.a));
    }
"""
NAR10B="""    if(iris_slot==672 && i==1) {
        float side=629.73-.598*(p.y-255.83);
        float cut=smoothstep(252.11,254.15,p.y)*(1.-smoothstep(257.72,259.72,p.y));
        cut*=smoothstep(side-.62,side+.82,p.x)*(1.-smoothstep(635.81,637.16,p.x));
        vec2 shade_uv=(p+vec2(-4.34,6.89)-cg_sheet.xy)/cg_sheet.zw;
        vec3 follow=textureLod(plate,shade_uv,0.).rgb;
        vec3 present=mix(source,pigment.rgb,pigment.a);
        float old_hue=smoothstep(.019,.075,present.r-present.g)*(1.-smoothstep(.56,.74,present.r));
        float washed=cut*old_hue;
        pigment.a=max(pigment.a,washed);
        pigment.rgb=mix(pigment.rgb,follow,washed/max(.0001,pigment.a));
    }
"""
BEGIN='vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut) {'
NAR10B_LEFT="""
    if(iris_slot==672 && i==0 && p.x>462.4 && p.x<470.64 && p.y>188.5 && p.y<197.51) {
        float side=470.37-.092*(p.y-193.);
        float cut=smoothstep(462.4,464.84,p.x)*(1.-smoothstep(side-1.27,side+.25,p.x));
        cut*=smoothstep(188.5,191.71,p.y)*(1.-smoothstep(194.89,197.51,p.y));
        float old_tip=smoothstep(-.051,.015,source.r-source.b);
        vec2 shade_uv=(p+vec2(-.61,5.76)-cg_sheet.xy)/cg_sheet.zw;
        vec3 cool=textureLod(plate,shade_uv,0.).rgb;
        source=mix(source,cool,cut*old_tip*smoothstep(.04,.49,shut));
    }"""
LIMIT=' bool high_tip=(iris_slot==481 && i==0);'
ALLOW="""
 if(iris_slot==658 && i==0) {
  high_tip=high_tip || (p.x>249.42 && p.x<269.13 && p.y>247.38 && p.y<261.36);
 }
 if(iris_slot==910 && i==1) {
  high_tip=high_tip || (p.x>270.64 && p.x<283.35 && p.y>154.6 && p.y<162.17);
 }"""


def insert(r,program,anchor,slots,extra):
    line=next((e for e in r if e['before']==anchor and program+'.gdshader'in e['files']),None)
    if line:
        line['slots']+=slots
        line['after']=extra+line['after']
    else:
        r.append(edit(slots,program,anchor,extra+anchor))


FOLLOW={
    534:[(1,50,126,31,111,5.54,.91)],
    577:[(4,77,112,91,103,3.66,.72)],
    618:[('s',1,140,39,4.04,4.38,139,43,.98,'light')],
    623:[('s',2,24,49,5.9,7.16,29,48,.93,'light')],
}
EDGE={s:v+FOLLOW.get(s,[]) for s,v in (FIRST|MID|GROUP|LAST).items()}


def edge_rows():
    r=end_rows()
    early=next(e for e in r if e['before']==ATLAS)
    early['after']=NAR10+ATLAS
    for name in ('paper','custom'):
        r.append(edit([672],name,BEGIN,BEGIN+NAR10B_LEFT))
        insert(r,name,ATLAS,[672],NAR10B)
    soft=next(e for e in r if e['slots']==[683])
    soft['after']+=NAR04+KOB67
    soft['slots']+=[658,910]
    r.append(edit([658,910],'soft_lids',LIMIT,LIMIT+ALLOW))
    return r


def balanced(spec):
    for p in calibrated(spec):
        if p.slot==476:
            x,y=p.xy(2)
            arc=np.interp(x,[86.,92.,96.,101.,106.,110.],[43.,41.,39.,37.,35.,34.])
            rim=1.-ease(.94,3.01,abs(y-arc))
            region=ease(85.,87.66,x)*(1.-ease(107.,111.,x))*rim
            near=np.stack([np.roll(p.work,d,axis=k) for k in (0,1) for d in (-1,1)])
            donor=np.median(near,axis=0)
            residual=donor[:,:,1]-p.work[:,:,1]
            p.apply(2,region*ease(1.,5.,residual),donor,'arc_dots',(85.,111.))
        yield p


if __name__=='__main__':
    publish('r06',edge_rows(),balanced(EDGE))
