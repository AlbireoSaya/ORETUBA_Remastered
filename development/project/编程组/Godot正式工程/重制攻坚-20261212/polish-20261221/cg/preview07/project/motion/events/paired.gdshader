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
vec4 contour_at(float x, int i) {
	vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
	float pct = clamp((x-b.x)/(b.y-b.x),0.,1.)*16.;
	int ix = min(int(pct),15);
	float within = pct-float(ix);
	if (true) {
		int n = i*4;
		if(x>=texelFetch(cg_lookup,ivec2(n+2,13),0).x) { n+=2; }
		if(x>=texelFetch(cg_lookup,ivec2(n+1,13),0).x) { n++; }
		vec4 part = texelFetch(cg_lookup,ivec2(n,13),0);
		int j = x>=part.z ? 2 : 0;
		if(x>=part[j+1]) { j++; }
		ix = (n-4*i)*4+j;
		float upper = b.y;
		if(j<3) { upper = part[j+1]; }
		else if(ix<15) { upper = texelFetch(cg_lookup,ivec2(n+1,13),0).x; }
		within = clamp((x-part[j])/max(.001,upper-part[j]),0.,1.);
	}
	return mix(texelFetch(cg_lookup,ivec2(17*i+ix,12),0),texelFetch(cg_lookup,ivec2(17*i+ix+1,12),0),within);
}
uniform sampler2D cg_lids : source_color, filter_linear, repeat_disable;
uniform vec4 cg_crop;
uniform vec2 cg_raster;
vec4 from_patch(vec2 px) {
 // The exact artwork is stored only under a nonzero mask. Filter in
 // premultiplied space to exclude black texels outside that mask.
 vec2 q = clamp(px-cg_crop.xy-vec2(.5),vec2(0.),cg_crop.zw-vec2(1.));
 ivec2 a = ivec2(floor(q));
 ivec2 b = min(a+ivec2(1),ivec2(cg_crop.zw)-ivec2(1));
 vec2 d = fract(q);
 vec4 nw = texelFetch(cg_lids,a,0);
 vec4 ne = texelFetch(cg_lids,ivec2(b.x,a.y),0);
 vec4 sw = texelFetch(cg_lids,ivec2(a.x,b.y),0);
 vec4 se = texelFetch(cg_lids,b,0);
 nw.rgb *= nw.a;
 ne.rgb *= ne.a;
 sw.rgb *= sw.a;
 se.rgb *= se.a;
 vec4 value = mix(mix(nw,ne,d.x),mix(sw,se,d.x),d.y);
 return vec4(value.rgb/max(value.a,.000001),value.a);
}
vec3 paired_eye(vec3 base, vec2 p, vec2 px, int i, float shut) {
 vec4 bounds=texelFetch(cg_lookup,ivec2(i,6),0);
 vec4 chart=texelFetch(cg_lookup,ivec2(i,5),0);
 vec2 local=(p-chart.xy)*texelFetch(cg_lookup,ivec2(i,7),0).xy;
 vec2 tangent=chart.zw;
 vec2 normal=vec2(-tangent.y,tangent.x);
 float x=dot(local,tangent);
 float y=dot(local,normal);
 if(x<bounds.x || x>bounds.y || abs(y)>1.35*(bounds.y-bounds.x)) {return base;}
 vec4 closed=from_patch(px);
 if(closed.a<.004) {return base;}
 vec4 curve=contour_at(x,i);
 float t=smoothstep(0.,1.,shut);
 float upper=mix(curve.x,curve.y,t);
 float lower=mix(curve.z,curve.y,t*t);
 float thick=max(1.,bounds.z);
 float feather=max(.8,.14*thick);
 float edge=1.-smoothstep(upper-.08*thick,upper+.38*thick+feather,y);
 float cheek=smoothstep(lower-.24*thick-feather,lower+.24*thick,y);
 
 float early=smoothstep(.0,.077,t);
 float late=smoothstep(.42,.93,t);
 float lift=curve.y-upper;
 vec4 swept=from_patch(px+lift*normal);
 float ink=(1.-smoothstep(.52*thick,1.17*thick,abs(y-upper)))*swept.a;
 float tip=1.-smoothstep(-.44*thick,.86*thick,-curve.w);
 ink*=tip;
 // At half closure the lash belongs only on the moving arc.
 // Suppress the stationary tip while that part of the source corner clears.
 vec4 cheek_color=from_patch(px+normal*(curve.y+thick*1.52-y));
 vec4 orbital=from_patch(px+normal*(curve.y-thick*1.33-y));
 vec3 midtone=texelFetch(cg_lookup,ivec2(i,11),0).rgb;
 vec3 adjacent=mix(midtone,orbital.rgb,orbital.a*(1.-smoothstep(.045,.22,distance(orbital.rgb,midtone))));
 vec4 under=vec4(mix(adjacent,cheek_color.rgb,cheek_color.a*(1.-smoothstep(.055,.24,distance(cheek_color.rgb,midtone)))),1.);
 float unchanged=1.-smoothstep(.015,.070,distance(base,closed.rgb));
 float taken=(1.-smoothstep(.62,1.52,abs(y-curve.y)/thick))*(1.-smoothstep(.54,.96,t));
 vec3 local_skin=mix(closed.rgb,under.rgb,taken*under.a*(1.-unchanged));
 vec3 skin=mix(local_skin,swept.rgb,ink);
 // Outside the two lash tips the complete corner closes with the upper lid.
 float terminal=(1.-smoothstep(-.46*thick,.57*thick,curve.w))*smoothstep(.045,.34,t);
 float cover=max(terminal,max(edge,ink));
 vec3 outc=mix(base,skin,cover*early*closed.a);
 outc=mix(outc,local_skin,cheek*late*closed.a);
 float settle=smoothstep(.73,.985,t);
 return mix(outc,mix(base,closed.rgb,closed.a),settle);
}
void fragment() {
 vec4 texel=textureLod(TEXTURE,UV,0.);
 vec2 px=UV*cg_raster;
 if(px.x>=cg_crop.x && px.y>=cg_crop.y && px.x<cg_crop.x+cg_crop.z && px.y<cg_crop.y+cg_crop.w) {
  vec2 p=cg_sheet.xy+UV*cg_sheet.zw;
  for(int i=0;i<cg_eye_count;i++) {
   float shut=cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
   if(shut>.0001) {texel.rgb=paired_eye(texel.rgb,p,px,i,shut);}
  }
 }
 COLOR=texel;
}
