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
uniform int iris_fringe = 0;
uniform int iris_slot = 0;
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
 // The opening follows the recorded top, lower and natural closed strokes.
 // The only iris sample is the unmodified live texture at this exact UV.
 float t=clamp(shut,0.,1.);
 // Match the open-side velocity at 68%, then ease into the native pose.
 float rest_u=max(0.,(t-.68)/.32);
 t+=.32*rest_u*rest_u*(1.-rest_u);
 float w=max(1.,bounds.z);
 float aa=max(.54,.107*w);
 float upper=mix(curve.x,curve.y,t);
 // Progressively follow the native lower contour while the iris closes.
 // Keep the paired painting at rest and preserve the near-side fringe.
 float lower=mix(curve.z+w*.75,curve.y,smoothstep(.255,.94,t));
 float shift=curve.y-upper;
 float across=curve.w/w;
 float tip=smoothstep(-.58,.22,across);
 float fit=smoothstep(-1.98,-1.36,across);
 float reach=mix(-1.48,-.08,smoothstep(0.,.76,t))*w;
 float side=smoothstep(reach-.32*w,reach+.20*w,curve.w);
 float gap=side*smoothstep(upper-.19*w-aa,upper-.015*w+aa,y);
 gap*=1.-smoothstep(lower-.14*w-aa,lower+.04*w+aa,y);
 gap*=1.-smoothstep(.84,.985,t);
 // Pull the outer corners in along the last visible part of the sclera.
 if(iris_slot>=180 && iris_slot<=182 && i==1) {
  gap*=1.-smoothstep(.65,.83,t)*smoothstep(23.,33.,x);
 }
 if(iris_slot==1073 && i==1) {
  gap*=1.-smoothstep(.44,.84,t)*smoothstep(27.,48.,x);
 }
 // Warp only the native lash strip. Its neighbouring skin samples stay
 // in the same donor plate, while the exposed iris always stays on base.
 float level=(y-upper)/w;
 // Translate the donor line as a single arc. A varying displacement normal
 // to the arc compresses the crease to a one-pixel secondary contour.
 vec4 swept=from_patch(px+normal*shift);
 float sweep_band=1.-smoothstep(.53,.95,abs(level));
 float detail=tip*sweep_band*swept.a;
 // Eliminate the resting stroke, including both curled tips, before
 // inserting the moving one. No equality test against a dark iris.
 float stationary=1.-smoothstep(1.47,2.29,abs(y-curve.y)/w);
 vec4 occlusion=texelFetch(cg_lookup,ivec2(2*i,20),0);
 if(occlusion.w<0. && y>curve.y) {
  float corner=1.-smoothstep(occlusion.y,occlusion.y+3.,abs(x-occlusion.x));
  stationary=max(stationary,corner*(1.-smoothstep(occlusion.z,occlusion.z+3.,y-curve.y)));
 }
 float remove=fit*stationary*smoothstep(.01,.19*w,shift);
 vec3 average=texelFetch(cg_lookup,ivec2(3*i,19),0).rgb;
 vec3 gx=texelFetch(cg_lookup,ivec2(3*i+1,19),0).rgb;
 vec3 gy=texelFetch(cg_lookup,ivec2(3*i+2,19),0).rgb;
 vec3 adjacent=clamp(average+(gx*x+gy*y)/(bounds.y-bounds.x),0.,1.);
 // Away from the stationary lash ink retain the donor's exact skin detail.
 // Never turn a one-pixel glint on the cheek into a vertical streak.
 // The old ink is antialiased into the cheek. A threshold on its
 // intensity leaves a thin contour in the transition band, especially
 // at the tips. Lift the old stroke continuously to the local surface.
 float body=1.-smoothstep(.46,1.02,abs(y-curve.y)/w);
 vec3 strip=mix(max(closed.rgb,adjacent),adjacent,body);
 // KOB71A alone has cooler ink correction and a light antialias rim
 // in the donor. Both sides of its moving stroke need the same skin.
 if(texelFetch(cg_lookup,ivec2(i,8),0).r<-.20) {strip=adjacent;}
 vec3 background=mix(closed.rgb,strip,remove);
 // Avoid painting the wing over the foreground fringe; the closed
 // image already records that occlusion at its native position.
 float hair=1.-smoothstep(.42,.79,closed.r);
 float edge=(1.-tip)*hair*(1.-smoothstep(.10,.35,distance(base,closed.rgb)));

 vec3 ink=texelFetch(cg_lookup,ivec2(i,8),0).rgb;
 vec3 lash=clamp(swept.rgb+ink*(1.-smoothstep(.3,.86,max(swept.r,max(swept.g,swept.b)))),0.,1.);
 // Premultiply only once. The original iris, not skin, must remain directly
 // below the lower lash edge. The outer strand is kept at its own coordinates.
 float deposit=smoothstep(.03,.33,distance(adjacent,swept.rgb));
 float center=1.-smoothstep(.04,.35,abs(level));
 detail*=max(center,deposit);
 if(iris_slot==613 && i==0) {
  // Never translate the intersection between the still lock and the
  // donor lashes as a second lock. Only carry the donor lash inside it.
  vec2 sample_at=px+normal*shift;
  float edge_x=278.+.835*(sample_at.y-326.);
  float blend_in=smoothstep(edge_x-1.,edge_x+5.,sample_at.x);
  detail*=mix(blend_in,1.,smoothstep(.85,.995,t));
 }
 float keep=1.-smoothstep(.09,.36,closed.r);
 float stay=(1.-smoothstep(-2.06,-1.56,across))*keep;
 vec3 clean=mix(background,closed.rgb,stay);
 vec3 exposed=mix(base,clean,1.-gap);
 // The donor's antialiased lower edge contains light cheek colour. Remove
 // that contribution before putting the edge over a darker live iris.
 float opacity=clamp((max(.72,adjacent.r)-lash.r)/max(.58,adjacent.r-.13),0.,1.);
 float bottom_edge=smoothstep(.02,.24,level)*(1.-smoothstep(.80,1.,t));
 vec3 matte=clamp(lash+(exposed-adjacent)*(1.-opacity),0.,1.);
 vec3 ink_over=mix(lash,min(lash,matte),bottom_edge*gap);
 // Roll a soft shadow under the moving original lashes. Only the exposed
 // surface is shaded. The native lower lid and iris keep their original UV.
 float shadeable=smoothstep(.55,.92,exposed.r)*(1.-gap)*tip;
 float penumbra=1.-smoothstep(.34,1.28,abs(level-.12));
 exposed-=vec3(.014,.048,.043)*shadeable*penumbra*smoothstep(.1,.43,t)*(1.-smoothstep(.76,1.,t));
 vec3 value=mix(exposed,ink_over,detail);
 vec3 now=mix(base,value,smoothstep(0.,.116,t)*closed.a*(1.-edge));
 vec3 rest=clamp(closed.rgb+ink*stationary*fit*(1.-smoothstep(.3,.86,max(closed.r,max(closed.g,closed.b)))),0.,1.);
 vec3 result=mix(now,mix(base,rest,closed.a),smoothstep(.942,1.,t));
 // A translucent foreground lock occupies the right edge of this pose.
 // It must stay in front of the moving lid at every intermediate phase.
 if(occlusion.w>0.) {
  float x0=occlusion.x+occlusion.y*(px.y-occlusion.z);
  float guard=smoothstep(x0-1.60,x0+.40,px.x);
  result=mix(result,mix(base,closed.rgb,closed.a*t),guard);
 }
 if(iris_slot==613 && i==0) {
  // This short lock exists in the real closed painting and crosses the lash.
  float tip_x=278.+.835*(px.y-326.);
  float angle=1.-smoothstep(tip_x-1.,tip_x+3.,px.x);
  float wave=smoothstep(294.,308.,px.y)*(1.-smoothstep(336.,345.,px.y));
  float fringe=smoothstep(.08,.57,t)*wave*angle*(1.-smoothstep(303.+37.*t,311.+37.*t,px.y));
  result=mix(result,mix(base,closed.rgb,closed.a),fringe);
 }
 if(iris_slot==1073 && i==1) {
  float bare=smoothstep(.85,.98,base.r)*smoothstep(.84,.98,closed.r);
  result=mix(result,base,bare*smoothstep(.27,1.10,(y-curve.z)/w));
 }
 return result;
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
