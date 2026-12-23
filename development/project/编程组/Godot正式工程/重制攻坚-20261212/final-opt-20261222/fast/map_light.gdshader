shader_type canvas_item;
render_mode unshaded;
// The blue field is faceted. The amber field is smooth translucent ink,
// with two drifting currents of light. A dual affordance retains both fields.
uniform bool blue = false;
uniform bool amber = false;
uniform bool selected = false;
uniform bool still = false;
uniform bool strong = false;
uniform vec2 extent = vec2(800.,72.);
varying float fade;
void vertex(){fade=COLOR.a;}

float seed(vec2 p){
	return fract(sin(dot(p,vec2(71.73,159.37)))*5173.63);
}
float spark(vec2 p,float x,float y,float t){
	vec2 d=abs(p-vec2(x,y))*extent;
	float s=exp(-d.x*.20-d.y*1.35)+exp(-d.x*1.35-d.y*.20);
	return s*(.24+.76*pow(max(0.,cos(t)),6.));
}
vec3 crystal(vec2 p,float t,float beam) {
	// A tilted rhombus lattice, split by each facet's straight diagonal.
	vec2 v=vec2(p.x*8.45+p.y*1.13,p.y*1.24-p.x*7.88)+vec2(.68,.21);
	vec2 tile=floor(v);
	vec2 f=fract(v);
	float cut=seed(tile+8.67)>.48 ? f.x-f.y:f.x+f.y-1.;
	float k=seed(tile+vec2(6.1,step(0.,cut)*19.5))*.78+.19*step(0.,cut);
	k=clamp(k+.12*(f.y-f.x),0.,1.);
	float edge=min(abs(cut)*.72,min(min(f.x,1.-f.x),min(f.y,1.-f.y)));
	float line=1.-smoothstep(.0,.024,edge);
	vec3 lo=selected?vec3(.06,.37,.72):vec3(.21,.56,.89);
	vec3 hi=selected?vec3(.54,.85,1.):vec3(.81,.96,1.);
	vec3 base=mix(lo,hi,k);
	float coat=mix(.49,.035,smoothstep(.19,.61,p.x));
	base=mix(base,selected?vec3(.40,.73,.99):vec3(.88,.97,1.),coat);
	base+=vec3(.13,.16,.15)*line*(.4+.6*beam);
	base+=vec3(.32,.36,.4)*beam*(.4+.6*k);
	base=mix(base,vec3(.09,.46,.84),.15*smoothstep(.9,1.,p.y));
	return base;
}
vec3 glow(vec2 p,float t,float beam) {
	float a=sin(p.x*5.4+t+.2)*.26+.54;
	float b=cos(p.x*7.5-t)*.17+.64;
	float h=(p.y-a);
	float g=(p.y-b);
	float wave=.28*exp(-14.*h*h)+.22*exp(-43.*g*g)+.11*(1.-smoothstep(.0,.023,abs(h)));
	vec3 low=selected?vec3(.99,.625,.16):vec3(1.,.769,.29);
	vec3 high=selected?vec3(1.,.871,.47):vec3(1.,.952,.76);
	vec3 base=mix(high,low,smoothstep(.01,.98,p.x)*.76+.2*p.y);
	return mix(base,vec3(1.,1.,.925),wave+beam*.44);
}
void fragment(){
	vec2 p=UV;
	vec2 edge=abs((p-.5)*extent)-extent*.5+5.;
	float corner=length(max(edge,vec2(0.)))-5.;
	float alpha=(1.-smoothstep(-1.,.15,corner))*fade;
	float moving=still?.24:fract(TIME/5.85);
	float t=moving*6.2831853;
	float travel=fract(.77*p.x+.037*p.y-moving+.53)-.5;
	float beam=exp(-travel*travel/.0049);
	vec3 base=selected?mix(vec3(.56,.77,.923),vec3(.80,.923,1.),p.x):mix(vec3(.947,.976,.998),vec3(1.),p.x);
	if(blue){base=crystal(p,t,beam);}
	if(amber){
		float border=blue?smoothstep(.53,.86,p.x+.035*sin(t+p.y*2.)):1.;
		base=mix(base,glow(p,t,beam),border);
	}
	if(blue||amber){
		float star=spark(p,.54,.28,t-2.6)+spark(p,.13,.73,t-1.3)+spark(p,.80,.19,t-3.9)+spark(p,.41,.88,t-.4)+spark(p,.947,.69,t-4.45);
		base+=vec3(.65,.65,.7)*min(1.,star);
		base=mix(base,vec3(1.),.30*(1.-smoothstep(.0,.08,p.y)));
	}
	if(strong){base=mix(base,vec3(1.),.22);}
	COLOR=vec4(base,alpha);
}
