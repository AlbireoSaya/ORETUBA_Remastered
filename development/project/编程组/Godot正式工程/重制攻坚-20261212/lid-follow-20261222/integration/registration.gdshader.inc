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

