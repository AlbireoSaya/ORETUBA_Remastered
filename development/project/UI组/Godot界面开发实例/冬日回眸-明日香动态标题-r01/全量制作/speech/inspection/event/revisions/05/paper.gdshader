shader_type canvas_item;
render_mode unshaded;

// The source UV stays fixed, including the side extensions of wide paintings.
// A member's regions are ordered head, shoulder, sleeve, locks, supports, cuts.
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
uniform bool cg_wire;
uniform bool cg_holds_paper;
varying float cg_affected;

#include "res://routes/eyes/skin.gdshaderinc"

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
    if (cg_holds_paper) {
        // YY_02 only. Both lips of the roll and the curled fingers share
        // a rigid transform. Blend through the wrist, away from nose and eyes.
        vec2 tube = max(abs(p-vec2(266.,182.5))-vec2(116.,38.5), vec2(0.));
        vec2 grip = max(abs(p-vec2(263.,176.))-vec2(91.,56.),vec2(0.));
        float f = max(1.-smoothstep(3.,43.,length(tube)),
                      1.-smoothstep(3.,46.,length(grip)));
        f *= 1.-smoothstep(383.,421.,p.x);
        f *= 1.-smoothstep(345.,389.,p.x)*(1.-smoothstep(122.,151.,p.y));
        if (f>0.) {
            vec2 pivot=vec2(290.,175.);
            vec2 shift=actor_at(pivot,0)*vec2(.07,.9);
            float turn=.33*cg_gesture[0].x;
            vec2 radius=p-pivot;
            vec2 solid=shift+vec2(-radius.y,radius.x)*sin(turn)+(cos(turn)-1.)*radius;
            motion=mix(motion,solid,f);
        }
    }
	vec2 edge = min(UV,1.-UV)*cg_sheet.zw;
	motion *= smoothstep(vec2(0.),vec2(63.,65.),edge);
	VERTEX += motion / cg_sheet.zw;
	cg_affected = min(1.,length(motion)*.82);
}

// The contour table lives in a rotated face-local reference frame. Each
// contour is [top of ink, bottom of ink, bottom of aperture, closed centre].
vec4 contour_at(float x, int i) {
	vec4 b = cg_bounds[i];
	float pct = clamp((x-b.x)/(b.y-b.x),0.,1.)*16.;
	int ix = min(int(pct),15);
	float within = pct-float(ix);
	if (cg_metrics[i].w>.5) {
		// Four packed vec4s hold x[0] through x[15], b.y holds x[16].
		int n = i*4;
		if(x>=cg_knots[n+2].x) { n+=2; }
		if(x>=cg_knots[n+1].x) { n++; }
		vec4 part = cg_knots[n];
		int j = x>=part.z ? 2 : 0;
		if(x>=part[j+1]) { j++; }
		ix = (n-4*i)*4+j;
		float upper = b.y;
		if(j<3) { upper = part[j+1]; }
		else if(ix<15) { upper = cg_knots[n+1].x; }
		within = clamp((x-part[j])/max(.001,upper-part[j]),0.,1.);
	}
	return mix(cg_line[17*i+ix],cg_line[17*i+ix+1],within);
}

vec3 nearby_ink(sampler2D plate, vec2 p, int i) {
	vec2 u = cg_chart[i].zw;
	vec2 page = (u*p.x + vec2(-u.y,u.x)*p.y)/max(.0001,dot(u,u));
	vec2 uv = (cg_chart[i].xy+page/cg_metrics[i].xy-cg_sheet.xy)/cg_sheet.zw;
	return texture(plate,uv).rgb;
}

vec3 blend_fringe(sampler2D plate, vec3 skin, vec2 pt, vec4 curve, float width, int i) {
	float root = pt.y-curve.x;
	if (root>width*3.8 || root<-.65*width) { return skin; }
	int count = int(cg_metrics[i].z);
	for (int j=0; j<count; j++) {
		vec4 knot = cg_strands[5*i+j];
		float t = clamp((root+.14*width)/knot.w,0.,1.);
		if(t>=1.) { continue; }
		vec2 span = mix(knot.xy,vec2(knot.z),t*(1.47-.47*t));
		float rim = min(pt.x-span.x,span.y-pt.x);
		if(rim<-.85) { continue; }
		float u = clamp((pt.x-span.x)/max(1.,span.y-span.x),0.,1.);
		float sx = mix(knot.x,knot.y,u);
		float top = contour_at(sx,i).x;
		vec3 pigment = nearby_ink(plate,vec2(sx,top-.37*width),i);
		vec3 tone = mix(pigment,cg_strand_inks[5*i+j].rgb,t*.69);
		tone *= 1.-.14*(1.-smoothstep(.0,1.25,rim));
		float f = smoothstep(-.84,.75,rim)*(1.-smoothstep(.79,.994,t));
		skin = mix(skin,tone,f);
	}
	return skin;
}

vec3 eye_at(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
	vec4 b = cg_bounds[i];
	vec2 diff = (p-cg_chart[i].xy)*cg_metrics[i].xy;
	vec2 axis = cg_chart[i].zw;
	vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
	float u = (point.x-b.x)/(b.y-b.x);
	float border = clamp(b.z*.23,1.1,3.8);
	if(point.x<b.x-border || point.x>b.y+border) { return source; }
	vec4 curve = contour_at(point.x,i);
	float y = point.y;
	float wing = abs(2.*u-1.);
	float weight = b.z;
	float center = mix((curve.x+curve.y)*.5,curve.w,shut);
	if(y<min(curve.x,center-weight)-border || y>max(curve.z,center+weight)+border) { return source; }
	float side = smoothstep(b.x-border,b.x+.3,point.x)*(1.-smoothstep(b.y-.3,b.y+border,point.x));
	float width = mix(curve.y-curve.x,weight*(1.-.35*wing*wing),shut);
	width *= (1.-smoothstep(.82,1.04,wing));
	float aa = clamp(weight*.09,.70,1.65);
	float top = 1.-smoothstep(center+width*.5-aa,center+width*.5+aa,y);
	float base = mix(curve.z,curve.w,smoothstep(.52,.96,shut));
	float bottom = smoothstep(.55,.81,shut)*smoothstep(base-aa,base+aa,y);
	float cover = max(top,bottom);
	cover = max(cover,smoothstep(.86,.96,shut));
	float faded = smoothstep(curve.x-border,curve.x,y)*(1.-smoothstep(curve.z,curve.z+border,y));
	int style = int(cg_complexion[i].w);
	vec3 skin = cg_complexion[i].rgb+cg_shades[i].rgb*(smoothstep(.05,.95,u)*2.-1.);
	if(style==1 || style==3 || style==4 || style==5 || style==7 || style==8 || style==11 || style==12) {
		skin = skin_at(point,style);
	} else {
		// Rejoin the cheek under this column. Reject a neighbouring ribbon,
		// shadow edge, or stray fringe if its hue is outside the face.
		float foot = max(curve.z,center+weight);
		vec3 cheek = nearby_ink(plate,vec2(point.x,foot+weight*.61+1.9),i);
		float same = 1.-smoothstep(.09,.28,distance(cheek,skin));
		float loc = smoothstep(curve.x-.5*weight,foot,y);
		skin = mix(skin,cheek,same*(.26+.74*loc));
		if (cg_metrics[i].z>.5) {
			skin = blend_fringe(plate,skin,point,curve,weight,i);
		}
	}
	float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))*(1.-smoothstep(.54,.89,wing));
	skin *= vec3(1.)-vec3(.021,.059,.044)*crease;
	float strength = smoothstep(.0,.155,shut)*side;
	vec3 out_rgb = mix(source,skin,cover*faded*strength);
	float lash = (1.-smoothstep(-aa,aa,abs(y-center)-width*.5))*(1.-smoothstep(.90,1.03,wing));
	vec3 ink = mix(vec3(.067,.035,.066),vec3(.28,.107,.086),smoothstep(.46,.98,wing));
	if(style==4 || style==7) { ink += vec3(.095,.02,.0); }
	out_rgb = mix(out_rgb,ink,lash*strength);
	if(style==21 || style==22) {
		// HIY10. The faint upper highlight belongs to the spectacle lens.
		float dx = point.x+(style==21 ? 9. : -2.);
		float rim = (style==21 ? -24. : -22.8)+.0037*dx*dx;
		float glass = smoothstep(rim-2.2,rim,y);
		float glint = 1.-smoothstep(.45,1.52,abs(y-rim));
		float band = side*faded*strength;
		out_rgb = mix(out_rgb,vec3(.98,.97,.99),(.19*glass+.46*glint)*band);
	}
	if(style==8) {
		vec2 tear = point-(point.x<520. ? vec2(202,350) : vec2(880,328));
		tear.y += (point.x<520. ? .30 : -.15)*tear.x;
		float wet = 1.-smoothstep(.85,1.08,length(tear/vec2(54.,30.)));
		out_rgb = mix(out_rgb,source,wet*mix(.44,1.,smoothstep(.51,.95,min(source.r,source.g))));
	}
	return out_rgb;
}

void fragment() {
	vec4 texel = texture(TEXTURE,UV);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(cg_bounds[i].w)].w;
		if(shut>.0001) { texel.rgb = eye_at(TEXTURE,texel.rgb,p,i,shut); }
	}
	if(cg_wire) {
		vec2 grid = UV*vec2(160.,120.);
		vec2 thin = abs(fract(grid+.5)-.5)/max(fwidth(grid),vec2(.0001));
		float border = 1.-smoothstep(.0,.85,min(thin.x,thin.y));
		texel.rgb = mix(texel.rgb,vec3(.17,.99,.82),border*(.075+.58*cg_affected));
		for(int i=0; i<cg_cast_size; i++) {
			float dot_size = 1.-smoothstep(3.,4.1,length(p-cg_joints[i].xy));
			texel.rgb = mix(texel.rgb,vec3(1.,.72,.05),dot_size);
		}
	}
	COLOR = texel;
}

