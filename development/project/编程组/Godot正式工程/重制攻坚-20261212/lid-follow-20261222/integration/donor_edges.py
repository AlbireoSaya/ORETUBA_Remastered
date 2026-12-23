"""Paired blinking. Reconcile expression differences in the two source
paintings, always on the animated plane. The source pictures remain intact."""
def edits(data,item):
 def prepend(slots,anchor,code):
  data.append(item('paired',set(slots),anchor,code+'\n'+anchor))

 brow=' if(iris_slot==967 && i==1) {'
 end=' return carry_pair_crease(result,base,px,normal,x,y,curve,bounds,i,t,closed,upper);'
 group=(769,771,772)
 anchor=' bool right_wing=(iris_slot==912 || iris_slot==914 || iris_slot==915) && i==1 && px.x>681.;'
 data.append(item('paired',set(group),anchor,anchor+"""
 right_wing=right_wing || ((iris_slot==769 || iris_slot==771 || iris_slot==772) && i==1 && px.x>603.);"""))
 prepend(group,end,""" if((iris_slot==769 || iris_slot==771 || iris_slot==772) && i==1 && px.x>601. && px.y>161.) {
  // Continue the actual blue lock where the original eye is longer
  // than the final eyelash. Avoid taking the nearby cheek highlight.
  float border=603.56-.17*(px.y-173.);
  float hair=smoothstep(border-1.06,border+1.13,px.x);
  float sweep=smoothstep(.04,.53,t);
  hair*=smoothstep(161.3,166.2,px.y)*(1.-smoothstep(178.53,181.74,px.y));
  result=mix(result,closed.rgb,hair*closed.a*sweep);
 }""")
 prepend((180,181,182),brow,""" if(iris_slot>=180 && iris_slot<=182 && i==0 && px.x>235. && px.x<256.) {
  // The lowered native brow grazes the matte even though the
  // original expression has a clear stretch of skin here.
  float band=px.y-266.97+.65*(px.x-245.36);
  float clean=1.-smoothstep(1.57,2.91,abs(band));
  clean*=smoothstep(235.71,241.25,px.x)*(1.-smoothstep(251.86,255.72,px.x));
  closed.rgb=mix(closed.rgb,base,clean*smoothstep(.86,.941,base.g));
 }""")
 prepend((209,210,211),brow,""" if(iris_slot>=209 && iris_slot<=211) {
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
 }""")

 prepend((613,),brow,""" if(iris_slot==613 && i==1 && px.x>457. && px.x<517. && px.y<259.6) {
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
 }""")
 prepend((676,),end,""" if(iris_slot==676 && i==0 && px.x>460. && px.x<478. && px.y>249. && px.y<274.) {
  float d=px.y-260.;
  float strand=470.46-.567*d-.0103*d*d;
  float span=2.07-.083*d;
  float protect=1.-smoothstep(span-.45,span+.58,abs(px.x-strand));
  protect*=smoothstep(249.,254.,px.y)*(1.-smoothstep(269.5,273.9,px.y));
  result=mix(result,base,protect*smoothstep(.02,.33,t));
 }""")
 prepend((616,),end,""" if(iris_slot==616 && i==0 && px.x>135. && px.x<159. && px.y>175. && px.y<204.) {
  float d=px.y-190.;
  float seam=146.05-.866*d-.0019*d*d;
  float narrow=1.-smoothstep(.94,3.37,abs(px.x-seam));
  narrow*=smoothstep(175.9,180.39,px.y)*(1.-smoothstep(197.4,201.19,px.y));
  float behind=smoothstep(.32,.861,t)*smoothstep(.66,.87,result.r);
  vec4 next=from_patch(vec2(seam-3.45,px.y));
  float match_plate=smoothstep(.65,.91,next.g)*smoothstep(.43,.96,next.a);
  result=mix(result,next.rgb,narrow*behind*match_plate);
 }""")
 prepend((912,914,915),end,""" if((iris_slot==912 || iris_slot==914 || iris_slot==915) && i==0) {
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
 }""")

 prepend((676,),end,""" if(iris_slot==676 && i==0 && px.x>361. && px.x<382. && px.y>216. && px.y<267.) {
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
 }""")

