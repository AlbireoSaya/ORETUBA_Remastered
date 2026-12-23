shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform sampler2D cg_lookup : filter_nearest, repeat_disable;
uniform int cg_cast_size;



uniform vec4 cg_gesture[10];
uniform vec4 cg_pulse[10];


uniform int cg_eye_count;
uniform int cg_steps = 5;
















uniform bool cg_wire;
const bool cg_has_lid = false;
uniform sampler2D cg_original_lid : source_color, filter_linear, repeat_disable;
uniform bool cg_holds_paper;
varying float cg_affected;
float field_at(vec2 p, int j) {
	vec2 q = p - texelFetch(cg_lookup,ivec2(j,3),0).xy;
	vec2 u = texelFetch(cg_lookup,ivec2(j,4),0).xy;
	vec2 d = vec2(dot(q,u),dot(q,vec2(-u.y,u.x))) * texelFetch(cg_lookup,ivec2(j,3),0).zw;
	return texelFetch(cg_lookup,ivec2(j,4),0).z * (1.0 - smoothstep(texelFetch(cg_lookup,ivec2(j,4),0).w,1.0,length(d)));
}
vec2 actor_at(vec2 p, int i) {
	ivec4 a = ivec4(texelFetch(cg_lookup,ivec2(i,1),0));
	ivec3 b = ivec3(texelFetch(cg_lookup,ivec2(i,2),0).xyz);
	vec4 weights = vec4(0.0);
	vec2 hair = vec2(0.0);
	float loose = 0.0;
	for(int j=a.x; j<b.x; j++) {
		float f = field_at(p,j);
		if(j<a.y) {
			weights.x = max(weights.x,f);
		} else if(j<a.z) {
			weights.y = max(weights.y,f);
		} else if(j<a.w) {
			weights.z = max(weights.z,f);
		} else if(f>loose) {
			vec2 n = vec2(texelFetch(cg_lookup,ivec2(j,4),0).y,-texelFetch(cg_lookup,ivec2(j,4),0).x);
			if(n.x < -0.0001) { n *= -1.0; }
			float delay = clamp(dot(p-texelFetch(cg_lookup,ivec2(j,3),0).xy,texelFetch(cg_lookup,ivec2(j,4),0).xy)*texelFetch(cg_lookup,ivec2(j,3),0).z,-1.0,1.0);
			hair = n*f*(1.65*cg_gesture[i].y*(1.0+delay*0.28)-0.34*cg_pulse[i].z);
			loose = f;
		}
	}
	if(weights.x+weights.y+weights.z+loose<=0.00001) { return vec2(0.0); }
	for(int j=b.x; j<b.y; j++) {
		weights.w = max(weights.w,field_at(p,j));
	}
	float free_weight = 1.0-weights.w;
	for(int j=b.y; j<b.z; j++) {
		free_weight *= smoothstep(texelFetch(cg_lookup,ivec2(j,3),0).z,texelFetch(cg_lookup,ivec2(j,3),0).z+texelFetch(cg_lookup,ivec2(j,3),0).w,dot(p,texelFetch(cg_lookup,ivec2(j,3),0).xy));
	}
	float h = weights.x;
	float sleeve = weights.z*(1.0-h);
	float coat = weights.y*(1.0-h)*(1.0-weights.z);
	vec2 arm = p-texelFetch(cg_lookup,ivec2(i,0),0).xy;
	vec2 up = texelFetch(cg_lookup,ivec2(i,0),0).zw;
	vec2 side = vec2(-up.y,up.x);
	float bias = texelFetch(cg_lookup,ivec2(i,2),0).w;
	float roll = cg_gesture[i].x;
	float spread = clamp(dot(arm,side)/133.0,-1.,1.);
	vec4 breath = cg_pulse[i];
	vec2 lift = (up*(3.52+bias*spread)+side*(spread*1.02))*breath.x;
	vec2 neck = (up*2.65+side*.78*bias)*breath.y;
	neck += sin(roll)*vec2(-arm.y,arm.x)+(cos(roll)-1.)*arm;
	vec2 hand = (up*1.86+side*.27*bias)*breath.z;
	vec2 swing = (-side*1.7-up*1.10)*breath.w;
	vec2 body = lift*coat+neck*h+hand*sleeve+swing*(h+.73*coat+.52*sleeve);
	return free_weight*cg_gesture[i].z*(body+hair);
}
void vertex() {
	vec2 p = cg_sheet.xy + UV*cg_sheet.zw;
	vec2 motion = vec2(0.);
	for(int i=0; i<cg_cast_size; i++) {
		motion += actor_at(p,i);
	}
	vec2 edge = min(UV,1.-UV)*cg_sheet.zw;
	motion *= smoothstep(vec2(0.),vec2(63.,65.),edge);
	motion *= 0.15;
	VERTEX += motion / cg_sheet.zw;
	cg_affected = min(1.,length(motion)*.82);
}

// Uniform Catmull-Rom interpolation of the original outline, in source pixels.
// The destination lash below is analytic, independent of the sampled eye outline.
vec4 local_outline(float u, int i) {
	float index_at = 16.0 * clamp(u, 0.0, 1.0);
	int j = min(15, int(index_at));
	float f = index_at - float(j);
	vec4 a = texelFetch(cg_lookup, ivec2(17*i+max(0,j-1),12), 0);
	vec4 b = texelFetch(cg_lookup, ivec2(17*i+j,12), 0);
	vec4 c = texelFetch(cg_lookup, ivec2(17*i+j+1,12), 0);
	vec4 d = texelFetch(cg_lookup, ivec2(17*i+min(16,j+2),12), 0);
	return b + 0.5*f*((c-a)+f*(2.0*a-5.0*b+4.0*c-d+f*(3.0*(b-c)+d-a)));
}
uniform int iris_fringe = 0;
uniform int iris_slot = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop;
vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
 vec4 b=texelFetch(cg_lookup,ivec2(i,6),0);
 vec4 chart=texelFetch(cg_lookup,ivec2(i,5),0);
 vec4 metric=texelFetch(cg_lookup,ivec2(i,7),0);
 vec2 diff=(p-chart.xy)*metric.xy;
 float x=dot(diff,chart.zw);
 float y=dot(diff,vec2(-chart.w,chart.z));
 float w=b.z;
 float width=b.y-b.x;
 if(x<b.x-2.1*w || x>b.y+2.1*w || abs(y)>1.1*width || iris_crop.z<=0.) {return source;}
 vec2 tile=(p-iris_crop.xy)/iris_crop.zw;
 if (min(tile.x,tile.y)<0. || max(tile.x,tile.y)>1.) {return source;}
 vec4 fill=textureLod(iris_patch,tile,0.);
 if(iris_slot==910 && i==0) {
  float across=265.87+.716*(p.x-158.);
  float side=smoothstep(157.64,158.47,p.x)*(1.-smoothstep(164.5,166.42,p.x));
  side*=smoothstep(263.5,265.3,p.y)*(1.-smoothstep(272.3,274.22,p.y));
  float blue=smoothstep(-.017,.026,source.b-source.r);
  vec2 nearby=vec2(157.17,clamp(p.y-.52*(p.x-158.),266.,271.));
  vec3 bank=textureLod(plate,(nearby-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  float dark=smoothstep(-.68,.69,p.y-across);
  vec3 skin_edge=textureLod(iris_patch,(vec2(164.7,266.3)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,mix(skin_edge,mix(bank,source,blue),dark),side);
  fill.a=max(fill.a,side);
 }
 if(iris_slot==911 && i==0) {
  // Follow the real fine lock across its two light gaps. The old chart
  // supplied a second stroke just above this one, detached from its root.
  float cross_fade=smoothstep(255.2,257.8,p.y)*(1.-smoothstep(264.81,266.1,p.y));
  float taper=1.-smoothstep(164.19,165.51,p.x);
  fill.a*=1.-taper*cross_fade;
  float remove_tip=cross_fade*smoothstep(163.21,164.5,p.x)*(1.-smoothstep(171.25,172.52,p.x));
  vec3 backing=textureLod(iris_patch,(vec2(p.x,265.62)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  fill.rgb=mix(fill.rgb,backing,remove_tip);
 }
 if(fill.a<=.0001) {return source;}
 float u=(x-b.x)/width;
 vec4 contour=local_outline(u,i);
 vec4 arc=texelFetch(cg_lookup,ivec2(2*i,20),0);
 vec4 flow=texelFetch(cg_lookup,ivec2(2*i+1,20),0);
 float s=2.*u-1.;
 float t=clamp(shut,0.,1.);
 float soft=smoothstep(.0,.12,t);
 float k=clamp(s,-1.,1.);
 float outer=k*arc.w;
 float z=clamp((s-.014*arc.w)/.975,-1.,1.);
 float meet=arc.x+z*(arc.y-arc.z*z);
 float low=contour.z;
 float top=contour.x;
 // The chart collapses to the outer corner before the original wing ends.
 // The calibrated alpha is the boundary over that wing.
 bool high_tip=(iris_slot==481 && i==0);
 if(iris_slot==910 && i==0) {
  high_tip=high_tip || (p.x>157.63 && p.x<162.6 && p.y>263.48 && p.y<270.3);
 }
 if(!high_tip && (y<min(top-1.82*w,meet-w) || y>max(low+2.3*w,meet+w))) {return source;}

 float aa=clamp(.125*w,.57,1.34);
 vec2 rest=texelFetch(cg_lookup,ivec2(i,17),0).xy;
 float rest_arc=rest.x+k*(rest.y+flow.z*k);
 float painted=mix(top,contour.y,.48);
 float start=mix(painted,rest_arc,smoothstep(.08,.63,t));
 float center=mix(start,meet,t)-.59*w*(1.-k*k)*4.*t*(1.-t);
 float phase=mix(k,z,t);
 float span=clamp(1.-phase*phase,0.,1.);
 float taper=pow(span,.54);
 // Lift the underside from the exact open contour. The shrinking gap is
 // continuous, including the last narrow sliver of exposed iris.
 float height=max(.01,low-painted);
 float roundness=1.-smoothstep(.68,.99,abs(s));
 float midspan=texelFetch(cg_lookup,ivec2(i,14),0).w;
 float remaining=1.-smoothstep(.13,.93,t);
 float amount=mix(height,max(.015,midspan)*max(.0,1.-.90*k*k),smoothstep(.18,.58,t));
 float swept=center+remaining*amount;
 float mouth=mix(low-.22*w,swept,smoothstep(.06,.55,t));
 mouth=min(mouth,low+.07*w);
 float bottom=max(center,mouth);
 float reveal=smoothstep(-aa,aa,y-center)*(1.-smoothstep(-aa,aa,y-bottom));
 reveal*=1.-smoothstep(.82+.08*(1.-t),1.035,abs(s));
 reveal*=smoothstep(.08*w,.63*w,bottom-center);
 float lower_keep=(1.-smoothstep(.17,.50,t))*smoothstep(-1.25*w,-.48*w,y-low);
 lower_keep*=smoothstep(-aa,aa,y-center)*roundness;
 float eye=max(reveal,lower_keep);
 // The moving margin has an opaque core and brown tapered outer hairs.
 // Its hue and pressure are bound to this eye, independently of skin.
 vec3 shade=vec3(texelFetch(cg_lookup,ivec2(3*i,19),0).w,texelFetch(cg_lookup,ivec2(3*i+1,19),0).w,texelFetch(cg_lookup,ivec2(3*i+2,19),0).w);
 float wing=smoothstep(.27,.86,outer);
 float tip=smoothstep(.52,1.,abs(s));
 vec3 pigment=shade+vec3(.055,.020,.020)*(.53+.47*tip);
 pigment+=vec3(.225,.117,.095)*(tip*.88+.11*wing);
 float pressure=mix(.54,.416,t)*(1.+.17*outer+.19*wing);
 float radius=w*pressure*taper*(iris_slot==739?1.22:1.0);
 float dist=abs(y-center);
 float band=1.-smoothstep(radius-aa,radius+aa,dist);
 band*=1.-smoothstep(.897,1.019,abs(s));
 float curl=wing*(1.-smoothstep(.82,1.,outer));
 float strand=abs(y-center+w*(.28+.33*outer));
 float bristle=1.-smoothstep(.025*w,.13*w+.43*aa,strand);
 bristle*=curl*(.72+.24*t);
 if(iris_slot==579 && i==1) {
  float fade=smoothstep(.53,.89,t)*smoothstep(196.38,201.2,p.x);
  bristle*=1.-fade;
  band*=1.-fade*smoothstep(200.3,202.34,p.x);
 }

 vec3 skin=fill.rgb;
 float shadeable=smoothstep(.37,.83,skin.r);
 float shadow=(1.-smoothstep(.07*w,.83*w,dist-radius))*taper*shadeable;
 skin-=vec3(.018,.074,.065)*shadow;
 // The lid fold follows the lash and dies out before the outer wing.
 float fold=(1.-smoothstep(.016*w,.24*w+aa,abs(y-center+w*(1.12+.25*span))))*taper;
 skin-=vec3(.016,.078,.066)*fold*shadeable*smoothstep(.09,.63,t);
 vec3 surface=mix(skin,source,eye);
 float lower=1.-smoothstep(.065*w*roundness,.18*w*roundness+aa,abs(y-bottom));
 lower*=roundness*smoothstep(.11,.39,t)*(1.-smoothstep(.58,.81,t));
 lower*=smoothstep(.52*w,1.43*w,bottom-center);
 surface=mix(surface,pigment,.58*lower);
 vec3 result=mix(surface,pigment,max(band,bristle));
 // Two subtle glints travel on the lash, rather than leaving a fixed
 // highlight at the original eye edge.
 float pulse=1.-smoothstep(.034,.112,abs(s-.11*arc.w));
 pulse+=.63*(1.-smoothstep(.012,.05,abs(s-.295*arc.w)));
 float glint=1.-smoothstep(.025*w,.11*w+.45*aa,abs(y-center+.09*w));
 result+=vec3(.36,.27,.27)*pulse*glint*band*smoothstep(.16,.73,t);
 // Expose reconstructed portions of the bangs above the moving ink.
 // Limit the foreground to opaque coloured hair, not cheek shadows.
 float fringe=(1.-smoothstep(.28,.64,max(fill.r,fill.g)))*(1.-smoothstep(.21,.62,(y-top)/max(w,low-top)));
 if(iris_slot==579) {
  // Leave dark-on-dark junctions with the live ink until it moves past the root.
  fringe*=smoothstep(.10,.36,t);
 }
 result=mix(result,fill.rgb,fringe);
 return mix(source,result,fill.a*soft);
}

void fragment() {
	vec4 texel = textureLod(TEXTURE,UV,0.);
	vec2 p = cg_sheet.xy+UV*cg_sheet.zw;
	for(int i=0; i<cg_eye_count; i++) {
		float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
		if(shut>.0001) {
            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);
        }
	}
	COLOR = texel;
}
