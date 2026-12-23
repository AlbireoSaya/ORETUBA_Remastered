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
 if(abs(distance_to_fold)>3.21*sigma) {return result;}
 float depth=exp(-.50*distance_to_fold*distance_to_fold/(sigma*sigma));
 vec3 contrast=mix(ink_a.rgb,ink_b.rgb,t);
 float on_skin=smoothstep(.53,.79,result.r)*smoothstep(.36,.62,result.g);
 float not_hair=smoothstep(.32,.68,plate.r)*smoothstep(.26,.57,plate.g);
 // Beginning the blink exposes skin under the original painted fringe.
 // Give the plate priority over the stationary iris colour in this interval.
 float onset=smoothstep(.026,.14,t);
 float visibility=min(on_skin,mix(1.,not_hair,onset));
 return clamp(result-contrast*(depth*coverage*visibility),0.,1.);
}

