"""First group of measured tip tapers. Points use each QA eye's own frame."""
from points import panels,publish
from base import edit
from residue import adjustments

# eye, visible attachment point, end, half width, colour pressure
FIRST={
    11:[(1,62,29,49,35,4.3,.88),(1,87,34,79,47,3.8),(2,69,38,56,47,4.7),
        (2,89,54,76,63,4.55),(2,94,76,81,85,4.25)],
    12:[(1,23,46,36,57,4.4),(2,75,27,82,38,4.05,.78)],
    16:[(1,76,37,62,47,5.45),(1,86,58,82,72,3.25),(2,91,48,78,55,2.9)],
    17:[(1,69,39,57,52,4.7),(1,81,56,70,69,3.95)],
    175:[(1,36,30,30,40,2.75,.64),(2,48,30,45,43,3.2,.67),
         (2,80,43,83,58,4.6,.64),(2,98,57,93,71,3.4,.65)],
    178:[(2,91,30,78,42,3.25,.68),(2,118,37,105,51,4.1,.67),
         (2,137,53,126,66,4.3,.73),(2,157,63,145,78,3.32,.69)],
    202:[(1,44,24,35,35,3.35),(2,57,30,44,37,3.7),
         (2,70,40,56,48,3.8),(2,87,53,75,61,2.7)],
    204:[(1,50,24,40,35,3.2),(2,62,33,50,42,3.55),
         (2,79,44,66,52,3.55),(2,92,57,82,65,2.6)],
    205:[(1,44,21,33,30,3.0),(2,48,29,37,36,2.8),
         (2,65,36,50,43,3.4),(2,79,50,68,57,2.4)],
    232:[(1,151,56,136,69,6.6),(2,107,51,96,63,5.6),(2,127,64,115,75,4.25)]
}
for pose in (18,19,20,21):
    FIRST[pose]=[(1,76,42,68,53,3.15),(2,72,31,59,41,3.51),
                 (2,81,44,69,53,4.35),(2,91,68,75,77,4.65)]


NIB='    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);'
FIRST_NIB="""    if((iris_slot==16||iris_slot==17||iris_slot==202||iris_slot==204||iris_slot==205) && i==1) {
        float nib_exit=smoothstep(.22,.48,shut)*smoothstep(.48,.82,outer);
        tip_fade*=1.-.89*nib_exit;
    }
    if((iris_slot==18||iris_slot==19||iris_slot==20||iris_slot==21||iris_slot==175) && i==1) {
        float nib_exit=smoothstep(.18,.42,shut)*smoothstep(.62,.94,outer);
        tip_fade*=1.-.92*nib_exit;
        core*=1.-.47*nib_exit;
    }
    if(iris_slot==232 && i==0) {
        float nib_exit=smoothstep(.735,.886,shut)*smoothstep(507.7,516.3,p.x);
        tip_fade*=1.-nib_exit;
        core*=1.-nib_exit;
    }
    if(iris_slot==232 && i==1) {
        tip_fade*=1.-.94*smoothstep(.59,.81,outer)*smoothstep(.53,.78,shut);
    }
"""


def makeup():
    rows=adjustments()
    rows.append(edit([16,17,18,19,20,21,175,202,204,205,232],'basic',NIB,FIRST_NIB+NIB))
    return rows


if __name__=='__main__':
    publish('r02',makeup(),panels(FIRST))
