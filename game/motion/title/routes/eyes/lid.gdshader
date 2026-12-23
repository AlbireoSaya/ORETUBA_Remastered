shader_type canvas_item;
render_mode unshaded;

uniform sampler2D trace : filter_linear, repeat_disable;
uniform sampler2D closed_art : source_color, filter_linear, repeat_disable;
uniform int style_id;
uniform bool use_art;
uniform bool laughing;
uniform vec2 along;
uniform vec2 span_x;
uniform vec4 iris;
uniform vec2 glint;
uniform float toward;
uniform float rim;
uniform float weight;
uniform float closure;
uniform float smile;
uniform float joy;
uniform vec2 gaze;
uniform bool wire;
varying vec2 chart;

#include "res://routes/eyes/skin.gdshaderinc"

void vertex() {
	chart = VERTEX;
}

float oval(vec2 p, vec2 radius) {
	vec2 d = p / radius;
	return 1.0 - smoothstep(0.38, 1.05, dot(d,d));
}

float stroke(vec2 p, vec2 a, vec2 b, float r) {
	vec2 stepper = b - a;
	float t = clamp(dot(p - a, stepper) / dot(stepper, stepper), 0.0, 1.0);
	float d = length(p - a - stepper * t) - r * (1.0 - t);
	return (1.0 - smoothstep(-0.76, 0.76, d)) * (1.0 - smoothstep(0.75, 1.0, t));
}

vec3 paint_lashes(vec3 base, vec2 p, float depth, float unit, float amount, float center, float aa) {
	float s = abs(unit);
	float half_depth = depth * 0.5;
	float local_y = p.y - center;
	float gap = abs(local_y) - half_depth;
	float band = (1.0 - smoothstep(-aa, aa, gap)) * (1.0 - smoothstep(0.84, 1.02, s));
	float root = smoothstep(0.46, 1.02, s);
	vec2 plume = vec2(s * 90.0, local_y * 11.0 / weight);
	plume.y -= (s * 90.0 - 67.0) * (unit > 0.0 ? 0.12 : 0.03);
	float tufts = stroke(plume, vec2(57,1), vec2(67,11), 2.4);
	tufts = max(tufts, stroke(plume, vec2(63,2), vec2(74,13), 2.8));
	tufts = max(tufts, stroke(plume, vec2(69,1), vec2(81,13), 2.6));
	tufts = max(tufts, stroke(plume, vec2(76,0), vec2(89,10), 2.2));
	float coverage = max(band, tufts * 0.76);
	float warmth = root * (0.33 + 0.67 * smoothstep(-0.8, 0.9, local_y / max(1.0, half_depth)));
	vec3 black = (style_id == 4 || style_id == 7) ? vec3(0.207,0.049,0.036) : vec3(0.047,0.026,0.051);
	if (style_id == 8) {
		black = vec3(0.080,0.054,0.116);
	}
	vec3 ink = mix(black, vec3(0.55,0.30,0.254), warmth);
	float reflection = oval(vec2(unit + 0.18, local_y / weight + 0.04),vec2(0.077,0.19));
	reflection += oval(vec2(unit - 0.32, local_y / weight - 0.03),vec2(0.065,0.18));
	ink = mix(ink, vec3(0.991,0.972,0.93), reflection * smoothstep(0.74,1.0,amount) * (0.40 + 0.49 * joy));
	float shadow = (1.0 - smoothstep(0.0, aa * 5.0, gap)) * (1.0 - smoothstep(0.68, 0.99, s));
	base *= vec3(1.0) - vec3(0.064,0.098,0.1) * shadow;
	return mix(base, ink, coverage * (1.0 - 0.21 * warmth));
}

// Both Misaki paintings show the bangs behind the top lash. Follow each
// visible edge into the small area uncovered by a blink. Use a cross section
// of that very lock for its colours, including cool and warm edge shading.
// Coordinates are in the rotated, full-resolution face chart of the CG.
vec3 misaki_strand(sampler2D src, vec2 origin, vec2 du, vec2 dv, vec2 p, vec3 skin,
		vec4 root, vec2 tip, vec3 row) {
	float t = clamp((p.y - root.z) / (tip.y - root.z), -0.45, 1.0);
	vec2 edges = mix(root.xy, vec2(tip.x), t) + root.w * t * (1.0 - t);
	float d = min(p.x - edges.x, edges.y - p.x);
	if (d < -5.0 || p.y > tip.y + 3.0) {
		return skin;
	}
	float s = clamp((p.x - edges.x) / max(0.35, edges.y - edges.x), 0.0, 1.0);
	vec3 pigment = texture(src, origin + du * mix(row.x,row.y,s) + dv * row.z).rgb;
	float shade = (1.0 - smoothstep(0.1, 4.0, abs(p.x - edges.y - 1.4))) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 3.0, p.y));
	float ink = smoothstep(-1.06, 1.06, d) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 0.45, p.y));
	float edge = 1.0 - smoothstep(0.0, 2.3, d);
	return mix(skin - shade * vec3(0.009,0.041,0.030), pigment * (1.0 - 0.21 * edge), ink);
}

vec3 misaki_lids(sampler2D src, vec2 origin, vec2 du, vec2 dv, vec2 p, int style) {
	float x = p.x;
	float y = p.y;
	vec3 skin;
	if (style == 11) {
		skin = mix(vec3(1.0,0.963,0.875),vec3(1.0,0.914,0.826),smoothstep(336.0,529.0,x));
		if (x < 300.0) {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(112.1,123.2,141.0,-2.4),vec2(131,168),vec3(110,120,135));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(135,139.8,130,-0.7),vec2(149,152),vec3(128,131,116));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(145.1,166.0,127,-6.5),vec2(180,163),vec3(138.8,161.0,114.8));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(177.3,190.2,119,-2.5),vec2(199,148),vec3(176,186,116));
		} else {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(381.8,402.9,138,-4.1),vec2(414,153.6),vec3(372.8,398.2,130.5));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(441,454.6,116,-2.6),vec2(477,143),vec3(436,447,112));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(456,482,116,-6.5),vec2(489,150),vec3(455,481,114));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(488.1,496.3,115,2.2),vec2(484,143),vec3(489,496,111));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(508.6,513.3,121,1.5),vec2(501,151),vec3(511,513,114));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(522.4,537.2,129,4.5),vec2(514,155),vec3(524,539,118));
			if (x > 545.0) {
				float side = smoothstep(152.0,198.0,y);
				float u = x + 1.5 * side;
				vec3 top = texture(src,origin + du * u + dv * 142.0).rgb;
				vec3 end = texture(src,origin + du * (u - 1.5) + dv * 206.0).rgb;
				skin = mix(skin, mix(top,end,side), smoothstep(548.8,551.4,u));
			}
		}
	} else {
		skin = mix(vec3(1.0,0.955,0.870),vec3(1.0,0.936,0.855),smoothstep(108.0,334.0,x));
		if (x < 240.0) {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(119.2,123.4,153,-1.2),vec2(129,172),vec3(115,118,141));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(129.0,142.3,150,-3.3),vec2(145.6,177),vec3(124,139,138));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(146.5,149.5,148,-1.4),vec2(159,172),vec3(142,143,126));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(156,171.8,147,-3.5),vec2(181,176),vec3(154,169,136));
		} else {
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(302.0,306.4,163,-1.2),vec2(311.8,174),vec3(297,300,153));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(319.1,329.0,150,-2.0),vec2(337,169),vec3(314,326,139));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(335,355.6,146,-2.6),vec2(355.1,179),vec3(334.5,355.5,134));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(359.7,362.0,146,0.4),vec2(358,171),vec3(361,363,132));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(365.6,382.9,146,2.8),vec2(365,179),vec3(368,384,136));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(389,391.8,146,0.6),vec2(384,177),vec3(391,392,132));
			skin = misaki_strand(src,origin,du,dv,p,skin,vec4(396.2,410.3,156,2.1),vec2(390,188),vec3(398,411,146));
			if (x > 409.0) {
				float side = smoothstep(163.0,215.0,y);
				float u = x - 4.5 * side;
				vec3 top = texture(src,origin + du * u + dv * 152.0).rgb;
				vec3 end = texture(src,origin + du * (u + 4.5) + dv * 227.0).rgb;
				skin = mix(skin, mix(top,end,side), smoothstep(411.5,414.2,u));
			}
		}
	}
	return skin;
}

void fragment() {
	vec2 p = chart;
	vec2 down = vec2(-along.y, along.x);
	vec2 du = along * TEXTURE_PIXEL_SIZE;
	vec2 dv = down * TEXTURE_PIXEL_SIZE;
	float x = p.x;
	float y = p.y;
	float s = (x - span_x.x) / (span_x.y - span_x.x);
	float u = (2.0 * s - 1.0) * toward;
	float z = abs(u);
	vec3 original = texture(TEXTURE, UV).rgb;
	vec4 line = texture(trace, vec2((0.5 + 255.0 * clamp(s, 0.0, 1.0)) / 256.0, laughing ? 0.75 : 0.25));
	float b = closure + 0.048 * closure * (1.0 - closure) * toward;
	float aa = clamp(weight * 0.085, 0.83, 1.68);
	float pad = max(2.6, 0.23 * weight);
	float flank = smoothstep(span_x.x - pad, span_x.x + 0.10, x) * (1.0 - smoothstep(span_x.y - 0.10, span_x.y + pad, x));
	float patch_area = flank * smoothstep(line.x - pad, line.x - 0.25, y) * (1.0 - smoothstep(line.z + 0.65, line.z + pad + 1.5, y));

	// Gaze moves within the aperture. The highlights drift on a shallower
	// arc, and the lower edge and tear layer stay attached to the cheek.
	float eye_width = 1.0 - smoothstep(0.84, 1.21, abs(x - iris.x) / iris.z);
	float guard = smoothstep(0.0, 0.40 * iris.w, y - line.y) * (1.0 - smoothstep(rim - 0.52 * iris.w, rim - 1.0, y));
	float glint_area = oval(p - glint, vec2(0.32,0.28) * iris.zw);
	float watch = (1.0 - smoothstep(0.45, 0.94, b)) * eye_width * guard;
	vec2 shift = gaze * iris.zw * vec2(0.103,0.076) * watch * (1.0 - 0.22 * glint_area);
	float lift = weight * (0.154 * smile + 0.27 * b * b);
	shift.y -= lift * smoothstep(rim - 1.45 * weight, rim, y) * (1.0 - smoothstep(0.62,0.90,z));
	vec3 opened = texture(TEXTURE, UV - shift.x * du - shift.y * dv).rgb;
	opened += vec3(0.059,0.046,0.044) * glint_area * (smile * 0.50 + length(gaze) * 0.47);

	float target = line.w;
	float arch = smoothstep(0.0,0.98,joy);
	if (!use_art) {
		float happiness = style_id == 8 ? 0.36 : 1.0;
		float high = iris.y + iris.w * (0.045 + 0.52 * u * u);
		target = mix(target, high, arch * happiness);
	}
	float taper = (1.0 - 0.31 * z * z) * (1.0 - smoothstep(0.82,1.06,z));
	// Register the two ink edges in space. Cross-fading a translated eyelash
	// with its resting copy would show both reflections at once.
	float contact = smoothstep(0.805, 0.976, b);
	float stroke_t = use_art ? b + (1.0 - b) * contact : b;
	float depth = max(0.0, mix(line.y - line.x, weight * taper, stroke_t));
	float center = mix(0.5 * (line.x + line.y), target, stroke_t);
	float bottom = center + 0.5 * depth;
	bool misaki = style_id == 11 || style_id == 12;
	float iris_distance = abs(x - iris.x) / iris.z;
	// Preserve both canthi. Close the outer edges of the slit slightly ahead
	// of the iris and keep a real column of the old lower ink at the centre.
	// line.z includes the irregular edge of the original eye and cheek.
	float apex = mix(0.5 * (span_x.x + span_x.y), iris.x, 0.70);
	float radius = min(iris.z * 1.82, (span_x.y - span_x.x) * 0.465);
	float landing = smoothstep(0.476,0.935,b);
	float offset = abs(x-apex) / (radius * (1.0 - 0.12 * landing));
	float sides = smoothstep(0.29,1.052,offset);
	float lip = min(rim - lift, line.z + aa);
	// The upturned drawing is the upper line. Taking its changing Y for
	// both edges would cancel the arc across the pupil. Sample its middle
	// height once and let the lower arc meet its ends from below.
	float at_iris = clamp((iris.x-span_x.x)/(span_x.y-span_x.x),0.0,1.0);
	float midline = texture(trace,vec2((0.5+255.0*at_iris)/256.0,laughing ? 0.75 : 0.25)).w;
	float bottom_target = min(target,mix(midline,target,0.17));
	float lower = mix(lip, bottom_target + 0.065 * weight, landing);
	float join = smoothstep(0.385,0.746,b);
	lower -= 0.21 * weight * smoothstep(0.0,1.18,iris_distance) * join;
	lower = mix(lower,min(lower,center - 0.13*weight),sides*join);
	// Bring the lower boundary in from outside the real painted footprint.
	// A whole-window tint during this motion causes visible grey polygons.
	lower = mix(line.z + pad + 3.0, lower, smoothstep(0.255,0.535,b));
	float cap = 1.0 - smoothstep(bottom - aa, bottom + aa, y);
	float wing = smoothstep(0.61, 0.88, z);
	float edge_mask = 1.0 - smoothstep(0.02, 1.38, (y-line.y)/weight);
	cap = max(cap, wing * edge_mask);
	if (use_art) {
		cap = max(cap, smoothstep(0.72, 0.91, z));
	}
	// The outside point near (731,299) belongs to the open KOB27 eye.
	// Once the upper lid passes it the underlying cheek must also cover
	// this last piece of open ink between the moving and lower edges.
	if (style_id == 10 && toward > 0.0 && x > 721.0 && x < 748.0) {
		float outside = smoothstep(721.0,729.0,x) * (1.0 - smoothstep(741.0,748.0,x));
		outside *= smoothstep(275.0,292.0,y) * (1.0 - smoothstep(307.0,314.0,y));
		cap = max(cap,outside * smoothstep(0.23,0.514,b));
	}
	float softness = misaki ? aa * 1.57 : aa;
	float lower_cover = smoothstep(lower - softness, lower + softness, y);
	float strength = smoothstep(0.0,0.114,b);
	vec3 moving = opened;

	// Close with the authored drawing whenever a matching expression exists.
	// Pin the bangs and eyebrow outside a narrow band around the lash itself.
	vec3 settled;
	vec3 below;
	if (use_art) {
		// Register the lash centres, never the complete features. Use a
		// separate cheek sample below to avoid a second, stationary lash.
		float travel = target - center;
		float h = y - center;
		float near_lash = 1.0 - smoothstep(0.79 * weight, 1.32 * weight, abs(h));
		vec3 shifted_art = texture(closed_art, UV + dv * travel).rgb;
		settled = texture(closed_art, UV).rgb;
		// Some corners contain a very fine downward flick on the shut sheet.
		// Projecting its last texel into the gap draws a standing vertical
		// line. Step just beyond that actual flick in the affected columns.
		float clearance = 1.10;
		if (style_id == 2) {
			clearance += 0.28 * (1.0 - smoothstep(16.0,34.0,abs(x-140.0)));
		} else if (style_id == 6) {
			if (toward < 0.0) {
				clearance += 0.70 * (1.0 - smoothstep(135.0,160.0,x));
			} else if (laughing) {
				clearance += 0.53 * smoothstep(644.0,664.0,x);
			}
		} else if (style_id == 9) {
			clearance += 0.39;
		} else if (style_id == 10 && toward < 0.0) {
			clearance += 0.27 * (1.0 - smoothstep(176.0,198.0,x));
		}
		below = texture(closed_art, UV + dv * max(0.0, target + clearance * weight - y)).rgb;
		// Preserve the real pearl on the cheek itself. Clamping to a row
		// that intersects it would pull the same bright texel up the face.
		if (style_id == 6 && toward < 0.0) {
			float cheek_x = smoothstep(72.0,82.0,x) * (1.0 - smoothstep(139.0,155.0,x));
			float sample_y = 334.0 + 0.10 * (y - 315.0);
			vec3 cheek_pixel = texture(TEXTURE, UV + dv * max(0.0,sample_y-y)).rgb;
			below = mix(below,cheek_pixel,cheek_x);
		} else if (style_id == 6 && toward > 0.0) {
			// The outer corner follows the temple. An offset along its normal
			// can cross the two fine strokes inside the ear. Follow the actual
			// slope of the ear in both drawings, without stretching its ink.
			float cheek_y = (laughing ? 362.0 : 344.0) + 0.07 * (y-319.0);
			float ear_limit = 332.0 + 0.04 * (y-319.0) - 1.92 * (x-716.0);
			cheek_y = min(cheek_y,ear_limit);
			float cheek_x = smoothstep(633.0,662.0,x);
			if (laughing) {
				float inside = 1.0 - smoothstep(520.0,543.0,x);
				cheek_y = mix(cheek_y,315.0 + 0.10 * (y-300.0),inside);
				cheek_x = max(cheek_x,inside);
			}
			vec3 cheek_pixel = texture(closed_art,UV + dv * max(0.0,cheek_y-y)).rgb;
			below = mix(below,cheek_pixel,cheek_x);
		} else if (style_id == 10 && toward > 0.0) {
			// KOB27A. The diagonal contour of the ear starts at x=750
			// (y=333) and runs down towards x=733 (y=367). Register
			// to the bare cheek under the lashes, before that contour.
			float cheek_y = 341.0 + 0.07*(y-340.0) - 0.83*(x-734.0);
			vec3 cheek_pixel = texture(closed_art,UV + dv * max(0.0,cheek_y-y)).rgb;
			below = mix(below,cheek_pixel,smoothstep(702.0,716.0,x));
		} else if (style_id == 2) {
			float cheek_x = smoothstep(260.0,278.0,x) * (1.0 - smoothstep(315.0,324.0,x));
			float sample_y = 222.5 + 0.05 * (y - 209.0);
			vec3 cheek_pixel = texture(closed_art, UV + dv * max(0.0,sample_y-y)).rgb;
			// MIY05A places the cheek glint 12 source pixels above MIY05.
			// Expose the actual MIY05 cheek there while the lower lid moves.
			float glint_patch = oval(p - vec2(292.8,233.1),vec2(15.5,9.65));
			glint_patch *= 1.0 - smoothstep(238.4,239.8,y);
			cheek_pixel = mix(cheek_pixel,original,glint_patch);
			below = mix(below,cheek_pixel,cheek_x);
			// MIY05A. The lash stops before the right lock. Keep the
			// painted hair at its own coordinate instead of projecting it
			// vertically from the outside of the cheek into the eye.
			float edge_y = 214.0 - 2.15 * max(0.0,x-335.0);
			vec3 at_edge = texture(closed_art,UV + dv * max(0.0,edge_y-y)).rgb;
			at_edge = mix(at_edge,settled,smoothstep(341.0,345.0,x));
			below = mix(below,at_edge,smoothstep(318.0,331.0,x));
		}
		// When the wings are narrower on the shut drawing, retain the
		// stationary skin beyond the tip. Below the moving brush the old
		// position must be clear even while the pupil is still partly visible.
		vec2 ends = span_x;
		if (style_id == 2) { ends = vec2(77.0,336.0); }
		if (style_id == 5) { ends = toward < 0.0 ? vec2(88.0,270.0) : vec2(391.0,572.0); }
		if (style_id == 6) { ends = toward < 0.0 ? vec2(84.0,303.0) : vec2(471.0,716.0); }
		if (style_id == 10) { ends = toward < 0.0 ? vec2(120.0,352.0) : vec2(490.0,729.0); }
		float painted = smoothstep(ends.x-1.5,ends.x+5.0,x) * (1.0 - smoothstep(ends.y-5.0,ends.y+1.5,x));
		// On KOB27 a strand crosses the far end of the authored eyelash.
		// Pin that strand to the cheek instead of sweeping it over the lid.
		if (style_id == 10 && toward < 0.0) {
			painted *= smoothstep(125.0,146.0,x + min(0.0,h) * 0.44);
		}
		vec3 clear_skin = mix(settled, below, smoothstep(0.18,0.61,h / weight) * painted);
		vec3 falling = mix(clear_skin, shifted_art, near_lash * painted);
		// The last reddish fold in MIY05A is longer than the dark lash.
		// Register it as a second strip of the actual drawing. The untouched
		// gap between the fold and the brush supplies the exposed paper.
		if (style_id == 2 && x > 293.0 && x < 348.5) {
			float dx = x - 298.0;
			float old_fold = 150.55 + 0.138 * dx + 0.0035 * dx * dx;
			float extent = smoothstep(293.0,324.0,x) * (1.0 - smoothstep(345.2,348.5,x));
			float here = 1.0 - smoothstep(2.7,5.6,abs(y-old_fold));
			float there = 1.0 - smoothstep(2.7,5.6,abs(y+travel-old_fold));
			vec3 paper = texture(closed_art, UV + dv * (old_fold + 7.0 - y)).rgb;
			float keep_moving = near_lash * painted;
			falling = mix(falling,paper,extent * here * (1.0 - keep_moving));
			falling = mix(falling,shifted_art,extent * there);
		}
		// MIY05A: the crease passes behind the fine central lock.
		// Restore the actual lock in place as each column is revealed;
		// the moving lash itself remains in front, as in the open painting.
		if (style_id == 2 && x > 304.0 && x < 331.0) {
			float q = x-308.0;
			float tip = 148.5 - 0.83*q - 0.067*q*q;
			float strand = smoothstep(304.0,307.0,x) * (1.0 - smoothstep(327.0,331.0,x));
			strand *= 1.0 - smoothstep(tip+0.4,tip+2.5,y);
			strand *= 1.0 - smoothstep(center-0.81*weight,center-0.52*weight,y);
			strand *= 1.0 - smoothstep(0.37,0.84,settled.g);
			falling = mix(falling,settled,strand);
		}
		// KOB27A. The outer fold continues to (731,311) while the
		// dark lash below it ends sooner. Carry the whole fine stroke
		// independently, without revealing its stationary tip a frame early.
		if (style_id == 10 && toward > 0.0 && x > 714.0 && x < 740.0) {
			float side = smoothstep(714.0,721.5,x) * (1.0 - smoothstep(734.0,740.0,x));
			float old_tip = smoothstep(297.0,302.0,y) * (1.0 - smoothstep(325.0,331.0,y));
			float arc = 303.4 + 0.63*(x-719.0);
			float last_columns = smoothstep(719.5,726.0,x) * (1.0 - smoothstep(732.5,735.5,x));
			float vacant = 1.0 - smoothstep(5.0,8.0,abs(y-arc));
			float moving_tip = 1.0 - smoothstep(3.2,5.8,abs(y+travel-arc));
			float exposed = side * old_tip * smoothstep(0.22,0.73,h/weight);
			exposed = max(exposed,last_columns * vacant * (1.0 - near_lash * painted));
			falling = mix(falling,below,exposed);
			falling = mix(falling,shifted_art,last_columns*moving_tip);
		}
		if (style_id == 5 && toward > 0.0) {
			// NAR25A also includes long comic stress lines. Keep the ink
			// inside the lid; those lines do not belong to the selected CG.
			vec3 complexion = skin_at(p, 5);
			float top_cut = smoothstep(-0.61,-0.34,(y-target) / weight);
			float low_cut = 1.0 - smoothstep(0.46,0.75,(y-target) / weight);
			settled = mix(complexion,settled,top_cut * low_cut);
			falling = mix(shifted_art, complexion, smoothstep(0.42,0.78,abs(h)/weight));
			below = complexion;
		}
		if (style_id == 2 || style_id == 5) {
			// Do not borrow the alternative cheek highlight as well.
			float pearl = smoothstep(0.86,0.965,settled.g) * smoothstep(rim + 3.0,rim + 10.0,y);
			pearl *= smoothstep(0.91,0.99,original.r) * smoothstep(0.045,0.16,original.r-original.b);
			settled = mix(settled, original, pearl);
		}
		moving = mix(moving, falling, cap);
	} else {
		float fold_y = center - weight * 1.54;
		float crease = (1.0 - smoothstep(0.15 * aa, 1.55 * aa, abs(y - fold_y))) * (1.0 - smoothstep(0.52,0.84,z));
		if (style_id == 11 || style_id == 12) {
			settled = misaki_lids(TEXTURE, UV - du * x - dv * y, du, dv, p, style_id);
		} else {
			settled = skin_at(p, style_id);
		}
		// Keep the original cheek wherever a full-strength skin pixel is
		// already available. It retains the side-light and the fine blush.
		float cheek_at = rim + 1.38 * weight + 3.0;
		vec3 cheek = texture(TEXTURE, UV + dv * (cheek_at - y)).rgb;
		float bare = smoothstep(0.93,0.989,cheek.r) * smoothstep(0.075,0.153,cheek.r-cheek.b);
		bare *= smoothstep(0.56,0.73,cheek.g) * smoothstep(rim - 1.37 * weight,cheek_at,y);
		bare *= 1.0 - smoothstep(0.61,0.84,z);
		settled = mix(settled,cheek,bare);
		// The skin fold remains underneath any fringe crossings.
		if (misaki) {
			crease *= smoothstep(0.53,0.94,settled.r);
		}
		settled *= vec3(1.0) - vec3(0.17,0.34,0.32) * crease * smoothstep(0.22,0.88,b);
		below = settled;
		moving = mix(moving, settled, cap);
	}

	// Translate the original lower brush as a single ribbon. Neither the iris
	// nor the skin under it is squashed to fit the remaining aperture.
	float shrink = 1.0 - 0.79 * smoothstep(0.485,0.742,b);
	float inset = (y - lower) / shrink;
	float on_paper = max(rim,lower + lift) + max(0.105*weight,inset);
	vec3 brush = texture(TEXTURE, UV + dv * (on_paper - y)).rgb;
	float pencil = (1.0 - smoothstep(0.53,1.011,iris_distance)) *
		(1.0 - smoothstep(0.37,0.91,inset / weight)) * (1.0 - smoothstep(0.514,0.779,b));
	pencil *= smoothstep(0.05,0.38,(lower - bottom) / weight);
	pencil *= 1.0 - smoothstep(0.64,0.87,z);
	moving = mix(moving, mix(below, brush, pencil), lower_cover * (1.0 - cap));
	// After the two edges meet, the displaced ink already coincides with
	// the source. This last transfer affects only the stable fringe/cheek.
	float settle = use_art ? smoothstep(0.966,0.997,b) : contact;
	moving = mix(moving, settled, settle);
	float alpha = patch_area;
	if (!use_art) {
		// The mobile brush has its own support. Cropping it to the old
		// eye footprint would square off the tips as they cross the corner.
		float extend = flank * (1.0 - smoothstep(1.48,1.95,abs(y-center) / weight)) * strength;
		moving = mix(original,moving,patch_area);
		opened = mix(original,opened,patch_area);
		moving = paint_lashes(moving, p, depth, u, b, center, aa);
		alpha = max(alpha,extend);
	}
	vec3 out_rgb = mix(opened, moving, strength);

	// The same strand is visible in both NAR13B and NAR13C. Follow its
	// two actual edges from the fringe all the way to the tip. This pass
	// sits in front of both eyelids, including the aperture between them.
	// Bounds in the upright source chart, checked at y=240..325.
	if (style_id == 6 && toward < 0.0 && y > 226.0 && y < 332.0 && x < 119.0 && b > 0.0 && b < 1.0) {
		float t = y - 260.0;
		float left_edge = 60.0 + t * (0.505 + 0.00455 * t);
		float right_edge = 83.45 + t * (0.245 + 0.00327 * t);
		float strand = smoothstep(left_edge-2.2,left_edge-0.12,x) *
			(1.0 - smoothstep(right_edge+0.15,right_edge+1.55,x));
		float reach = 260.0 + 72.0 * smoothstep(0.0,0.43,b);
		strand *= smoothstep(226.0,245.0,y) * (1.0 - smoothstep(reach-4.0,reach,y));
		vec3 lock_pixel = texture(closed_art,UV).rgb;
		strand *= 1.0 - smoothstep(0.49,0.87,lock_pixel.g);
		out_rgb = mix(out_rgb,lock_pixel,strand*strength);
	}

	// Preserve the two different curved menisci on AI_38. Their pale body
	// and reflected rim sit in front of the lid rather than sliding with gaze.
	if (style_id == 8) {
		bool left = x < 520.0;
		vec2 tear = p - (left ? vec2(202,350) : vec2(880,328));
		tear.y += (left ? 0.30 : -0.15) * tear.x;
		float boundary = length(tear / (left ? vec2(51.5,26.8) : vec2(55.8,29.7)));
		float wet = 1.0 - smoothstep(0.93,1.055,boundary);
		wet = max(wet, oval(p - (left ? vec2(246,325) : vec2(850,309)), vec2(19,13)));
		vec3 water = texture(TEXTURE, UV).rgb;
		float gleam = smoothstep(0.52,0.95,min(water.r,water.g));
		out_rgb = mix(out_rgb, water + vec3(0.024) * smile * gleam, wet * mix(0.44,1.0,gleam));
	}
	if (wire) {
		float guide = 1.0 - smoothstep(0.44,1.6,abs(y-center));
		guide = max(guide, 1.0 - smoothstep(0.5,1.4,abs(length(p-glint-shift) - weight * 0.65)));
		out_rgb = mix(out_rgb,vec3(0.13,1.0,0.76),guide);
	}
	COLOR = vec4(out_rgb, alpha);
}
