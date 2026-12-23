"""Hiyoko, Kobato and Naru foreground. Atlas coordinates stay in source space."""
from sweep import makeup,FIRST,NIB
from points import panels,publish,ease
import numpy as np
from base import edit

MID={
    480:[(1,43,56,59,68,3.47,.65),(1,23,90,31,99,3.51,.71),
         (2,41,51,57,60,3.6,.74)],
    476:[(2,38,77,40,90,3.1,.76),(2,50,83,54,98,5.2,.84),
         (2,75,45,78,58,4.4,.78)],
    477:[(2,37,80,42,95,5.55,.78),(2,66,46,69,59,3.75,.72)],
    484:[(1,43,26,56,31,3.5,.71),(1,18,66,30,73,2.8,.81),
         (2,27,40,37,49,3.3,.69)],
    495:[(3,61,25,85,31,4.25,.76),(3,32,40,40,51,3.3,.83),
         (4,43,34,46,47,5.13,.81),(4,27,43,34,57,3.24,.78),
         ('s',3,24,65,4.3,4.1,28,71,.91,'light')],
    497:[(3,62,24,82,30,3.84,.77),(3,31,39,40,51,3.3,.72),
         (4,48,35,51,47,5.32,.81),(4,32,44,38,56,3.5,.77),
         ('s',3,24,62,4.2,4.15,31,68,.91,'light')],
    534:[(1,93,30,116,39,5.9,.82),(2,51,47,60,57,3.7,.72)],
    537:[(1,42,26,53,37,4.4),(1,27,42,33,55,3.4),(2,27,39,33,51,3.1,.76)],
    577:[(1,63,29,57,42,5.22),(1,86,35,87,49,3.76),
         (2,74,38,77,50,4.6),(2,114,63,114,80,4.05),
         (3,94,31,93,45,3.31),(3,108,45,107,60,3.5),
         (4,85,32,79,48,3.8),(4,101,58,86,72,5.3)],
    578:[(1,56,35,67,49,5.22),(1,31,64,44,77,4.13),
         (2,79,41,88,55,4.28),(2,116,39,127,54,4.62)],
    587:[(1,51,32,64,43,4.8),(1,38,47,52,56,4.27),
         (2,36,66,46,81,4.04),(2,44,45,43,57,2.73)],
    618:[(1,50,59,59,75,4.45,.78),(2,173,56,179,74,4.67,.73),
         ('s',1,42,108,3.84,6.32,40,113,.69,'dark')],
    623:[(2,46,29,41,43,3.86),(2,102,47,100,64,6.5),
         (3,64,30,55,40,2.97),(3,140,70,130,85,3.86)],
    658:[(1,33,58,48,70,4.62),(1,25,81,37,94,4.28),
         (2,49,50,61,66,5.27,.81)],
    664:[(1,54,31,52,45,4.38,.76),(2,80,40,78,51,3.61,.81),
         ('s',1,100,38,3.74,4.02,95,40,.82,'light')],
    670:[(1,52,44,45,55,3.41),(2,98,44,86,57,5.75),
         (2,138,59,128,71,3.67)],
    683:[(1,28,51,41,62,4.61),(1,23,68,34,76,3.06),
         (2,44,43,49,57,4.18,.78)],
    719:[(2,78,40,73,53,3.77,.69),(2,91,56,85,65,2.32,.58),
         (3,59,30,53,44,3.08,.67),(4,71,39,65,49,2.78,.68)],
}
BRIDGE='        result=mix(result,bridge,front);'
INK="""    if((iris_slot==495||iris_slot==497) && (i==2||i==3)) {
        tip_fade*=1.-.80*smoothstep(.47,.83,wing)*smoothstep(.24,.52,shut);
    }
    if((iris_slot==577 && i==3)||(iris_slot==623 && i==1)) {
        float exit_side=smoothstep(.64,.93,outer)*smoothstep(.39,.83,shut);
        tip_fade*=1.-.98*exit_side;
        core*=1.-.38*exit_side;
    }
"""

# Lift the contact halo only while the measured fringe lies over a moving
# nib. Restrict this to a bright outline pixel, retaining the dark lock.
def contact(test):
    return """        if(%s) {
            float join_edge=smoothstep(.14,.28,pigment.r)*(1.-smoothstep(.64,.78,pigment.r));
            float nearness=1.-smoothstep(-.40,1.88,ink_edge/aa);
            float touch=join_edge*nearness*(1.-smoothstep(.19,.53,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.038)),touch*.88);
            result=mix(result,min(result,bridge),.28*touch);
        }
"""%test


ATLAS='    if(pigment.a<.001) {return source;}'
NAR10="""    if(iris_slot==670 && i==1) {
        float side=633.52-.59*(p.y-247.5);
        float on_lock=smoothstep(239.5,243.,p.y)*(1.-smoothstep(250.76,253.3,p.y));
        on_lock*=smoothstep(side-.84,side+.58,p.x)*(1.-smoothstep(side+6.8,side+8.4,p.x));
        vec2 tint_uv=(p+vec2(-6.37,10.79)-cg_sheet.xy)/cg_sheet.zw;
        vec3 strand=textureLod(plate,tint_uv,0.).rgb;
        float plum=smoothstep(.002,.042,pigment.r-pigment.b)*(1.-smoothstep(.40,.65,pigment.r));
        pigment.rgb=mix(pigment.rgb,strand,on_lock*plum);
    }
"""

SOFT=' if(fill.a<=.0001) {return source;}'
NAR16=""" if(iris_slot==683 && i==0) {
  float edge=155.76+.93*(p.y-234.4);
  float bridge=smoothstep(232.16,234.6,p.y)*(1.-smoothstep(236.7,238.63,p.y));
  bridge*=1.-smoothstep(edge-.79,edge+.46,p.x);
  vec2 inside=p+vec2(-2.6,.74);
  vec3 dark_strand=textureLod(plate,(inside-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,dark_strand,bridge);
 }
"""


def next_rows():
    r=makeup()
    r[-1]['after']=INK+r[-1]['after']
    r[-1]['slots']+=[495,497,577,623]
    r.append(edit([670],'basic',ATLAS,NAR10+ATLAS))
    r.append(edit([683],'soft_lids',SOFT,NAR16+SOFT))
    for name in ('paper','custom'):
        slots=[534,618]
        cond='(iris_slot==534 && i==1)||(iris_slot==618 && i==1)'
        if name=='paper':
            slots.append(537)
            cond+='||(iris_slot==537 && i==0)'
        r.append(edit(slots,name,BRIDGE,contact(cond)+BRIDGE))
    return r


def hiy(p):
    # A narrow row of the open-lash antialiasing survives between the
    # moving brush and the original reddish fold. Keep the red line.
    x,y=p.xy(2)
    bx=[80.,87.,101.,108.,120.,129.,143.,150.]
    by=[43.7,40.5,35.1,33.4,30.2,28.6,28.,28.4] if p.slot==476 else [44.,41.,36.,34.,31.,30.,29.,29.]
    offset=abs(y-np.interp(x,bx,by))
    band=ease(80.,85.,x)*(1.-ease(145.,150.,x))*(1.-ease(.88,2.46,offset))
    above=np.roll(p.work,2,axis=0)
    below=np.roll(p.work,-2,axis=0)
    ref=.54*above+.46*below
    excess=p.work[:,:,1]-ref[:,:,1]
    safe=(np.minimum(above[:,:,1],below[:,:,1])>203.)
    p.apply(2,band*safe*ease(.35,3.1,excess),ref,'arc',by)


def painted(spec):
    for p in panels(spec):
        if p.slot in (476,477):hiy(p)
        yield p


if __name__=='__main__':
    publish('r03',next_rows(),painted(FIRST|MID))
