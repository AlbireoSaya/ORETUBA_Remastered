"""Last thirteen gallery masks in the 64-card foreground set."""
from group import FIRST,MID,GROUP,painted,rows,NIB,BRIDGE,contact,ATLAS,RETURN
from points import publish,ease
from base import edit
import numpy as np

LAST={
    991:[(2,109,41,96,53,3.25,.79),(2,119,48,111,60,3.57,.72),
         ('s',2,133,91,4.65,5.66,130,83,.79,'middle')],
    992:[(2,108,44,90,56,5.55,.77),
         ('s',2,140,98,4.55,5.18,139,90,.82,'dark')],
    994:[(2,83,38,73,56,5.7,.83),(2,66,24,60,36,3.25,.69)],
    1084:[(2,43,47,55,57,4.75,.78),(2,56,34,67,43,4.31,.81),
          (2,65,27,78,34,3.6,.75)],
    1085:[(2,57,21,49,30,3.05,.72)],
    1088:[(2,57,22,49,32,3.14,.72)],
    1095:[('s',1,77,35,10.91,4.42,83,40,.99,'light'),
          ('s',1,81,34,6.4,4.66,85,37,.99,'light'),
          (1,86,28,93,38,5.42,.91),(1,56,46,63,60,5.1,.80),
          (1,37,67,52,79,4.98,.76)],
    1096:[(1,27,26,32,35,2.66,.74),(1,63,23,69,32,3.17,.82),
          (2,68,23,65,32,2.33,.76),(2,55,21,52,30,2.2,.66)],
    1132:[(2,28,49,44,57,4.73,.76),(2,30,40,37,48,3.93,.87),
          (2,42,39,58,50,5.07,.84),(2,58,31,66,44,4.78,.72)],
    1142:[('s',1,131,42,4.42,6.97,131,47,.98,'light'),
          ('s',1,130,37,3.69,4.0,132,41,.98,'light'),
          (1,120,38,125,50,4.7,.67),(3,54,29,62,40,3.91,.77)],
}
for s in (986,987,988):
    LAST[s]=[(2,76,39,61,49,4.24,.84),(2,91,51,76,60,3.73,.81),
             (2,102,63,95,74,3.12,.72)]
AI31="""    if((iris_slot==986||iris_slot==987||iris_slot==988) && i==1) {
        float end_lash=smoothstep(.47,.86,outer)*smoothstep(.15,.53,shut);
        tip_fade*=1.-.94*end_lash;
        core*=1.-.39*end_lash;
    }
"""

def end_rows():
    r=rows()
    from middle import SOFT,NAR16
    soft=next(e for e in r if e['before']==SOFT)
    soft['before']='  fill.rgb=mix(fill.rgb,backing,remove_tip);\n }'
    soft['after']=soft['before']+'\n'+NAR16.rstrip()
    line=next(e for e in r if e['before']==NIB and 'basic.gdshader'in e['files'])
    line['slots']+=[986,987,988]
    line['after']=AI31+line['after']
    return r


def calibrated(spec):
    for p in painted(spec):
        if p.slot in (1085,1088):
            # Extend the original cool dark stripe through the soft join
            # between the two grey values. No contact with the cheek.
            x,y=p.xy(2)
            yy=y+(1 if p.slot==1088 else 0)
            contour=108.3-.63*(yy-76.)
            dist=x-contour
            active=ease(58.,68.,yy)*(1.-ease(88.,97.,yy))
            span=active*(1.-ease(.66,2.96,abs(dist-2.75)))
            v=p.colour(2,108,77,mode='dark')
            span=span*ease(54.,94.,p.work[:,:,0])*(1.-ease(147.,174.,p.work[:,:,0]))
            p.apply(2,span*.58,v,'lock',(108.3,-.63,2.75))
        yield p

if __name__=='__main__':
    publish('r05',end_rows(),calibrated(FIRST|MID|GROUP|LAST))
