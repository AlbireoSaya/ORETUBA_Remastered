shader_type canvas_item;
render_mode unshaded;
uniform sampler2D perf_map : filter_linear, repeat_disable;
uniform vec4 perform_a;
uniform vec4 perform_b;
uniform vec4 perform_c;
void fragment() {
	vec2 side = vec2(.809,.588);
	vec2 up = vec2(.588,-.809);
	vec2 p = UV * vec2(800.,600.);
	float standing = dot(p - vec2(288.,510.),up);
	float lift = smoothstep(-9.,294.,standing);
	float high = smoothstep(186.,328.,standing);
	float arm = smoothstep(86.,159.,abs(dot(p-vec2(419.,324.),side)));
	float cuff = arm*(1.-smoothstep(104.,235.,standing));
	float hair = smoothstep(661.,698.,p.x)*smoothstep(127.,209.,p.y);
	float hem = (1.-smoothstep(0.,132.,standing))*smoothstep(-83.,12.,standing);
	float rise = mix(perform_a.x,perform_a.y,high);
	vec2 motion = up*(rise*1.95)+side*(perform_a.z*1.96);
	motion *= mix(lift,.63,cuff);
	motion += side*perform_a.w*(.91*hair+.71*hem+.83*cuff);
	float phone = (1.-smoothstep(281.,319.,p.x))*smoothstep(256.,301.,p.y)*(1.-smoothstep(365.,412.,p.y));
	vec2 grip = (up*perform_a.y*1.78+side*(perform_a.z*1.96+.91*perform_a.w))*.74;
	motion = mix(motion,grip,phone);
	motion *= mix(1.,.31,smoothstep(532.,594.,p.y));
	vec2 q = (p-motion)/vec2(800.,600.);
	float follow = textureLod(perf_map,q,0.).b;
	COLOR = textureLod(TEXTURE,(p-motion*follow)/vec2(800.,600.),0.);
}
