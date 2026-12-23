shader_type canvas_item;
render_mode unshaded;
void fragment(){
	vec2 p = UV*vec2(528.,272.);
	vec2 d = min(p,vec2(528.,272.)-p);
	float edge = min(d.x,d.y);
	vec2 a = mod(p,16.)-8.;
	float cut = min(length(vec2(d.x,a.y)),length(vec2(a.x,d.y)));
	vec3 stock=vec3(1.,.996,.973);
	vec3 c=stock;
	if(edge>=14.){
		vec2 q = (p-vec2(14.))/vec2(500.,244.);
		float u = dot(q,vec2(.43,.57));
		vec3 base=mix(vec3(.675,.839,.906),vec3(.945,.957,.863),smoothstep(0.,.48,u));
		base=mix(base,vec3(.56,.733,.824),smoothstep(.48,1.,u));
		float r=length((q-vec2(.52,.48))/vec2(.66,.78));
		c=mix(vec3(1.,1.,.98),vec3(.937,.973,.992),smoothstep(.12,.44,r));
		c=mix(c,base,smoothstep(.44,.95,r));
		if(edge<16.) c=vec3(.380,.553,.663);
		else if(abs(edge-19.5)<.55 || abs(edge-22.5)<.55) c=vec3(.435,.584,.698);
	}
	COLOR=vec4(c,smoothstep(4.7,5.45,cut))*COLOR;
}
