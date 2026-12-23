"""Follow each measured margin across the supporting-cast variants."""
from extras import EDGE,SHARED,balanced,extras,insert,ATLAS,NIB,BRIDGE,RETURN,contact
from points import publish,ease
import numpy as np

MARGINS={
    487:[],489:[],
    488:[('s',2,132,28,5.02,3.8,132,35,.96,'middle')],
    498:[(2,30,90,27,103,3.56,.73),(2,38,66,47,81,4.5,.74)],
    499:[(2,33,77,30,91,4.53,.76),(2,45,54,54,65,4.47,.75),
         ('s',2,124,38,5.37,3.69,122,42,.94,'light')],
    541:[(2,118,93,108,104,4.1,.81),(2,118,64,112,71,2.46,.67)],
    543:[(2,121,76,111,91,4.82,.88),(2,119,70,114,84,3.63,.78)],
    544:[(2,115,95,106,108,3.95,.81)],
    579:[(2,91,37,95,48,2.65,.73),(2,78,34,85,45,3.65,.76)],
    738:[(1,46,33,53,45,4.67,.7),('s',1,91,30,3.62,4.32,95,33,.86,'middle')],
    (738,68671):[(1,42,32,48,44,4.42,.72)],
    797:[(2,60,58,61,79,8.56,.82),(2,140,39,142,55,4.74,.78),
         (2,173,48,176,63,4.79,.76)],
    798:[(2,132,68,135,82,3.83,.83),(2,115,48,103,45,3.13,.62)],
    892:[(3,31,51,32,64,4.46,.75),(3,54,35,59,52,4.68,.78),
         (3,83,32,88,45,4.38,.76),(4,38,37,39,52,5.06,.75),
         (4,66,34,68,47,4.93,.72),(4,99,39,95,53,3.77,.71)],
    1015:[(3,59,43,61,57,4.69,.76),(3,90,37,83,55,4.95,.75),
          (3,125,40,147,52,4.68,.81)],
    1019:[(2,83,42,75,52,3.29,.82),(2,101,60,94,68,3.41,.81)],
    1020:[(2,104,50,97,61,3.72,.81),(2,78,31,71,44,3.44,.73)],
    1083:[(2,42,33,54,43,3.73,.8),(2,57,32,67,46,4.18,.81),
          (2,75,25,81,38,3.24,.75)],
    1094:[(2,65,29,52,41,4.46,.82),(2,92,30,78,40,3.71,.79),
          (3,85,39,87,51,3.47,.72)],
}

# Keep the live brush behind its measured lock. Remove the flat extension
# into the lower margin once the original lid is moving away.
NARROW="""    if((iris_slot==541||iris_slot==543||iris_slot==544) && i==1) {
        float tip_area=smoothstep(.46,.82,outer)*smoothstep(.15,.58,shut);
        tip_fade*=1.-.96*tip_area;
        core*=1.-.23*tip_area;
    }
    if((iris_slot==798||iris_slot==1019||iris_slot==1020) && i==1) {
        float tip_area=smoothstep(.52,.91,outer)*smoothstep(.16,.56,shut);
        tip_fade*=1.-.93*tip_area;
        core*=1.-.44*tip_area;
    }
"""

HIY15="""    if(iris_slot==498 && i==1) {
        float lip=275.84+.305*(p.y-148.5)-.0026*(p.y-148.5)*(p.y-148.5);
        float shadow_width=p.x-lip;
        float blend_side=smoothstep(139.6,143.7,p.y)*(1.-smoothstep(163.2,168.46,p.y));
        blend_side*=smoothstep(-1.55,-.30,shadow_width)*(1.-smoothstep(2.16,3.47,shadow_width));
        vec2 at=vec2(lip+3.13,p.y);
        vec3 side_hair=textureLod(plate,(at-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 edge_colour=textureLod(iris_patch,(vec2(lip-3.78,p.y)-iris_crop.xy)/iris_crop.zw,0.).rgb;
        vec3 smooth_side=mix(edge_colour,side_hair,smoothstep(-.54,.74,shadow_width));
        pigment.a=max(pigment.a,blend_side);
        pigment.rgb=mix(pigment.rgb,smooth_side,blend_side/max(.0001,pigment.a));
    }
"""


def marginal_rows():
    rows=extras()
    insert(rows,'basic',NIB,[541,543,544,798,1019,1020],NARROW)
    for program in ('paper','custom'):
        insert(rows,program,ATLAS,[498],HIY15)
    insert(rows,'basic',BRIDGE,[738,892],
           contact('(iris_slot==738 && i==0)||(iris_slot==892 && (i==2||i==3))'))
    insert(rows,'paper',BRIDGE,[738],contact('iris_slot==738 && i==0'))
    return rows


def correct(spec):
    for p in balanced(spec):
        if p.slot in (487,488,489):
            x,y=p.xy(1)
            if p.slot==488:
                xx=30.2+.671*(y-98.)
                depth=100.61+.914*(x-26.)-y
                along=ease(94.,99.,y)*(1.-ease(111.,115.5,y))
                dx,dy=45,110
            else:
                xx=30.6+.653*(y-111.)
                depth=117.95+.729*(x-26.)-y
                along=ease(107.,112.,y)*(1.-ease(121.7,126.,y))
                dx,dy=45,123
            band=ease(-3.42,-1.1,x-xx)*(1.-ease(2.96,5.03,x-xx))
            band*=along*ease(-.34,1.46,depth)
            light=p.colour(1,dx,dy)
            p.apply(1,band,light,'hiy11',(dx,dy))
        yield p


if __name__=='__main__':
    publish('r09',marginal_rows(),correct(EDGE|SHARED|MARGINS))
