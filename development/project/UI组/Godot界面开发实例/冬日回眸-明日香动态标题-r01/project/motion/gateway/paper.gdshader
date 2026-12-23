shader_type canvas_item;
render_mode unshaded;

// Translucent washes at the paper's edges. No second illustration, animation
// or screen copy is needed behind the selection sheet.
float grain(vec2 p) {
	vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.11369, 0.13787));
	q += dot(q, q.yzx + 19.19);
	return fract((q.x + q.y) * q.z);
}

float paper(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f*f*(3.0 - 2.0*f);
	return mix(mix(grain(i), grain(i+vec2(1,0)), f.x),
		mix(grain(i+vec2(0,1)), grain(i+vec2(1,1)), f.x), f.y);
}

void fragment() {
	vec2 p = UV;
	float wave = 0.09*paper(p*7.5) + 0.036*paper(p*22.0) + 0.009*paper(p*80.0);
	float top = length((p-vec2(0.0,0.0))*vec2(0.7,1.8))-wave;
	float edge = length((p-vec2(1.0,0.98))*vec2(1.1,2.5))-wave;
	vec3 ink = vec3(0.984,0.981,0.961);
	ink = mix(ink, vec3(0.803,0.907,0.958), 1.0-smoothstep(-0.12,0.38,top));
	ink = mix(ink, vec3(0.75,0.903,0.87), 0.75*(1.0-smoothstep(0.0,0.51,edge)));
	ink = mix(ink, vec3(0.66,0.855,0.91), 0.16*(1.0-smoothstep(0.25,0.26,top)));
	ink = mix(ink, vec3(0.736,0.86,0.94), 0.16*(1.0-smoothstep(0.2,0.215,edge)));
	COLOR = vec4(ink + 0.014*(grain(floor(UV*vec2(1440.0,1080.0)))-0.5),1.0);
}
