shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform int cg_cast_size;
uniform vec4 cg_joints[10];
uniform vec4 cg_indices_a[10];
uniform vec4 cg_indices_b[10];
uniform vec4 cg_gesture[10];
uniform vec4 cg_pulse[10];
uniform vec4 cg_zone[80];
uniform vec4 cg_turn[80];
uniform int cg_eye_count;
uniform vec4 cg_chart[8];
uniform vec4 cg_bounds[8];
uniform vec4 cg_metrics[8];
uniform vec4 cg_shades[8];
uniform vec4 cg_strands[40];
uniform vec4 cg_strand_inks[40];
uniform vec4 cg_complexion[8];
uniform vec4 cg_line[136];
uniform vec4 cg_knots[32];
uniform vec4 cg_finish[8];
uniform vec4 cg_hair_edges[32];
uniform vec4 cg_brow[16];
uniform vec4 cg_margins[8];
uniform vec4 cg_aperture[8];
uniform vec4 cg_edge_ink[24];
uniform vec4 cg_lower_brush[16];
uniform bool cg_wire;
uniform bool cg_has_lid;
uniform sampler2D cg_original_lid : source_color, filter_linear, repeat_disable;
uniform bool cg_holds_paper;
varying float cg_affected;
float field_at(vec2 p, int j) {
	vec2 q = p - cg_zone[j].xy;
	vec2 u = cg_turn[j].xy;
	vec2 d = vec2(dot(q,u),dot(q,vec2(-u.y,u.x))) * cg_zone[j].zw;
	return cg_turn[j].z * (1.0 - smoothstep(cg_turn[j].w,1.0,length(d)));
}
vec2 actor_at(vec2 p, int i) {
	ivec4 a = ivec4(cg_indices_a[i]);
	ivec3 b = ivec3(cg_indices_b[i].xyz);
	vec4 weights = vec4(0.0);
	vec2 hair = vec2(0.0);
	float loose = 0.0;
	for(int j=a.x; j<b.x; j++) {
		float f = field_at(p,j);
		if(j<a.y) {
			weights.x = max(weights.x,f);
		} else if(j<a.z) {
			weights.y = max(weights.y,f);
		} else if(j<a.w) {
			weights.z = max(weights.z,f);
		} else if(f>loose) {
			vec2 n = vec2(cg_turn[j].y,-cg_turn[j].x);
			if(n.x < -0.0001) { n *= -1.0; }
			float delay = clamp(dot(p-cg_zone[j].xy,cg_turn[j].xy)*cg_zone[j].z,-1.0,1.0);
			hair = n*f*(1.65*cg_gesture[i].y*(1.0+delay*0.28)-0.34*cg_pulse[i].z);
			loose = f;
		}
	}
	if(weights.x+weights.y+weights.z+loose<=0.00001) { return vec2(0.0); }
	for(int j=b.x; j<b.y; j++) {
		weights.w = max(weights.w,field_at(p,j));
	}
	float free_weight = 1.0-weights.w;
	for(int j=b.y; j<b.z; j++) {
		free_weight *= smoothstep(cg_zone[j].z,cg_zone[j].z+cg_zone[j].w,dot(p,cg_zone[j].xy));
	}
	float h = weights.x;
	float sleeve = weights.z*(1.0-h);
	float coat = weights.y*(1.0-h)*(1.0-weights.z);
	vec2 arm = p-cg_joints[i].xy;
	vec2 up = cg_joints[i].zw;
	vec2 side = vec2(-up.y,up.x);
	float bias = cg_indices_b[i].w;
	float roll = cg_gesture[i].x;
	float spread = clamp(dot(arm,side)/133.0,-1.,1.);
	vec4 breath = cg_pulse[i];
	vec2 lift = (up*(3.52+bias*spread)+side*(spread*1.02))*breath.x;
	vec2 neck = (up*2.65+side*.78*bias)*breath.y;
	neck += sin(roll)*vec2(-arm.y,arm.x)+(cos(roll)-1.)*arm;
	vec2 hand = (up*1.86+side*.27*bias)*breath.z;
	vec2 swing = (-side*1.7-up*1.10)*breath.w;
	vec2 body = lift*coat+neck*h+hand*sleeve+swing*(h+.73*coat+.52*sleeve);
	return free_weight*cg_gesture[i].z*(body+hair);
}
void vertex() {
	vec2 p = cg_sheet.xy + UV*cg_sheet.zw;
	vec2 motion = vec2(0.);
	for(int i=0; i<cg_cast_size; i++) {
		motion += actor_at(p,i);
	}
	vec2 edge = min(UV,1.-UV)*cg_sheet.zw;
	motion *= smoothstep(vec2(0.),vec2(63.,65.),edge);
	motion *= 0.15;
	VERTEX += motion / cg_sheet.zw;
	cg_affected = min(1.,length(motion)*.82);
}
uniform int iris_slot=0;
vec3 tucked_rest(vec2 at, vec3 native_ink, vec3 nearby, vec3 face, vec3 warm) {
    if(at.x<249. || at.x>301. || at.y<280. || at.y>348.) {return native_ink;}
    float dy=at.y-308.;
    float left=257.68+.83*dy+.0015*dy*dy;
    float right=272.44+.454*dy+.0063*dy*dy;
    float area=smoothstep(left-9.1,left-4.1,at.x)*(1.-smoothstep(right+1.4,right+4.9,at.x));
    area*=smoothstep(280.,290.,at.y)*(1.-smoothstep(342.7,347.9,at.y));
    float warmth=1.-smoothstep(252.7,269.4,at.x-.25*(at.y-293.));
    float shade=smoothstep(308.,341.,at.y)*smoothstep(266.,285.,at.x);
    vec3 cheek=mix(face,warm,.88*warmth)-vec3(.0,.044,.034)*shade;
    float below=smoothstep(334.5,350.,at.y)*smoothstep(275.,302.,at.x);
    cheek-=vec3(.0,.055,.034)*below;
    float curl=clamp((at.x-276.3)/16.1,0.,1.);
    float feather=smoothstep(276.6,293.1,at.x);
    float inside=1.-smoothstep(4.6*curl,2.2+6.5*curl,abs(at.y-327.6+2.7*curl));
    float brow=smoothstep(274.3,289.4,at.x)*(1.-smoothstep(313.6,317.5,at.y));
    vec3 remade=mix(cheek,nearby,max(feather*inside,brow));
    return mix(native_ink,remade,area);
}
vec3 tuck_side(sampler2D page, vec3 shown, vec2 art) {
    if(art.x<230. || art.x>278. || art.y<257. || art.y>322.) {return shown;}
    vec2 unit=vec2(800.,600.);
    float v=art.y-270.;
    float left=235.5+.767*(art.y-277.)+.0014*(art.y-277.)*(art.y-277.);
    float old_edge=260.47+.308*v+.00167*v*v;
    float turn=smoothstep(257.,300.,art.y);
    float new_edge=old_edge-14.45*turn-2.35*smoothstep(281.,300.,art.y);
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
    float end=(1.-smoothstep(300.,302.4,art.y))*smoothstep(left-.83,left+.37,art.x);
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
    // Keep the brow across the shifted lock on the resting drawing.
    if(iris_slot==614) {
        float db=art.y-275.54+.56*(art.x-250.5);
        float brow=(1.-smoothstep(.815,1.83,abs(db)))*(1.-smoothstep(.15,.52,shown.r));
        layer=mix(layer,min(layer,shown),brow);
    }
    return mix(shown,layer,mask);
}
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
}
