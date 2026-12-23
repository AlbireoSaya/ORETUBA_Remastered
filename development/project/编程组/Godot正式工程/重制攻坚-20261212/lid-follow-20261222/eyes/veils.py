"""Fine points in the navy-haired pair and the slanted dark locks."""
from positions import *
import horizon,marginal,brow,forelocks
from collections import defaultdict

def safe(n,i,x,y,lim=9):
    s=view(n,i)
    m=(s.frames[0,:,:,0]>238)&(s.frames[0,:,:,1]>159)
    d=m.astype(float)
    for _ in range(5):
        m=np.logical_and.reduce([np.roll(m,(dy,dx),axis=(0,1)) for dy,dx in [(0,0),(0,1),(0,-1),(1,0),(-1,0)]])
        d+=m
    gy,gx=np.indices(d.shape)
    score=d-np.hypot(gx-x,gy-y)*(.971/lim)
    a,b=np.unravel_index(np.argmax(score),d.shape)
    assert d[a,b]>=3.9,(n,i,int(b),int(a))
    return float(b),float(a)
def patch_of_skin(b,n,i,x,y,rx,ry,angle=0.,gain=.978,dx=0.,dy=-5.):
    p=safe(n,i,x+dx,y+dy)
    b.area(n,i,(x,y,rx,ry,*p,angle,gain))

class Surface:
    # Final narrow silhouette, for an original lock demonstrably continuous
    # to both sides of the eye opaquely and in the very same colour.
    def __init__(self):self.masks=defaultdict(list)
    def stay(self,n,i,x0,x1,y0,y1,curve=0.,span=3.2,cut=.672):
        self.masks[n,i].append(((x0,x1,y0,y1),(curve,span,cut)))
    def edits(self):
        out=[]
        for (n,i),rows in self.masks.items():
            s=view(n,i)
            m=receipt(s.folder)[s.tag]['geometry']
            panel=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
            code=['                if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
                  '                    vec4 origin_scale='+panel+';',
                  '                    vec2 p_screen=UV*origin_scale.xy-origin_scale.zw;',
                  '                    vec3 natural=textureLod(TEXTURE,UV,0.).rgb;']
            for path,controls in rows:
                code.append("""                    {
                        vec4 route="""+forelocks.vec(path)+""";
                        vec3 paint="""+forelocks.vec(controls)+""";
                        float v=clamp((p_screen.y-route.z)/(route.w-route.z),0.,1.);
                        float h=mix(route.x,route.y,v)+4.*v*(1.-v)*paint.x;
                        float w=paint.y;
                        float bridge=smoothstep(.0,.231,v)*(1.-smoothstep(.8,1.,v));
                        bridge*=1.-smoothstep(w*.54,w,abs(p_screen.x-h));
                        bridge*=1.-smoothstep(paint.z-.137,paint.z+.11,natural.r);
                        texel.rgb=mix(texel.rgb,natural,bridge*smoothstep(.001,.088,shut));
                    }""")
            code.append('                }')
            head=forelocks.anchor(s.program)
            out.append(dict(slots=[n],files=[s.program+'.gdshader'],before=head,after=head+'\n'+'\n'.join(code)))
        return out

def navy(b,j,v):
    # The inner gap of the large close-up stays pink, keeping the original
    # thickness of the two foreground locks as they cross its upper edge.
    b.parts[232,2]=[]
    b.area(232,2,(103.6,126.61,13.39,5.7,107.41,119.75,.327,.932))
    b.lock(232,2,(95.39,108.79,116.13,85.53,97.11,127.59,82.75,144.16),
           (117.6,130.02,118.08,103.36,118.91,132.89,99.56,147.39),
           (136.88,166.53,119.72,122.58,149.74,139.1,114.39,166.66),
           (161.93,182.12,135.22,144.88,166.47,152.53,133.37,176.18))
    # The long hair on the right of the KIN04 portrait is already painted.
    # Restrict restoration to the terminal part, away from the travelling
    # upper eyelash, retaining the separate shadow near the pupil.
    v.stay(543,1,132.33,131.18,130.28,160.31,-.5,4.43,.718)
    for n,dx,dy in [(541,0,0),(542,2.,3.29),(544,2.,5.55)]:
        b.lock(n,1,(80.1+dx,104.41+dx,104.3+dy,81.45+dx,98.29+dx,118.1+dy,87.43+dx,134.06+dy),
               (112.91+dx,119.72+dx,103.2+dy,109.97+dx,116.67+dx,115.8+dy,106.65+dx,129.23+dy))
        patch_of_skin(b,n,1,120.22+dx,120.74+dy,10.17,5.43,.47,.91)
    patch_of_skin(b,543,1,107.39,112.52,22.75,5.99,.44,.97)
    patch_of_skin(b,543,1,124.97,124.42,9.62,6.25,.87,.966)
    b.lock(543,1,(75.14,94.92,92.73,79.84,90.46,104.07,80.25,115.14),
           (108.07,112.18,89.2,105.93,108.99,100.72,105.39,110.43))
    v.stay(543,2,126.45,114.67,173.44,188.68,-.33,3.2,.794)
    for n,dx in [(546,0.),(547,-11.)]:
        v.stay(n,1,158.36+dx,154.29+dx,157.32,194.,-.32,3.51,.75)
        b.lock(n,1,(118.3+dx,127.33+dx,128.9,116.91+dx,124.12+dx,140.06,115.89+dx,154.42),
               (130.92+dx,157.93+dx,136.8,128.05+dx,142.9+dx,152.31,134.26+dx,174.66))
        b.lock(n,2,(138.09+dx*.18,155.96+dx*.18,138.26,136.01+dx*.18,149.26+dx*.18,156.13,134.82+dx*.18,181.84))
    patch_of_skin(b,550,1,149.46,161.36,9.12,16.86,.274,.92,-12.,-21.)
    patch_of_skin(b,550,2,81.79,132.66,21.67,9.85,.15,.965)
    b.lock(550,2,(80.73,86.78,118.51,80.16,83.62,130.09,80.61,143.33))
    patch_of_skin(b,552,1,70.87,119.,9.65,5.54,.01,.933)
    patch_of_skin(b,552,2,70.,154.38,19.88,7.25,-.154,.977)
    patch_of_skin(b,552,2,138.95,191.88,9.13,12.32,1.19,.86,-7.,-12.)
    b.lock(587,2,(37.31,50.18,115.37,52.24,66.27,137.83,63.64,149.81),
           (47.51,61.91,112.22,64.12,78.75,131.24,76.81,144.12),
           (58.57,75.03,109.81,74.83,87.99,125.33,89.62,138.67),
           (75.07,92.92,108.52,87.98,101.77,119.84,103.32,132.92))
    # KOB14's outer cheek edge descends to the existing long side lock.
    v.stay(577,4,134.76,124.37,152.68,178.59,-1.29,4.43,.752)
    for n,dy in [(910,0.),(911,-4.7)]:
        b.lock(n,2,(33.76,58.37,108.+dy,52.03,63.91,130.+dy,66.98,147.82+dy),
             (61.41,72.26,98.4+dy,70.52,78.46,116.1+dy,82.65,132.91+dy))

def buildall():
    b,j=horizon.buildall()
    v=Surface()
    navy(b,j,v)
    return b,j,v

def compose(b,j,v):
    old=horizon.compose(b,j)+v.edits()
    return [d for d in old if not (d['slots']==[232] and 'lf_tip(' in d['after'] and '&& i==1' in d['after'])]
def edits():return compose(*buildall())