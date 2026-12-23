shader_type canvas_item;
render_mode unshaded;
uniform sampler2D city : source_color, filter_linear;
varying vec4 tint;
void vertex(){ tint=COLOR; }
void fragment(){
	vec2 dim=vec2(910.,620.);
	vec2 pixel=UV*dim;
	vec2 edge=min(pixel,dim-pixel);
	float rim=min(edge.x,edge.y);
	vec3 paper=mix(vec3(.955,.978,1.),vec3(.9,.95,.99),UV.x*.65+UV.y*.35);
	float dots=length(mod(pixel,20.45)-10.22);
	paper=mix(paper,vec3(.48,.61,.71),.22*(1.-smoothstep(.65,1.45,dots)));
	vec2 crop=(UV-vec2(.5,.49))*vec2(.833,.76)+.5;
	vec4 wash=texture(city,crop);
	paper*=mix(vec3(1.),wash.rgb,wash.a*.092);
	paper=mix(vec3(.65,.78,.86),paper,smoothstep(.55,1.35,rim));
	COLOR=vec4(paper,1.)*tint;
}