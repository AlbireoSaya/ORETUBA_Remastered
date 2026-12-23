shader_type canvas_item;
render_mode unshaded;
uniform int mode = 0;
uniform vec2 extent = vec2(324.);
uniform vec2 image_size = vec2(4.,3.);
varying vec4 modulation;
void vertex(){modulation=COLOR;}
vec3 vinyl(float t) {
	vec3 a = vec3(.067,.169,.275);
	vec3 b = vec3(.349,.475,.576);
	vec3 c = vec3(.035,.106,.196);
	vec3 d = vec3(.133,.278,.400);
	vec3 e = vec3(.047,.137,.251);
	vec3 f = vec3(.400,.518,.600);
	vec3 g = vec3(.055,.149,.247);
	return mix(mix(mix(mix(mix(mix(mix(a,b,min(t,1.)),c,clamp(t-1.,0.,1.)),d,clamp(t-2.,0.,1.)),e,clamp(t-3.,0.,1.)),f,clamp(t-4.,0.,1.)),g,clamp(t-5.,0.,1.)),a,clamp(t-6.,0.,1.));
}
void fragment() {
	vec2 p=(UV-.5)*extent;
	float r=length(p);
	float aa=max(.5,fwidth(r)*.5);
	if (mode==0) {
		float t=fract(atan(p.x,-p.y)/6.2831853+1.)*7.;
		vec3 disc=vinyl(t);
		disc=mix(disc,vec3(.741,.87,.969),.12*(1.-smoothstep(.5-aa,.5+aa,abs(mod(r,3.56)-3.))));
		vec2 ratio=image_size/min(image_size.x,image_size.y);
		vec3 photo=texture(TEXTURE,.5+p/(178.2*ratio)).rgb;
		disc=mix(photo,disc,smoothstep(89.-aa,89.+aa,r));
		disc=mix(disc,vec3(1.),1.-smoothstep(1.8-aa,1.8+aa,abs(r-90.8)));
		disc=mix(vec3(1.),disc,smoothstep(13.-aa,13.+aa,r));
		disc=mix(vec3(.02,.157,.275),disc,smoothstep(9.-aa,9.+aa,r));
		COLOR=vec4(disc,1.-smoothstep(162.-aa,162.+aa,r));
	} else {
		float a=abs(mod((p.x+p.y)*.70710678,7.11)-3.55);
		COLOR=vec4(mix(vec3(.871,.914,.941),vec3(.82,.882,.918),1.-smoothstep(.55,1.45,a)),1.);
	}
	COLOR*=modulation;
}
