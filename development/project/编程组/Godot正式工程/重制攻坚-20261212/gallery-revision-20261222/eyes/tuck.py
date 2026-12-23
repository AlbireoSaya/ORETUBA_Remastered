"""KOB27/KOB27A/KOB27B, in the common 800 x 600 art coordinates.

Keep the ear-side lock, the warm band behind it and the new tip on one
fixed UV curve. The closed donor must be cleaned before its eyebrow and
lash samples are translated. Otherwise its old lock travels with the ink.
"""
from lines import edit,insert
from reference import r16

FIXED="""vec3 tuck_side(sampler2D page, vec3 shown, vec2 art) {
    if(art.x<230. || art.x>278. || art.y<257. || art.y>322.) {return shown;}
    vec2 unit=vec2(800.,600.);
    float v=art.y-270.;
    float left=235.5+.767*(art.y-277.)+.0014*(art.y-277.)*(art.y-277.);
    float old_edge=260.47+.308*v+.00167*v*v;
    float turn=smoothstep(257.,300.,art.y);
    float new_edge=old_edge-14.45*turn;
    float section=clamp((art.x-left)/max(.65,new_edge-left),0.,1.);
    float top_y=art.y-max(0.,art.y-282.)*.872;
    float tx=top_y-270.;
    float hinge=235.5+.767*(top_y-277.)+.0014*(top_y-277.)*(top_y-277.);
    float outer=260.47+.308*tx+.00167*tx*tx;
    float tap=mix(hinge+.9,outer-1.12,section);
    float move=smoothstep(258.,284.,art.y);
    vec2 trace=mix(art+vec2(14.45*turn*section,0.),vec2(tap,top_y),move);
    vec3 strand=textureLod(page,trace/unit,0.).rgb;
    vec3 edge_ink=textureLod(page,vec2(247.0,274.4)/unit,0.).rgb;
    float border=1.-smoothstep(.06,1.27,abs(new_edge-art.x-.54));
    strand=mix(strand,edge_ink,border*.8);
    vec3 warm=textureLod(page,vec2(257.5,313.5)/unit,0.).rgb;
    vec3 fair=textureLod(page,vec2(270.5,335.5)/unit,0.).rgb;
    float light=smoothstep(252.7,269.4,art.x-.25*(art.y-293.));
    float shade=smoothstep(274.,303.,art.y)*(1.-smoothstep(303.,319.,art.y));
    vec3 face=mix(warm,fair,.12+.88*light);
    face-=vec3(.013,.037,.028)*shade*(1.-smoothstep(-.5,5.,art.x-new_edge));
    float end=1.-smoothstep(300.5,302.87,art.y);
    float silhouette=(1.-smoothstep(new_edge-.69,new_edge+.60,art.x))*end;
    vec3 layer=mix(face,strand,silhouette);
    // The open lash is brown and the occluding hair is blue. Retain the
    // moving wing on the progressively revealed side of their junction.
    float edge_open=259.4+.42*max(0.,312.-art.y);
    float ear=smoothstep(left-1.12,left+.24,art.x);
    ear=max(ear,smoothstep(297.,301.,art.y)*smoothstep(250.5,253.6,art.x));
    float mask=(1.-smoothstep(old_edge+.18,old_edge+1.9,art.x))*ear;
    float paint=smoothstep(.011,.047,shown.b-shown.r);
    float stay=smoothstep(edge_open-.9,edge_open+1.09,art.x)*(1.-paint);
    mask*=1.-stay*smoothstep(284.,292.,art.y);
    mask*=smoothstep(257.,266.,art.y)*(1.-smoothstep(307.,317.4,art.y));
    return mix(shown,layer,mask);
}"""

# The old dark spike crosses the donor ink at a diagonal. Continue the
# clean, adjacent part of that very ink with a tapered root. Re-use the
# same colour function below on the paired donor and the locked expression.
REST="""vec3 tucked_rest(vec2 at, vec3 native_ink, vec3 nearby, vec3 face, vec3 warm) {
    if(at.x<249. || at.x>301. || at.y<280. || at.y>348.) {return native_ink;}
    float dy=at.y-308.;
    float left=257.68+.83*dy+.0015*dy*dy;
    float right=272.44+.454*dy+.0063*dy*dy;
    float area=smoothstep(left-3.,left-.1,at.x)*(1.-smoothstep(right+1.4,right+4.9,at.x));
    area*=smoothstep(280.,290.,at.y)*(1.-smoothstep(341.,347.1,at.y));
    float warmth=1.-smoothstep(252.7,269.4,at.x-.25*(at.y-293.));
    vec3 cheek=mix(face,warm,.88*warmth);
    float curl=clamp((at.x-276.3)/16.1,0.,1.);
    float feather=smoothstep(276.6,293.1,at.x);
    float inside=1.-smoothstep(4.6*curl,2.2+6.5*curl,abs(at.y-327.6+2.7*curl));
    float brow=smoothstep(274.3,289.4,at.x)*(1.-smoothstep(313.6,317.5,at.y));
    vec3 remade=mix(cheek,nearby,max(feather*inside,brow));
    return mix(native_ink,remade,area);
}"""
STILL="""uniform int iris_slot=0;
"""+REST+'\n'+FIXED+"""
void fragment() {
    vec4 shown=texture(TEXTURE,UV);
    vec2 art=UV*vec2(800.,600.);
    if(iris_slot==614 && art.x>230. && art.x<301. && art.y>257. && art.y<348.) {
        vec2 dims=vec2(800.,600.);
        float donor_x=clamp(293.+.5*(art.x-287.),291.,303.);
        vec3 nearby=textureLod(TEXTURE,vec2(donor_x,art.y)/dims,0.).rgb;
        vec3 fair=textureLod(TEXTURE,vec2(278.5,306.5)/dims,0.).rgb;
        vec3 warm=textureLod(TEXTURE,vec2(257.5,313.5)/dims,0.).rgb;
        shown.rgb=tucked_rest(art,shown.rgb,nearby,fair,warm);
        shown.rgb=tuck_side(TEXTURE,shown.rgb,art);
    }
    COLOR=shown;
}"""
PAIRED=REST+"""
vec4 from_patch(vec2 px) {
    vec4 value=original_patch(px);
    if(iris_slot==613 && px.x>249. && px.x<301. && px.y>280. && px.y<348. && value.a>.001) {
        float donor_x=clamp(293.+.5*(px.x-287.),291.,303.);
        vec3 nearby=original_patch(vec2(donor_x,px.y)).rgb;
        vec3 fair=original_patch(vec2(278.5,306.5)).rgb;
        vec3 warm=original_patch(vec2(257.5,313.5)).rgb;
        value.rgb=tucked_rest(px,value.rgb,nearby,fair,warm);
    }
    return value;
}
"""+FIXED

def changes():
    raw=r16('paired.gdshader').decode()
    rows=[edit('plain',[614],'void fragment() { COLOR = texture(TEXTURE,UV); }',STILL),
          edit('paired',[613],'vec4 from_patch(vec2 px) {','vec4 original_patch(vec2 px) {'),
          insert('paired',[613],'vec3 paired_eye(vec3 base, vec2 p, vec2 px, int i, float shut) {',PAIRED),
          insert('paired',[613],' COLOR=texel;',' if(iris_slot==613) {texel.rgb=tuck_side(TEXTURE,texel.rgb,UV*vec2(800.,600.));}'),
          insert('basic',[615],'void fragment() {',FIXED),
          insert('basic',[615],'\tCOLOR = texel;','    if(iris_slot==615) {texel.rgb=tuck_side(TEXTURE,texel.rgb,UV*vec2(800.,600.));}')]
    # The former moving intersection and late restore would uncover the old
    # pointed donor for one frame. Neither step belongs to the moved lock.
    for text in ('Never translate the intersection','This short lock exists'):
        start=raw.index(' if(iris_slot==613 && i==0) {\n  // '+text)
        end=raw.index('\n }',start)+3
        rows.append(edit('paired',[613],raw[start:end],' // KOB27 foreground is anchored in artwork coordinates.'))
    return rows