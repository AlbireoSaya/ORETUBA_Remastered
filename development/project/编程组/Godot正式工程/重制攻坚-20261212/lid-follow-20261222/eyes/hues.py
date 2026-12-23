"""Cold glass and the short secondary pencil at the temple."""
import courses,forelocks
from positions import *

COOL="""        if(iris_slot==674) {
            // The glass makes both cheek and crease blue. Visibility
            // follows the luminance of the lit plane behind the glass.
            float glass=smoothstep(.446,.754,min(colour.r,colour.g));
            glass*=1.-smoothstep(.16,.36,abs(colour.b-colour.r));
            tint=glass*.835;
            glint*=.26;
            pen.rgb=mix(pen.rgb,vec3(.207,.237,.204),.57);
        }
"""
def secondary():
    out=[]
    def add(n,i,body):
        s=view(n,i);m=receipt(s.folder)[s.tag]['geometry']
        ref=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
        code=['    if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
              '        vec4 plane='+ref+';',
              '        vec2 loc=lf_uv*plane.xy-plane.zw;',
              body,'    }']
        head='    if(pen.a>.001) {'
        out.append(dict(files=[s.program+'.gdshader'],slots=[n],before=head,after='\n'.join(code)+'\n'+head))
    add(670,1,"""        // The short second curve points down toward the brow tail.
        float dx=loc.x-145.;
        float h=155.3+1.03*dx+.017*dx*dx;
        float a=smoothstep(131.1,138.7,loc.x)*(1.-smoothstep(152.,157.8,loc.x));
        a*=1.-smoothstep(3.46,6.38,abs(loc.y-h));
        a*=start*smoothstep(.7*radius,1.74*radius,center-y);
        if(a>.001) {
            vec2 p=vec2(136.+.15*dx,143.+.12*dx);
            vec2 q=vec2(156.+.21*dx,164.+.09*dx);
            vec3 light=textureLod(lf_art,(plane.zw+p)/plane.xy,0.).rgb;
            vec3 shade=textureLod(lf_art,(plane.zw+q)/plane.xy,0.).rgb;
            vec3 pigment=mix(light,shade,smoothstep(136.,156.,loc.x));
            colour=mix(colour,pigment,a);
        }""")
    for n,d1,d2,x0,x1 in [(964,146.82,.00645,80.,143.),(965,149.12,.00509,86.,150.)]:
        h='146.82+.00645*dx*dx' if n==964 else '149.12-.306*dx+.00509*dx*dx'
        add(n,1,"""        // The short companion is lower than the long pencil. Its
        // original ink borders a hard shadow continuing from the temple.
        float dx=loc.x-134.;
        float h="""+h+""";
        float a=smoothstep("""+forelocks.dec(x0)+','+forelocks.dec(x0+10)+""",loc.x)*(1.-smoothstep("""+forelocks.dec(x1-5)+','+forelocks.dec(x1)+""",loc.x));
        a*=1.-smoothstep(4.6,9.3,abs(loc.y-h+2.15));
        a*=smoothstep(.61,.87,colour.r)*start*smoothstep(.94*radius,1.84*radius,center-y);
        if(a>.001) {
            vec2 from=loc-vec2(16.8,25.47);
            vec3 bank=textureLod(lf_art,(plane.zw+from)/plane.xy,0.).rgb;
            float skin=smoothstep(.84,.953,bank.r);
            colour=mix(colour,bank,a*skin);
        }""")
    return out
def edits():
    before='        float strength=start*pen.a*tint*mix(1.,below.a,relax);'
    return courses.edits()+secondary()+[dict(slots=[674],files=['basic.gdshader'],before=before,after=COOL+before)]
