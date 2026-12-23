"""Second pass on the 01 contact shots. Emit cumulative edits against 07."""
from pilot import initial, edit, emit, MASKS, RETURN, WATER, DROPLET

# The corner of the open eye was painted over the original side lock.
# Reconstruct only the occluded part, in the blue from the same scanline.
MIS72 = """    if(iris_slot==1079 && i==0) {
        float dy=p.y-170.;
        float side=264.12+.194*dy+.0051*dy*dy;
        float enter=smoothstep(167.,170.5,p.y)*(1.-smoothstep(199.9,203.2,p.y));
        float strand=1.-smoothstep(side-.66,side+.58,p.x);
        float cool=smoothstep(.002,.081,source.b-source.r);
        vec2 inside=vec2(260.35+.225*max(0.,p.y-186.),p.y);
        vec3 blue=textureLod(plate,(inside-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float bevel=smoothstep(.05,2.61,side-p.x);
        vec3 lock_col=mix(blue*(.47+.47*bevel),source,cool);
        result=mix(result,lock_col,strand*enter);
    }
"""

# At full contact use the contiguous water surface just inside the rim.
# Interpolation by position avoids retaining a trace of the original lower
# brush where the grey reflection used to pass through it.
CLEAR = DROPLET[:DROPLET.index('            vec2 pool=')] + """            vec2 pool=vec2(234.35+.40*(p.x-234.35),max(p.y,335.92));
            vec3 light=textureLod(plate,(pool-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
            float clear=smoothstep(334.1,337.8,p.y)*(1.-smoothstep(238.8,241.2,p.x));
            vec3 liquid=mix(light,source,clear);
            result=mix(result,mix(under_drop,liquid,rim),contact);"""
GLOSS = '    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);'
SPOT = """    if(iris_slot==999 && i==0) {
        // The secondary reflection on the brush fades as it meets the
        // water. Do not move the original glint, or sample the pupil.
        float touch=smoothstep(314.,324.,p.y)*(1.-smoothstep(229.,240.,p.x));
        gloss*=1.-touch*smoothstep(.60,.805,shut);
    }
"""

# The first two original strokes are dark brown. A colour key alone would
# restore parts of the old lash, so bound them by the painted side contour.
SIDE = """    if((iris_slot==459||iris_slot==460) && i==0) {
        float side=423.78+.671*(p.y-162.7);
        float guard=smoothstep(159.2,162.3,p.y)*(1.-smoothstep(169.8,171.4,p.y));
        uncover*=1.-guard*(1.-smoothstep(side-.72,side+.64,p.x));
    }
    if(iris_slot==779 && i==0) {
        vec2 art=(p-vec2(100.,0.))/vec2(.75,1.);
        float side=228.25+.605*(art.y-254.);
        float edge=smoothstep(251.6,255.1,art.y)*(1.-smoothstep(264.5,266.4,art.y));
        float strip=(1.-smoothstep(side-.59,side+.7,art.x))*edge;
        vec2 inside=vec2(100.+.75*(225.9+.31*(art.y-258.)),max(262.9,art.y));
        vec3 hair=textureLod(plate,(inside-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        vec3 trace=mix(hair*(.65+.35*smoothstep(.15,1.5,side-art.x)),source,smoothstep(.039,.115,source.g));
        result=mix(result,trace,strip);
    }
    if(iris_slot==1077 && i==1) {
        // Leave the taper and reflected light over the cheek intact.
        float side=585.-1.42*(p.y-230.);
        uncover*=1.-smoothstep(221.9,227.2,p.y)*smoothstep(side-1.4,side+.2,p.x);
    }
"""

# Only the small antialiased edge can brighten here, as the painted lock
# and moving black stroke overlap. Keep the dark interior entirely intact.
BRIDGE = '        result=mix(result,bridge,front);'
CONTACT = """        if(((iris_slot==195||iris_slot==196||iris_slot==197) && i==2) ||
                ((iris_slot==779||iris_slot==459||iris_slot==460) && i==1)) {
            float pressure_edge=smoothstep(.135,.373,pigment.r)*(1.-smoothstep(.57,.81,pigment.r));
            float touch=(1.-smoothstep(-.27,1.34,ink_edge/aa))*(1.-smoothstep(.26,.57,shut));
            bridge=mix(bridge,min(bridge,ink+vec3(.062)),pressure_edge*touch*.93);
        }
"""

# Extend the pointed end in pigment space, using a sample of the original
# lock continuation. Reveal the point above the moving ink, not on the iris.
TIPS = """    if((iris_slot==459||iris_slot==460||iris_slot==779) && i==1) {
        vec2 base=iris_slot==779?vec2(370.60,199.2):vec2(505.6,110.60);
        vec2 tip=iris_slot==779?vec2(371.74,205.3):vec2(511.15,116.42);
        vec2 aim=tip-base;
        float rise=clamp(dot(p-base,aim)/dot(aim,aim),0.,1.);
        float wing_d=length(p-base-aim*rise);
        float narrow=(iris_slot==779?2.37:2.01)*(1.-rise);
        float point_alpha=(1.-smoothstep(narrow-.57,narrow+.61,wing_d))*smoothstep(.12,.74,rise);
        point_alpha*=1.-smoothstep(.86,1.,rise);
        vec3 tuft=textureLod(iris_patch,(base-iris_crop.xy)/iris_crop.zw,0.).rgb;
        float visible=1.-smoothstep(-.53,.17,(y-center)/weight);
        result=mix(result,tuft,point_alpha*visible);
    }
"""

# The soft eyelids use a different local coordinate system. Only the gallery
# and story shots sharing the same slot and eye are admitted here.
SOFT_MARK = ' if(fill.a<=.0001) {return source;}'
ROOTS = """ if(iris_slot==910 && i==0) {
  float across=265.87+.716*(p.x-158.);
  float side=smoothstep(157.72,159.25,p.x)*(1.-smoothstep(164.5,166.42,p.x));
  side*=smoothstep(263.5,265.3,p.y)*(1.-smoothstep(272.3,274.22,p.y));
  float blue=smoothstep(-.017,.026,source.b-source.r);
  vec2 nearby=vec2(157.17,clamp(p.y-.52*(p.x-158.),266.,271.));
  vec3 bank=textureLod(plate,(nearby-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  float dark=smoothstep(-.68,.69,p.y-across);
  vec3 skin_edge=textureLod(iris_patch,(vec2(164.7,266.3)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,mix(skin_edge,mix(bank,source,blue),dark),side);
  fill.a=max(fill.a,side);
 }
 if(iris_slot==911 && i==0) {
  // Follow the real fine lock across its two light gaps. The old chart
  // supplied a second stroke just above this one, detached from its root.
  float cross_fade=smoothstep(255.2,257.8,p.y)*(1.-smoothstep(264.35,265.81,p.y));
  float taper=1.-smoothstep(164.19,165.51,p.x);
  fill.a*=1.-taper*cross_fade;
  float remove_tip=cross_fade*smoothstep(163.21,164.5,p.x)*(1.-smoothstep(168.8,170.13,p.x));
  vec3 backing=textureLod(iris_patch,(vec2(p.x,265.62)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,backing,remove_tip);
 }
"""
CURL = ' bristle*=curl*(.72+.24*t);'
FEATHER = """
 if(iris_slot==579 && i==1) {
  float fade=smoothstep(.53,.89,t)*smoothstep(196.38,201.2,p.x);
  bristle*=1.-fade;
  band*=1.-fade*smoothstep(200.3,202.34,p.x);
 }
"""


def changes():
    rows = initial()
    rows[2] = edit([999], WATER, WATER+CLEAR)
    rows[3] = edit([653,1079], RETURN, MASKS[:MASKS.index('    if(iris_slot==1079')]+MIS72+RETURN)
    basic=['basic.gdshader']
    soft=['soft_lids.gdshader']
    rows += [
        edit([999], GLOSS, SPOT+GLOSS, ['paper.gdshader']),
        edit([459,460,779,1077], RETURN, SIDE+TIPS+RETURN, basic),
        edit([195,196,197,459,460,779], BRIDGE, CONTACT+BRIDGE, basic),
        edit([910,911], SOFT_MARK, ROOTS+SOFT_MARK, soft),
        edit([579], CURL, CURL+FEATHER, soft),
    ]
    return rows


if __name__ == '__main__':
    emit('r02',changes())
