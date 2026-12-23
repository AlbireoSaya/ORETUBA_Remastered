// Extend the specific strands that disappear into the open eye line. Each
// root meets both edges of the painted fringe, at two different heights.
vec3 lock_tip(vec2 p, vec3 before, vec3 hair, vec4 roots, vec2 tip, float bend) {
	vec2 t = clamp((vec2(p.y) - roots.yw) / max(vec2(1.0), vec2(tip.y) - roots.yw), vec2(-0.2), vec2(1.0));
	vec2 edges = mix(roots.xz, vec2(tip.x), t) + bend * t * (1.0 - t);
	float dist = min(p.x - edges.x, edges.y - p.x);
	float ink = smoothstep(-0.98, 0.98, dist) * (1.0 - smoothstep(tip.y - 1.1, tip.y + 0.5, p.y));
	float edge = 1.0 - smoothstep(0.25, 2.45, dist);
	float shadow = (1.0 - smoothstep(0.5, 5.0, abs(p.x - edges.y - 1.7))) * (1.0 - smoothstep(tip.y - 1.0, tip.y + 4.0, p.y));
	return mix(before - shadow * vec3(0.006, 0.034, 0.026), hair * (1.0 - 0.42 * edge), ink);
}

vec3 skin_at(vec2 p, int style) {
	float x = p.x;
	float y = p.y;
	vec3 skin;
	vec3 hair;
	if (style == 1) {
		// MIY01: the hidden eye is outside the patch.
		skin = mix(vec3(1.0, 0.956, 0.863), vec3(1.0, 0.835, 0.744), smoothstep(120.0, 264.0, x));
		skin -= vec3(0.0, 0.033, 0.020) * smoothstep(171.0, 238.0, y);
		hair = vec3(0.216, 0.208, 0.28);
		skin = lock_tip(p, skin, hair, vec4(147.6,85,165,76), vec2(143,119), 3.2);
		skin = lock_tip(p, skin, hair, vec4(187,71,204,71), vec2(174,105), 3.7);
		skin = lock_tip(p, skin, hair, vec4(238.8,76,254,83), vec2(229,108), 6.0);
		skin = mix(skin, hair, smoothstep(310.6, 312.3, x + 0.09 * (y - 143.0)));
	} else if (style == 3) {
		// HIY10A: bright scarf-side light, two short fringes above the eye.
		skin = mix(vec3(0.998,0.976,0.873), vec3(0.998,0.826,0.727), smoothstep(229.0, 353.0, x));
		hair = vec3(0.247,0.227,0.337);
		skin = lock_tip(p, skin, hair, vec4(85,148,94,145), vec2(99,166), -1.5);
		skin = lock_tip(p, skin, hair, vec4(106,141,126,140), vec2(129,165), -6.0);
		skin = lock_tip(p, skin, hair, vec4(138,140,143,141), vec2(148,158), -0.8);
		skin = lock_tip(p, skin, hair, vec4(238,144,252,138), vec2(254,161), -2.4);
		skin = lock_tip(p, skin, hair, vec4(267,135,270,135), vec2(277,151), -1.0);
		skin = lock_tip(p, skin, hair, vec4(280,135,299,136), vec2(311,158), -3.1);
	} else if (style == 4) {
		// HIY09: the light falls off steeply from ear to nose.
		skin = mix(vec3(1.0,0.949,0.782), vec3(1.0,0.774,0.590), smoothstep(51.0,181.0,x));
		skin -= vec3(0.05,0.078,0.061) * smoothstep(338.0,413.0,x);
		hair = vec3(0.615,0.298,0.224);
		skin = lock_tip(p, skin, hair, vec4(63,152,78,148), vec2(69,179), -1.8);
		skin = lock_tip(p, skin, hair, vec4(94.5,141,98,141), vec2(97,162), -1.1);
		skin = lock_tip(p, skin, hair, vec4(106.8,141,110.1,141), vec2(111,164), -2.0);
		skin = lock_tip(p, skin, hair, vec4(126,141,129,141), vec2(123,159), 0.8);
		skin = lock_tip(p, skin, hair, vec4(146,144,159,149), vec2(143,176), 2.6);
		skin = lock_tip(p, skin, hair, vec4(164,151,169,154), vec2(158,178), 1.0);
		skin = lock_tip(p, skin, hair, vec4(306,138,313,137), vec2(297,163), 2.1);
		skin = lock_tip(p, skin, hair, vec4(317,136,321,135), vec2(310,156), 0.6);
		skin = lock_tip(p, skin, hair, vec4(333,135,337,135), vec2(328,157), 1.0);
		skin = lock_tip(p, skin, hair, vec4(345,134,348,134), vec2(338,157), 0.7);
		skin = lock_tip(p, skin, hair, vec4(359,137,362,137), vec2(354,157), 0.9);
		skin = mix(skin, vec3(0.473,0.173,0.123), 1.0 - smoothstep(31.0,33.3,x + 0.075 * (y - 163.0)));
	} else if (style == 5) {
		// NAR25A has additional emotion strokes across one eye. Rejoin
		// the four locks of the chosen image instead of importing the strokes.
		skin = mix(vec3(1.0,0.812,0.746),vec3(1.0,0.948,0.825),smoothstep(413.0,575.0,x));
		hair = vec3(0.232,0.220,0.274);
		skin = lock_tip(p, skin, hair, vec4(410,134,424,127), vec2(405,154), 1.5);
		skin = lock_tip(p, skin, hair, vec4(463,121,477,122), vec2(460,157), 3.3);
		skin = lock_tip(p, skin, hair, vec4(481,121,489,123), vec2(472,146), 0.4);
		skin = lock_tip(p, skin, hair, vec4(500,125,525,133), vec2(482,173), 3.7);
		skin = lock_tip(p, skin, hair, vec4(537,140,548,151), vec2(512,184), 4.1);
	} else if (style == 7) {
		// AI_36A: warm rim light on the near cheek and shaded temple.
		float side = smoothstep(294.0,412.0,x);
		skin = mix(vec3(1.0,0.90,0.743), vec3(1.0,0.748,0.588), side);
		skin += vec3(0.0,0.047,0.039) * (1.0 - smoothstep(173.0,236.0,y));
		hair = vec3(0.684,0.361,0.298);
		skin = lock_tip(p, skin, hair, vec4(201.5,167,206.2,167), vec2(203,184), 0.9);
		skin = lock_tip(p, skin, hair, vec4(233.4,171,235.9,172), vec2(234,185), 0.9);
		skin = lock_tip(p, skin, hair, vec4(356,175,362,169), vec2(353,186), 1.0);
		skin = lock_tip(p, skin, hair, vec4(377,166,401,166), vec2(370,188), 2.6);
		skin = lock_tip(p, skin, hair, vec4(417,168,425,172), vec2(411,188), -0.7);
		skin = mix(skin, hair, smoothstep(441.0,444.0,x + (y-201.0) * 0.55));
	} else if (style == 8) {
		// AI_38: pink light, very close crop. The tears are composited last.
		skin = mix(vec3(0.996,0.816,0.787), vec3(1.0,0.877,0.822), smoothstep(434.0,879.0,x));
		skin += vec3(0.0,0.016,0.016) * smoothstep(255.0,347.0,y);
		hair = vec3(0.803,0.568,0.656);
		skin = lock_tip(p, skin, hair, vec4(96,232,145,233), vec2(172,341), -7.6);
		skin = lock_tip(p, skin, hair, vec4(161,221,184,218), vec2(202,263), -4.9);
		skin = lock_tip(p, skin, hair, vec4(201,215,225,213), vec2(243,255), -3.1);
		skin = lock_tip(p, skin, hair, vec4(376,227,391,241), vec2(398,282), -1.4);
		skin = lock_tip(p, skin, hair, vec4(633,234,663,216), vec2(619,260), 3.2);
		skin = lock_tip(p, skin, hair, vec4(681,214,757,212), vec2(676,278), 12.5);
		skin = lock_tip(p, skin, hair, vec4(791,211,863,212), vec2(774,284), 15.1);
		skin = lock_tip(p, skin, hair, vec4(871,213,875,213), vec2(859,251), 1.3);
		skin = lock_tip(p, skin, hair, vec4(894,217,936,242), vec2(867,287), 9.2);
		skin = lock_tip(p, skin, hair, vec4(947,251,960,260), vec2(918,315), 2.4);
	} else if (style == 11) {
		skin = mix(vec3(1.0,0.963,0.875),vec3(1.0,0.914,0.826),smoothstep(336.0,529.0,x));
		hair = vec3(0.341,0.374,0.397);
		skin = lock_tip(p, skin, hair, vec4(115,146,124,139), vec2(131,174), -2.1);
		skin = lock_tip(p, skin, hair, vec4(137,131,140,130), vec2(151,154), -0.6);
		skin = lock_tip(p, skin, hair, vec4(146,128,166,123), vec2(182,166), -5.4);
		skin = lock_tip(p, skin, hair, vec4(177,119,190,119), vec2(200,151), -2.8);
		skin = lock_tip(p, skin, hair, vec4(386,142,401,130), vec2(417,154), -0.8);
		skin = lock_tip(p, skin, hair, vec4(439,115,454,116), vec2(476,148), -3.3);
		skin = lock_tip(p, skin, hair, vec4(457,116,483,116), vec2(489,152), -7.4);
		skin = lock_tip(p, skin, hair, vec4(488,116,496,117), vec2(482,143), 2.3);
		skin = lock_tip(p, skin, hair, vec4(509,120,514,121), vec2(500,153), 1.2);
		skin = lock_tip(p, skin, hair, vec4(522,125,537,132), vec2(513,155), 4.2);
		skin = mix(skin, hair, smoothstep(548.0,551.0,x + 0.07 * (y-184.0)));
	} else {
		skin = mix(vec3(1.0,0.955,0.870),vec3(1.0,0.936,0.855),smoothstep(108.0,334.0,x));
		hair = vec3(0.327,0.357,0.390);
		skin = lock_tip(p, skin, hair, vec4(120,154,124,153), vec2(129,172), -1.7);
		skin = lock_tip(p, skin, hair, vec4(129,151,143,148), vec2(144,178), -3.4);
		skin = lock_tip(p, skin, hair, vec4(147,148,150,148), vec2(160,172), -1.3);
		skin = lock_tip(p, skin, hair, vec4(156,147,173,147), vec2(182,176), -3.8);
		skin = lock_tip(p, skin, hair, vec4(306,167,330,150), vec2(345,194), -4.2);
		skin = lock_tip(p, skin, hair, vec4(335,149,357,146), vec2(356,181), -2.4);
		skin = lock_tip(p, skin, hair, vec4(360,146,363,146), vec2(359,174), 0.4);
		skin = lock_tip(p, skin, hair, vec4(365,145,385,146), vec2(365,180), 2.9);
		skin = lock_tip(p, skin, hair, vec4(389,146,392,147), vec2(384,178), 0.4);
		skin = lock_tip(p, skin, hair, vec4(396,149,410,161), vec2(390,190), 1.7);
		skin = mix(skin, hair, smoothstep(411.0,413.5,x + 0.17 * (y-187.0)));
	}
	return skin;
}
