shader_type canvas_item;
render_mode unshaded;

uniform sampler2D painting : source_color, filter_linear, repeat_disable;
uniform sampler2D profile : filter_linear, repeat_disable;
uniform sampler2D motion : filter_linear, repeat_disable;
uniform vec2 scan;
uniform int first;
uniform int count;
uniform bool vertical_offset;
uniform bool wire;
varying vec2 art_point;

void vertex() {
	art_point = VERTEX;
}

vec4 paint(float across, float along) {
	vec2 xy = vertical_offset ? vec2(along, across) : vec2(across, along);
	return texture(painting, xy / vec2(1934.0, 1450.0));
}

// 发丝下的楼窗向左下倾斜。让延长线落在发丝另一侧的原有窗框上。
vec4 windows(float x, float y, float donor, vec4 base) {
	float side = sign(donor - x);
	float col = y;
	float clean = donor;
	for (int it = 0; it < 3; it++) {
		col = max(0.5, y - 0.431 * (clean - x));
		vec2 ends = texture(profile, vec2(0.5, (col - scan.x) / (scan.y - scan.x + 1.0))).rg;
		clean = (side > 0.0 ? ends.y : ends.x) + 4.3 * side;
	}
	return mix(paint(clean, col), base, smoothstep(272.0, 326.0, y));
}

// 沿同一栏杆的斜率追到相邻空隙。每次都重新查轮廓，避免采到另一束头发。
vec4 back_rail(float x, float y, int slot, float donor, vec4 base) {
	float src = donor;
	float row = y;
	for (int it = 0; it < 3; it++) {
		row = y + 0.422 * (src - x);
		float t = (row - scan.x) / (scan.y - scan.x + 1.0);
		float l = slot > 1 ? texture(profile, vec2((float(slot) - 1.5) / 5.0, t)).g : -4.0;
		float r = slot < 6 ? texture(profile, vec2((float(slot) - 0.5) / 5.0, t)).r : 1934.0;
		if (r - l < 12.0) {
			return base;
		}
		src = clamp(x, l + 4.4, r - 4.4);
	}
	return mix(base, paint(src, row), smoothstep(724.0, 817.0, y) * (1.0 - smoothstep(1040.0, 1110.0, y)));
}

// 斜栏杆和袖缘在最外层发束下相交。未遮挡的同一根栏杆给出颜色和轮廓，
// 袖口与栏杆接触的两处切线给出藏在发束内的那一小段边缘。
vec4 sleeve_edge(float x, float y, vec4 base) {
	float k = y - 0.428 * x;
	float col = clamp(13.0 + 0.42 * (k - 1080.0), 13.0, 67.0);
	vec4 rail = paint(col, k + 0.428 * col);
	float h = y - 1260.0;
	float cuff = 254.5 - 0.4 * h - 0.0045 * h * h;
	float cover = smoothstep(1220.0, 1239.0, y) * smoothstep(cuff - 1.15, cuff + 1.15, x);
	vec4 cloth = paint(267.0, 1248.0);
	float use_rail = smoothstep(1070.0, 1089.0, k) * (1.0 - smoothstep(1230.0, 1240.0, k));
	return mix(base, mix(rail, cloth, cover), use_rail * (1.0 - smoothstep(1301.0, 1319.0, y)));
}

// 以原画可见的折痕剖面延续两道袖褶。两道线的斜率相反，不能直接横向延展。
vec4 sleeve_fold(float x, float y, vec4 base) {
	if (y < 1030.0) {
		return base;
	}
	if (y > 1204.0) {
		float reach = max(0.0, 0.5 * (y - 1300.0) + 598.0 - x);
		float shift = clamp(reach, 0.0, 66.0);
		return mix(base, paint(x + shift, y - 0.85 * shift), smoothstep(1224.0, 1285.0, y));
	}
	float h = y - 1070.0;
	float center = 446.0 + 0.092 * h + 0.00162 * h * h;
	float half_width = clamp(4.25 - 0.023 * (y - 1080.0), 1.85, 4.35);
	float uv = 445.6 + clamp((x - center) * 4.1 / half_width, -9.5, 8.0);
	vec4 cloth = paint(uv, 1060.5);
	float crease = 497.0 + 0.285 * (y - 1150.0);
	float folded = smoothstep(1142.0, 1154.0, y) * (1.0 - smoothstep(1177.0, 1204.0, y));
	float line = 1.0 - smoothstep(1.45, 3.0, abs(x - crease));
	cloth = mix(cloth, paint(497.5, 1150.5), line * folded);
	return mix(base, cloth, smoothstep(1030.0, 1066.0, y));
}

vec4 scarf_edge(float x, float y) {
	float h = y - 865.0;
	float seam = 963.0 - 0.026 * h - 0.0026 * h * h;
	return paint(clamp(962.2 + x - seam, 953.0, 970.0), 874.5);
}

// 尖端已经在原画中和红围巾做过抗锯齿，吹到浅色衣料上要先扣掉原底色。
vec4 ink(float src, float x, float y, int lane) {
	vec4 color = paint(src, y);
	if (lane == 12 && x < 968.0 && y > 871.0 && y < 895.0) {
		vec4 cloth = paint(970.0, 874.5);
		float coverage = clamp((cloth.r - color.r) * 1.98, 0.0, 1.0);
		color.rgb += (scarf_edge(x, y).rgb - cloth.rgb) * (1.0 - coverage) * smoothstep(871.0, 881.0, y);
	}
	return color;
}

vec4 inner_cuff(float x, float y, vec4 base) {
	float edge = 304.7 - 0.299 * (y - 1051.0);
	float iy = clamp(y, 1025.0, 1066.0);
	vec4 blue = paint(294.5 + (iy - 1051.0) * 0.26, iy);
	blue = mix(blue, paint(268.0, 1082.0), smoothstep(1064.0, 1075.0, y - 0.428 * (x - 292.0)));
	vec4 seam = mix(blue, paint(308.0, 1072.0), smoothstep(edge - 1.15, edge + 1.15, x));
	return mix(base, seam, smoothstep(1020.0, 1038.0, y) * (1.0 - smoothstep(1085.0, 1101.0, y)));
}

vec4 repair(float x, float y, int slot, float donor) {
	vec4 base = paint(donor, y);
	if (first == 0 && y < 326.0) {
		return windows(x, y, donor, base);
	}
	if (first == 1) {
		if (slot == 6) {
			return sleeve_fold(x, y, base);
		}
		if (slot == 5 && y > 1020.0 && y < 1101.0) {
			return inner_cuff(x, y, base);
		}
		if (slot <= 2 && y > 1090.0 && y < 1319.0) {
			return sleeve_edge(x, y, base);
		}
		if (y > 724.0 && y < 1110.0 && x < 373.0) {
			return back_rail(x, y, slot, donor, base);
		}
	}
	if (first == 11 && y > 852.0 && x > 927.0 && x < 1002.0) {
		return mix(base, scarf_edge(x, y), smoothstep(852.0, 862.0, y) * (1.0 - smoothstep(982.0, 1002.0, x)));
	}
	if (first == 10 && y > 410.0 && y < 676.0) {
		vec4 sky = paint(1877.0, y - 0.515 * (1877.0 - x));
		return mix(base, sky, smoothstep(410.0, 439.0, y) * (1.0 - smoothstep(625.0, 661.0, y)));
	}
	return base;
}

// 屏幕中仍可见的背景保持原坐标。只在移开发束后新露出的窄条和抗锯齿边缘取样。
vec4 gap(float x, float y, float a, float b, float na, float nb, int slot) {
	if (abs(a - na) + abs(b - nb) < 0.0005) {
		return vec4(0.0);
	}
	float near_a = x - na;
	float near_b = nb - x;
	if (x >= a + 2.2 && x <= b - 2.2 && min(near_a, near_b) > 3.1) {
		return vec4(0.0);
	}
	float f = clamp(near_a / max(0.001, nb - na), 0.0, 1.0);
	if (b - a < 9.0) {
		return paint(mix(a, b, f), y);
	}
	float margin = min((b - a) * 0.43, 4.1);
	float donor = clamp(x, a + margin, b - margin);
	float spread = min(max(0.0, (b - a) * 0.45 - margin), 3.8);
	donor += clamp((donor - x) * 0.21, -spread, spread);
	vec4 base = repair(x, y, slot, donor);
	float travel = x - a < b - x ? abs(a - na) : abs(b - nb);
	float exposed = (1.0 - smoothstep(0.7, 2.2, min(x - a, b - x))) * smoothstep(0.0, 1.7, travel);
	base = mix(paint(x, y), base, exposed);
	float closest = min(near_a, near_b);
	if (closest < 3.1) {
		float edge = near_a < near_b ? a + near_a : b - near_b;
		base = mix(ink(edge, x, y, near_a < near_b ? slot - 1 : slot), base, smoothstep(0.6, 2.55, closest));
	}
	if (b - a < 17.0) {
		base = mix(paint(mix(a, b, f), y), base, smoothstep(9.0, 17.0, b - a));
	}
	return base;
}

vec4 solve(float x, float y) {
	float fraction = clamp((y - scan.x - 0.5) / (scan.y - scan.x), 0.0, 1.0);
	float row = (y - scan.x) / (scan.y - scan.x + 1.0);
	float last = -2048.0;
	float moved_last = last;
	for (int i = 0; i < 5; i++) {
		if (i >= count) {
			break;
		}
		int lane = first + i;
		if (lane == 12 && y >= 895.0) {
			break;
		}
		vec2 bounds = texture(profile, vec2((float(i) + 0.5) / float(count), row)).rg;
		float l = max(last, bounds.x);
		float r = max(l, bounds.y);
		float d = texture(motion, vec2((fraction * 47.0 + 0.5) / 48.0, (float(lane) + 0.5) / 13.0)).r;
		float dl = d;
		float dr = d;
		if (lane == 1 || lane == 6) {
			// 穿过画面左边的发梢在画外没有源像素，边界只允许做切向延伸。
			l = max(l, 0.0);
			dl *= smoothstep(0.0, 63.0, l);
			dr *= smoothstep(0.0, 67.0, r);
		} else if (lane == 7) {
			// 右后发被围巾压住；外缘可以自由摆动。
			dl *= smoothstep(1318.0, 1415.0, y);
		}
		if (i > 0) {
			float width = l - last;
			float prev = moved_last - last;
			// 交叉处共用位移，间距增大后才放开相位差。反向阵风不能使截面翻转。
			float coupled = mix(prev, dl, smoothstep(3.0, 24.0, width));
			coupled = max(coupled, prev - width * 0.48);
			dr += coupled - dl;
			dl = coupled;
		}
		float ml = l + dl;
		float mr = max(ml, r + dr);
		if (x < ml) {
			return gap(x, y, last, l, moved_last, ml, lane);
		}
		if (x < mr) {
			float f = (x - ml) / max(0.001, mr - ml);
			vec4 result = ink(mix(l, r, f), x, y, lane);
			if (wire) {
				float cell = abs(mod(y - scan.x + 14.0, 28.0) - 14.0);
				float guide = min(min(x - ml, mr - x), abs(x - 0.5 * (ml + mr)));
				float strength = 1.0 - smoothstep(0.35, 1.35, min(cell, guide));
				vec3 ink = mix(vec3(0.23, 1.0, 0.9), vec3(1.0, 0.82, 0.31), mod(float(lane), 2.0));
				result.rgb = mix(result.rgb, ink, strength * 0.84);
			}
			return result;
		}
		last = r;
		moved_last = mr;
	}
	return gap(x, y, last, 4096.0, moved_last, 4096.0, first + count);
}

// 两撮细刘海取脸侧同一动力链的末段位移。活动域在眼线外，羽化区也不得触及眼睛。
vec4 fringe(vec2 p) {
	bool temple = p.x < 1180.0;
	float mask;
	if (temple) {
		float rim = 1054.0 + max(0.0, p.y - 575.0) * 0.41;
		mask = smoothstep(rim, rim + 14.0, p.x) * (1.0 - smoothstep(1107.0, 1118.0, p.x));
		mask *= smoothstep(539.0, 609.0, p.y) * (1.0 - smoothstep(638.0, 662.0, p.y));
	} else {
		float rim = 1296.0 - 48.0 * smoothstep(531.0, 554.0, p.y);
		mask = smoothstep(rim, rim + 15.0, p.x) * (1.0 - smoothstep(1336.0, 1356.0, p.x));
		mask *= smoothstep(484.0, 547.0, p.y) * (1.0 - smoothstep(560.0, 586.0, p.y));
	}
	if (mask <= 0.0) {
		return vec4(0.0);
	}
	float lane = temple ? 11.5 : 12.5;
	float shift = texture(motion, vec2(0.89, lane / 13.0)).r * mask;
	vec2 src = p - shift * (temple ? vec2(0.24, 0.0) : vec2(0.18, 0.085));
	vec4 result = paint(src.x, src.y);
	if (wire) {
		vec2 stripe = abs(mod(src, 16.0) - 8.0);
		result.rgb = mix(result.rgb, vec3(0.23, 1.0, 0.9), mask * (1.0 - smoothstep(0.2, 1.1, min(stripe.x, stripe.y))));
	}
	return result;
}

void fragment() {
	vec2 p = vertical_offset ? art_point.yx : art_point;
	if (first < 0) {
		COLOR = fringe(art_point);
	} else {
		COLOR = solve(p.x, p.y);
	}
}
