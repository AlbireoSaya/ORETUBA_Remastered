"""YY_02 only. A rigid rolled-paper contact region follows the upper hand."""
import argparse, hashlib
from evidence import MASTER, U, build, checked, sha, EXTRA_PINS, pack, dump
from subset import scope

N=214
ART='2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd'
LABEL='手握蓝色纸卷，另一只手落在纸面。'
BODY="""    if (cg_holds_paper) {
        // YY_02 only. Both lips of the roll and the curled fingers share
        // a rigid transform. Blend through the wrist, away from nose and eyes.
        vec2 tube = max(abs(p-vec2(266.,182.5))-vec2(116.,38.5), vec2(0.));
        vec2 grip = max(abs(p-vec2(263.,176.))-vec2(91.,56.),vec2(0.));
        float f = max(1.-smoothstep(3.,43.,length(tube)),
                      1.-smoothstep(3.,46.,length(grip)));
        f *= 1.-smoothstep(383.,421.,p.x);
        f *= 1.-smoothstep(345.,389.,p.x)*(1.-smoothstep(122.,151.,p.y));
        if (f>0.) {
            vec2 pivot=vec2(290.,175.);
            vec2 shift=actor_at(pivot,0)*vec2(.07,.9);
            float turn=.33*cg_gesture[0].x;
            vec2 radius=p-pivot;
            vec2 solid=shift+vec2(-radius.y,radius.x)*sin(turn)+(cos(turn)-1.)*radius;
            motion=mix(motion,solid,f);
        }
    }
"""


def activate(surface,shader):
    fields='\t_mat.set_shader_parameter(&"cg_sheet",'
    vertex='\tvec2 edge = min(UV,1.-UV)*cg_sheet.zw;'
    guard='uniform bool cg_wire;'
    assert surface.count(fields)==shader.count(vertex)==shader.count(guard)==1
    hook='\tvar holds_paper:bool=card.get("sha256","")=="'+ART+'"\n'
    hook+='\t_mat.set_shader_parameter(&"cg_holds_paper",holds_paper)\n'
    hook+='\tif holds_paper:\n\t\t_detail.reason="'+LABEL+'"\n'
    surface=surface.replace(fields,hook+fields)
    return surface,shader.replace(guard,guard+'\nuniform bool cg_holds_paper;').replace(vertex,BODY+vertex)


def sample():
    pack()
    plans,_=build()
    assert plans[N-1]['id']=='cg:yy_02' and plans[N-1]['sha256']==ART
    source=MASTER.parent
    s,t=activate(*((source/f).read_text(encoding='utf8') for f in ('surface.gd','paper.gdshader')))
    runner=scope([N]).decode('utf8').replace('if keep and tag in ["half","shut"]:', 'if keep and tag not in ["art","half","shut"]:')
    hook='\t\tawait frame(host,stage,line,"repeat",{"t":0.81},false)'
    assert runner.count(hook)==1
    runner=runner.replace(hook,"""\t\tvar moments:Dictionary={"early":.6,"before":6.6-.2,"peak":6.6,"after":6.6+.2,"later":6.6+1.75,"return":6.6}
\t\tfor label:String in moments:
\t\t\tawait frame(host,stage,line,label,{"t":moments[label]},label!="return")
\t\texpect(stamp(line,"return")==stamp(line,"peak"),mid+" return to paper pose")
"""+hook)
    return {'surface.gd':s.encode('utf8'),'paper.gdshader':t.encode('utf8'),
            'candidate.gd':runner.encode('utf8'),'selection.json':dump([[N]])}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    opts=cli.parse_args()
    folder=U/'revisions'/'05'
    if opts.write: folder.mkdir(exist_ok=True,parents=True)
    for f,a in sample().items():
        print(f,checked(folder/f,a) if opts.write else hashlib.sha256(a).hexdigest())

