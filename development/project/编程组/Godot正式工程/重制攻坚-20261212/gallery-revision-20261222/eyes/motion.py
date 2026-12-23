"""KOB27B wing, arch, closing margin and AA. Original open pose at shut=0."""
from lines import insert

BEND="""    if(iris_slot==615) {
        // Carry the eye's tilt in its tangent frame. Let the leading wing
        // lag a little; roll the centre from convex to concave late.
        float progress=smoothstep(.036,.288,shut);
        float upper=weight*(-3.46+1.95*x*x+.697*outer+.204*outer*wing);
        float rest=weight*(1.336-.652*x*x-.11*outer+.153*sin(5.63*outer+.438));
        float arch_y=mix(upper,rest,shut)-.49*weight*arc*width_swing;
        center=mix(center,arch_y,.82*progress);
        float wing_span=1.-smoothstep(.475,.978,wing);
        float brush_width=weight*(.63+.37*wing_span+.146*sin(5.77*outer-.43));
        width=mix(width,brush_width,.86*progress);
        aa=mix(aa,2.06,progress);
    }"""

LOWER="""    if(iris_slot==615) {
        // The native lower line has two abrupt corners. Its screen-space
        // centre and both canthi are measured independently of the upper.
        float bulge=clamp(x+(i==0?-.017:.028),-1.,1.);
        float lift=smoothstep(.128,.324,shut);
        float opening_bowl=1.-bulge*bulge*(.35+.65*bulge*bulge);
        float guide=center+radius+clearance*(.937-.047*outer)*opening_bowl;
        guide+=weight*.062*arc*(1.-roll);
        lower_path=mix(lower_path,guide,lift);
        transition=mix(transition,1.,lift);
    }"""
WING="""    if(iris_slot==615) {
        float follow=smoothstep(.091,.368,shut);
        float rim=smoothstep(.39,.892,wing);
        float end_weight=1.-smoothstep(.664,.985,wing);
        // Fine translucent tips are swept at four different offsets in
        // the direction of the actual rise at each corner.
        float micro=0.;
        for(int n=0;n<4;n++) {
            float k=float(n);
            float fibre_u=clamp((wing-.425)/(.42+.026*k),0.,1.);
            float curl=(.21+.16*k)*fibre_u*fibre_u-.33+.16*k;
            float beam=height+curl*mix(.52,1.,shut);
            float sail=1.-smoothstep(.026,.134+.087*(1.-fibre_u),abs(beam));
            float fibre=sail*(1.-smoothstep(.662+.047*k,.838+.052*k,wing));
            micro=max(micro,fibre);
        }
        float fine=max(core*end_weight,micro*.883);
        core=mix(core,fine,follow*rim);
        tip_fade*=1.-.84*follow;
        ink=mix(ink,min(vec3(.40,.25,.28),ink+vec3(.107,.026,.053)),rim*follow*.64);
    }"""
# A narrow portion of the original ink lies outside the per-eye interior.
# Restore the continuous cheek-side foreground after the entire blink pass.
CHEEK="""                if(iris_slot==999 && i==0) {
                    vec2 spot=UV*vec2(1440.563,1080.)-vec2(293.781,467.5);
                    if(spot.x>20. && spot.x<80. && spot.y>106. && spot.y<161.) {
                        float z=max(0.,spot.y-101.);
                        float perimeter=mix(33.8+.681*(spot.y-94.)+.00041*(spot.y-94.)*(spot.y-94.),
                                             33.72+.128*z+.00965*z*z,smoothstep(101.,143.,spot.y));
                        float d=spot.x-perimeter;
                        float trace=25.87+.547*(spot.y-112.);
                        float lock=smoothstep(trace-4.7,trace-1.8,spot.x)*(1.-smoothstep(-.98,1.18,d));
                        lock*=smoothstep(106.,118.,spot.y)*(1.-smoothstep(145.,156.,spot.y));
                        vec3 rose=textureLod(TEXTURE,vec2(309.,554.)/vec2(1440.563,1080.),0.).rgb;
                        vec3 contour=textureLod(TEXTURE,vec2(318.,575.)/vec2(1440.563,1080.),0.).rgb;
                        float line=1.-smoothstep(.54,2.21,abs(spot.x-trace));
                        float rim=1.-smoothstep(.245,1.75,abs(d+.78));
                        vec3 strand=mix(rose,contour,max(.93*line,.84*rim));
                        texel.rgb=mix(texel.rgb,strand,lock*smoothstep(.018,.198,shut));
                    }
                }"""
def sweep(rows):
    for row in rows:
        if row['files']!=['basic.gdshader']:continue
        a=row['after']
        if 'float rise_phase=' in a:
            row['after']=a+'\n'+BEND
        if 'float trim=' in a:
            row['after']=a.replace(row['before'],WING+'\n'+row['before'])
    rows.append(insert('basic',[615],'    float floor_y=mix(native_floor,lower_path,transition);',LOWER))
    rows.append(insert('paper',[999],'                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);',CHEEK,after=True))
    rows.append(insert('basic',[991],'    float ink_edge=abs(y-center)-radius;',"""    if(iris_slot==991 && i==1) {
        float taper_side=smoothstep(.51,.86,x)*smoothstep(.338,.66,shut);
        radius*=1.-.72*taper_side;
        root*=1.-.946*taper_side;
    }"""))
    return rows
