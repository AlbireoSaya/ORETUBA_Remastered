shader_type canvas_item;
render_mode unshaded;
// Shared by visible chapter badges; no per-frame rebuild of the chart.
uniform bool still=false;
varying float fade;
void vertex(){fade=COLOR.a;}
float glint(vec2 v){
	v=abs(v);
	return exp(-v.x*6.-v.y*49.)+exp(-v.x*47.-v.y*5.);
}
void fragment(){
	vec2 q=2.*UV-1.;
	float t=still?1.0:TIME*2.15;
	float r=length(q);
	float amp=.5+.5*sin(t);
	float halo=(1.-smoothstep(.54,1.,r))*smoothstep(.47,.62,r);
	float star=glint(q-vec2(.43,-.42))*(.55+.43*amp)+glint(q-vec2(-.52,.29))*(.95-.7*amp);
	float fillet=1.-smoothstep(.0,.037,abs(r-(.61+.033*amp)));
	star+=.28*fillet*(.6+.4*cos(atan(q.y,q.x)*3.-t));
	vec3 tint=mix(vec3(1.,.71,.12),vec3(1.,.997,.89),smoothstep(.26,.74,star));
	COLOR=vec4(tint,min(.98,star+halo*(.22+.27*amp))*fade);
}
