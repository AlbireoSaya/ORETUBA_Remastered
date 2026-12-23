"""A second isolated colour trial covering the 13 documented test subjects.
Keep all measured eye tilts and the original 17-sample closing curves.
The selector below is restricted to trial material. The integrated version
uses explicit card identity, not eye position, to choose an exception.
"""
from candidate1 import shader
from evidence import U,checked,build
from subset import SELECTED

PROFILE="""float corner_profile(vec2 pt, int i) {
    vec2 o = cg_chart[i].xy;
    float x = pt.x;
    float drop = max(0.,pt.y);
    float outer = 1.;
    float edge_x = 4096.;
    if(distance(o,vec2(139.,216.))<.01) {
        edge_x = -49.85 + .243*drop;
        return smoothstep(edge_x-1.6,edge_x+.26,x);
    }
    if(distance(o,vec2(242.,196.5))<.01) { edge_x = 28.85-.037*drop-.0067*drop*drop; }
    if(distance(o,vec2(451.,168.5))<.01) { edge_x = 52.5-.32*(pt.y+20.); }
    if(distance(o,vec2(539.166667,167.222222))<.01 || distance(o,vec2(539.166667,168.333333))<.01) {
        edge_x = 38.9-.287*drop;
    }
    if(distance(o,vec2(553.333333,213.888889))<.01) {edge_x = 33.4-.305*drop;}
    if(distance(o,vec2(364.583333,210.))<.01) {edge_x = 52.6-.19*drop-.0043*drop*drop;}
    if(distance(o,vec2(309.410548,168.827586))<.01) {edge_x = 44.1-.207*max(0.,pt.y-13.);}
    return outer*(1.-smoothstep(edge_x-.74,edge_x+1.28,x));
}

"""

def second():
    raw=shader()
    def patch(old,new):
        nonlocal raw
        assert raw.count(old)==1,old
        raw=raw.replace(old,new)
    raw=raw[:raw.index('float corner_profile(')]+PROFILE+raw[raw.index('vec3 blend_fringe('):]
    patch('min(knot.w*.77,1.20*width)','min(knot.w*.82,1.58*width)')
    patch('t*(.42+.58*t)','t*(.93+.07*t)')
    patch('smoothstep(.59,1.,t)','smoothstep(.67,1.,t)')
    patch('vec4 knot = cg_strands[5*i+j];',"""vec4 knot = cg_strands[5*i+j];
        if(distance(cg_chart[i].xy,vec2(451.,168.5))<.01 && knot.x>29.) {continue;}""")
    patch('curve.x -= 3.3*side_pad;','curve.x -= 2.6*side_pad;')
    patch('curve.z += 3.4*side_pad;','curve.z += 5.3*side_pad;')
    patch('if(y<min(curve.x,center-weight)-border || y>max(curve.z,center+weight)+border) { return source; }',
        """float extra_edge = cg_complexion[i].w<.5 ? (.84*weight+1.6)*(1.-smoothstep(.65,.96,wing)) : 0.;
    if(y<min(curve.x,center-weight)-border || y>max(curve.z,center+weight)+border+extra_edge) { return source; }""")
    patch('float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(curve.z,curve.z+border,y));',
        """float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(curve.z+extra_edge*.11,curve.z+border+extra_edge,y));""")
    patch('float y = contour_at(x,i).z+2.5+.075*width;', 'float y = contour_at(x,i).z+3.15+.185*width;')
    patch('return mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);',"""vec3 colour = mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);
    if(distance(cg_chart[i].xy,vec2(309.410548,168.827586))<.01) {
        // CG_ASU01: the white area beside the right eye is a rim light.
        float travel = dot(point,vec2(.913545,.4067366));
        colour = mix(vec3(1.,.76,.673),vec3(1.,.992,.946),smoothstep(-7.,54.,travel));
    }
    if(distance(cg_chart[i].xy,vec2(451.,168.5))<.01) {
        float travel = dot(point,vec2(.825336,-.564642));
        colour = mix(vec3(1.,.799,.607),vec3(.985,.687,.521),smoothstep(-34.,39.,travel));
    }
    return colour;""")
    patch('float lip = max(smoothstep(.53,.89,depth),smoothstep(.58,.93,wing));',
        """float lip = smoothstep(.61,.98,wing)*smoothstep(.04,.51,depth);
        if(y>curve.z+border*.96) {
            // Outside the eye only join skin. Do not extend a fade across
            // an adjacent dark lock, spectacle arm or drawn blush line.
            float neighbour = 1.-smoothstep(.18,.45,distance(source,skin));
            faded *= neighbour;
        }""")
    patch('float same = 1.-smoothstep(.042,.127,distance(skin,source));',
        'float same = 1.-smoothstep(.022,.12,distance(skin,source));')
    return raw


if __name__=='__main__':
    rows,_=build()
    print([rows[i-1]['id'] for i in SELECTED])
    print(checked(U/'trial02.gdshader',second().encode('utf8')))

