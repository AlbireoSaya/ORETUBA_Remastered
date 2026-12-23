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
void fragment() { COLOR = texture(TEXTURE,UV); }
