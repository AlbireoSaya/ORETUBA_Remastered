shader_type canvas_item;
render_mode unshaded;

#include "res://motion/faces/eyes.gdshaderinc"

#include "res://motion/faces/speech.gdshaderinc"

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

void fragment() {
	vec4 original = texture(TEXTURE,UV);
	vec4 base = motion_eyes(TEXTURE,UV,original);
	if (motion_asuka.x > 0.0 && motion_blink > 0.86) {
		base.rgb = asuka_lashes(UV*motion_size,base.rgb);
	} else if (motion_closed_map.x > 0.0 && motion_blink > 0.0 && base.a > 0.995) {
		base.rgb = native_lid(UV*motion_size,original.rgb,base.rgb,motion_eye0,0.25);
		base.rgb = native_lid(UV*motion_size,original.rgb,base.rgb,motion_eye1,0.75);
	}
	if ((motion_opening > 0.0 || speech_weight > 0.0) && speech_axis.y > 0.0 && base.a > 0.995) {
		base.rgb = speech_pixel(TEXTURE,UV*motion_size,base.rgb);
	}
	COLOR = base;
}
