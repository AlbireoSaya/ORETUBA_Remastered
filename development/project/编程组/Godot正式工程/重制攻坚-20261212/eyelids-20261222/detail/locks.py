"""Cumulative detail, reusing 07 geometry and card permissions."""
from slots import changes
from pilot import CROWN, MASKS, edit, emit
from occlusion import PIGMENT

# This one-pixel strand is completely outside the old lashes. Preserve
# both the dark line and the bright colour on its two antialiased edges.
AI07 = """    if(iris_slot==184 && i==1) {
        uncover*=1.-smoothstep(183.2,187.2,p.y)*smoothstep(282.04,283.06,p.x);
    }
"""


def asu01(slot):
    # The warm open lash is fused with the darker red lock. Keep the
    # violet pixels and borrow only the covered part from the same strand.
    return """    if(iris_slot==%d && i==0) {
        float side_y=p.y-232.;
        float side=%s+.626*side_y+.019*side_y*side_y;
        float enter=smoothstep(229.8,234.3,p.y)*(1.-smoothstep(244.1,246.2,p.y));
        float span=smoothstep(180.,182.7,p.x)*(1.-smoothstep(side-.65,side+.62,p.x));
        vec2 tap=vec2(182.21+.52*(p.y-235.),p.y+3.9);
        vec3 brown=textureLod(plate,(tap-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        float original=smoothstep(.002,.022,source.b-source.g);
        vec3 strand=mix(brown*(.62+.36*smoothstep(.0,1.76,side-p.x)),source,original);
        result=mix(result,strand,span*enter);
    }
""" % (slot,'184.09' if slot==188 else '183.70')


# The same picture uses the rect [100,0,600,600] in one card and
# [0,0,800,600] in the other. Sample the lower continuation in art space.
# Use it under the moving upper brush rather than pasting over that brush.
KOB27 = """    if(iris_slot==615 && i==1) {
        float sx=cg_sheet.z/800.;
        float art_x=(p.x-cg_sheet.x)/sx;
        float band=smoothstep(532.77,534.64,art_x)*(1.-smoothstep(538.95,540.28,art_x));
        band*=smoothstep(286.74,291.,p.y)*(1.-smoothstep(303.31,307.55,p.y));
        float along=311.35+.2*(p.y-296.);
        vec2 at=p+vec2(-.111*sx*(along-p.y),along-p.y);
        vec3 follow=textureLod(plate,(at-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
        pigment.rgb=mix(pigment.rgb,follow,band);
        pigment.a=max(pigment.a,band);
    }
"""

NATIVE='    float native_floor=curve.z;'
# The native lower line changes direction twice between two measured
# knots. Ease onto one descending arc as the original lower lash lifts.
# The original and the fully closed poses retain their own geometry.
FLOOR = """
    if(iris_slot==615 && i==1) {
        float flank=clamp((x-.25)/.75,0.,1.);
        float guide_floor=weight*(4.44-3.27*pow(flank,1.47));
        native_floor=mix(native_floor,guide_floor,smoothstep(.11,.34,x)*smoothstep(.12,.295,shut));
    }"""


def review():
    rows=changes()
    # 652 and 653 have identical eye geometry. Only 652 story cards use
    # the iris pass. No gallery card or portrait permission is changed.
    side=MASKS[:MASKS.index('    if(iris_slot==1079')]
    for ix,block in ((0,CROWN),(3,side)):
        rows[ix]['after']=block.replace('iris_slot==653','iris_slot==652')+rows[ix]['after']
        rows[ix]['slots'].append(652)

    rows[3]['after']=asu01(188)+rows[3]['after']
    rows[3]['slots'].append(188)
    row=next(r for r in rows if r['before'].startswith('    float same='))
    row['after']=asu01(1015)+row['after']
    row['slots'].append(1015)
    rows[5]['after']=AI07+rows[5]['after']
    rows[5]['slots'].append(184)
    row=next(r for r in rows if r['before']==PIGMENT and 'basic.gdshader' in r['files'])
    row['after']+=KOB27
    row['slots'].append(615)
    rows.append(edit([615],NATIVE,NATIVE+FLOOR,['basic.gdshader']))
    return rows


if __name__ == '__main__':
    emit('r05',review())
