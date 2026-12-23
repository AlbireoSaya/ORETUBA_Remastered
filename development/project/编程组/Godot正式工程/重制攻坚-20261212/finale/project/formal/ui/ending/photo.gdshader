shader_type canvas_item;
render_mode unshaded;
uniform float phase : hint_range(0.0,1.5625);
uniform bool bad = false;
float paper(vec2 p) {
	p = mod(floor(p),188.0);
	vec3 seed=fract(vec3(p.xyx+21.)*vec3(.1031,.103,.0973));
	seed+=dot(seed,seed.yzx+33.33);
	return fract((seed.x+seed.y)*seed.z);
}
void fragment() {
	vec3 rgb = COLOR.rgb;
	float a = phase;
	float l = dot(rgb, vec3(0.213,0.715,0.072));
	if (bad) {
		rgb = 0.87 * mix(rgb,vec3(l),0.72*a/1.5625);
	} else {
		rgb = mix(rgb,vec3(l),0.225*a);
		vec3 sepia = vec3(dot(rgb, vec3(0.393,0.769,0.189)),
			dot(rgb,vec3(0.349,0.686,0.168)),dot(rgb,vec3(0.272,0.534,0.131)));
		rgb = mix(rgb,sepia,0.108*a);
		rgb = ((rgb - 0.5)*(1.0-0.11*a)+0.5)*(1.0+0.045*a);
	}
	// CSS combines both wash gradients, then applies opacity to the composite.
	float d = length((UV-vec2(0.51,0.45))/vec2(0.81,0.85));
	float outer = clamp((d-.82)/.26,0.,1.);
	float edge = mix(.245098*clamp((d-.48)/.34,0.,1.),.642157,outer);
	vec3 cream = mix(vec3(1.,.96078,.84314),vec3(1.,.98824,.96078),outer);
	float falloff = dot(vec2(UV.x,1.-UV.y),vec2(.275637*1280.,.961262*960.))/(.275637*1280.+.961262*960.);
	float warmth = .147059*(1.-clamp(falloff/.37,0.,1.));
	float light = .093137*clamp((falloff-.37)/.63,0.,1.);
	vec3 wash = mix(rgb,vec3(1.,.86275,.76863),warmth);
	wash = mix(wash,vec3(1.,1.,.96471),light);
	rgb = mix(rgb,mix(wash,cream,edge),a/1.5625);
	float n = paper(UV*vec2(1280.,960.))*2.-1.;
	vec3 dark = ((16.*rgb-12.)*rgb+4.)*rgb;
	vec3 bright = mix(dark,sqrt(max(rgb,vec3(0.))),step(vec3(.25),rgb));
	vec3 soft = n < 0. ? rgb*(1.-rgb) : bright-rgb;
	COLOR = vec4(clamp(rgb+soft*n*.13*a,vec3(0.),vec3(1.)),COLOR.a);
}
