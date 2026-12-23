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
vec4 original_patch(vec2 px) {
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
vec3 tucked_rest(vec2 at, vec3 native_ink, vec3 nearby, vec3 face, vec3 warm) {
    if(at.x<249. || at.x>301. || at.y<280. || at.y>348.) {return native_ink;}
    float dy=at.y-308.;
    float left=257.68+.83*dy+.0015*dy*dy;
    float right=272.44+.454*dy+.0063*dy*dy;
    float area=smoothstep(left-9.1,left-4.1,at.x)*(1.-smoothstep(right+1.4,right+4.9,at.x));
    area*=smoothstep(280.,290.,at.y)*(1.-smoothstep(342.7,347.9,at.y));
    float warmth=1.-smoothstep(252.7,269.4,at.x-.25*(at.y-293.));
    float shade=smoothstep(308.,341.,at.y)*smoothstep(266.,285.,at.x);
    vec3 cheek=mix(face,warm,.88*warmth)-vec3(.0,.044,.034)*shade;
    float below=smoothstep(334.5,350.,at.y)*smoothstep(275.,302.,at.x);
    cheek-=vec3(.0,.055,.034)*below;
    float curl=clamp((at.x-276.3)/16.1,0.,1.);
    float feather=smoothstep(276.6,293.1,at.x);
    float inside=1.-smoothstep(4.6*curl,2.2+6.5*curl,abs(at.y-327.6+2.7*curl));
    float brow=smoothstep(274.3,289.4,at.x)*(1.-smoothstep(313.6,317.5,at.y));
    vec3 remade=mix(cheek,nearby,max(feather*inside,brow));
    return mix(native_ink,remade,area);
}
vec4 from_patch(vec2 px) {
    vec4 value=original_patch(px);
    if(iris_slot==613 && px.x>249. && px.x<301. && px.y>280. && px.y<348. && value.a>.001) {
        float donor_x=clamp(293.+.5*(px.x-287.),291.,303.);
        vec3 nearby=original_patch(vec2(donor_x,px.y)).rgb;
        vec3 fair=original_patch(vec2(278.5,306.5)).rgb;
        vec3 warm=original_patch(vec2(257.5,313.5)).rgb;
        value.rgb=tucked_rest(px,value.rgb,nearby,fair,warm);
    }
    return value;
}
vec3 tuck_side(sampler2D page, vec3 shown, vec2 art) {
    if(art.x<230. || art.x>278. || art.y<257. || art.y>322.) {return shown;}
    vec2 unit=vec2(800.,600.);
    float v=art.y-270.;
    float left=235.5+.767*(art.y-277.)+.0014*(art.y-277.)*(art.y-277.);
    float old_edge=260.47+.308*v+.00167*v*v;
    float turn=smoothstep(257.,300.,art.y);
    float new_edge=old_edge-14.45*turn-2.35*smoothstep(281.,300.,art.y);
    float section=clamp((art.x-left)/max(.65,new_edge-left),0.,1.);
    float top_y=art.y-max(0.,art.y-282.)*.872;
    float tx=top_y-270.;
    float hinge=235.5+.767*(top_y-277.)+.0014*(top_y-277.)*(top_y-277.);
    float outer=260.47+.308*tx+.00167*tx*tx;
    float tap=mix(hinge+.9,outer-1.12,section);
    float move=smoothstep(258.,284.,art.y);
    vec2 trace=mix(art+vec2(14.45*turn*section,0.),vec2(tap,top_y),move);
    vec3 strand=textureLod(page,trace/unit,0.).rgb;
    vec3 edge_ink=textureLod(page,vec2(247.0,274.4)/unit,0.).rgb;
    float border=1.-smoothstep(.06,1.27,abs(new_edge-art.x-.54));
    strand=mix(strand,edge_ink,border*.8);
    vec3 warm=textureLod(page,vec2(257.5,313.5)/unit,0.).rgb;
    vec3 fair=textureLod(page,vec2(270.5,335.5)/unit,0.).rgb;
    float light=smoothstep(252.7,269.4,art.x-.25*(art.y-293.));
    float shade=smoothstep(274.,303.,art.y)*(1.-smoothstep(303.,319.,art.y));
    vec3 face=mix(warm,fair,.12+.88*light);
    face-=vec3(.013,.037,.028)*shade*(1.-smoothstep(-.5,5.,art.x-new_edge));
    float end=(1.-smoothstep(300.,302.4,art.y))*smoothstep(left-.83,left+.37,art.x);
    float silhouette=(1.-smoothstep(new_edge-.69,new_edge+.60,art.x))*end;
    vec3 layer=mix(face,strand,silhouette);
    // The open lash is brown and the occluding hair is blue. Retain the
    // moving wing on the progressively revealed side of their junction.
    float edge_open=259.4+.42*max(0.,312.-art.y);
    float ear=smoothstep(left-1.12,left+.24,art.x);
    ear=max(ear,smoothstep(297.,301.,art.y)*smoothstep(250.5,253.6,art.x));
    float mask=(1.-smoothstep(old_edge+.18,old_edge+1.9,art.x))*ear;
    float paint=smoothstep(.011,.047,shown.b-shown.r);
    float stay=smoothstep(edge_open-.9,edge_open+1.09,art.x)*(1.-paint);
    mask*=1.-stay*smoothstep(284.,292.,art.y);
    mask*=smoothstep(257.,266.,art.y)*(1.-smoothstep(307.,317.4,art.y));
    // Keep the brow across the shifted lock on the resting drawing.
    if(iris_slot==614) {
        float db=art.y-275.54+.56*(art.x-250.5);
        float brow=(1.-smoothstep(.815,1.83,abs(db)))*(1.-smoothstep(.15,.52,shown.r));
        layer=mix(layer,min(layer,shown),brow);
    }
    return mix(shown,layer,mask);
}
uniform sampler2D lf_guide : filter_nearest, repeat_disable;
uniform bool lf_valid=false;

vec4 paired_row(int j,int y,float frac_x) {
 return mix(texelFetch(lf_guide,ivec2(j,y),0),texelFetch(lf_guide,ivec2(j+1,y),0),frac_x);
}

// Track the two original crease arcs in the local, rotating lash frame.
// Only the contrast of the narrow stroke travels. Hard painted light and
// bangs remain at their native UV, and both registered endpoint plates stay exact.
vec3 carry_pair_crease(vec3 result, vec3 native, vec2 px, vec2 normal,
                       float x, float y, vec4 curve, vec4 bounds, int i,
                       float t, vec4 plate, float upper) {
 if(!lf_valid || t>.99998 || y>upper+1.0) {return result;}
 float u=64.*clamp((x-bounds.x)/max(.001,bounds.y-bounds.x),0.,1.);
 int j=min(63,int(u));
 float f=u-float(j);
 int offset=i*4;
 vec4 guide=paired_row(j,offset,f);
 if(guide.a<.001) {return result;}
 float sigma=guide.z;
 bool long_fringe=(iris_slot==769 || iris_slot==771 || iris_slot==772) && i==1;
 float ai_gain=smoothstep(.176,.524,t)*(1.-smoothstep(.78,.94,t));
 if(long_fringe) {sigma+=.101*ai_gain;}
 float distance_to_fold=upper-y-mix(guide.x,guide.y,t);
 float deposited=curve.y-y-guide.y;
 float starting=curve.x-y-guide.x;
 float removal=1.-smoothstep(.2,1.8,curve.y-upper);
 // During the last fractional pixel the original ink itself takes over.
 float coverage=guide.a*smoothstep(.0,.057,t)*(1.-removal);
 if(coverage<.0001) {return result;}
 vec4 ink_a=paired_row(j,offset+1,f);
 vec4 ink_b=paired_row(j,offset+2,f);
 // Where the donor's crease projects above the old lash-removal strip,
 // recover its neighbouring on-plate skin without flattening the colour ramp.
 if(abs(deposited)<3.48*sigma && y<upper-.68*bounds.z && t>.42) {
  vec2 q=px+normal*deposited;
  float gap=max(1.52,3.18*sigma);
  vec4 high=from_patch(q-normal*gap);
  vec4 low=from_patch(q+normal*gap);
  vec3 tone=mix(high.rgb,low.rgb,clamp(.5-.5*deposited/gap,0.,1.));
  float hair=smoothstep(.47,.72,min(high.g,low.g))*smoothstep(.49,.73,result.r);
  float transition=1.-smoothstep(.93*sigma,3.48*sigma,abs(deposited));
  float recovery=transition*hair*min(high.a,low.a)*plate.a*coverage*smoothstep(.12,.57,ink_b.a);
  result=mix(result,max(result,tone),recovery);
 }
 if(iris_slot==627 && px.x>500.5 && px.x<513.8 && px.y>213.84 && px.y<223.4) {
  float ridge=216.82+.289*(px.x-504.68);
  float strip=1.-smoothstep(.92,2.73,abs(px.y-ridge));
  strip*=smoothstep(500.62,504.1,px.x)*(1.-smoothstep(510.06,513.58,px.x));
  strip*=smoothstep(214.11,216.25,px.y)*smoothstep(.17,.58,result.r);
  strip*=1.-smoothstep(-.94,-.50,(y-upper)/bounds.z);
  vec3 warm=from_patch(vec2(px.x,ridge+3.66)).rgb;
  result=mix(result,max(result,warm),coverage*strip);
 }
 if(abs(distance_to_fold)>3.21*sigma) {return result;}
 float depth=exp(-.50*distance_to_fold*distance_to_fold/(sigma*sigma));
 vec3 contrast=mix(ink_a.rgb,ink_b.rgb,t);
 float on_skin=smoothstep(.53,.79,result.r)*smoothstep(.36,.62,result.g);
 float not_hair=smoothstep(.32,.68,plate.r)*smoothstep(.26,.57,plate.g);
 // Beginning the blink exposes skin under the original painted fringe.
 // Give the plate priority over the stationary iris colour in this interval.
 float onset=smoothstep(.026,.14,t);
 float visibility=min(on_skin,mix(1.,not_hair,onset));
 if(long_fringe) {
  // Very pale, narrow spaces between wisps also receive the travelling
  // line. Do not use the donor's dark endpoint ink as a fringe matte.
  float face=smoothstep(.27,.64,result.r)*smoothstep(.21,.46,result.g);
  float loose=smoothstep(.19,.46,plate.r);
  visibility=mix(visibility,max(visibility,face*loose),ai_gain);
  contrast*=1.+.19*ai_gain;
 }
 return clamp(result-contrast*(depth*coverage*visibility),0.,1.);
}


vec3 paired_eye(sampler2D art, vec3 base, vec2 p, vec2 px, int i, float shut) {
 vec4 bounds=texelFetch(cg_lookup,ivec2(i,6),0);
 vec4 chart=texelFetch(cg_lookup,ivec2(i,5),0);
 vec2 local=(p-chart.xy)*texelFetch(cg_lookup,ivec2(i,7),0).xy;
 vec2 tangent=chart.zw;
 vec2 normal=vec2(-tangent.y,tangent.x);
 float x=dot(local,tangent);
 float y=dot(local,normal);
 bool right_wing=(iris_slot==912 || iris_slot==914 || iris_slot==915) && i==1 && px.x>681.;
 right_wing=right_wing || ((iris_slot==769 || iris_slot==771 || iris_slot==772) && i==1 && px.x>603.);
 if(x<bounds.x || x>bounds.y+(right_wing?7.3:0.) || abs(y)>1.35*(bounds.y-bounds.x)) {return base;}
 vec4 closed=from_patch(px);
 if(iris_slot==1073 && i==1 && px.x>509. && px.x<533. && px.y>197. && px.y<208.) {
  // KOB71 has a short expression line *only in its own closed drawing*.
  // It appears after the moving crease reaches the lower part of its
  // travel. The donor's final ink and the unmodified open picture stay exact.
  float ridge=202.54-.105*(px.x-520.);
  float dy=px.y-ridge;
  float reach=smoothstep(510.1,514.8,px.x)*(1.-smoothstep(526.72,531.4,px.x));
  reach*=1.-smoothstep(1.28,3.02,abs(dy));
  float x0=px.x-.14*(4.82+dy);
  vec3 src=textureLod(art,vec2(x0,ridge-4.82)/cg_raster,0.).rgb;
  float hair=1.-smoothstep(.46,.72,closed.r);
  float same=(1.-smoothstep(.45,.7,src.r))*hair+smoothstep(.48,.72,src.r)*(1.-hair);
  float wait=1.-smoothstep(.717,.977,shut);
  closed.rgb=mix(closed.rgb,src,same*wait*reach);
 }
 if(iris_slot>=209 && iris_slot<=211 && i==0 && px.x>452.5 && px.x<475.1 && px.y>198.2 && px.y<226.9) {
  // A hairline at this corner belongs to both source plates. Continue the
  // warm ramp from the outside of the arc, including the edge AA.
  float v=px.y-205.;
  float ridge=458.08+.645*v-.0043*v*v;
  float keep=(1.-smoothstep(1.76,3.36,abs(px.x-ridge)))*smoothstep(200.47,204.23,px.y)*(1.-smoothstep(222.88,226.71,px.y));
  vec3 skin=textureLod(art,vec2(ridge+5.83,px.y)/cg_raster,0.).rgb;
  closed.rgb=mix(mix(base,closed.rgb,smoothstep(.005,.18,closed.a)),skin,keep);
  closed.a=max(closed.a,keep);
 }
 if(closed.a<.004) {return base;}
 // The closed expression lowers its eyebrows and has a few separate
 // expression strokes of its own. They do not travel with the upper lid.
 if((iris_slot>=209 && iris_slot<=211) || iris_slot==613) {
  bool blue=iris_slot==613;
  float eyebrow;
  float gradient;
  float reach=1.;
  if(blue) {
   float dx=px.x-(i==0?346.:497.);
   eyebrow=i==0 ? 235.51-.101*dx+.00432*dx*dx : 246.31+.324*dx+.00209*dx*dx;
   gradient=i==0 ? .41 : -.15;
   if(i==0) {reach=smoothstep(274.,285.,px.x);}
  } else if(i==0) {
   float dx=px.x-405.;
   eyebrow=179.68+.302*dx+.00241*dx*dx;
   gradient=-.42+.12*smoothstep(398.,436.,px.x);
   reach=smoothstep(351.6,363.,px.x)*(1.-smoothstep(464.,472.,px.x));
  } else {
   float dx=px.x-580.;
   eyebrow=297.68+1.235*dx+.0065*dx*dx;
   gradient=-1.06;
   reach=smoothstep(532.,551.,px.x);
  }
  float error=px.y-eyebrow;
  if(abs(error)<6.2 && reach>.001) {
   vec2 along=vec2(gradient,1.);
   vec4 upper_edge=from_patch(px-along*(error+5.24));
   vec4 lower_edge=from_patch(px+along*(5.24-error));
   vec3 origin=textureLod(art,(px-along*(error+5.24))/cg_raster,0.).rgb;
   vec3 top=mix(origin,upper_edge.rgb,smoothstep(.14,.68,upper_edge.a));
   vec3 bottom=mix(base,lower_edge.rgb,smoothstep(.12,.70,lower_edge.a));
   vec3 tone=mix(top,bottom,clamp((error+5.24)/10.48,0.,1.));
   float remove_line=reach*(1.-smoothstep(3.14,5.24,abs(error)));
   if(!blue && i==1) {
    // The fringe lies in front of the displaced brow.
    remove_line=reach*(1.-smoothstep(3.84,6.18,abs(error)));
   }
   closed.rgb=mix(closed.rgb,tone,remove_line);
  }
  if(blue && i==1 && px.x>432. && px.x<500.) {
   float z=px.x-470.1;
   float ridge=249.65+.0093*z*z;
   float off=px.y-ridge;
   float keep=smoothstep(436.6,452.,px.x)*(1.-smoothstep(479.4,492.8,px.x));
   keep*=1.-smoothstep(2.18,4.31,abs(off));
   if(keep>.001) {
    vec2 direction=vec2(-.22,1.);
    vec3 top=textureLod(art,(px-direction*(off+6.97))/cg_raster,0.).rgb;
    vec3 bottom=from_patch(px+direction*(5.12-off)).rgb;
    closed.rgb=mix(closed.rgb,mix(top,bottom,clamp((off+6.97)/12.09,0.,1.)),keep);
   }
  }
  if(blue && i==0 && px.x>321. && px.x<348. && px.y>245. && px.y<255.) {
   float z=px.x-335.;
   float keep=smoothstep(321.6,326.8,px.x)*(1.-smoothstep(343.1,347.8,px.x));
   keep*=1.-smoothstep(1.45,3.37,abs(px.y-250.05-.008*z*z));
   closed.rgb=mix(closed.rgb,base,keep);
  }
 }


 if(iris_slot>=180 && iris_slot<=182 && i==0 && px.x>235. && px.x<256.) {
  // The lowered native brow grazes the matte even though the
  // original expression has a clear stretch of skin here.
  float band=px.y-266.97+.65*(px.x-245.36);
  float clean=1.-smoothstep(1.57,2.91,abs(band));
  clean*=smoothstep(235.71,241.25,px.x)*(1.-smoothstep(251.86,255.72,px.x));
  closed.rgb=mix(closed.rgb,base,clean*smoothstep(.86,.941,base.g));
 }
 if(iris_slot>=209 && iris_slot<=211) {
  if(i==0 && px.x>448. && px.x<471. && px.y>192. && px.y<228.) {
   if(iris_slot==211) {
    // The lower outer eyebrow is already drawn on this expression.
    // Preserve that authentic slanted line and clear skin below it.
    float boundary=449.18+.54*(px.y-207.);
    float keep=smoothstep(boundary-1.15,boundary+2.25,px.x);
    keep*=smoothstep(448.15,451.16,px.x)*(1.-smoothstep(468.34,470.91,px.x));
    keep*=smoothstep(192.5,196.7,px.y)*(1.-smoothstep(220.7,227.4,px.y));
    closed.rgb=mix(closed.rgb,base,keep);
   } else {
    float m=length((px-vec2(461.13,207.15))/vec2(4.57,3.08));
    vec3 warm=textureLod(art,vec2(467.74,px.y)/cg_raster,0.).rgb;
    closed.rgb=mix(closed.rgb,warm,1.-smoothstep(.71,1.45,m));
   }
  }
  if(i==1 && px.x>519. && px.x<538. && px.y>310. && px.y<323.) {
   // The front tip of the second painted brow intersects a short
   // expression stroke below this lock. Keep the strand's own AA.
   float dx=px.x-526.22;
   float v=px.y-314.96;
   float mask=1.-smoothstep(.79,1.27,length(vec2(dx/5.93,v/4.26)));
   mask*=smoothstep(310.66,312.06,px.y);
   vec3 left=from_patch(vec2(520.54,px.y)).rgb;
   vec3 right=from_patch(vec2(533.73,px.y)).rgb;
   vec3 skin=mix(left,right,smoothstep(520.54,533.73,px.x));
   mask*=smoothstep(.66,.79,min(left.g,right.g));
   closed.rgb=mix(closed.rgb,skin,mask);
  }
  if(i==1 && px.x>570. && px.x<599. && px.y>290. && px.y<320.) {
   // At the intersection of the brow and two oblique wisps, carry
   // colour along the same side of the strand. Preserve the narrow
   // ochre band of shadow immediately below the lock.
   float d=px.y-297.;
   float arc=579.12+1.113*d-.016*d*d;
   float follow=1.-smoothstep(1.89,3.43,abs(px.x-arc));
   float upper_rim=297.28-.528*(px.x-579.)-.017*(px.x-579.)*(px.x-579.);
   float lower_rim=306.27-1.13*(px.x-588.1);
   float stop=1.-smoothstep(-1.16,.22,px.y-lower_rim);
   vec3 local=textureLod(art,vec2(586.58,297.84)/cg_raster,0.).rgb;
   vec3 strand=textureLod(art,vec2(583.3,293.32)/cg_raster,0.).rgb;
   float tint=smoothstep(-1.48,.26,px.y-upper_rim);
   vec3 hint=mix(strand,local,tint);
   float accent=1.-smoothstep(.062,.88,abs(px.y-upper_rim+.31));
   hint=mix(hint,vec3(.132,.024,.031),.72*accent);
   follow*=smoothstep(292.1,296.88,px.y)*stop;
   closed.rgb=mix(closed.rgb,hint,follow);
   if(px.y>306. && px.y<319.7) {
    float pin=1.-smoothstep(1.11,2.21,abs(px.x-arc));
    pin*=smoothstep(1.16,2.73,px.y-lower_rim)*(1.-smoothstep(314.3,318.91,px.y));
    closed.rgb=mix(closed.rgb,textureLod(art,vec2(593.5,310.5)/cg_raster,0.).rgb,pin*smoothstep(.39,.61,closed.g));
   }
  }
 }
 if(iris_slot==613 && i==1 && px.x>457. && px.x<517. && px.y<259.6) {
  // Above and across the upper-lid fold the artwork is unchanged.
  // Use the common, original shadow and hair from the open plate,
  // following each of the three locks through the thin stroke.
  float d=px.x-475.4;
  float tail=px.x-499.;
  float ridge=mix(246.07+.00447*d*d,249.73+.285*tail+.00523*tail*tail,smoothstep(493.11,500.21,px.x));
  float off=px.y-ridge;
  float slope=px.x<473.7?-.129:(px.x<488.6?-.236:mix(-.508,.027,smoothstep(499.03,505.6,px.x)));
  vec2 drift=vec2(slope,1.);
  vec3 up=textureLod(art,(px-drift*(off+3.04))/cg_raster,0.).rgb;
  vec3 down=textureLod(art,(px-drift*(off-2.97))/cg_raster,0.).rgb;
  vec3 bridge=mix(up,down,smoothstep(-3.04,2.97,off));
  float wing=smoothstep(497.58,501.62,px.x);
  float band=1.-smoothstep(1.02+.32*wing,2.36+.39*wing,abs(off));
  float trim=smoothstep(457.4,462.1,px.x)*(1.-smoothstep(511.13,516.83,px.x));
  float bottom=251.07+.163*max(0.,px.x-479.);
  trim*=1.-smoothstep(bottom-.9,bottom+1.71,px.y);
  vec3 common=mix(base,bridge,band);
  closed.rgb=mix(closed.rgb,common,trim);
 }
 if(iris_slot==967 && i==1) {
  float rim=length((px-vec2(646.,265.03))/vec2(2.45,3.87));
  float lift=(1.-smoothstep(.68,1.28,rim))*smoothstep(.008,.17,closed.a);
  lift*=smoothstep(.035,.105,base.r-base.b);
  closed.a=mix(closed.a,1.,lift);
 }
 vec4 curve=contour_at(x,i);
 if(iris_slot>=209 && iris_slot<=211) {
  float pressure=i==0?smoothstep(15.2,21.,x)*(1.-smoothstep(50.4,57.7,x)):smoothstep(-46.,-39.2,x)*(1.-smoothstep(-7.,1.4,x));
  float sep=i==0?33.77+.042*(x-29.):35.65+.041*(x+21.);
  float dist=curve.y-y-sep;
  if(abs(dist)<5.18 && pressure>.001) {
   vec2 q=px+normal*dist;
   vec4 hi=from_patch(q-normal*5.42);
   vec4 lo=from_patch(q+normal*5.42);
   vec3 tone=mix(hi.rgb,lo.rgb,clamp(.5-.5*dist/5.42,0.,1.));
   float keep=pressure*(1.-smoothstep(3.05,5.18,abs(dist)));
   keep*=smoothstep(.39,.74,min(hi.g,lo.g))*smoothstep(.18,.74,min(hi.a,lo.a));
   closed.rgb=mix(closed.rgb,tone,keep);
  }
 }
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
 if(iris_slot==180||iris_slot==181||iris_slot==182||iris_slot==209||iris_slot==211||iris_slot==613||iris_slot==627||iris_slot==676||iris_slot==1073) {
  float settle=smoothstep(.638,.848,t)*(1.-smoothstep(.852,.977,t));
  float span=smoothstep(.08,3.85,across);
  float clearance=.205+.68*span;
  if(iris_slot==613 && i==1) {clearance=.16+.36*span;}
  if(iris_slot==613 && i==0) {settle=0.;}
  lower=mix(lower,min(lower,upper+clearance*w),settle);
 }
 float tip=smoothstep(-.58,.22,across);
 float fit=smoothstep(-1.98,-1.36,across);
 float reach=mix(-1.48,-.08,smoothstep(0.,.76,t))*w;
 float side=smoothstep(reach-.32*w,reach+.20*w,curve.w);
 if(iris_slot==627) {
  float sideward=clamp(abs((x+1.51)/44.86),0.,1.);
  float round_edge=1.-sideward*sideward;
  float late=smoothstep(.522,.677,t);
  float shape=mix(round_edge,round_edge*round_edge*(.62+.38*round_edge),late);
  float width_cap=.186*w+shape*45.*(1.-smoothstep(.281,.927,t));
  float pinch=smoothstep(.378,.673,t)*(1.-smoothstep(.738,.91,t));
  lower=mix(lower,min(lower,upper+width_cap),pinch);
 }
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
 if(iris_slot==912 || iris_slot==914 || iris_slot==915) {
  // The donor has a dark bang in front of the outer lash. Never transport
  // that bang as an extra section of the moving lash.
  vec2 sample_at=px+normal*shift;
  float side=i==0?smoothstep(572.82,575.2,sample_at.x):1.-smoothstep(676.9,681.4,sample_at.x);
  if(i==0) {
   // Sample the lash just past the intersection with the fringe. Keep
   // the tip of the temple lock underneath it at its actual image UV.
   float crossfade=1.-smoothstep(.716,.887,t);
   float reach_tip=(1.-smoothstep(574.,580.7,sample_at.x))*crossfade;
   vec2 clean_at=vec2(max(577.6,sample_at.x),sample_at.y);
   vec4 clean_rim=from_patch(clean_at);
   swept=mix(swept,clean_rim,reach_tip);
   detail=max(detail,sweep_band*reach_tip*clean_rim.a*smoothstep(571.3,575.2,px.x));
  }
  detail*=mix(side,1.,smoothstep(.73,.89,t));
 }
 if(iris_slot==616 || iris_slot==769 || iris_slot==771 || iris_slot==772) {
  float leading_edge=(1.-smoothstep(-1.18,-.13,level));
  detail*=1.-.26*leading_edge*(1.-smoothstep(.71,.962,t));
 }
 // Eliminate the resting stroke, including both curled tips, before
 // inserting the moving one. No equality test against a dark iris.
 float stationary=1.-smoothstep(1.47,2.29,abs(y-curve.y)/w);
 vec4 occlusion=texelFetch(cg_lookup,ivec2(2*i,20),0);
 if(occlusion.w<0. && y>curve.y) {
  float corner=1.-smoothstep(occlusion.y,occlusion.y+3.,abs(x-occlusion.x));
  stationary=max(stationary,corner*(1.-smoothstep(occlusion.z,occlusion.z+3.,y-curve.y)));
 }
 float remove=fit*stationary*smoothstep(.01,.19*w,shift);
 if(iris_slot==912 || iris_slot==914 || iris_slot==915) {
  // Use the donor's dark temple pixels in place. The source's real fringe
  // emerges gradually, rather than against a straight eraser edge.
  float turn_side=i==0?1.-smoothstep(574.1,578.0,px.x):smoothstep(677.,681.8,px.x);
  float temple=i==0?1.-smoothstep(162.9,166.03,px.y):1.-smoothstep(189.4,194.3,px.y);
  remove*=1.-turn_side*temple;
 }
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
 if(iris_slot==627 && y>curve.y-.76*w) {
  // The same radial reference applies to both the old lower edge and the
  // illuminated skin. An RGB threshold here would trace every lash fibre.
  vec4 below=from_patch(px+normal*(curve.y+1.56*w-y));
  vec3 cheek=clamp(below.rgb,adjacent-vec3(.032,.094,.094),adjacent+vec3(.028,.088,.076));
  float depth=smoothstep(-.76,.84,(y-curve.y)/w);
  float span=1.-smoothstep(34.4,49.3,abs(x+1.4));
  strip=mix(strip,cheek,.84*span*depth*smoothstep(.4,.88,below.a));
 }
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
 if((iris_slot==912 || iris_slot==914 || iris_slot==915) && i==0) {
  // Continue the native wing to a rounded, moving point at the temple.
  float near_side=1.-smoothstep(575.2,581.7,px.x);
  float phase=smoothstep(.025,.21,t)*(1.-smoothstep(.74,.932,t));
  float at=px.x-(570.66-.68*t);
  float curl_at=clamp(at/7.75,0.,1.);
  float pressure_at=.473*sqrt(curl_at);
  float wing_y=.347*(1.-curl_at)*(1.23-curl_at);
  float tip_ink=1.-smoothstep(pressure_at-.127,pressure_at+.16,abs(level-wing_y));
  tip_ink*=smoothstep(-.04,1.73,at)*closed.a;
  float slope=1.-smoothstep(.18,.94,curl_at);
  vec3 brown=mix(vec3(.247,.099,.079),vec3(.487,.244,.183),slope);
  float strength=near_side*phase;
  detail=mix(detail,tip_ink,strength);
  lash=mix(lash,brown,strength);
 }
 // KOB27 foreground is anchored in artwork coordinates.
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
 float native_exposure=smoothstep(0.,.116,t);
 if(lf_valid && t<.116) {
  // Take the resting stroke out with the same timing as the new stroke
  // entering. Outside the registered narrow stroke retain the donor's
  // normal transition rate, including its original eyelash and highlights.
  float g=64.*clamp((x-bounds.x)/max(.001,bounds.y-bounds.x),0.,1.);
  int idx=min(63,int(g));
  vec4 arc=paired_row(idx,i*4,g-float(idx));
  float off=abs(curve.x-y-arc.x);
  float ramp=1.-smoothstep(2.71*arc.z,4.37*arc.z,off);
  float marked=smoothstep(.08,.65,arc.a)*ramp*smoothstep(.14*w,.49*w,curve.x-y);
  native_exposure=mix(native_exposure,smoothstep(0.,.057,t),marked);
 }
 vec3 now=mix(base,value,native_exposure*closed.a*(1.-edge));
 vec3 rest=clamp(closed.rgb+ink*stationary*fit*(1.-smoothstep(.3,.86,max(closed.r,max(closed.g,closed.b)))),0.,1.);
 vec3 result=mix(now,mix(base,rest,closed.a),smoothstep(.942,1.,t));
 if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
  float chin=smoothstep(-56.,-46.,x)*(1.-smoothstep(-26.,-18.,x));
  chin*=smoothstep(.64,1.11,(y-curve.y)/w)*smoothstep(.48,.92,(y-curve.z)/w);
  chin*=smoothstep(.858,.951,base.g)*smoothstep(.744,.855,closed.g);
  result=mix(result,base,chin*(1.-smoothstep(.74,.97,t)));
 }
 if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
  float under=smoothstep(-48.,-42.,x)*(1.-smoothstep(-29.,-23.,x));
  under*=smoothstep(.76,1.18,(y-curve.y)/w)*smoothstep(.21,.66,(y-curve.z)/w);
  under*=smoothstep(.88,.955,base.g)*smoothstep(.48,.69,closed.g);
  result=mix(result,base,.87*under*(1.-smoothstep(.678,.96,t)));
 }
 if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
  float d_crest=px.y-341.03+.231*(px.x-251.);
  float cone=smoothstep(241.,248.,px.x)*(1.-smoothstep(260.,270.,px.x));
  cone*=smoothstep(-6.6,-2.3,d_crest)*(1.-smoothstep(2.69,5.03,d_crest));
  float rose=smoothstep(.015,.076,base.g-base.b)*smoothstep(.814,.933,base.g);
  float common=(1.-smoothstep(.012,.044,distance(base,closed.rgb)));
  common*=smoothstep(.81,.956,base.r)*smoothstep(.72,.79,base.g);
  float clear_skin=smoothstep(.859,1.163,level)*smoothstep(.732,.847,result.g);
  float passing=smoothstep(.179,.478,t)*(1.-smoothstep(.688,.92,t));
  result=mix(result,base,.946*cone*max(rose,common)*clear_skin*passing);
 }
 if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
  float wing_window=smoothstep(314.5,321.1,px.x)*(1.-smoothstep(331.,334.8,px.x));
  wing_window*=smoothstep(270.1,275.8,px.y)*(1.-smoothstep(298.2,303.45,px.y));
  float warm=smoothstep(.034,.083,base.g-base.b)*smoothstep(.883,.962,base.g);
  float beyond=smoothstep(.87,1.17,abs(level))*smoothstep(.79,.895,result.g);
  float pause=smoothstep(.179,.472,t)*(1.-smoothstep(.688,.92,t));
  result=mix(result,base,.89*wing_window*warm*beyond*pause);
 }
 // A translucent foreground lock occupies the right edge of this pose.
 // It must stay in front of the moving lid at every intermediate phase.
 if(occlusion.w>0.) {
  float x0=occlusion.x+occlusion.y*(px.y-occlusion.z);
  float guard=smoothstep(x0-1.60,x0+.40,px.x);
  float veil=t;
  if(iris_slot==1073 && i==1) {
   // The white under this translucent fringe should follow the narrowing
   // opening. The dense outer half stays on the same strands throughout.
   float hidden=max(smoothstep(-.42*w,.19*w,upper-y),smoothstep(-.33*w,.26*w,y-lower));
   veil=max(veil,smoothstep(.053,.361,t)*hidden);
  }
  result=mix(result,mix(base,closed.rgb,closed.a*veil),guard);
 }
 // KOB27 foreground is anchored in artwork coordinates.
 if(iris_slot==613 && i==0) {
  float fall=smoothstep(.15,.45,t)*(1.-smoothstep(.86,.985,t));
  float outside=1.-smoothstep(266.+23.*t,272.+25.*t,px.x);
  // Keep the stationary ear and its warm reflected band untouched.
  outside*=smoothstep(260.2,268.8,px.x-.18*(px.y-313.));
  outside*=smoothstep(298.,315.,px.y)*(1.-smoothstep(323.,336.,px.y));
  float intact=1.-smoothstep(.58,.85,closed.r);
  vec3 fair=from_patch(vec2(275.5,304.5)).rgb;
  vec3 clear_cheek=mix(closed.rgb,fair,max(intact,1.-smoothstep(274.,283.,px.x)));
  // A translated lid should not import the stationary crease.
  float lifted=smoothstep(.5,.74,t);
  clear_cheek=mix(clear_cheek,fair,smoothstep(.31,.73,t));
  float side_clear=1.-smoothstep(276.,286.,px.x);
  result=mix(result,clear_cheek,outside*fall*mix(1.,side_clear,lifted));
 }
 if(iris_slot==1073 && i==1) {
  float bare=smoothstep(.85,.98,base.r)*smoothstep(.84,.98,closed.r);
  result=mix(result,base,bare*smoothstep(.27,1.10,(y-curve.z)/w));
  // Continue the original warm cheek light outside the lower lash.
  float depth=smoothstep(287.,297.,px.y)*(1.-smoothstep(309.,317.,px.y));
  float span=smoothstep(520.,531.,px.x)*(1.-smoothstep(581.,588.,px.x));
  float warm=smoothstep(.86,.979,result.r)*smoothstep(.804,.871,result.g);
  vec3 cheek=textureLod(art,vec2(clamp(px.x,526.,583.),315.74)/cg_raster,0.).rgb;
  vec3 high=mix(vec3(1.,.943,.857),vec3(1.,.934,.842),smoothstep(530.,579.,px.x));
  float clear=smoothstep(.81,.932,cheek.g);
  vec3 bed=mix(high,cheek,smoothstep(291.,315.74,px.y));
  result=mix(result,bed,span*warm*clear*depth*smoothstep(.084,.302,t));

 }

 if(iris_slot==616 || iris_slot==769 || iris_slot==771 || iris_slot==772 || iris_slot==912 || iris_slot==914 || iris_slot==915) {
  // Return from the eyelid paint to the original rosy cheek. Outside the
  // near-black stroke, the donor's glint and blush are not part of the blink.
  float inside=1.;
  float edge_y=1000.;
  if(iris_slot==616) {
   // The diagonal lower lash in the base must vanish completely.
   vec2 tail=vec2(141.1,195.1);
   float ridge=(px.x-tail.x)+.91*(px.y-tail.y);
   float cover=smoothstep(-1.,1.3,ridge)*(1.-smoothstep(1.31,4.8,ridge));
   cover*=smoothstep(132.,138.,px.x)*(1.-smoothstep(149.,155.,px.x));
   result=mix(result,closed.rgb,cover*closed.a*smoothstep(.18,.64,t));
  }
  if(iris_slot==769 || iris_slot==771 || iris_slot==772) {
   if(i==0) {
    edge_y=(iris_slot==772?162.6:165.5)+.127*(px.x-519.);
    float glint=1.-smoothstep(1.16,2.84,length(px-vec2(502.,161.9)));
    vec3 tone=from_patch(vec2(505.6,161.6)).rgb;
    result=mix(result,tone,glint*smoothstep(.268,.6,t));
   } else {
    edge_y=182.6+.238*(px.x-589.);
    float glint=1.-smoothstep(1.69,2.84,length(px-vec2(592.94,181.46)));
    glint*=smoothstep(.713,.858,result.r)*smoothstep(1.32,4.42,y-lower);
    vec3 tone=from_patch(vec2(590.26,182.5)).rgb;
    result=mix(result,tone,glint*smoothstep(.287,.61,t));
   }
  }
  if(iris_slot==912 || iris_slot==914 || iris_slot==915) {
   if(i==0) {
    // Keep the temple strand contiguous all the way to its actual point.
    float tip_x=574.93-.044*(px.y-154.);
    float side=1.-smoothstep(tip_x-.84,tip_x+1.48,px.x);
    float cap=1.-smoothstep(163.76,165.45,px.y);
    float strand=smoothstep(.039,.385,t)*side*cap;
    float shape=1.-smoothstep(.06,.57,abs(level-.12));
    strand*=1.-shape*.49*(1.-smoothstep(.735,.922,t));
    result=mix(result,mix(base,closed.rgb,closed.a),strand);
    edge_y=(iris_slot==912?176.9:(iris_slot==914?180.9:184.1))+.26*(px.x-595.);
    edge_y=max(175.2,edge_y);
   } else {
    float hair_edge=687.92-.116*max(0.,px.y-180.)-.667*max(0.,px.y-196.);
    float stop=smoothstep(hair_edge-1.52,hair_edge+.31,px.x);
    float onhair=smoothstep(.017,.37,t)*stop;
    result=mix(result,mix(base,closed.rgb,closed.a),onhair);
    edge_y=(iris_slot==912?201.6:(iris_slot==914?205.9:209.8))+.386*(px.x-673.);
    edge_y=max(edge_y,190.7);
   }
  }
  float skin_pixel=smoothstep(.825,.958,base.r)*smoothstep(.015,.062,base.r-base.b);
  float retain=smoothstep(edge_y+1.68,edge_y+5.3,px.y);
  float tone_shift=smoothstep(.662,.806,result.r);
  float point_light=smoothstep(.906,.993,min(base.g,base.b))*smoothstep(edge_y+1.09,edge_y+1.9,px.y);
  inside=1.-max(point_light,skin_pixel*retain)*tone_shift;
  result=mix(base,result,inside);
 }
 if((iris_slot==769 || iris_slot==771 || iris_slot==772) && i==1 && px.x>601. && px.y>161.) {
  // Continue the actual blue lock where the original eye is longer
  // than the final eyelash. Avoid taking the nearby cheek highlight.
  float border=603.56-.17*(px.y-173.);
  float hair=smoothstep(border-1.06,border+1.13,px.x);
  float sweep=smoothstep(.04,.53,t);
  hair*=smoothstep(161.3,166.2,px.y)*(1.-smoothstep(178.53,181.74,px.y));
  result=mix(result,closed.rgb,hair*closed.a*sweep);
 }
 if(iris_slot==676 && i==0 && px.x>460. && px.x<478. && px.y>249. && px.y<274.) {
  float d=px.y-260.;
  float strand=470.46-.567*d-.0103*d*d;
  float span=2.07-.083*d;
  float protect=1.-smoothstep(span-.45,span+.58,abs(px.x-strand));
  protect*=smoothstep(249.,254.,px.y)*(1.-smoothstep(269.5,273.9,px.y));
  result=mix(result,base,protect*smoothstep(.02,.33,t));
 }
 if(iris_slot==616 && i==0 && px.x>135. && px.x<159. && px.y>175. && px.y<204.) {
  float d=px.y-190.;
  float seam=146.05-.866*d-.0019*d*d;
  float narrow=1.-smoothstep(.94,3.37,abs(px.x-seam));
  narrow*=smoothstep(175.9,180.39,px.y)*(1.-smoothstep(197.4,201.19,px.y));
  float behind=smoothstep(.32,.861,t)*smoothstep(.66,.87,result.r);
  vec4 next=from_patch(vec2(seam-3.45,px.y));
  float match_plate=smoothstep(.65,.91,next.g)*smoothstep(.43,.96,next.a);
  result=mix(result,next.rgb,narrow*behind*match_plate);
 }
 if((iris_slot==912 || iris_slot==914 || iris_slot==915) && i==0) {
  // Protect the fine red contour from the lower edge of the outer
  // corner downwards. Its registration is shared by all three poses.
  if(px.x>562. && px.x<573. && px.y>154. && px.y<189.) {
   float d=px.y-165.;
   float rim=568.43-.0718*d+.00115*d*d;
   float width=1.-smoothstep(1.35,2.35,abs(px.x-rim));
   float hold=smoothstep(156.4,162.2,px.y)*(1.-smoothstep(183.6,188.8,px.y));
   result=mix(result,base,width*hold);
  }
  if(iris_slot==912 && px.x>568. && px.x<578. && px.y>154. && px.y<168.) {
   float d=px.y-157.;
   float left=569.47+.57*d;
   float right=574.56-.029*d;
   float shaft=smoothstep(left-.52,left+.64,px.x)*(1.-smoothstep(right-.35,right+.74,px.x));
   shaft*=1.-smoothstep(163.33,165.36,px.y);
   float under=smoothstep(155.8,159.3,px.y)*(1.-smoothstep(165.4,167.9,px.y));
   under*=smoothstep(569.2,570.95,px.x)*(1.-smoothstep(575.04,577.57,px.x));
   under*=smoothstep(.61,.89,base.g)*smoothstep(.081,.35,t)*(1.-smoothstep(.68,.87,t));
   result=mix(result,base,under*(1.-shaft));
  }
 }
 if(iris_slot==676 && i==0 && px.x>361. && px.x<382. && px.y>216. && px.y<267.) {
  // The open lash is drawn on top of the left lock. After the sweep
  // the true lock is visible on the registered plate down to its tip.
  // Keep the left edge of the exposed wisp, including its AA.
  float d=px.y-239.;
  float left=367.62+.233*d+.0057*d*d;
  float right=377.68-.102*d+.00429*d*d;
  float hair=smoothstep(left-1.32,left+.74,px.x)*(1.-smoothstep(right-.42,right+.97,px.x));
  float top=smoothstep(219.68,227.36,px.y);
  float tip=1.-smoothstep(255.87,262.07,px.y);
  float reveal=smoothstep(.018,.234,t);
  vec3 transferred=closed.rgb;
  float on_dark=1.-smoothstep(.409,.687,closed.r);
  result=mix(result,transferred,hair*top*tip*reveal*on_dark*closed.a);
 }
 return carry_pair_crease(result,base,px,normal,x,y,curve,bounds,i,t,closed,upper);
}
void fragment() {
 vec4 texel=textureLod(TEXTURE,UV,0.);
 vec2 px=UV*cg_raster;
 if(px.x>=cg_crop.x && px.y>=cg_crop.y && px.x<cg_crop.x+cg_crop.z && px.y<cg_crop.y+cg_crop.w) {
  vec2 p=cg_sheet.xy+UV*cg_sheet.zw;
  for(int i=0;i<cg_eye_count;i++) {
   float shut=cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
   if(shut>.0001) {texel.rgb=paired_eye(TEXTURE, texel.rgb,p,px,i,shut);}
  }
 }
 if(iris_slot==613) {texel.rgb=tuck_side(TEXTURE,texel.rgb,UV*vec2(800.,600.));}
 COLOR=texel;
}
