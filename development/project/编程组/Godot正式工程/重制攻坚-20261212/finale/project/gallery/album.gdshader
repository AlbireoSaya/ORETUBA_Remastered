shader_type canvas_item;
render_mode unshaded;
// archive.css .record, .sealed and letter.css .avatar. All distances are stage pixels.
uniform int mode = 0;
uniform vec2 extent = vec2(413.);
uniform vec2 image_size = vec2(4.,3.);
varying vec4 modulation;
void vertex(){modulation=COLOR;}
vec3 vinyl(float t) {
	vec3 a = vec3(.102,.165,.224);
	vec3 b = vec3(.306,.369,.427);
	vec3 c = vec3(.075,.137,.204);
	vec3 d = vec3(.078,.145,.227);
	vec3 e = vec3(.298,.357,.427);
	vec3 f = vec3(.075,.137,.200);
	return mix(mix(mix(mix(mix(mix(a,b,min(t,1.)),c,clamp(t-1.,0.,1.)),d,clamp(t-2.,0.,1.)),e,clamp(t-3.,0.,1.)),f,clamp(t-4.,0.,1.)),a,clamp(t-5.,0.,1.));
}
void fragment() {
	vec2 p = (UV-.5)*extent;
	float r = length(p);
	float aa = max(.5,fwidth(r)*.5);
	if (mode==0) {
		float t = fract(atan(p.x,-p.y)/6.2831853+1.)*6.;
		vec3 record = vinyl(t);
		float line = abs(mod(r+1.5,4.)-2.);
		record = mix(record,vec3(1.),.13*(1.-smoothstep(.5-aa,.5+aa,line)));
		record = mix(record,vec3(.09,.157,.216),smoothstep(194.5-aa,194.5+aa,r));
		vec2 ratio = image_size / min(image_size.x,image_size.y);
		vec3 photo = texture(TEXTURE,.5+p/(225.*ratio)).rgb;
		record = mix(photo,record,smoothstep(109.5-aa,109.5+aa,r));
		float ring = min(abs(r-111.5),abs(r-108.5));
		record = mix(record,vec3(.98,.949,.867),1.-smoothstep(.9-aa,.9+aa,ring));
		record = mix(vec3(.082,.188,.286),record,smoothstep(12.5-aa,12.5+aa,r));
		record = mix(vec3(1.,.969,.925),record,smoothstep(10.5-aa,10.5+aa,r));
		COLOR=vec4(record,1.-smoothstep(206.5-aa,206.5+aa,r));
	} else if (mode==1) {
		float a = abs(mod((p.x-p.y)*.70710678,7.)-3.5);
		COLOR=vec4(mix(vec3(.91,.925,.914),vec3(.467,.541,.584),.125*(1.-smoothstep(.5,1.5,a))),1.);
	} else {
		float diameter=extent.x-6.;
		vec2 scale=vec2(image_size.x/image_size.y,1.)*diameter*1.36;
		vec2 st=(p+vec2(-.77,.64)*diameter)/scale+vec2(1.,0.);
		vec4 face=texture(TEXTURE,clamp(st,0.,1.));
		vec3 color=mix(vec3(.875,.922,.945),face.rgb,face.a);
		float border=r-diameter*.5;
		color=mix(color,vec3(1.),smoothstep(-aa,aa,border));
		color=mix(color,vec3(.62,.706,.761),smoothstep(2.-aa,2.+aa,border));
		COLOR=vec4(color,1.-smoothstep(3.-aa,3.+aa,border));
	}
	COLOR*=modulation;
}
