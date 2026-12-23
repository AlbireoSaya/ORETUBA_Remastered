"""NAR62B's real eyebrow intersects the current and the former upper pen."""
import marginal,forelocks
from positions import *

def continuous():
    before=forelocks.anchor('soft_lids')
    out=[]
    for i in (1,2):
        s=view(950,i)
        m=receipt(s.folder)[s.tag]['geometry']
        panel=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
        if i==1:
            path="""                    float d=loc.x-74.;
                    float v=loc.y-(81.48+.849*d+.009*d*d-.00038*d*d*d);
                    float gate=smoothstep(69.,74.,loc.x)*(1.-smoothstep(104.,108.,loc.x));
                    float edge=1.-smoothstep(.74,2.27,abs(v));"""
        else:
            path="""                    float d=loc.x-77.;
                    float v=loc.y-(103.17+.409*d-.003*d*d);
                    float gate=smoothstep(50.,55.,loc.x)*(1.-smoothstep(96.,101.,loc.x));
                    float edge=1.-smoothstep(.5,1.98,abs(v));"""
        body="""                if(iris_slot==950 && i=="""+str(i-1)+""") {
                    vec4 frame="""+panel+""";
                    vec2 loc=UV*frame.xy-frame.zw;
"""+path+"""
                    vec3 written=textureLod(TEXTURE,UV,0.).rgb;
                    texel.rgb=mix(texel.rgb,written,gate*edge);
                }"""
        out.append(dict(slots=[950],files=['soft_lids.gdshader'],before=before,after=before+'\n'+body))
    return out
def wipe(b):
    b.lock(950,1,(58.77,70.44,79.99,57.91,67.43,87.79,58.97,99.74),
           (99.34,104.78,82.51,92.76,98.29,94.2,82.79,106.36))
    b.area(950,2,(78.89,112.56,30.5,8.91,64.51,93.37,.528,.826))
    b.lock(950,2,(73.11,94.46,89.49,70.43,84.55,99.5,64.22,111.32),
          (97.76,110.1,92.24,90.61,100.41,107.82,80.79,120.28),
          (107.1,128.25,98.01,97.69,115.15,111.81,97.36,125.52))
def edits():
    b,j=marginal.buildall()
    wipe(b)
    return marginal.sidelocks.prior()+b.entries()+marginal.reveal.relief()+j.edits()+marginal.lashes()+continuous()