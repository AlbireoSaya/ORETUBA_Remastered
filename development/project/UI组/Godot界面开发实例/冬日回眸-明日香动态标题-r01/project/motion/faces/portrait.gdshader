shader_type canvas_item;
render_mode unshaded;

#include "res://motion/faces/eyes.gdshaderinc"

uniform vec4 motion_lips;
// Unit axis along the resting lips, original aperture, curvature.
uniform vec4 motion_lip_shape;
uniform float motion_opening;
uniform float motion_smile;
uniform float motion_wide;
uniform float motion_preserve;
uniform vec4 motion_protect;
uniform sampler2D motion_palette : source_color, filter_linear, repeat_disable;
uniform sampler2D motion_shut : source_color, filter_linear, repeat_disable;
uniform sampler2D motion_fringe : source_color, filter_linear, repeat_disable;
uniform vec3 motion_asuka;
uniform sampler2D motion_closed : source_color, filter_linear, repeat_disable;
uniform vec2 motion_closed_size;
uniform vec3 motion_closed_map;
uniform vec2 motion_closed_arch;
uniform bool motion_glasses;

vec3 native_lid(vec2 p, vec3 original, vec3 moved, vec4 box, float row) {
	if (box.z <= 0.0) { return moved; }
	vec2 q = (p-box.xy)/box.zw;
	if (q.x <= -0.16 || q.x >= 1.16 || q.y <= -0.16 || q.y >= 1.25) {
		return moved;
	}
	vec4 profile = texture(motion_lids,vec2((clamp(q.x,0.0,1.0)*127.0+0.5)/128.0,row));
	vec2 uv = (p*motion_closed_map.x+motion_closed_map.yz)/motion_closed_size;
	vec3 shut = texture(motion_closed,uv).rgb;
	float h = box.w;
	float border = max(box.y-0.14*h,profile.r-0.15*h);
	float mask = smoothstep(border,border+0.078*h,p.y);
	mask *= smoothstep(-0.16,-0.065,min(q.x,1.0-q.x))*(1.0-smoothstep(1.12,1.25,q.y));
	float b = motion_blink;
	// Stable strands and cheek colours should remain fixed while the upper
	// brush travels. At full closure, the real painting supplies the lashes.
	float stable = (1.0-smoothstep(0.045,0.22,length(original-shut)))*(1.0-motion_flesh(original));
	stable *= max(smoothstep(0.22,0.42,abs(q.x-0.5)),1.0-smoothstep(0.08,0.36,q.y));
	// A frowning donor can have a lower eyebrow than the current expression.
	// Reject dark strokes there unless the same strand crosses both drawings.
	float arch = row < 0.5 ? motion_closed_arch.x : motion_closed_arch.y;
	float roof = clamp(arch-0.30,-0.05,0.234);
	float high = 1.0-smoothstep(roof-0.055,roof+0.092,q.y);
	float strand = max(profile.a,stable*smoothstep(0.20,0.43,abs(q.x-0.5)));
	if (motion_glasses) {
		// The rim, lens and overlaid bangs occur in both original paintings.
		// Preserve the shared lens pixels throughout a blink.
		strand = 1.0;
		stable = max(stable,1.0-smoothstep(0.018,0.114,length(original-shut)));
	}
	shut = mix(shut,moved,high*(1.0-strand));
	float crest = mix(profile.r,profile.b,b);
	float above = 1.0-smoothstep(crest-h*0.175,crest-h*0.070,p.y);
	float cover = max(stable,above*motion_flesh(shut))*smoothstep(0.03,0.20,b);
	cover = max(cover,profile.a*above*smoothstep(0.08,0.34,b));
	if (motion_glasses) {
		cover = max(cover,above*smoothstep(0.045,0.20,b));
	}
	float contact = smoothstep(0.76,0.962,b);
	return mix(moved,shut,mask*mix(cover,1.0,contact));
}

vec3 asuka_lashes(vec2 pt, vec3 base) {
	vec2 p = (pt-motion_asuka.yz)/motion_asuka.x-vec2(300.0,144.0);
	if (p.y < 62.0 || p.y > 145.0 || p.x < 43.0 || p.x > 263.0) { return base; }
	bool left = p.x < 142.0;
	float mask = left ? smoothstep(43.0,51.0,p.x)*(1.0-smoothstep(128.0,136.0,p.x))
		: smoothstep(157.0,166.0,p.x)*(1.0-smoothstep(254.0,263.0,p.x));
	float border = left ? 74.0+0.25*max(0.0,86.0-p.x) : 65.5+0.14*abs(p.x-205.0);
	mask *= smoothstep(border,border+5.0,p.y)*(1.0-smoothstep(135.0,144.0,p.y));
	float meet = left ? 88.0+0.46*max(0.0,83.0-p.x) : 80.5+0.20*max(0.0,p.x-218.0);
	vec3 fringe = texture(motion_fringe,(p-vec2(46))/vec2(220,64)).rgb;
	vec3 shut = texture(motion_shut,p/vec2(280,216)).rgb;
	vec3 paint = mix(fringe,shut,smoothstep(meet-1.7,meet+1.7,p.y));
	return mix(base,paint,mask*smoothstep(0.86,0.985,motion_blink));
}

vec2 motion_lip_uv(vec2 local) {
	vec2 axis = motion_lip_shape.xy;
	vec2 normal = vec2(-axis.y,axis.x);
	return (motion_lips.xy+motion_lips.zw*0.5+axis*local.x+normal*local.y)/motion_size;
}

vec3 motion_lip_pixel(sampler2D src, vec2 p, vec3 original) {
	vec2 rel = p-motion_lips.xy-motion_lips.zw*0.5;
	vec2 axis = motion_lip_shape.xy;
	float w = motion_lips.z;
	float h = motion_lips.w;
	float q = motion_opening;
	float native = motion_lip_shape.z;
	float curve = motion_lip_shape.w;
	float rounded = 1.0-smoothstep(0.12,0.70,curve);
	vec2 xy = vec2(dot(rel,axis),dot(rel,vec2(-axis.y,axis.x)));
	if (motion_preserve > 0.0) {
		// For beards, an object at one corner or a thick inked lip, shift
		// just the painted pixels inside the explicitly measured rectangle.
		vec2 unit = abs(xy)/motion_lips.zw;
		if (any(greaterThanEqual(unit,vec2(0.5)))) { return original; }
		float room = 1.0-smoothstep(0.34,0.5,max(unit.x,unit.y));
		if (motion_protect.z > 0.0) {
			vec2 edge = max(motion_protect.xy-p,p-motion_protect.xy-motion_protect.zw);
			room *= smoothstep(0.0,2.5,max(edge.x,edge.y));
		}
		if (room <= 0.0) { return original; }
		float amount = motion_preserve*q*room;
		vec2 sample_at = vec2(xy.x,(xy.y-h*0.115*amount)/(1.0+0.26*amount));
		vec2 sample_uv = motion_lip_uv(sample_at);
		if (motion_protect.z > 0.0) {
			vec2 at = sample_uv*motion_size;
			vec2 edge = max(motion_protect.xy-at,at-motion_protect.xy-motion_protect.zw);
			if (max(edge.x,edge.y) <= 0.75) { return original; }
		}
		return texture(src,sample_uv).rgb;
	}
	vec2 margin = vec2(w*0.70+1.5, max(w*0.61,h*0.91)+1.5);
	if (any(greaterThan(abs(xy),margin))) { return original; }
	float feather = max(1.15,w*0.066);
	float region = 1.0-smoothstep(margin.x-feather,margin.x,abs(xy.x));
	region *= 1.0-smoothstep(margin.y-feather,margin.y,abs(xy.y));

	// A painted open mouth already has its own interior. Move just the jaw
	// and corners, without replacing its contours or changing the emotion.
	if (native >= 0.49) {
		vec2 overflow = abs(xy)-motion_lips.zw*0.5;
		float near_lip = 1.0-smoothstep(0.55,6.0,max(overflow.x,overflow.y));
		if (near_lip <= 0.0) { return original; }
		float jaw_move = q*min(1.0,24.0/h);
		vec2 inverse = vec2(xy.x/(1.0-0.071*q),(xy.y-h*0.075*jaw_move)/(1.0+0.235*jaw_move));
		return mix(original,texture(src,motion_lip_uv(inverse)).rgb,region*near_lip);
	}

	// A closed or lightly parted mouth keeps the lips' original slope.
	float jaw = mix(1.0,0.44,motion_wide);
	float radius = w*0.49*(1.0+0.16*rounded*q*jaw);
	float u = xy.x/radius;
	float x = clamp(u,-1.0,1.0);
	float arc = max(0.0,1.0-x*x);
	float smile = curve*(0.105+0.033*motion_smile)*w*jaw*(0.56-x*x);
	float extent = max(0.0,h-0.22*w)*native+q*w*jaw*mix(0.424,0.585,rounded);
	float height = extent*mix(pow(arc,0.8),sqrt(arc),rounded);
	float top = smile - 0.065*w*q*jaw + rounded*(0.20*extent-0.5*height);
	float v = (xy.y-top)/max(0.75,height);
	float aa = max(0.74,0.033*w*mix(1.0,0.64,motion_wide));
	float edge = min(min(xy.y-top,top+height-xy.y),radius-abs(xy.x));
	float flank = smoothstep(0.42,1.0,abs(x));

	// Replace only the original brush and the opening. Sample local skin
	// above both ends of the stroke; carry the lower lip accent down with it.
	float above = -max(0.5*h+1.35,w*0.195);
	vec3 column = texture(src,motion_lip_uv(vec2(xy.x,above))).rgb;
	vec3 left = texture(src,motion_lip_uv(vec2(-0.37*w,above))).rgb;
	vec3 right = texture(src,motion_lip_uv(vec2(0.37*w,above))).rgb;
	vec3 grad = mix(left,right,smoothstep(-0.37*w,0.37*w,xy.x));
	// Use this drawing's own skin, including dark complexions and shadows.
	// A strand or nose stroke in one column cannot stripe the entire lip.
	vec3 skin = mix(column,grad,smoothstep(0.065,0.20,length(column-grad)));
	float offset = 0.183*w*q*arc*jaw;
	float clear = max(0.52*h+1.0,w*0.153);
	float clear_top = smoothstep(-clear-aa,-clear,xy.y);
	float clear_bottom = 1.0-smoothstep(clear+offset,clear+offset+aa,xy.y);
	vec3 moved = texture(src,motion_lip_uv(xy-vec2(0.0,offset))).rgb;
	vec3 base = mix(original,moved,smoothstep(0.0,clear,xy.y));
	float across = 1.0-smoothstep(0.46*w,0.60*w,abs(xy.x));
	float stroke = smoothstep(0.015,0.095,length(base-skin));
	base = mix(base,skin,clear_top*clear_bottom*across*stroke);

	// Use CUT's existing enamel and tongue pigment as a palette. The width,
	// tilt, curvature and ink at the corners belong to the current drawing.
	float teeth = 0.155+0.072*rounded;
	float row = mix(167.4+1.9*clamp(v/teeth,0.0,1.0),170.5+16.1*clamp((v-teeth)/(1.0-teeth),0.0,1.0),
		smoothstep(teeth-0.033,teeth+0.033,v));
	vec3 tongue = texture(motion_palette,vec2(163.6+9.1*x,row)/vec2(280.0,216.0)).rgb;
	vec3 pigment = texture(motion_palette,vec2(150.5,171.5)/vec2(280.0,216.0)).rgb;
	vec3 corner = texture(src,motion_lip_uv(vec2(sign(x)*0.423*w,-curve*0.043*w))).rgb;
	vec3 ink = mix(min(corner,vec3(0.67,0.37,0.33)),pigment,0.25+0.24*flank);
	float shade = flank*(0.40-0.12*x)+0.19*smoothstep(teeth,teeth+0.08,v)*(1.0-smoothstep(0.35,0.7,v));
	tongue = mix(tongue,pigment,shade);
	float ambient = mix(0.52,1.0,smoothstep(0.35,0.94,0.5*(skin.r+skin.g)));
	tongue *= mix(0.5+0.5*ambient,ambient,smoothstep(teeth-0.06,teeth+0.06,v));
	ink *= ambient;
	vec3 color = mix(base,tongue,smoothstep(-0.62*aa,0.71*aa,edge));
	float brush = 1.0-smoothstep(0.15*aa,1.14*aa,abs(xy.y-top));
	brush *= 1.0-smoothstep(radius-0.30*aa,radius+aa,abs(xy.x));
	color = mix(color,ink,brush);
	color = mix(color,ink,(1.0-smoothstep(0.05*aa,aa,abs(edge)))*(0.17+0.67*flank));
	return mix(original,color,region*smoothstep(0.0,0.19,q));
}

void fragment() {
	vec4 original = texture(TEXTURE,UV);
	vec4 base = motion_eyes(TEXTURE,UV,original);
	if (motion_asuka.x > 0.0 && motion_blink > 0.86) {
		base.rgb = asuka_lashes(UV*motion_size,base.rgb);
	} else if (motion_closed_map.x > 0.0 && motion_blink > 0.0 && base.a > 0.995) {
		base.rgb = native_lid(UV*motion_size,original.rgb,base.rgb,motion_eye0,0.25);
		base.rgb = native_lid(UV*motion_size,original.rgb,base.rgb,motion_eye1,0.75);
	}
	if (motion_opening > 0.0 && motion_lips.z > 0.0 && base.a > 0.995) {
		base.rgb = motion_lip_pixel(TEXTURE,UV*motion_size,base.rgb);
	}
	COLOR = base;
}
