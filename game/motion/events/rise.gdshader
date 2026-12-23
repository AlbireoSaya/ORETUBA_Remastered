shader_type canvas_item;
render_mode unshaded;
uniform sampler2D perf_map : filter_linear, repeat_disable;
uniform vec4 perform_a;
uniform vec4 perform_b;
uniform vec4 perform_c;
// Banded light flecks share the perspective of the original diagonal rain.
float perf_rush(vec2 p, float age, vec2 scale, float salt) {
	float lateral = p.x - .403*p.y;
	float id = floor(lateral/scale.x);
	float noise = fract(sin(id*23.172+salt)*771.17);
	float phase = fract(sin(id*11.731+salt*12.93)*141.11);
	float x = (fract(lateral/scale.x)-(.10+.80*noise))*scale.x;
	float y = (fract(p.y/scale.y-age+phase)-.5)*scale.y;
	float falloff = exp(-abs(x)*(.84+.83*phase));
	float taper = 1.-smoothstep(.02,.31,abs(y/scale.y));
	return falloff*taper*(.24+.76*phase);
}

void fragment() {
	vec2 dims = vec2(967.,725.);
	vec2 p = UV*dims;
	// Guard screen edges whilst allowing the original head to stay cropped.
	vec2 camera = perform_b.xy*smoothstep(vec2(0.),vec2(9.),min(p,dims-p));
	p -= camera;
	float hem = smoothstep(287.,652.,p.y);
	float tip = smoothstep(183.,322.,p.y)*(1.-smoothstep(322.,342.,p.y));
	float right = smoothstep(544.,609.,p.x)*tip;
	float left = (1.-smoothstep(346.,369.,p.x))*tip;
	float sleeve = smoothstep(590.,755.,p.x)*hem;
	float delay = mix(perform_a.y,perform_a.z,hem*.66);
	vec2 motion = vec2(perform_a.x-2.37*delay,-6.21*delay);
	motion += vec2(4.37,2.29)*(right+.70*left)*(.68*perform_a.w+.42*perform_a.z);
	motion += vec2(3.69,1.65)*(.59*perform_a.w+.5*perform_a.z)*(sleeve+.31*hem);
	motion.y *= smoothstep(0.,54.,min(p.y,dims.y-p.y));
	vec2 trial=(p-motion)/dims;
	vec4 support = textureLod(perf_map,trial,0.);
	vec2 q=(p-motion*support.b)/dims;
	vec3 sky = textureLod(TEXTURE,q,0.).rgb;
	float cover=support.a;
	float t = perform_b.z;
	float gust = .107*perform_b.w;
	float stream = perf_rush(p,t*2.375+gust,vec2(26.,331.),2.);
	stream += .60*perf_rush(p,t*1.875+gust,vec2(17.,171.),9.);
	stream += .75*perf_rush(p,t*2.875+gust,vec2(53.,213.),17.);
	vec2 spark = vec2(p.x-.403*p.y,p.y)/vec2(109.,145.);
	float seed = fract(sin(floor(spark.x)*32.13)*438.73);
	vec2 st = (fract(spark-vec2(seed*.7-.35,t*2.25+seed+gust))-.5)*vec2(109.,145.);
	float dust = exp(-.48*dot(st,st*vec2(1.,.069)));
	float speed = .89+.11*perform_b.w;
	sky += (1.-sky)*vec3(1.,.37,.54)*speed*(.262*stream+.41*dust)*(1.-cover);
	vec3 ink = sky;
	ink += (1.-ink)*vec3(1.,.43,.67)*(.053*stream*hem*cover);
	COLOR = vec4(ink,1.);
}
