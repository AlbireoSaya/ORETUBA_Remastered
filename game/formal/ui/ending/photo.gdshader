shader_type canvas_item;
render_mode unshaded;
uniform float phase : hint_range(0.,1.);
uniform sampler2D stock : source_color, repeat_disable;
void fragment(){
	vec3 rgb=COLOR.rgb;
	float l=dot(rgb,vec3(.213,.715,.072));
	rgb=mix(rgb,vec3(l),.35*phase);
	vec3 sepia=vec3(dot(rgb,vec3(.393,.769,.189)),dot(rgb,vec3(.349,.686,.168)),dot(rgb,vec3(.272,.534,.131)));
	rgb=mix(rgb,sepia,.17*phase);
	rgb=((rgb-.5)*(1.-.17*phase)+.5)*(1.+.07*phase);
	float d=length((UV-vec2(.51,.45))/vec2(.81,.85));
	float outer=clamp((d-.82)/.26,0.,1.);
	float edge=mix(.157*clamp((d-.48)/.34,0.,1.),.412,outer);
	vec3 cream=mix(vec3(1.,.96,.84),vec3(1.,.99,.96),outer);
	float f=dot(vec2(UV.x,1.-UV.y),vec2(.276*1280.,.961*960.))/(.276*1280.+.961*960.);
	vec3 paper=mix(texture(stock,UV).rgb,vec3(1.,.863,.769),.14*(1.-clamp(f/.37,0.,1.)));
	paper=mix(paper,vec3(1.,1.,.965),.098*clamp((f-.37)/.63,0.,1.));
	vec3 wash=mix(paper,cream,edge);
	vec3 dark=((16.*rgb-12.)*rgb+4.)*rgb;
	vec3 bright=mix(dark,sqrt(max(rgb,vec3(0.))),step(vec3(.25),rgb));
	vec3 soft=mix(rgb*(1.-rgb),bright-rgb,step(vec3(.5),wash));
	COLOR=vec4(clamp(rgb+soft*(2.*wash-1.)*.22,vec3(0.),vec3(1.)),COLOR.a);
}
