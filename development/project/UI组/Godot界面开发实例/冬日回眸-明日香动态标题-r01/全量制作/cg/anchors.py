"""Original 800 x 600 layout. Each member owns a pivot, articulated
regions, stationary contacts, and zero or more *visible* eyes.
Shapes use (cx,cy,rx,ry,rotation-deg=0,gain=1,rigid-core=.56).
No raster part files are created.
"""
import ast
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parent
S = P.parent
ORIGINAL = S / 'project'
CATALOG = P / 'catalog/cg.jsonl'
OUT = P / 'project/motion/cg'
ROOT = next(p for p in HERE.parents if (p / 'Galgame.md').is_file())

# Use only the numeric charts in the approved study. Never execute GDScript.
def read_chart(path, key):
    source = (ORIGINAL / path).read_text('utf-8-sig').split('const ' + key + ' := ', 1)[1]
    source = re.sub(r"Vector[234]\(([^)]+)\)", r"[\1]", source)
    return ast.literal_eval(source)


def member(neck, head, coat, *, arm=(), pin=(), lock=(), cuts=(), axis=(0,-1),
           gain=1, roll=.76, bias=.38, phase=None, tag=''):
    return dict(neck=list(neck), axis=list(axis), gain=gain, roll=roll, bias=bias, phase=phase,
                head=list(head), coat=list(coat), arm=list(arm), pin=list(pin), lock=list(lock),
                cuts=list(cuts), tag=tag, eyes=[])


def approved_bodies():
    result = {}
    text = (ORIGINAL / 'routes/body/anatomy.gd').read_text('utf-8-sig')
    for scene, script in re.findall(r'static func _(\w+)\(\) -> Array:\s+(.*?)return \[[^\]]+\]',text,re.S):
        defs = {}
        for var, txt in re.findall(r'var (\w+) := Person.oval\(([^)]*)\)', script):
            defs[var] = ast.literal_eval('[' + txt + ']')
        actors = []
        for var, value in re.findall(r'var (\w+) := Person.new\((.*)\)',script):
            neck, _, axis, gain, roll, bias, *offset = ast.literal_eval(
                '[' + re.sub(r'Vector2\(([^)]*)\)',r'[\1]', value.replace('Vector2.ZERO','[0,0]')) + ']')
            person = member(neck, [], [], axis=axis, gain=gain, roll=roll, bias=bias,
                            phase=offset[0] if offset else None,tag=var)
            for key, arr in re.findall(re.escape(var) + r'\.(\w+) = \[(.*?)\]', script, re.S):
                key = {'skull':'head','limb':'arm'}.get(key,key)
                raw = re.sub(r'(?:Person\.oval|Vector4)\(([^)]*)\)', r'[\1]',arr)
                for label, points in defs.items():
                    raw = re.sub(r'\b'+label+r'\b',repr(points),raw)
                person[key] = ast.literal_eval('[' + raw + ']')
            actors.append(person)
        result[scene] = actors
    assert len(result)==12 and sum(map(len,result.values()))==16
    return result


def approved_locks():
    # Compress one control section around each marked ribbon/strand's
    # strongest excursion. Keep the local winding angle and free edge.
    panels = read_chart('routes/locks/guide.gd', 'PANELS')
    result = {}
    for scene, specs in panels.items():
        sx, sy = ((800/1934,600/1450) if scene.startswith('ai_') else
                  (800/967,600/725) if scene.startswith('mis') else (1.,1.))
        shapes = []
        for direction, mode, phase, sections in specs:
            cross = direction.lower() == 'x'
            centers = []
            for values in sections:
                along, left, *other = values
                if len(values)==4:
                    right, delta = other
                else:
                    right, delta = values[-1],max(values[3:-1:2],key=abs)
                mid = .5 * (left+right)
                x, y = (mid,along) if cross else (along,mid)
                centers.append((x*sx, y*sy, abs(right-left)*(sx if cross else sy),
                                abs(delta)*(sx if cross else sy)))
            top = max(range(len(centers)), key=lambda k:centers[k][3])
            x, y, span, delta = centers[top]
            a, b = centers[max(top-1,0)], centers[min(top+1,len(centers)-1)]
            d = math.dist(a[:2],b[:2])
            tilt = math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
            if delta > .07 and d > .2:
                shapes.append([round(x,2),round(y,2),round(max(13,min(75,.74*d)),2),
                               round(max(10,.63*span+6),2),round(tilt,2),round(min(1,delta*.22),3),.28])
        result[scene] = shapes
    return result


def original_eyes():
    charts = read_chart('routes/eyes/traces.gd', 'DATA')
    result = {}
    for scene, c in charts.items():
        # Keep the angle and coordinates of the source chart. Body and hair
        # can transfer between expressions. Eyelids cannot.
        scene=c.get('open',scene)
        x, y, ox, oy = c['frame']
        a = c['angle']
        px = x - ox*math.cos(a) + oy*math.sin(a)
        py = y - ox*math.sin(a) - oy*math.cos(a)
        result[scene] = [dict(origin=[round(px*800/1934,6),round(py*600/1450,6)],angle=a,
                         factor=round(600/1450,8), style=c['style'], line=e['line'],
                         iris=e['iris'], weight=e['lid'], side=e['sign']) for e in c['eyes']]
    return result


def original():
    bodies = approved_bodies()
    locks = approved_locks()
    eyes = original_eyes()
    for scene, people in bodies.items():
        people[0]['lock'] = locks[scene]
        people[0]['eyes'] = eyes.get(scene,[])
    # The neck, waist, grip and scarf ends come from pose/pose.gd and
    # pose/summer_pose.gd. The adjacent lamps and sky stay out of the mesh.
    bodies['asu20'] = [member((445,321), [(536,164,225,245,12,1,.68),(490,250,155,121,-16,1,.73)],
        [(386,361,228,173,14),(309,443,166,194,-21),(500,385,119,174,-18)],
        arm=[(458,473,71,164,-1,.84)], lock=[(660,269,80,37,-66),(458,520,67,33,92,.7),
            (671,140,69,29,75,.6)], pin=[(285,99,80,72),(695,394,60,180)],
        cuts=[(1,0,125,80),(-1,0,-775,77)], axis=(.36,-.94),tag='scarf')]
    bodies['asu21'] = [member((269,189),[(230,104,156,111,-9,1,.7),(287,82,127,81,0,1,.67)],
        [(288,204,121,100,-19),(240,226,80,85)],arm=[(232,288,66,120,13,.8),
        (195,424,57,160,17,.57),(365,109,102,39,37,.96),(367,157,104,36,-7,.76)],
        pin=[(98,209,88,41),(401,290,73,92)],lock=[(483,89,83,27,10),(469,131,68,26,18),
        (194,176,49,20,7,.7)],axis=(-.31,-.95),gain=.92,tag='hat')]
    return bodies

