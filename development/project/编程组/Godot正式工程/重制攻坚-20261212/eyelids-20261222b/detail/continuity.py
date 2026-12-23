"""Restore corners beyond alpha holes and follow the measured direction."""
from margins import EDGE,SHARED,MARGINS,correct,marginal_rows,insert,ATLAS,NIB,BRIDGE
from edge import NAR04,KOB67,NAR10,NAR10B
from group import HIY62
from points import publish

# Keep guide strips continuous. Multiplying by the old red fringe's colour
# at each pixel exposed the old, antialiased contour as isolated flecks.
NAR04_B=NAR04.replace('float warmth=smoothstep(-.009,.108,source.r-source.b)*(1.-smoothstep(.59,.84,source.r));',
                     'float warmth=smoothstep(246.63,248.86,p.y);').replace(
                     'smoothstep(-5.4,-3.95,dy_side)','smoothstep(-6.06,-4.82,dy_side)').replace(
                     'smoothstep(1.86,3.4,dy_side)','smoothstep(1.15,2.55,dy_side)')
KOB67_B=KOB67.replace('float old_tip=smoothstep(.024,.086,source.r-source.b)*(1.-smoothstep(.39,.61,source.r));',
                     'float old_tip=1.-smoothstep(.04,.46,source.r-.53)*smoothstep(.31,.92,across_y-p.y);').replace(
                     'smoothstep(-2.86,-1.63,p.y-across_y)','smoothstep(-2.23,-1.24,p.y-across_y)').replace(
                     'smoothstep(.42,1.47,p.y-across_y)','smoothstep(.79,1.74,p.y-across_y)')

# Sample a clean part of the same strand, down and to the left, but never
# expose that displaced sample on the face. Fit the border independently
# from the first dark pixels above and below the crossing.
NAR10_B="""    if(iris_slot==670 && i==1) {
        float side=633.94-.443*(p.y-247.5);
        float depth_side=p.x-side;
        float cut=smoothstep(238.78,242.7,p.y)*(1.-smoothstep(253.78,256.83,p.y));
        cut*=smoothstep(-2.5,-1.18,depth_side)*(1.-smoothstep(639.84,641.26,p.x));
        vec2 shade_uv=(vec2(630.47-.302*(p.y-247.5)+max(.0,depth_side),256.2+.43*(p.y-247.5))-cg_sheet.xy)/cg_sheet.zw;
        vec3 follow=textureLod(plate,shade_uv,0.).rgb;
        vec3 mid=textureLod(iris_patch,(vec2(627.5,247.4)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 fitted=mix(mid,follow,smoothstep(-.91,.35,depth_side));
        pigment.a=max(pigment.a,cut);
        pigment.rgb=mix(pigment.rgb,fitted,cut/max(.0001,pigment.a));
    }
"""
NAR10B_B="""    if(iris_slot==672 && i==1) {
        float side=630.33-.568*(p.y-255.83);
        float depth_side=p.x-side;
        float cut=smoothstep(252.14,254.18,p.y)*(1.-smoothstep(257.72,260.1,p.y));
        cut*=smoothstep(-1.7,-.54,depth_side)*(1.-smoothstep(635.77,637.18,p.x));
        vec2 shade_uv=(vec2(626.33+max(.0,depth_side),263.2)-cg_sheet.xy)/cg_sheet.zw;
        vec3 follow=textureLod(plate,shade_uv,0.).rgb;
        vec3 mid=textureLod(iris_patch,(vec2(626.5,254.7)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 fitted=mix(mid,follow,smoothstep(-.92,.36,depth_side));
        pigment.a=max(pigment.a,cut);
        pigment.rgb=mix(pigment.rgb,fitted,cut/max(.0001,pigment.a));
    }
"""

# Continue the original slanted lock over the part of the immobile open
# eyelash that projects outside the chart. Keep the bright strand above.
UPPER="""    if((iris_slot==861||iris_slot==862) && i==1) {
        float lip_y=p.y-125.5;
        float lip_x=353.01+.422*lip_y-.00082*lip_y*lip_y;
        float into_side=p.x-lip_x;
        float lip=smoothstep(122.54,125.36,p.y)*(1.-smoothstep(136.3,139.2,p.y));
        lip*=smoothstep(-.53,.73,into_side)*(1.-smoothstep(364.07,366.94,p.x));
        vec2 nearby=vec2(352.19+max(.0,into_side),122.51);
        vec3 lock=textureLod(plate,(nearby-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 dim=textureLod(plate,(vec2(364.1,142.4)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float strand_end=.94*smoothstep(125.9,132.76,p.y);
        result=mix(result,mix(lock,dim,strand_end),lip);
    }
"""
XX67="""    if(iris_slot==981 && i==1) {
        float depth_y=p.y-284.;
        float step_side=p.x-(302.19+.347*depth_y);
        float gate=smoothstep(280.36,283.83,p.y)*(1.-smoothstep(289.11,291.69,p.y));
        gate*=smoothstep(-1.44,-.39,step_side)*(1.-smoothstep(308.72,310.76,p.x));
        vec2 shift=vec2(298.72+max(.0,step_side),276.6);
        vec3 upper=textureLod(plate,(shift-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 ground=textureLod(iris_patch,(vec2(298.9,286.03)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 resolved=mix(ground,upper,smoothstep(-.67,.63,step_side));
        pigment.a=max(pigment.a,gate);
        pigment.rgb=mix(pigment.rgb,resolved,gate/max(.0001,pigment.a));
    }
    if(iris_slot==981 && i==3) {
        float depth_y=p.y-97.5;
        float step_side=p.x-(589.32+.866*depth_y-.041*depth_y*depth_y);
        float gate=smoothstep(95.32,98.83,p.y)*(1.-smoothstep(104.58,107.65,p.y));
        gate*=smoothstep(-2.57,-1.22,step_side)*(1.-smoothstep(595.54,597.4,p.x));
        vec2 shift=vec2(594.86+max(.0,step_side),108.75);
        vec3 upper=textureLod(plate,(shift-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 ground=textureLod(iris_patch,(vec2(585.9,102.54)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 resolved=mix(ground,upper,smoothstep(-.78,.58,step_side));
        pigment.a=max(pigment.a,gate);
        pigment.rgb=mix(pigment.rgb,resolved,gate/max(.0001,pigment.a));
    }
"""

MIS64="""    if(iris_slot==933 && i==0) {
        float from_strand=p.x-(407.76-.204*(p.y-198.05));
        float brush=smoothstep(187.8,191.94,p.y)*(1.-smoothstep(198.,201.16,p.y));
        brush*=smoothstep(-.62,.68,from_strand)*(1.-smoothstep(7.33,8.96,from_strand));
        vec2 shift=vec2(406.87+.62*max(.0,from_strand),206.95);
        vec3 upper=textureLod(plate,(shift-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        pigment.a=max(pigment.a,brush);
        pigment.rgb=mix(pigment.rgb,upper,brush/max(.0001,pigment.a));
    }
"""
MIY54="""
 if(iris_slot==1142 && i==0) {
  float ring=smoothstep(524.87,525.77,p.x)*(1.-smoothstep(526.82,527.69,p.x));
  ring*=smoothstep(125.98,127.74,p.y)*(1.-smoothstep(130.04,131.39,p.y));
  vec3 clean=textureLod(iris_patch,(vec2(527.19,130.26)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.a=max(fill.a,ring);
  fill.rgb=mix(fill.rgb,clean,ring/max(.0001,fill.a));
 }"""


def continuous_rows():
    rows=marginal_rows()
    for row in rows:
        for before,after in [(NAR04,NAR04_B),(KOB67,KOB67_B),(NAR10,NAR10_B),
                             (NAR10B,NAR10B_B),(HIY62,HIY62+UPPER)]:
            if before in row['after']:
                row['after']=row['after'].replace(before,after)
        if NAR04_B in row['after']:
            row['after']+=MIY54
            row['slots'].append(1142)
    for prog in ('paper','custom'):
        insert(rows,prog,ATLAS,[981],XX67)
    insert(rows,'basic',ATLAS,[933],MIS64)
    return rows


FIXED=EDGE|SHARED|MARGINS
FIXED[862]=FIXED[862]+[('s',1,135,38,4.67,3.62,134,42,.99,'middle')]

if __name__=='__main__':
    publish('r10',continuous_rows(),correct(FIXED))
