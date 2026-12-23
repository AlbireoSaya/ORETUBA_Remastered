"""Oblique marks at the temple and the narrow white rim of ASU20."""
import joins,reveal,sidelocks,forelocks
from positions import *
from collections import defaultdict

def joins_asu(b):
    b.area(186,1,(89.19,109.89,17.14,7.26,92.31,101.29,-.363,.982))
    b.area(187,1,(123.18,127.22,25.83,7.16,129.41,119.04,.116,.932))
    b.lock(187,1,
        (40.15,53.84,130.44,46.5,64.1,151.28,76.41,178.81),
        (61.89,100.92,115.89,78.51,110.35,137.83,112.13,158.43),
        (109.91,122.39,115.51,118.46,128.8,127.78,128.37,137.55))
    b.area(187,2,(79.2,120.73,35.58,7.87,81.28,109.04,.02,.87))
    b.lock(187,2,
        (33.58,42.07,113.63,38.38,46.78,136.03,46.98,155.25),
        (48.31,76.21,108.36,53.6,79.22,129.35,68.94,154.57),
        (84.73,95.59,109.,88.66,98.73,123.59,95.36,137.2))
    b.area(187,3,(87.58,98.38,22.31,8.19,82.4,90.61,-.34,.932),
           (116.14,98.32,31.17,9.72,85.77,87.62,.007,.891))
    b.lock(187,3,
        (31.71,52.5,92.01,34.71,52.48,110.66,38.58,142.31),
        (58.57,70.27,87.15,61.47,72.91,105.08,73.64,124.82),
        (92.38,106.53,83.7,97.5,111.15,96.39,108.32,115.74),
        (110.13,122.33,83.6,115.52,126.33,100.4,125.43,114.4),
        (128.41,139.35,85.27,133.06,144.3,101.74,143.9,118.67))
    for n in (198,200):
        b.area(n,1,(52.3,136.9,13.56,6.5,49.58,130.92,-.46,.971),
            (131.37,158.34,10.21,19.43,131.63,174.91,.72,.956))
        b.lock(n,1,(62.85,80.12,116.15,58.09,74.28,123.41,54.41,131.2),
            (88.45,99.42,115.32,83.79,92.24,125.6,82.64,136.57))
    for n,dx,dy in [(202,0.,0.),(204,6.,4.),(205,2.,1.)]:
        b.area(n,1,(49.65+dx,107.61+dy,9.6,5.6,44.86+dx,113.88+dy,-.26,.945),
            (105.45+dx,121.1+dy,10.2,14.22,110.67+dx,113.6+dy,.58,.941))
    # The red secondary line passes between two brown side locks here.
    b.area(232,2,(100.41,127.38,18.05,7.57,107.87,123.45,.29,.976),
        (144.72,163.77,15.71,7.82,148.95,144.05,.65,.94))
    for n in [233,234]:
        b.area(n,1,(61.17,93.39,17.09,6.27,54.77,85.07,-.46,.98))
        b.lock(n,2,(39.06,51.33,93.67,46.4,55.28,103.,53.67,113.31),
             (52.42,64.12,91.22,57.12,69.53,99.11,65.96,106.57),
             (73.15,83.03,91.8,78.45,86.58,98.44,84.12,106.79))

def scene(n,i):
    try:return view(n,i)
    except (KeyError,IndexError):
        for v in ['story33','story25','story13a']:
            path=T/'qa'/v/'lids'
            for tag,r in receipt(path).items():
                if active.get(r['name'])==n and len(r['eyes'])>=i:
                    return Shot(path,tag,i)
    raise KeyError((n,i))

class Spots:
    def __init__(self):self.rows=defaultdict(list)
    def spot(self,n,i,c,r,d,begin=.113,end=.37,rotate=0.,gain=.99):
        self.rows[n,i].append((c,r,d,(begin,end),rotate,gain))
    def edits(self):
        out=[]
        for (n,i),rows in self.rows.items():
            s=scene(n,i)
            m=receipt(s.folder)[s.tag]['geometry']
            rect=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
            code=['                if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
                  '                    vec4 atom='+rect+';',
                  '                    vec2 coord=UV*atom.xy-atom.zw;']
            for j,(c,r,d,t,rot,gain) in enumerate(rows):
                part="""                    {
                        vec2 slip=coord-CENTER;
                        slip.y-=slip.x*ANGLE;
                        float gate=(1.-smoothstep(.36,1.,length(slip/WIDTH)));
                        gate*=smoothstep(LOW,HIGH,shut)*OPACITY;
                        vec2 sample_uv=(SAMPLE+vec2(.105,.134)*slip+atom.zw)/atom.xy;
                        vec3 side=textureLod(TEXTURE,sample_uv,0.).rgb;
                        texel.rgb=mix(texel.rgb,side,gate);
                    }"""
                for a,v in dict(CENTER=c,WIDTH=r,SAMPLE=d,LOW=t[0],HIGH=t[1],ANGLE=rot,OPACITY=gain).items():
                    part=part.replace(a,forelocks.vec(v) if type(v)==tuple else forelocks.dec(v))
                code.append(part)
            code.append('                }')
            head=forelocks.anchor(s.program)
            out.append(dict(slots=[n],files=[s.program+'.gdshader'],before=head,after=head+'\n'+'\n'.join(code)))
        return out
def edges(j):
    # The small faces have separate cards in the ordinary story.
    j.spot(190,1,(61.96,67.17),(10.43,4.16),(56.42,60.93),.035,.24,-.29)
    j.spot(192,6,(78.34,76.45),(3.95,4.86),(79.58,81.91),.31,.57,.63)
    j.spot(193,2,(87.4,73.62),(4.61,3.49),(83.14,68.69),.25,.56)
    j.spot(193,3,(78.93,73.05),(5.87,4.62),(82.46,68.79),.26,.58,.36)
    j.spot(193,4,(79.77,61.54),(4.18,4.19),(84.3,56.75),.33,.71)
    j.spot(193,7,(79.96,81.16),(3.63,3.11),(86.73,79.04),.32,.57)
    for n in (195,196,197):
        j.spot(n,3,(89.75,96.07),(5.01,3.92),(90.08,102.44),.23,.53,.14)

def lashes():
    a='    float radius=max(.23,.5*width);'
    add="""    if(iris_slot==232 && i==0) {
        // The original ink narrows obliquely, to the left of the side lock.
        float flick=smoothstep(.564,.968,shut)*smoothstep(.398,.829,x);
        width*=1.-.935*flick;
    }
"""
    b='    float floor_y=mix(native_floor,lower_path,transition);'
    c="""    if(iris_slot==232 && i==0) {
        // Let the lower skin and the moving pen meet in an arc.
        float wing_lift=smoothstep(.16,.467,shut)*smoothstep(.327,.788,x);
        lower_path=mix(lower_path,center+.69*radius,wing_lift);
    }
"""
    d='        float nib_exit=smoothstep(.735,.886,shut)*smoothstep(507.7,516.3,p.x);'
    e='        float nib_exit=smoothstep(.735,.915,shut)*smoothstep(503.7,523.7,p.x);'
    return [dict(slots=[232],files=['basic.gdshader'],before=p,after=q) for p,q in [(a,add+a),(b,c+b),(d,e)]]
def buildall():
    b=reveal.polish(sidelocks.register())
    joins_asu(b)
    j=Spots();edges(j)
    return b,j
def edits():
    b,j=buildall()
    return sidelocks.prior()+b.entries()+reveal.relief()+j.edits()+lashes()