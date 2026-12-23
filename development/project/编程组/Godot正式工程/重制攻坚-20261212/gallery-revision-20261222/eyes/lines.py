"""Scoped shader changes. Every edit has one non-overlapping anchor on sweep16."""
from reference import read, B, scope, r16

plans=read(B/'integration/baseline.json')
allowed={s:set() for s in scope}
for p in plans['gallery']+plans['story']:
    if p['slot'] in allowed:
        allowed[p['slot']].update(p['programs'])
allowed[614]={'plain'}

def edit(shader,slots,anchor,new):
    name=shader+'.gdshader'
    data=r16(name).decode()
    assert data.count(anchor)==1,(name,anchor)
    assert all(shader in allowed[s] for s in slots), (shader,slots)
    return dict(slots=sorted(set(slots)),files=[name],before=anchor,after=new)

def insert(shader,slots,anchor,body,*,after=False):
    return edit(shader,slots,anchor,anchor+'\n'+body if after else body+'\n'+anchor)

# The two tangents of the half-open eye meet above the chord. The lower
# path is measured separately, so changing the centre of the upper brush
# does not translate the visible iris or make a straight slit.
SOFT_ARC=""" if(iris_slot==192) {
  float turn=smoothstep(.049,.32,t)*(1.-smoothstep(.45,.928,t));
  float rise=i==0?.86:(i==1?.99:.48);
  float slope=i==0?.238:(i==1?.176:.104);
  center-=w*(rise+slope*outer)*span*turn;
  aa=mix(aa,1.24,smoothstep(.055,.263,t));
 }"""
SOFT_BOTTOM=""" if(iris_slot==192) {
  float lead=smoothstep(.078,.357,t)*(1.-smoothstep(.52,.865,t));
  bottom+=w*(i<2?.38:.21)*lead*span;
  bottom-=w*.22*smoothstep(.55,.974,abs(k))*lead;
 }"""
SOFT_HAIR=""" if(iris_slot==192 && i<2) {
  float depth_lock=(y-center)/w;
  float reveal_tip=1.-smoothstep(-.52,.01,depth_lock);
  float touch=1.-smoothstep(-.38,.49,depth_lock);
  float paint=1.-smoothstep(.40,.78,max(fill.r,fill.g));
  float coverage=mix(reveal_tip,1.,smoothstep(.15,.50,t));
  vec3 lock_tone=mix(min(result,fill.rgb),fill.rgb,touch);
  result=mix(result,lock_tone,paint*coverage);
 }"""

# Screen-space local dimensions only enter at the calibration scale. Motion,
# zoom and story crop all use the card's normalised cg_sheet coordinates.
# Keep highlights, the warm reflection at the part, and the two water lines.
TEAR="""    if(iris_slot==999) {
        vec2 paper_xy=(p-cg_sheet.xy)/cg_sheet.zw;
        vec2 in_eye=paper_xy*vec2(1440.563,1080.)+vec2(239.219,-.5);
        if(i==0) {
            vec2 hq=in_eye-vec2(533.,467.);
            if(hq.x<95. && hq.y>58. && hq.y<161.) {
                float ry=hq.y-94.;
                float contour=34.6+.693*ry+.00095*ry*ry;
                float inset=hq.x-contour;
                float mask=1.-smoothstep(-.99,1.21,inset);
                mask*=smoothstep(79.,97.,hq.y)*(1.-smoothstep(144.,156.,hq.y));
                // Sample the actual highlight either side of the fine
                // inner strand. Its dark outline follows the curved tangent.
                vec2 bank=vec2(20.8+clamp(inset,-10.,0.),102.3);
                vec3 hair_col=textureLod(plate,(bank+vec2(293.781,467.5))/vec2(1440.563,1080.),0.).rgb;
                vec3 rose_col=textureLod(plate,vec2(309.0,554.)/vec2(1440.563,1080.),0.).rgb;
                float line_density=1.-smoothstep(.15,1.81,abs(inset+.84));
                hair_col=mix(rose_col,hair_col,.38*(1.-smoothstep(-5.,-.6,inset)));
                vec3 fine=textureLod(plate,vec2(318.,575.)/vec2(1440.563,1080.),0.).rgb;
                hair_col=mix(hair_col,fine,.82*line_density);
                float water_pass=smoothstep(.833,.974,min(source.r,source.g));
                result=mix(result,hair_col,mask*(1.-water_pass)*smoothstep(.008,.169,shut));
                // The shorter upper lock points down and inward, in front
                // of the crease. Taper both sides rather than cutting a disc.
                float along=clamp((hq.y-70.)/28.,0.,1.);
                float left_x=32.9+35.2*along-2.7*along*along;
                float right_x=56.8+10.8*along-2.3*along*along;
                float tip=smoothstep(left_x-1.,left_x+1.,hq.x)*(1.-smoothstep(right_x-1.,right_x+1.,hq.x));
                tip*=smoothstep(70.,79.,hq.y)*(1.-smoothstep(96.,99.,hq.y));
                float rim=1.-smoothstep(.42,2.,min(hq.x-left_x,right_x-hq.x));
                vec3 warm=mix(rose_col,fine,.64*rim);
                result=mix(result,warm,tip*smoothstep(.023,.214,shut));
            }
        } else {
            vec2 hq=in_eye-vec2(870.,328.);
            if(hq.x>210. && hq.x<293. && hq.y<98.) {
                float dl=clamp(hq.y-24.,0.,62.);
                // Two forelocks frame a slit of warm skin and a reflected
                // ivory edge. The edge is part of the hair, not eyelid skin.
                float left_x=219.7+.158*dl+.0049*dl*dl;
                float right_x=255.2-.098*dl-.0017*dl*dl;
                float into_lock=min(hq.x-left_x,right_x-hq.x);
                float taper=smoothstep(-1.02,1.06,into_lock);
                taper*=1.-smoothstep(77.,84.,hq.y);
                float line_x=244.2-.138*dl-.0008*dl*dl;
                float line=smoothstep(.26,2.0,abs(hq.x-line_x));
                float rim=1.-smoothstep(.32,2.14,into_lock);
                vec3 lit=textureLod(plate,vec2(866.0,351.9)/vec2(1440.563,1080.),0.).rgb;
                vec3 dark=textureLod(plate,vec2(875.7,352.1)/vec2(1440.563,1080.),0.).rgb;
                vec3 fore=mix(lit,dark,max(.84*rim,.98*(1.-line)));
                float gate=smoothstep(24.,31.,hq.y);
                gate*=smoothstep(.008,.19,shut);
                float sparkle=smoothstep(.823,.962,min(source.r,source.g))*smoothstep(76.,88.,hq.y);
                result=mix(result,fore,taper*gate*(1.-sparkle));
                // Trace the long outer lock all the way to the near tear,
                // in its original texture. Use the intact stripe above the
                // moving brush only where the brush conceals the source.
                float inner=264.5+.055*dl-.00073*dl*dl;
                float side=smoothstep(-1.18,1.0,hq.x-inner)*(1.-smoothstep(282.,288.,hq.x));
                float sample_x=hq.x-.055*dl+.00073*dl*dl;
                vec3 root=textureLod(plate,(vec2(sample_x,28.5)+vec2(630.781,328.5))/vec2(1440.563,1080.),0.).rgb;
                float edge=1.-smoothstep(-.06,1.9,hq.x-inner);
                root=mix(root,dark,.47*edge);
                float inherit=smoothstep(62.,74.,hq.y);
                result=mix(result,mix(root,source,inherit),side*gate*(1.-sparkle));
            }
        }
    }"""

def profile(shader,slots):
    # Common optical controls are evaluated only inside the affected eye.
    # The open pose remains the exact source and both endpoints are fixed.
    condition='||'.join('iris_slot=='+str(s) for s in slots)
    return [insert(shader,slots,'    float width=mix(w0,weight*pressure,travel);',"""    if("""+condition+""") {
        float rise_phase=smoothstep(.052,.34,shut)*(1.-smoothstep(.47,.925,shut));
        float crest=iris_slot==192 && i<2?.85:(iris_slot==999?.226:.462);
        crest+=.116*outer-.061*wing*wing;
        center-=weight*arc*crest*rise_phase;
        float brush_phase=smoothstep(.035,.285,shut);
        aa=max(aa,(1.27+.54*smoothstep(7.,17.,weight))*brush_phase);
        width*=1.-.118*rise_phase*smoothstep(.43,.99,wing);
    }""",after=True),
    insert(shader,slots,'    float lower_path=center+radius+opening+lower_angle*(1.-roll);',"""    if("""+condition+""") {
        float lift_phase=smoothstep(.092,.38,shut)*(1.-smoothstep(.52,.857,shut));
        lower_path+=weight*lift_phase*(arc*(iris_slot==192?.53:.32)-.188*wing*wing);
    }""",after=True),
    insert(shader,slots,'        result=mix(result,bridge,front);',"""        if("""+condition+""") {
            float eyelash_at=(y-center)/weight;
            float swept_tip=1.-smoothstep(-.53,-.052,eyelash_at);
            float emerging=mix(swept_tip,1.,smoothstep(.16,.525,shut));
            float dark_lock=1.-smoothstep(.36,.74,max(pigment.r,pigment.g));
            float under_ink=1.-smoothstep(-.91,.06,eyelash_at);
            float cutout=1.-smoothstep(.20,.799,depth);
            front=dark_lock*emerging*cutout;
            bridge=mix(min(result,pigment.rgb),pigment.rgb,under_ink);
        }""")]

def first():
    rows=profile('basic',[192,195,196,197,577])+profile('paper',[578,999])
    rows+=[insert('soft_lids',[192],' float taper=pow(span,.54);',SOFT_ARC,after=True),
           insert('soft_lids',[192],' float bottom=max(center,mouth);',SOFT_BOTTOM,after=True),
           insert('soft_lids',[192],' result=mix(result,fill.rgb,fringe);',SOFT_HAIR,after=True),
           insert('paper',[999],'    return mix(source,result,pigment.a*uncover);',TEAR)]
    return rows