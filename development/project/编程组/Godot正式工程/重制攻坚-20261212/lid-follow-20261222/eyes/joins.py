"""Rejoin severed locks with the two measured edges above and below a crossing.

Start, through and end are in the same real render as positions.view. They
move with the UV, never with the moving iris. The width at the crossing is an
independent measurement so the shape can turn before tapering.
"""
from collections import defaultdict
import hues,forelocks
from positions import *

THREAD="""// Sample the actual ink and core at the unoccluded end. Splice with
// a tangent-continuous bend at the old fold, separate for either edge.
vec3 lf_join(sampler2D art,vec3 dst,vec4 scale,vec2 p,float wait,vec3 root,vec3 through,vec3 tip) {
    vec2 q=tip.z<0.?p.yx:p;
    if(q.y<root.z || q.y>tip.y+.5 || wait<.001) {return dst;}
    float z=max(.01,through.z-root.z);
    float w=max(.01,tip.y-through.z);
    vec2 a=(through.xy-root.xy)/z;
    vec2 b=(vec2(tip.x)-through.xy)/w;
    float v=q.y-through.z;
    float r=min(min(z,w)*.69,6.4);
    float s=clamp(v/r,-1.,1.);
    float h=abs(v)<r?r*(s*s+1.)*.5:abs(v);
    vec2 edge=through.xy+(a+b)*(.5*v)+(b-a)*(.5*h);
    float d=min(q.x-edge.x,edge.y-q.x);
    if(d< -1.32) {return dst;}
    float u=clamp((q.x-edge.x)/max(.97,edge.y-edge.x),0.,1.);
    float shrink=clamp((q.y-root.z)/(tip.y-root.z),0.,1.);
    // Keep one source outline at either side as the lock comes to a point.
    float lead=mix(root.x+.16,root.y-.16,u);
    vec2 src=vec2(lead,root.z);
    vec3 pigment=textureLod(art,((tip.z<0.?src.yx:src)+scale.zw)/scale.xy,0.).rgb;
    float ink=1.-smoothstep(.0,1.43,d);
    pigment*=1.-(.074+.072*shrink)*ink*smoothstep(.0,.43,shrink);
    float mask=smoothstep(-1.09,.72,d)*smoothstep(.0,min(3.9,z*.59),q.y-root.z);
    mask*=1.-smoothstep(tip.y-.57,tip.y+.51,q.y);
    return mix(dst,pigment,mask*wait*abs(tip.z));
}
vec3 lf_under(sampler2D art,vec3 dst,vec4 scale,vec2 p,float wait,vec4 area,vec4 donor) {
    vec2 d=p-area.xy;
    d.y-=donor.z*d.x;
    float f=length(d/area.zw);
    if(f>1. || wait<.001) {return dst;}
    vec2 xy=donor.xy+vec2(.12,.17)*d;
    vec3 bank=textureLod(art,(xy+scale.zw)/scale.xy,0.).rgb;
    return mix(dst,bank,wait*(1.-smoothstep(.48,1.,f))*donor.w);
}
"""
class Locks:
    def __init__(self):self.parts=defaultdict(list)
    def lock(self,n,i,*rows,across=False):
        for row in rows:
            x0,x1,y0,a,b,c,x,y,*args=row
            assert x1>x0 and b>a and y>c>y0
            opacity=args[0] if args else .986
            if across:opacity=-opacity
            self.parts[n,i].append(('join',[(x0,x1,y0),(a,b,c),(x,y,opacity)]))
    def area(self,n,i,*rows):
        for row in rows:
            assert len(row)==8
            self.parts[n,i].append(('under',[tuple(row[:4]),tuple(row[4:])]))
    def code(self,n,i,body):self.parts[n,i].append((None,body))
    def entries(self):
        out=[]
        patches=defaultdict(list)
        for (n,i),pieces in self.parts.items():
            s=view(n,i);m=receipt(s.folder)[s.tag]['geometry']
            rect=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
            code=['    if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
                  '        vec4 panel='+rect+';',
                  '        vec2 loc=lf_uv*panel.xy-panel.zw;',
                  '        float free_top=start*smoothstep(.65*radius,1.32*radius,center-y);']
            for op,args in pieces:
                if op is None:
                    code.append(args)
                else:
                    code.append('        colour=lf_'+op+'(lf_art,colour,panel,loc,free_top,'+','.join(forelocks.vec(v) for v in args)+');')
            code.append('    }')
            patches[s.program].append((n,'\n'.join(code)))
        for name,items in patches.items():
            file=name+'.gdshader'
            head='vec4 lf_column(int row, int j, float f) {'
            out.append(dict(slots=sorted(set(n for n,code in items)),files=[file],before=head,after=THREAD+head))
            head='    if(pen.a>.001) {'
            for n,code in items:out.append(dict(slots=[n],files=[file],before=head,after=code+'\n'+head))
        return out

def first(b):
    # AI_01 is pale rose near the light. End each filament at a different
    # height. No replacement is applied to the horizontal brow.
    b.lock(175,1,
        (31.,46.1,88.1,27.8,42.92,100.3,36.72,112.3),
        (51.3,60.39,89.,47.1,55.8,99.6,45.79,115.82),
        (65.2,73.2,89.,61.36,69.1,99.4,57.04,110.07))
    b.lock(175,2,
        (42.14,46.56,93.1,45.82,49.33,102.47,52.17,112.3),
        (52.92,74.96,92.,56.94,75.69,102.93,63.59,120.05),
        (82.17,116.2,95.,86.44,112.55,115.8,99.26,135.63),
        (117.2,134.18,101.1,113.3,128.94,124.67,111.8,146.94))
    # Preserve the narrow white opening between the two rose pencils.
    b.lock(176,1,(84.28,109.45,99.76,100.8,124.47,115.61,127.76,128.81))
    b.area(176,2,(94.3,134.9,13.,6.2,88.6,130.3,-.36,.84),
        (124.46,121.5,14.85,7.47,130.61,114.68,-.13,.98),
        (148.05,121.84,16.34,5.31,131.4,115.,.004,.91))
    b.lock(176,2,
        (33.85,61.73,133.,42.25,65.12,158.3,64.41,185.17),
        (64.28,80.57,128.46,71.49,82.13,148.68,80.87,162.51),
        (91.38,111.67,118.38,95.84,112.53,134.64,110.19,151.42),
        (114.5,125.39,111.11,116.7,127.6,126.31,126.98,137.73),
        (132.32,156.93,110.4,137.19,157.97,122.18,151.23,140.3))
    # The centre of the forehead has the same light as the upper cheek.
    # Extend its actual warm shift past the old pencil, without using one
    # uniform composite colour on both sides of the cast shadow.
    b.code(178,1,"""        if(loc.x>88. && loc.x<144. && loc.y>115. && loc.y<176.) {
            float a=smoothstep(88.,98.,loc.x)*(1.-smoothstep(134.,143.,loc.x));
            a*=smoothstep(116.,126.,loc.y)*(1.-smoothstep(141.,176.,loc.y));
            vec2 probe=vec2(clamp(loc.x-1.38,94.3,135.91),114.51+.067*(loc.y-127.));
            vec3 paint=textureLod(lf_art,(panel.zw+probe)/panel.xy,0.).rgb;
            colour=mix(colour,paint,a*free_top*.979);
        }""")
    b.lock(178,1,(53.45,58.9,116.25,53.34,58.21,134.32,56.46,151.21),
        (60.3,70.71,115.41,60.6,69.82,133.56,66.23,151.21),
        (73.6,91.61,113.5,74.82,90.72,133.08,84.2,153.16),
        (139.42,147.28,122.7,140.21,147.83,140.25,142.69,158.68))
    b.area(178,2,(100.52,128.14,28.31,7.12,105.3,119.1,.06,.85),
        (148.02,139.45,25.51,9.2,140.58,119.14,.5,.9))
    b.lock(178,2,
        (38.45,46.91,121.32,34.3,41.89,139.59,27.4,164.6),
        (56.91,65.46,119.3,52.65,58.78,135.66,39.43,157.56),
        (68.64,98.63,118.02,63.18,89.07,134.61,62.77,157.41),
        (109.92,136.71,115.92,103.29,123.37,135.66,97.03,157.7),
        (141.1,166.87,118.22,129.54,147.34,139.29,124.88,162.73),
        (167.38,188.32,126.63,154.46,173.5,148.03,147.45,175.28))
    b.lock(184,1,
        (31.24,42.39,111.65,38.84,52.24,132.8,51.06,153.68),
        (46.63,77.79,111.09,53.02,80.31,126.12,75.36,146.53),
        (84.65,101.81,105.59,90.58,104.73,118.71,103.19,134.44))
    b.area(184,1,(120.2,112.5,23.71,5.42,121.09,105.05,.046,.94))
    b.area(184,2,(95.17,116.82,24.65,6.49,87.25,108.1,-.16,.9),
        (140.73,119.98,20.01,7.98,134.,107.,.29,.97))
    b.lock(184,2,
        (27.68,39.82,118.26,35.55,47.51,134.16,47.7,153.66),
        (46.01,84.61,110.18,56.24,91.5,127.09,86.12,153.67),
        (92.07,126.95,104.13,106.88,136.31,124.16,132.26,148.86),
        (141.48,177.5,113.33,154.18,179.12,135.61,174.84,153.83))

def edits():
    prior=hues.edits()
    b=Locks()
    first(b)
    old=[d for d in prior if not (d['slots'] in ([178],[184]) and 'lf_tip(' in d['after'])]
    return old+b.entries()