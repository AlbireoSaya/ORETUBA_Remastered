"""Local secondary-stroke handling. Do this before the moving crease pass."""
from traces import *
import forelocks,blend

def strokes():
    blocks=[]
    def add(files,slots,code):
        block='    if(pen.a>.001) {'
        blocks.append(dict(files=[s+'.gdshader' for s in files],slots=slots,before=block,after=code+'\n'+block))
    add(['paper','custom'],[652,653],'''    if((iris_slot==652 || iris_slot==653) && i==0) {
        vec2 loc=lf_uv*vec2(1440.563,1080.)-vec2(391.781,291.5);
        float x0=loc.x-95.;
        float yy=148.7-.509*x0+.00917*x0*x0;
        float gate=smoothstep(74.,84.,loc.x)*(1.-smoothstep(111.,122.,loc.x));
        gate*=1.-smoothstep(1.71,4.13,abs(loc.y-yy));
        if(gate>.001) {
            vec2 uv=lf_uv-vec2(7.9,17.3)/vec2(1440.563,1080.);
            vec3 fill=textureLod(lf_art,uv,0.).rgb;
            float light=smoothstep(.609,.829,colour.r);
            colour=mix(colour,fill,gate*light*start);
        }
    }''')
    add(['paper'],[491],'''    if(iris_slot==491) {
        vec2 base=i==0?vec2(344.781,257.5):vec2(661.781,203.5);
        vec2 loc=lf_uv*vec2(1440.563,1080.)-base;
        float x0=loc.x-(i==0?182.:93.);
        float yy=i==0?145.92+.00713*x0*x0:155.58+.00626*x0*x0;
        float extent=i==0?2.69:2.74;
        float gate=i==0?smoothstep(148.,164.,loc.x)*(1.-smoothstep(202.,220.,loc.x))
                       :smoothstep(61.,78.,loc.x)*(1.-smoothstep(116.,131.,loc.x));
        gate*=1.-smoothstep(extent,extent+2.24,abs(loc.y-yy));
        if(gate>.001) {
            vec2 uv=lf_uv-(i==0?vec2(9.1,23.8):vec2(-8.05,34.8))/vec2(1440.563,1080.);
            vec3 fill=textureLod(lf_art,uv,0.).rgb;
            float away=smoothstep(.73*w,2.1*w,center-y);
            colour=mix(colour,fill,away*gate*start);
        }
    }''')
    add(['live'],[1143],'''    if(i==1) {
        // Pose registration includes the centre actor's fixed-frame rise.
        vec2 loc=lf_uv*vec2(1440.563,1080.)-vec2(773.437,324.439);
        float v=loc.y-135.;
        float xx=122.+.73*v-.0103*v*v;
        float gate=smoothstep(118.,133.,loc.y)*(1.-smoothstep(168.,175.,loc.y));
        gate*=1.-smoothstep(5.4,13.4,abs(loc.x-xx));
        gate*=1.-smoothstep(303.,310.,loc.x+loc.y);
        if(gate>.001) {
            vec3 lit=textureLod(lf_art,(vec2(773.437,324.439)+vec2(146.47,135.54))/vec2(1440.563,1080.),0.).rgb;
            vec3 shade=vec3(.978,.858,.816)+vec3(-.00017,-.00051,-.00022)*(loc.x-121.);
            float fit=smoothstep(-9.,10.,loc.x-xx);
            vec3 cheeks=mix(shade,lit,fit);
            float skin=smoothstep(.64,.836,colour.r)*smoothstep(.84*w,2.1*w,center-y);
            colour=mix(colour,cheeks,gate*skin*start);
        }
    }''')
    return blocks
def revised():
    g=forelocks.hairs()
    g.rows[663,1,1]=[]
    g.touch(663,1,(85.2,33.24),(5.,4.21),(94.69,48.4),.11,.465,1)
    g.tip(951,1,81.,89.,27.,80.5,41.7,-.19,.89)
    g.tip(951,1,92.,99.,29.,88.15,46.27,.14,.95)
    g.tip(951,2,58.1,66.,22.35,55.36,35.02,-.30)
    g.tip(951,2,77.,83.,31.2,71.1,44.5,-.16)
    # Register using each camera's own wide grid instead of assuming
    # that all narrow receipts have identical top-left coordinates.
    from spans import wide
    def point(n,i,*coordinates):
        s=eye(n,i)
        ref=wide(s.card_id,i)
        dx=s.bx-ref.bx;dy=s.by-ref.by
        a,b,y,x,end,*option=coordinates
        g.tip(n,i,a-dx,b-dx,y-dy,x-dx,end-dy,*option)
    for n in (40,41,42):
        point(n,2,42.,68.,77.,68.43,107.23,.59)
        point(n,2,81.,103.,74.,102.82,103.85,-.62)
    for row in [(53.,69.,110.,66.35,149.8,-.49),(75.,91.,109.,84.15,151.7,-.67)]:point(178,1,*row)
    for row in [(78.44,102.,112.,62.,153.12,1.19),(116.,134.37,114.,97.3,155.58,.57),
                (144.74,161.18,118.2,125.,158.2,.84),(173.,190.21,137.33,146.04,175.33,-.44)]:
        point(178,2,*row)
    for row in [(50.22,69.2,111.71,74.72,145.88,.26),(87.01,99.07,102.,102.84,132.91,.72)]:
        point(184,1,*row)
    for row in [(44.,76.,107.3,86.74,153.8,-.8),(90.5,123.32,100.4,132.75,148.37,-.64)]:
        point(184,2,*row)
    return g
def edits():
    return blend.changes()+revised().patch()+strokes()
