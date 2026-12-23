shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform sampler2D cg_lookup : filter_nearest, repeat_disable;
uniform int cg_cast_size;



uniform vec4 cg_gesture[10];
uniform vec4 cg_pulse[10];


uniform int cg_eye_count;
uniform int cg_steps = 5;
















uniform bool cg_wire;
const bool cg_has_lid = false;
uniform sampler2D cg_original_lid : source_color, filter_linear, repeat_disable;
uniform bool cg_holds_paper;
varying float cg_affected;
float field_at(vec2 p, int j) {
	vec2 q = p - texelFetch(cg_lookup,ivec2(j,3),0).xy;
	vec2 u = texelFetch(cg_lookup,ivec2(j,4),0).xy;
	vec2 d = vec2(dot(q,u),dot(q,vec2(-u.y,u.x))) * texelFetch(cg_lookup,ivec2(j,3),0).zw;
	return texelFetch(cg_lookup,ivec2(j,4),0).z * (1.0 - smoothstep(texelFetch(cg_lookup,ivec2(j,4),0).w,1.0,length(d)));
}
vec2 actor_at(vec2 p, int i) {
	ivec4 a = ivec4(texelFetch(cg_lookup,ivec2(i,1),0));
	ivec3 b = ivec3(texelFetch(cg_lookup,ivec2(i,2),0).xyz);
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
			vec2 n = vec2(texelFetch(cg_lookup,ivec2(j,4),0).y,-texelFetch(cg_lookup,ivec2(j,4),0).x);
			if(n.x < -0.0001) { n *= -1.0; }
			float delay = clamp(dot(p-texelFetch(cg_lookup,ivec2(j,3),0).xy,texelFetch(cg_lookup,ivec2(j,4),0).xy)*texelFetch(cg_lookup,ivec2(j,3),0).z,-1.0,1.0);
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
		free_weight *= smoothstep(texelFetch(cg_lookup,ivec2(j,3),0).z,texelFetch(cg_lookup,ivec2(j,3),0).z+texelFetch(cg_lookup,ivec2(j,3),0).w,dot(p,texelFetch(cg_lookup,ivec2(j,3),0).xy));
	}
	float h = weights.x;
	float sleeve = weights.z*(1.0-h);
	float coat = weights.y*(1.0-h)*(1.0-weights.z);
	vec2 arm = p-texelFetch(cg_lookup,ivec2(i,0),0).xy;
	vec2 up = texelFetch(cg_lookup,ivec2(i,0),0).zw;
	vec2 side = vec2(-up.y,up.x);
	float bias = texelFetch(cg_lookup,ivec2(i,2),0).w;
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

// Uniform Catmull-Rom interpolation of the original outline, in source pixels.
// The destination lash below is analytic, independent of the sampled eye outline.
vec4 local_outline(float u, int i) {
	float index_at = 16.0 * clamp(u, 0.0, 1.0);
	int j = min(15, int(index_at));
	float f = index_at - float(j);
	vec4 a = texelFetch(cg_lookup, ivec2(17*i+max(0,j-1),12), 0);
	vec4 b = texelFetch(cg_lookup, ivec2(17*i+j,12), 0);
	vec4 c = texelFetch(cg_lookup, ivec2(17*i+j+1,12), 0);
	vec4 d = texelFetch(cg_lookup, ivec2(17*i+min(16,j+2),12), 0);
	return b + 0.5*f*((c-a)+f*(2.0*a-5.0*b+4.0*c-d+f*(3.0*(b-c)+d-a)));
}
vec3 source_tone(sampler2D plate, vec4 chart, vec2 unit, vec2 local_point) {
	vec2 dir = chart.zw;
	vec2 world = (dir*local_point.x+vec2(-dir.y,dir.x)*local_point.y)/max(0.0001,dot(dir,dir));
	vec2 uv = (chart.xy+world/unit-cg_sheet.xy)/cg_sheet.zw;
	return textureLod(plate, uv, 0.0).rgb;
}
vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
	vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
	vec4 chart = texelFetch(cg_lookup,ivec2(i,5),0);
	vec4 metric = texelFetch(cg_lookup,ivec2(i,7),0);
	vec2 unit = metric.xy;
	vec2 diff = (p-chart.xy)*unit;
	float x = dot(diff, chart.zw);
	float y = dot(diff, vec2(-chart.w,chart.z));
	float weight = b.z;
	float width = b.y-b.x;
	if (x<b.x-1.4*weight || x>b.y+1.4*weight || abs(y)>1.1*width) { return source; }
	float u = (x-b.x)/width;
	vec4 contour = local_outline(u,i);
	vec4 arc = texelFetch(cg_lookup,ivec2(2*i,20),0);
	vec4 flow = texelFetch(cg_lookup,ivec2(2*i+1,20),0);
	float raw_s = 2.0*u-1.0;
	float s = clamp(raw_s,-1.0,1.0);
	float top = contour.x;
	float low = contour.z;
	float z = clamp((raw_s-0.028*arc.w)/0.957,-1.0,1.0);
	float meet = arc.x + z*(arc.y-arc.z*z);
	float level = y-top;
	float outer = arc.w*s;
	float aa = clamp(weight*0.12,0.59,1.6);
	float pct = smoothstep(0.0,0.072,shut);
	// The old lower stroke is irregular and sometimes nearly vertical at
	// the ends. Enclose both neighbours before fading to the cheek.
	float reach = (0.66*weight+0.9)/width;
	vec4 prev = local_outline(u-reach,i);
	vec4 next = local_outline(u+reach,i);
	float rim = max(low,max(prev.z,next.z)-0.11*weight);
	float roof = min(top,min(prev.x,next.x)+0.44*weight);
	float corner = smoothstep(0.08,0.64,(y-top)/weight);
	float edge = weight*mix(0.29,0.94,corner);
	float side = smoothstep(b.x-edge,b.x-0.03*weight,x)
		*(1.0-smoothstep(b.y+0.03*weight+max(0.0,flow.y)*0.63,b.y+edge+max(0.0,flow.y),x));
	float above = smoothstep(-0.44*weight,-0.12*weight,y+flow.x-mix(top,roof,0.72));
	float below = 1.0-smoothstep(0.48*weight,1.72*weight,y-rim);
	float mask = pct*side*above*below;
	vec2 rest = texelFetch(cg_lookup,ivec2(i,17),0).xy;
	float span = texelFetch(cg_lookup,ivec2(i,14),0).w;
	float rest_arc = rest.x+s*(rest.y+flow.z*s);
	float start = mix(0.5*(contour.x+contour.y),rest_arc,smoothstep(0.11,0.51,shut));
	float center = mix(start,meet,shut);
	if (mask < 0.00001 && abs(y-center)>weight) { return source; }

	// The colour changes down the cheek and across the face. The lower edge uses
	// three measured skin colours instead of one opaque colour for the whole eye.
	vec3 temple = texelFetch(cg_lookup,ivec2(3*i,19),0).rgb;
	vec3 cheek = texelFetch(cg_lookup,ivec2(3*i+1,19),0).rgb;
	vec3 nose = texelFetch(cg_lookup,ivec2(3*i+2,19),0).rgb;
	vec3 lower = mix(mix(temple,cheek,smoothstep(-0.66,0.0,s)),nose,smoothstep(0.0,0.66,s));
	vec3 base = texelFetch(cg_lookup,ivec2(i,11),0).rgb;
	float vertical = smoothstep(-0.60,0.92,(y-meet)/max(0.38*width,1.0));
	vec3 skin = mix(base,lower,vertical);
	float inner = 1.0-smoothstep(0.58,0.90,abs(raw_s));
	skin -= vec3(0.0,0.067,0.066)*(1.0-smoothstep(-0.08,0.68,level/max(2.0*weight,low-top)))*inner;
	// Six calibrated rays at most. Their roots sample the original plate
	// above the rim. Follow only a tapering strand, not the whole upper edge.
	float gap = max(1.9,0.47*weight);
	if (level < 3.5*weight && abs(raw_s)<0.99) {
		float strongest = 0.0;
		vec3 sampled = skin;
		for (int j=0; j<6; j++) {
			vec4 path = j<4 ? texelFetch(cg_lookup,ivec2(4*i+j,15),0)
				: texelFetch(cg_lookup,ivec2(2*i+j-4,16),0);
			if (path.y<=0.0) { break; }
			float along = level+gap;
			float rel = x-path.x-path.z*along;
			float depth = clamp(along/path.w,0.0,1.0);
			float radius = path.y*pow(max(0.0,1.0-depth),0.79);
			if (abs(rel)>radius+aa || depth>=1.0) { continue; }
			float ray = path.x+rel*min(2.0,path.y/max(0.38,radius));
			float roof_at = local_outline((ray-b.x)/width,i).x;
			vec3 strand = source_tone(plate,chart,unit,vec2(ray,roof_at-gap));
			float strength = (1.0-smoothstep(-aa,aa,abs(rel)-radius))
				*(1.0-smoothstep(0.84,1.0,depth))*(flow.y<0.0 ? 1.0 : 1.0-smoothstep(0.84,0.99,strand.r));
			if (strength>strongest) {
				strongest = strength;
				sampled = strand;
			}
		}
		skin = mix(skin,sampled,strongest);
	}
	// Keep the pupil at exactly the current page UV. Neither aperture edge
	// resamples the iris. The lower edge folds upwards into the descending
	// upper stroke; the original lower ink clears before it becomes a ghost.
	// A single shrinking smooth arc prevents the irregular lower rim of the
	// painted plate from becoming a second jagged stroke during occlusion.
	float space = max(0.1*weight,span-0.50*weight)*(1.0-shut)*(1.0-smoothstep(0.68,0.915,shut));
	float bottom = mix(low-0.61*weight,center+space*(1.0-1.22*s*s),smoothstep(0.46,0.665,shut));
	float reveal = smoothstep(-aa,aa,y-center)*(1.0-smoothstep(-aa,aa,y-bottom));
	float open_rim = 1.0-smoothstep(0.45,0.62,shut);
	float exit_ink = smoothstep(0.34,0.74,(bottom-center)/weight);
	float lower_rim = smoothstep(-1.60*weight,-0.94*weight,y-low)*open_rim*(1.0-smoothstep(0.57,0.86,abs(s)));
	float eye = max(reveal*exit_ink,lower_rim*smoothstep(-aa,aa,y-center));
	eye *= 1.0-smoothstep(0.84,1.0,abs(s));
	if (flow.y>0.0) { eye *= 1.0-smoothstep(0.72,0.93,s); }
	float t = mix(s,z,shut);
	float taper = sqrt(max(0.0,1.0-t*t));
	float power = mix(0.53,0.35,shut);
	float rad = weight*power*taper*(1.0+0.22*outer+0.12*smoothstep(0.44,0.76,outer));
	float crease = 1.0-smoothstep(0.0,0.23*weight+0.18,abs(y-center+1.22*weight));
	skin *= vec3(1.0)-vec3(0.014,0.076,0.065)*crease*taper;
	vec3 surface = mix(skin,source,eye);
	float dist = abs(y-center);
	float ink = 1.0-smoothstep(-aa,aa,dist-rad);
	ink *= 1.0-smoothstep(0.84,flow.w,abs(t));
	vec3 shade = vec3(texelFetch(cg_lookup,ivec2(3*i,19),0).w,texelFetch(cg_lookup,ivec2(3*i+1,19),0).w,texelFetch(cg_lookup,ivec2(3*i+2,19),0).w);
	vec3 pigment = mix(shade,shade+vec3(0.23,0.115,0.098),smoothstep(0.22,1.0,abs(t)));
	float lip = (1.0-smoothstep(-aa,aa,abs(y-bottom)-0.115*weight*taper))
		*(1.0-smoothstep(0.46,0.83,abs(s)))*(1.0-open_rim)
		*(1.0-smoothstep(0.65,0.89,shut))*smoothstep(0.39,1.2,(bottom-center)/weight);
	surface = mix(surface,pigment,0.49*lip);
	float shadow = (1.0-smoothstep(0.0,0.35*weight,dist-rad))*taper;
	surface = mix(surface,pigment,0.12*shadow);
	float guard = 1.0;
	for(int j=0; j<int(metric.z); j++) {
		vec4 bound = texelFetch(cg_lookup,ivec2(5*i+j,9),0);
		float margin = dot(vec2(x,y),bound.xy)-bound.z;
		guard *= smoothstep(-0.48*bound.w,0.67*bound.w,margin);
	}
	return mix(source,mix(mix(source,surface,mask),pigment,ink*pct),guard);
}
void fragment() {
	vec4 texel = textureLod(TEXTURE,UV,0.);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
		if(shut>.0001) {
            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);
        }
	}
	COLOR = texel;
}
