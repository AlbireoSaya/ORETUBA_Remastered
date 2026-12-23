"""Medium and small supporting portraits, including separate story crops."""
from middle import FIRST,MID,painted,next_rows,NIB,BRIDGE,contact,ATLAS
from points import publish
from base import edit

GROUP={
    722:[(1,55,23,60,34,3.6,.65)],
    (722,55155):[(2,28,27,24,40,3.28,.72),(3,52,23,66,31,3.55,.71)],
    723:[(1,46,28,54,40,4.65,.69),(2,46,29,51,42,3.52,.72)],
    (723,56027):[(2,27,29,24,40,3.55,.72),(3,40,25,47,37,3.8,.72),
                 (4,43,27,50,37,4.28,.72),(6,34,31,29,43,3.65,.74)],
    776:[(1,120,37,106,48,4.1,.72),(2,134,73,125,86,4.66,.78)],
    777:[(1,137,49,131,62,5.6,.72),(2,92,42,84,56,4.86,.75),(2,151,85,141,98,5.2,.76)],
    782:[(1,33,46,47,55,3.58,.74),(1,25,67,38,79,4.03,.71)],
    783:[(1,27,41,40,48,3.42,.73),(1,21,63,33,74,3.42,.72)],
    784:[(1,29,37,40,44,3.52,.74),(1,21,59,34,68,3.15,.72),(3,25,63,34,71,3.42,.75)],
    857:[(1,47,29,42,43,3.34,.67),(3,74,34,68,47,4.36,.66),
         (4,54,32,39,42,3.46,.67),(4,74,44,67,52,3.11,.63)],
    (857,63776):[(2,46,25,37,34,3.04,.73),(3,70,31,64,45,4.12,.72),(4,43,25,34,34,3.25,.71)],
    861:[(1,39,89,50,105,5.54,.71),(2,52,69,61,83,4.57,.77)],
    862:[(1,43,93,54,106,4.72,.74),(2,57,70,65,85,4.73,.73),
         ('s',1,31,135,3.62,7.5,37,135,.97,'light')],
    889:[(1,45,35,55,49,4.14,.77),(2,42,41,48,56,4.01,.77),(2,26,55,34,68,3.85,.77)],
    933:[('s',1,45,50,5.25,10.6,48,46,.74,'light'),(2,110,48,97,60,4.23,.73)],
    947:[('s',1,27,69,5.35,4.57,33,68,.97,'light'),(1,24,38,35,46,3.42,.71)],
    974:[(1,20,43,27,55,3.91,.67),(4,34,25,40,34,3.11,.71),(4,23,30,28,40,2.72,.63)],
    977:[(1,30,48,44,56,4.45),(2,41,34,54,44,4.43),(4,37,42,47,55,4.65)],
    978:[(3,27,36,34,45,3.55,.63),(4,28,32,33,39,2.55,.69)],
    981:[(2,30,59,35,78,5.11,.79),(2,55,38,64,50,4.83,.77),
         (4,52,37,61,51,3.62,.83),(4,69,31,77,44,3.82,.79)],
}
for v in (720,721):
    GROUP[v]=[(1,30,48,23,65,4.26,.76),(2,41,23,48,34,4.43,.79),
              (3,41,26,51,35,3.92,.75),(4,39,29,47,41,3.83,.76)]
for v in (926,928):
    GROUP[v]=[('s',1,38,106,4.82,5.76,44,109,.98,'light'),
              (2,76,45,89,58,6.5,.78),(2,43,73,52,88,4.13,.75)]

# Follow the warm grey lock on the outer side of HIY62. Below the old
# lash all pixels of the original lock may be revealed. Across the actual
# old lash, continue the colour along the oblique line from below it.
RETURN='    return mix(source,result,pigment.a*uncover);'
HIY62="""    if((iris_slot==861||iris_slot==862) && i==1) {
        float along=p.y-149.;
        float side=362.11+.322*along-.0038*along*along;
        float margin_side=p.x-side;
        float span_side=smoothstep(-1.35,.12,margin_side)*(1.-smoothstep(5.3,7.42,margin_side));
        span_side*=smoothstep(131.4,136.15,p.y)*(1.-smoothstep(161.55,165.42,p.y));
        vec2 sample_xy=vec2(364.34+max(.0,margin_side),156.62+.16*along);
        vec3 strand=textureLod(plate,(sample_xy-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float natural=smoothstep(142.92,147.16,p.y);
        result=mix(result,mix(strand,source,natural),span_side);
    }
"""

BASIC="""    if((iris_slot==720||iris_slot==721||iris_slot==977) && i==2) {
        tip_fade*=1.-.72*smoothstep(.49,.84,wing)*smoothstep(.3,.73,shut);
    }
    if((iris_slot==926||iris_slot==928||iris_slot==947) && i==0) {
        tip_fade*=1.-.83*smoothstep(.52,.81,outer)*smoothstep(.43,.75,shut);
    }
    if(iris_slot==857 && i==1) {
        tip_fade*=1.-.81*smoothstep(.59,.89,outer)*smoothstep(.22,.72,shut);
    }
"""
AKI="""    if((iris_slot==776||iris_slot==777)&& i==1) {
        float at_lock=smoothstep(.59,.93,outer)*smoothstep(.27,.67,shut);
        tip_fade*=1.-.94*at_lock;
        core*=1.-.39*at_lock;
    }
"""


def rows():
    r=next_rows()
    basic=next(e for e in r if e['before']==NIB and 'basic.gdshader'in e['files'])
    basic['after']=BASIC+basic['after']
    basic['slots']+=[720,721,977,926,928,947,857]
    r.append(edit([861,862],'paper',RETURN,HIY62+RETURN))
    for program in ('custom','paper'):
        r.append(edit([776,777],program,NIB,AKI+NIB))
        row=next(e for e in r if e['before']==BRIDGE and program+'.gdshader'in e['files'])
        row['after']=contact('iris_slot==981 && (i==1||i==3)')+row['after']
        row['slots'].append(981)
    return r


if __name__=='__main__':
    publish('r04',rows(),painted(FIRST|MID|GROUP))
