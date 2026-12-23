"""Build only the material substitutions, using the installed 07 source as the base."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1] / 'eyelids-20261221/integration/r07/project/motion/events'
ALL = ['paper.gdshader', 'custom.gdshader']
CENTER = '    float center=mix(a,meet,shut)-crown*width_swing;'
RETURN = '    return mix(source,result,pigment.a*uncover);'
WET = '        float alpha=max(wet,flare)*smoothstep(.32,.88,min(source.r,source.g));'
WATER = '            result=mix(result,max(result,water),falloff*.96);'

# Positive x is the outer end of the second eye. The 75 and 87.5 percent
# knots originally reverse direction under a lock. Fit the sloping end only
# while it is moving away from that part of the open drawing.
CROWN = """    if(iris_slot==653 && i==1) {
        float flank=x-.50;
        float rim=-36.43+119.*flank-108.*flank*flank;
        a=mix(a,rim,smoothstep(.48,.69,x)*smoothstep(.0,.113,shut));
    }
"""

# The coordinates below are in the card's 800 x 600 sheet, before breathing.
# Hide the brush behind the two original locks, never behind the open lash.
# The lower lock sweeps across a white reflection and black edge. Its opaque
# mask therefore follows the contour, not a luminance key.
MASKS = """    if(iris_slot==653 && i==1) {
        float dy=p.y-210.;
        float side=435.66-.16*dy-.005*dy*dy;
        float line=smoothstep(195.,200.5,p.y)*smoothstep(side-.96,side+.72,p.x);
        float high=1.-smoothstep(185.,191.8,p.y);
        float left=422.52+.28*(p.y-175.)+.42*max(0.,p.y-184.);
        float right=429.65+.106*(p.y-175.);
        float tip=smoothstep(left-1.8,left+.12,p.x)*(1.-smoothstep(right-.1,right+1.38,p.x));
        uncover*=1.-max(line,high*tip);
    }
    if(iris_slot==1079 && i==0) {
        // The blue side fringe curves under the warm brown corner. At
        // contact the original lash is excluded by the opponent colour.
        float dy=max(0.,184.-p.y);
        float slope=max(0.,p.y-191.5);
        float side=262.54+.011*dy*dy+min(1.81*slope,5.7+.73*slope);
        float cool=smoothstep(.0,.076,source.b-source.r);
        float tail=1.-smoothstep(side+.1,side+3.6,p.x);
        float head=smoothstep(165.,170.5,p.y)*(1.-smoothstep(201.,205.,p.y));
        uncover*=1.-head*tail*cool;
    }
"""

# Keep both glints where they were painted. At contact, draw a single
# meniscus on the first eye instead of two clipped circles and a lost notch.
# Its dark portion gets water colour from just below, never from the iris.
DROPLET = """
            float contact=smoothstep(.52,.815,shut)*smoothstep(216.,225.,p.x);
            contact*=1.-smoothstep(339.,345.,p.y);
            vec2 neck=p-vec2(222.,348.55);
            vec2 oval=vec2(dot(neck,drop_axis),dot(neck,vec2(-drop_axis.y,drop_axis.x)));
            float edge=length(oval/vec2(25.07,12.60));
            float rim=1.-smoothstep(.942,1.063,edge);
            vec2 pool=vec2(p.x-.24*max(0.,p.x-235.),max(p.y,335.9));
            vec3 light=textureLod(plate,(pool-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            float clear=smoothstep(.70,.93,min(source.r,source.g));
            vec3 liquid=mix(max(source,light),source,.058+.942*clear);
            result=mix(result,mix(under_drop,liquid,rim),contact);"""


def edit(slots, before, after, files=ALL):
    return dict(slots=slots, files=files, before=before, after=after)


def initial():
    return [
        edit([653], CENTER, CROWN+CENTER),
        edit([999], WET, WET+'\n        vec3 under_drop=result;'),
        edit([999], WATER, WATER+DROPLET),
        edit([653, 1079], RETURN, MASKS+RETURN),
    ]


def emit(version, edits):
    for name in sorted({f for e in edits for f in e['files']}):
        txt = (BASE/name).read_text(encoding='utf-8')
        for e in edits:
            if name in e['files']:
                assert txt.count(e['before']) == 1, (name, e['before'])
                txt = txt.replace(e['before'], e['after'])
        assert txt.count('{') == txt.count('}')
        assert txt.count('(') == txt.count(')')
        print(name, len(txt))
    path=ROOT/version/'edits.json'
    raw=(json.dumps(edits, ensure_ascii=False, indent=2)+'\n').encode()
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        assert path.read_bytes()==raw, 'Frozen release changed'
    else:
        with path.open('xb') as f:
            f.write(raw)
    print(version, sorted({s for e in edits for s in e['slots']}), hashlib.sha256(raw).hexdigest())


if __name__ == '__main__':
    emit('r01', initial())
