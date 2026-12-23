"""Recompose the seven-file event-only delta from the frozen gallery02 export."""
from pathlib import Path
import json,os,sys,re,hashlib
from collections import Counter
p=Path(__file__).resolve().parent
root=next(v for v in p.parents if (v/'Galgame.md').is_file())
Y=p.parents[1]
o=root/'临时/Wingless-CGBreath-20261220/motion'
os.environ['TMP']=os.environ['TEMP']=str(o)
sys.dont_write_bytecode=True
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
def sha(b):return hashlib.sha256(b).hexdigest()
pack=(root/'临时/Wingless-Gallery-20261220/release/preview10/Wingless.pck').read_bytes()
assert sha(pack)=='ee3da3d4bde423151a3f83be020f01bd94bb0460a60d211aab50b6692a32d5de'
base=parse(pack)
def text(n):return base['motion/events/'+n].decode('utf8')
def swap(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def splice(s,a,b,value):
    i=s.index(a);j=s.index(b,i)
    return s[:i]+value+s[j:]
idx=json.loads(text('index.json'))['items']
links=json.loads(text('links.json'))
import math
import numpy as np
RESTRICT = {
 'cg:ai_07':[(280,142,479,312)],
 'cg:cg_ai_02':[(278,271,414,445)],
 'cg:e_ai_02':[(278,271,414,445)],
 'cg:yy_02':[(120,90,410,275)]
}
def layout(key,card):
    # p = sheet.xy + UV * sheet.zw. Each active vertex can affect an
    # adjacent triangle spanning at most hypot(5,5) sheet units.
    placements = [v['rect'] for name in ('story','gallery') for v in links[name].values() if v['id']==key]
    assert placements
    people=card['people']
    discs=[]
    for actor in people:
        if not actor['coat']:
            discs.append([0,0,0])
            continue
        def gap(z):
            cx,cy,w,h,angle=z[:5]
            c=math.cos(math.radians(angle));s=math.sin(math.radians(angle))
            # The ellipse gauge is 1/min(w,h) Lipschitz. Convert its
            # normalized distance to a lower bound on distance in pixels.
            d=np.hypot(((x-cx)*c+(y-cy)*s)/w,((y-cy)*c-(x-cx)*s)/h)
            # A supporting tangent through the ray/ellipse intersection
            # bounds the outside distance even for narrow oblique sleeves.
            a=((x-cx)*c+(y-cy)*s)/w**2
            b=((y-cy)*c-(x-cx)*s)/h**2
            return d,min(w,h),d/np.maximum(1e-10,np.hypot(a,b))
        x,y=np.mgrid[0:801:4,0:601:4]
        safe=np.full(x.shape,-1.)
        for z in actor['coat']:
            d,m,outside=gap(z)
            safe=np.maximum(safe,(.76-d)*m)
        valid=safe>19
        x=x[valid];y=y[valid];safe=safe[valid]
        if not x.size:
            discs.append([0,0,0])
            continue
        for left,top,w,h in {tuple(b) for b in placements}:
            safe=np.minimum(safe,np.minimum.reduce([x-left,left+w-x,y-top,top+h-y]))
        for peer in people:
            for part in ['head','arm','pin','lock']:
                for z in peer.get(part,[]):
                    d,m,outside=gap(z)
                    safe=np.minimum(safe,(d-1.)*outside)
            for eye in peer['eyes']:
                cx,cy=eye['origin']
                span=max(abs(eye['lo']),abs(eye['hi']))*eye['factor']
                safe=np.minimum(safe,np.hypot(x-cx,y-cy)-max(22,1.45*span))
        for nx,ny,start,span in actor['cuts']:
            safe=np.minimum(safe,(x*nx+y*ny-start-span)/math.hypot(nx,ny))
        for left,top,right,bottom in RESTRICT.get(key,[]):
            safe=np.minimum(safe,np.hypot(np.maximum(0,np.maximum(left-x,x-right)),np.maximum(0,np.maximum(top-y,y-bottom))))
        for cx,cy,radius in discs:
            if radius:
                safe=np.minimum(safe,np.hypot(x-cx,y-cy)-radius-9)
        j=int(np.argmax(safe))
        radius=min(90,math.floor(safe[j]-9))
        discs.append([int(x[j]),int(y[j]),radius] if radius>=14 else [0,0,0])
    return discs
poses={k:layout(k,z) for k,z in idx.items() if z['mode']=='motion'}
quiet={k for k,data in poses.items() if not any(a[2] for a in data)}
static={k for k in quiet if not any(a['eyes'] for a in idx[k]['people'])}

# Explicitly bounded interiors on the two reported drawings. Keep the
# foreground head completely out of AI_02's smaller projected sheet.
poses['cg:ai_07']=[[362,380,21],[0,0,0]]
poses['cg:cg_ai_02']=[[550,390,15],[0,0,0]]
poses['cg:e_ai_02']=[[550,390,15],[0,0,0]]
assert quiet=={k for k,data in poses.items() if not any(a[2] for a in data)}
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
rest=compact({idx[k]['sha256']:v for k,v in poses.items()})
out={}
shader="""// cg_pulse encodes the approved interior centre, inverse squared
// radius and signed lift in sheet units. The one-ring mesh footprint
// has been subtracted from every approved region. No adjacent actors
// can contribute to the same triangle. The eye passes use unchanged UV.
void vertex() {
    vec2 p = cg_sheet.xy + UV * cg_sheet.zw;
    vec2 motion = vec2(0.0);
    for (int i=0; i<cg_cast_size; i++) {
        vec4 core = cg_pulse[i];
        vec2 q = p - core.xy;
        float falloff = 1.0 - dot(q,q)*core.z;
        if (core.z>0.0 && falloff>0.0) {
            vec2 axis = cg_gesture[i].xy / cg_sheet.zw;
            vec2 projected = (CANVAS_MATRIX * (MODEL_MATRIX * vec4(axis,0.0,0.0))).xy;
            float limit = min(1.0, 2.2 / max(length(projected),0.001));
            motion = axis * (core.w * limit * falloff * falloff * falloff);
            break;
        }
    }
    VERTEX += motion;
    cg_affected = min(1.0,length(motion*cg_sheet.zw)*10.0);
}
"""
surface=text('surface.gd')
contract=text('contract.gd')
for path in ['plain.gdshader','basic.gdshader','custom.gdshader','paper.gdshader']:
    old=text(path)
    end=old.index('\n}',old.index('cg_affected ='))+2
    revised=old[:old.index('float field_at(')]+shader+old[end:]
    assert revised.split('void fragment()')[1]==old.split('void fragment()')[1]
    out[path]=revised
    if path.startswith('paper'):
        contract=swap(contract,sha(old.encode()),sha(revised.encode()))
    else:
        surface=swap(surface,sha(old.encode()),sha(revised.encode()))
surface=swap(surface,'const COLS := 161','const REST := '+rest+'\nvar _cores: Array = []\nvar _fixed := false\nconst COLS := 161')
surface=swap(surface,'\tvar pose: Array = card.get("people",[])','''\tvar pose: Array = card.get("people",[])
\t_cores = REST.get(card.get("sha256",""),[])
\t_fixed = card.get("fixed_expression",false) == true
\tif _cores.size() != pose.size():
\t\treturn''')
surface=splice(surface,'static func _lift(', 'static func _lid(','''# Keep each person's phase but slow the old cycle. The sine has no
# abrupt inhale, pause, shoulder recoil, or discontinuity at the wrap.
static func _lift(t: float, period: float, phase: float) -> float:
\treturn sin(TAU * (t / (period + 1.1) + phase))

''')
surface=splice(surface,'\t\tvar neck_lag :=','\t\tvar interval :=','''\t\tvar zone: Array = _cores[i]
\t\tvar radius := float(zone[2])
\t\tvar axis := Vector2(p.axis[0],p.axis[1]).normalized()
\t\tvar lead := _lift(t,period,phase)
\t\tif state.has("breath"):
\t\t\tlead = clampf(float(state.breath),-1.,1.)
\t\t# Shorter spans must also have shallower gradients.
\t\tvar lift := lead * minf(.1,radius*.003)
''')
surface=splice(surface,'\t\t_blink[i] = clampf','\t_mat.set_shader_parameter(&"cg_pulse"','''\t\t_blink[i] = 0.0 if _fixed or p.get("eyes",[]).is_empty() else clampf(float(state.get("closure",close)),0.,1.)
\t\t_tempo[i] = Vector4(zone[0],zone[1],1.0 / (radius*radius) if radius>0.0 else 0.0,lift)
\t\t_gesture[i] = Vector4(axis.x,axis.y,0.0,_blink[i])
''')
surface=swap(surface,'{"shoulder":v.x,"neck":v.y,"arm":v.z,"closure":_blink[i]}','{"shoulder":v.w,"neck":0.0,"arm":0.0,"closure":_blink[i]}')
contract=swap(contract,sha(base['motion/events/surface.gd']),sha(surface.encode()))
contract+='\n# A drawing can have a registration for eyes but no safe body interior.\nconst BLINK_ONLY := '+compact(dict.fromkeys(quiet,True))+'\n'
events=base['motion/events.gd'].decode('utf8')
events=swap(events,'if entry.is_empty() or not _same(req,entry.request)', 'if not _moves(entry) or not _same(req,entry.request)')
events=swap(events,'static func _gallery_entry(','''static func _moves(entry: Dictionary) -> bool:
\treturn not entry.is_empty() and (entry.mode == "motion" or not Contract.BLINK_ONLY.has(entry.id))

static func _gallery_entry(''')
events=swap(events,'if entry.is_empty() or entry.kind != row.get("kind")','if not _moves(entry) or entry.kind != row.get("kind")')
out.update({'contract.gd':contract,'surface.gd':surface})
delta={'motion/events/'+key:val.encode('utf-8') for key,val in out.items()}
delta['motion/events.gd']=events.encode()
hashes={}
for n,b in delta.items():
    target=p/'project'/n
    hashes[n]=sha(b)
    if '--write' in sys.argv:
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_bytes(b)
    assert target.read_bytes()==b
print(compact(hashes))
print('quiet',sorted(quiet))
print('profiles',Counter(bool(d[2]) for v in poses.values() for d in v))
