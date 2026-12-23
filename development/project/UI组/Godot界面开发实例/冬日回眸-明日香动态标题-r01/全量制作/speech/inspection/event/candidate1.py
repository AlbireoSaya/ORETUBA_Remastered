"""Isolated A1–A10 colour and fringe trial. Never install as a live shader.
Factory-frozen stage, motion, contours, cast, textures and eye timing.
"""
from agenda import U,MASTER,sha,build
from evidence import EXTRA_PINS,checked

# This isolated trial has the scope of the first ten approved IDs only.
# A released selection must be keyed by the signed card and eye, not coordinates.
COLOUR = """// Estimate a smooth complexion from *separated* eyelid-border samples.
// Copying each column of the drawing also copies blush, speculars and hair.
vec4 tone_point(sampler2D plate, float x, float v, float w, vec3 skin, int i) {
    vec3 sample_rgb = nearby_ink(plate,vec2(x,v),i);
    float quality = 1.-smoothstep(.075,.215,distance(sample_rgb,skin));
    quality *= 1.-smoothstep(.17,.33,abs((sample_rgb.r-sample_rgb.b)-(skin.r-skin.b)));
    return vec4(sample_rgb,1.)*(quality*w);
}

vec3 cheek_surface(sampler2D plate, vec3 base_col, vec2 point, vec4 curve, float width, int i) {
    vec4 b = cg_bounds[i];
    float u = clamp((point.x-b.x)/(b.y-b.x),0.,1.);
    vec4 sum_tones = vec4(base_col,1.)*.36;
    for(int j=0; j<5; j++) {
        float t = .12+.19*float(j);
        float x = mix(b.x,b.y,t);
        float y = contour_at(x,i).z+2.5+.075*width;
        float d = abs(t-u);
        float f = 1.-smoothstep(.0,.51,d);
        sum_tones += tone_point(plate,x,y,f,base_col,i);
    }
    vec3 below = sum_tones.rgb/max(.001,sum_tones.a);
    // The inner canthus and the temple do not necessarily share a tint.
    vec4 lateral = vec4(base_col,1.)*.38;
    float bias = smoothstep(.08,.92,u);
    lateral += tone_point(plate,b.x-.68*width,point.y*.36,1.-bias,base_col,i);
    lateral += tone_point(plate,b.y+.68*width,point.y*.36,bias,base_col,i);
    float y01 = smoothstep(curve.x-.3*width,curve.z,point.y);
    return mix(lateral.rgb/max(.001,lateral.a),below,.19+.81*y01);
}

float corner_profile(vec2 pt, int i) {
    vec2 o=cg_chart[i].xy;
    if(distance(o,vec2(139.,216.))<.01){
        // AI_07. Outer strand runs underneath the left eye, not straight down.
        float boundary = -52.8 + max(0.,pt.y+1.)*.236;
        return smoothstep(boundary-.66,boundary+1.04,pt.x);
    }
    if(distance(o,vec2(242.,196.5))<.01){
        // AI_37. A dark side lock obliquely enters the outer canthus.
        float boundary = 25.-.235*(pt.y+5.);
        return 1.-smoothstep(boundary-.7,boundary+.65,pt.x);
    }
    return 1.;
}

"""

OLD="""\t\t// Rejoin the cheek under this column. Reject a neighbouring ribbon,
\t\t// shadow edge, or stray fringe if its hue is outside the face.
\t\tfloat foot = max(curve.z,center+weight);
\t\tvec3 cheek = nearby_ink(plate,vec2(point.x,foot+weight*.61+1.9),i);
\t\tfloat same = 1.-smoothstep(.09,.28,distance(cheek,skin));
\t\tfloat loc = smoothstep(curve.x-.5*weight,foot,y);
\t\tskin = mix(skin,cheek,same*(.26+.74*loc));"""

NEW="""        skin = cheek_surface(plate,skin,point,curve,weight,i);
        // Keep the plate where untouched skin already meets the lid. The
        // neutral sclera must not be mistaken for a skin highlight.
        float same = 1.-smoothstep(.042,.127,distance(skin,source));
        float chroma = skin.r-skin.b;
        same *= smoothstep(.16,.68,(source.r-source.b)/max(.026,chroma));
        float depth = (point.y-curve.x)/max(1.,curve.z-curve.x);
        float lip = max(smoothstep(.53,.89,depth),smoothstep(.58,.93,wing));
        skin = mix(skin,source,same*lip);"""

def shader():
    path=MASTER.with_name('paper.gdshader')
    assert sha(path)==EXTRA_PINS[path]
    raw=path.read_text('utf8')
    def patch(old,new):
        nonlocal raw
        assert raw.count(old)==1,old
        raw=raw.replace(old,new)
    patch('vec3 blend_fringe(',COLOUR+'vec3 blend_fringe(')
    patch(OLD,NEW)
    patch('float t = clamp((root+.14*width)/knot.w,0.,1.);',
        'float extent = min(knot.w*.77,1.20*width);\\n\\t\\tfloat t = clamp((root+.045*width)/max(.5,extent),0.,1.);'.replace('\\n','\n').replace('\\t','\t'))
    patch('t*(1.47-.47*t)','t*(.42+.58*t)')
    patch('float sx = mix(knot.x,knot.y,u);','float sx = mix(knot.x,knot.y,mix(u,.5,.19*t));')
    patch('top-.37*width','top-.27*width')
    patch('t*.69','t*.33')
    patch('1.-.14*(1.-smoothstep(.0,1.25,rim))','1.-.074*(1.-smoothstep(.0,1.25,rim))')
    patch('smoothstep(-.84,.75,rim)*(1.-smoothstep(.79,.994,t))','smoothstep(-1.1,.84,rim)*(1.-smoothstep(.59,1.,t))')
    patch('float center = mix((curve.x+curve.y)*.5,curve.w,shut);',"""float center = mix((curve.x+curve.y)*.5,curve.w,shut);
    if(distance(cg_chart[i].xy,vec2(451.,168.5))<.01) {
        // AI_36 outer upper ink extends beyond the right-hand fit.
        float side_pad = smoothstep(24.,40.,point.x);
        curve.x -= 3.3*side_pad;
        curve.z += 3.4*side_pad;
    }""")
    patch('float strength = smoothstep(.0,.155,shut)*side;',
        'float strength = smoothstep(.0,.155,shut)*side*corner_profile(point,i);')
    return raw

if __name__=='__main__':
    items,_=build()
    print([q['id'] for q in items[:10]])
    path=U/'trial01.gdshader'
    print(path.name,checked(path,shader().encode('utf8')))

