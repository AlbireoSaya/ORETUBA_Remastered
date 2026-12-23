"""Keep the original varnished lock exposed; limit old lash ink to the opening."""
from feather import feather_rows, FIX, finished, publish, SLENDER
from speck import insert, ATLAS, MIY54

# Under the old chart, a strip of original blue highlights was uniformly
# covered up to one horizontal edge. The original material is undisturbed
# below the old lash and where the artwork is cool enough to be blue hair.
GRAIN="""
 if(iris_slot==1142 && i==0) {
  float lower_grain=smoothstep(145.57,148.93,p.y)*smoothstep(528.14,531.55,p.x);
  float upper_grain=(1.-smoothstep(128.14,130.02,p.y))*smoothstep(529.78,531.36,p.x);
  float intact=smoothstep(.025,.063,source.b-source.r)*smoothstep(530.91,532.92,p.x);
  fill.a*=1.-max(max(lower_grain,upper_grain),intact);
 }"""
# Ease out the thin exposed sliver before it opens into a normal gap.
GAP="""
 if(iris_slot==910 && i==1) {
  float arc_gap=p.y-(158.31+.511*(p.x-275.));
  float near_root=smoothstep(271.86,273.51,p.x)*(1.-smoothstep(279.93,282.14,p.x));
  near_root*=smoothstep(-.61,.13,arc_gap)*(1.-smoothstep(1.57,2.42,arc_gap));
  float still_covered=.86*(1.-smoothstep(.138,.56,t));
  vec2 bank_uv=(vec2(273.74+.06*(p.x-274.),155.12+.184*(p.x-274.))-cg_sheet.xy)/cg_sheet.zw;
  vec3 hair_bank=textureLod(plate,bank_uv,0.).rgb;
  result=mix(result,hair_bank,near_root*still_covered);
 }"""

# The diagonal dark hair in ASU08A, separating face and pale brown lock,
# continues outside the small triangle of old brown ink. Follow its slope
# between the original pixels above and below. Preserve the strand itself.
TRACE="""    if(iris_slot==1019 && i==1) {
        float cut_x=p.x-(665.69-1.027*(p.y-196.5));
        float old_nib=smoothstep(193.61,195.81,p.y)*(1.-smoothstep(199.89,201.59,p.y));
        old_nib*=smoothstep(-5.88,-4.01,cut_x)*(1.-smoothstep(-.79,.35,cut_x));
        vec3 margin=textureLod(iris_patch,(vec2(657.22,198.71)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 edge_ink=textureLod(plate,(vec2(660.16+clamp(cut_x,-.85,.95),201.99)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 resolved=mix(margin,edge_ink,smoothstep(-1.45,-.04,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }
    if(iris_slot==1020 && i==1) {
        float cut_x=p.x-(491.18-.453*(p.y-300.));
        float old_nib=smoothstep(295.84,298.22,p.y)*(1.-smoothstep(301.54,302.98,p.y));
        old_nib*=smoothstep(488.64,490.43,p.x)*(1.-smoothstep(493.48,494.84,p.x));
        vec3 margin=textureLod(iris_patch,(vec2(488.21,299.77)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec2 side_uv=(vec2(495.09-.07*(p.y-300.),p.y)-cg_sheet.xy)/cg_sheet.zw;
        vec3 hair=textureLod(plate,side_uv,0.).rgb;
        vec3 resolved=mix(margin,hair,smoothstep(-.66,.72,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }
    if(iris_slot==892 && i==3) {
        float cut_x=p.x-(694.1+.027*(p.y-191.4));
        float old_nib=smoothstep(184.48,187.98,p.y)*(1.-smoothstep(192.81,195.4,p.y));
        old_nib*=smoothstep(-1.15,-.28,cut_x)*(1.-smoothstep(2.86,4.39,cut_x));
        vec3 margin=textureLod(iris_patch,(vec2(691.66,191.28)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec2 side_uv=(vec2(695.49+max(.0,cut_x),196.33)-cg_sheet.xy)/cg_sheet.zw;
        vec3 hair=textureLod(plate,side_uv,0.).rgb;
        vec3 resolved=mix(margin,hair,smoothstep(-.77,.37,cut_x));
        pigment.a=max(pigment.a,old_nib);
        pigment.rgb=mix(pigment.rgb,resolved,old_nib/max(.0001,pigment.a));
    }
"""


def fringe_rows():
    rows=feather_rows()
    grain=next(r for r in rows if MIY54 in r['after'])
    grain['after']+=GRAIN
    gap=next(r for r in rows if SLENDER in r['after'])
    gap['after']+=GAP
    gap['slots']+=[910]
    insert(rows,'basic',ATLAS,[1019,1020,892],TRACE)
    return rows


if __name__=='__main__':
    publish('r14',fringe_rows(),finished(FIX))
