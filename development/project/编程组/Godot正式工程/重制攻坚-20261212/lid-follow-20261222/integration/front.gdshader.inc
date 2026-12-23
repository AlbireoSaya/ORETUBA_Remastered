// The original bangs and their cast shadows remain in picture space.
// Only extend those tips that the open lashes hid in the source drawing.
vec3 detail_plate(sampler2D art,vec2 q) {
 return textureLod(art,(q-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
}
float detail_span(float x,float a,float b,float margin) {
 return smoothstep(a-margin,a+margin,x)*(1.-smoothstep(b-margin,b+margin,x));
}
float detail_lock(vec2 p,float left,float right,float tip,float edge) {
 return detail_span(p.x,left,right,edge)*(1.-smoothstep(tip-.46,tip+.48,p.y));
}
vec3 warm_lock(sampler2D art,vec3 result,vec2 p,vec2 stem,float row,vec2 tip,float onset) {
 float t=clamp((p.y-row)/max(.001,tip.y-row),0.,1.);
 float left=mix(stem.x,tip.x,t)-.56*t*(1.-t);
 float right=mix(stem.y,tip.x,t)+.62*t*(1.-t);
 float u=clamp((p.x-left)/max(.1,right-left),.0,1.);
 float fade=smoothstep(row-.36,row+1.53,p.y)*detail_lock(p,left,right,tip.y,.63);
 vec3 lock=detail_plate(art,vec2(mix(stem.x+.38,stem.y-.47,u),row));
 return mix(result,lock,fade*onset);
}
// Coordinates are for the NAR16 chart, including the original 3/4 tilt.
// Axes of the upper and temporal strands have independent directions.
vec3 arc683(sampler2D art,vec3 result,vec2 spot,vec4 section,vec4 head,float clear) {
 float along=spot.y;
 float t=clamp((along-section.z)/(section.w-section.z),0.,1.);
 float inset=4.*t*(1.-t);
 float left=mix(section.x,head.x,t)+head.y*inset;
 float right=mix(section.y,head.x,t)+head.z*inset;
 if(spot.x>=left-head.w && spot.x<=right+head.w && along>=section.z-.65 && along<section.w+1.18) {
  float u=clamp((spot.x-left)/max(.19,right-left),0.,1.);
  float row=section.z-.58+.72*t;
  vec2 sample_at=vec2(mix(section.x+.63,section.y-.63,u),row);
  sample_at+=(sample_at.y-section.z)*vec2(.17,0.);
  if(section.z>400.) {
   sample_at=sample_at.yx;
  }
  vec2 q=(sample_at-vec2(239.218643,-.5))/vec2(1.80070343,1.8);
  vec3 tone=detail_plate(art,q);
  float tip_end=1.-smoothstep(section.w-.93,section.w+.34,along);
  float side=detail_span(spot.x,left,right,head.w);
  float softness=smoothstep(section.z-.58,section.z+2.23,along);
  float shadow=1.-.11*smoothstep(.38,1.,t)-.08*smoothstep(.6,.97,abs(u-.5)*2.);
  result=mix(result,tone*shadow,clear*tip_end*side*softness);
 }
 return result;
}
// Piecewise affine transfer between measured positions on two horizontal
// sections of the same strand. Skin gaps are sampled independently, so
// they cannot leave horizontal fragments of the resting crease in front.
float transverse683(float x,float a,float b,float u,float v) {
 return mix(u,v,clamp((x-a)/(b-a),0.,1.));
}
vec3 cap683(sampler2D art,vec2 pos) {
 float t=clamp((pos.y-267.8)/17.64,0.,1.);
 float a=mix(678.77,680.13,t);
 float b=mix(686.54,695.62,t*t*.67+t*.33);
 float c=mix(697.35,700.1,t);
 float d=mix(703.1,709.11,t*t*.3+t*.7);
 float e=mix(712.67,714.23,t);
 float f=mix(718.94,725.2,t*t*.63+t*.37);
 float g=mix(732.12,732.54,t);
 float x=pos.x;
 float source_x;
 if(x<a) {source_x=x-a+678.77;}
 else if(x<b) {source_x=transverse683(x,a,b,678.77,686.54);}
 else if(x<c) {source_x=transverse683(x,b,c,686.54,697.35);}
 else if(x<d) {source_x=transverse683(x,c,d,697.35,703.1);}
 else if(x<e) {source_x=transverse683(x,d,e,703.1,712.67);}
 else if(x<f) {source_x=transverse683(x,e,f,712.67,718.94);}
 else if(x<g) {source_x=transverse683(x,f,g,718.94,732.12);}
 else {source_x=x-g+732.12;}
 vec2 bank=vec2(source_x,267.65+.42*t);
 vec3 paint=detail_plate(art,(bank-vec2(239.218643,-.5))/vec2(1.80070343,1.8));
 float lamp=smoothstep(.517,.863,paint.r);
 paint=mix(paint,paint*vec3(.924,.91,.927),t*.86*(1.-lamp));
 paint+=vec3(.0,.034,.035)*lamp*t;
 return min(vec3(1.),paint);
}
vec3 restore_tips(sampler2D art,vec3 result,vec2 p,int i,float shut,float showable) {
 if(iris_slot==683 && i==0 && p.x>155.1 && p.x<201.7 && p.y>195.3 && p.y<221.4) {
  float touch=smoothstep(.086,.315,shut);
  if(p.x>158.1 && p.x<183.5 && p.y<215.6) {
   // The porcelain highlight above the lashes continues softly into the
   // warm lower surface. The edge of the old eraser is not a colour stop.
   vec2 local=(p-vec2(136.49,138.61))*vec2(1.8007,1.8);
   float dx=local.x-78.;
   float level=local.y-(108.27+.01672*dx*dx);
   float band=detail_span(level,-4.2,6.8,6.2);
   float span=detail_span(local.x,44.1,78.2,3.9);
   float skin=smoothstep(.762,.966,result.r);
   vec3 above=detail_plate(art,vec2(169.04,198.58));
   vec3 below=mix(vec3(.991,.864,.775),vec3(.993,.907,.822),smoothstep(46.,73.,local.x));
   vec3 ramp=mix(above,below,smoothstep(-7.4,13.91,level));
   result=mix(result,ramp,band*span*skin*smoothstep(.18,.427,shut));
   vec2 mark=local-vec2(74.31,108.31);
   mark.x-=.39*mark.y;
   float spot=1.-smoothstep(.43,1.04,length(mark/vec2(3.16,3.21)));
   result=mix(result,ramp,spot*smoothstep(.113,.317,shut));
  }
  if(p.x>175.7 && p.y<205.7) {
   float y=p.y-196.;
   float u=clamp((p.x-177.5-.94*y)/max(.5,6.44-.65*y),0.,1.);
   vec3 strand=detail_plate(art,vec2(178.13+3.67*u,194.48));
   vec3 peach=detail_plate(art,vec2(186.45,195.92));
   vec3 side=mix(detail_plate(art,vec2(169.6,198.11)),peach,smoothstep(178.,185.,p.x));
   // The root crosses under the eyebrow at y=191. Stop below it.
   float start=smoothstep(194.77,196.89,p.y);
   float cone=detail_lock(p,177.48+.98*y,183.92+.27*y,204.56,.72);
   float cover=detail_span(p.x,176.87+.39*y,187.76+.54*y,.64);
   float feather=smoothstep(196.31,198.73,p.y)*(1.-smoothstep(201.72,204.77,p.y));
   float clear=feather*smoothstep(.11,.31,shut)*cover;
   result=mix(result,side,clear);
   result=mix(result,strand,cone*start*touch);
   // The next tuft is separated by an illuminated channel and is
   // always above the lash. Its real source colour must be used here.
   vec3 flank=detail_plate(art,p);
   float cut=189.35+.63*y;
   float edge=detail_span(p.x,cut,cut+6.8,.63)*(1.-smoothstep(201.97,205.66,p.y));
   result=mix(result,flank,edge*smoothstep(.018,.119,shut));
  }
  if(p.x<172.4 && p.y>205.21) {
   vec2 pos=p*vec2(1.80070343,1.8)+vec2(239.218643,-.5);
   float a=pos.x;
   float b=pos.y;
   // Sample the longitudinal section before the two diagonal locks cross
   // the source lash. Keep their illumination and dark inner margins.
   float advance=mix(smoothstep(.013,.079,shut),smoothstep(.082,.263,shut)*showable,smoothstep(526.72,535.28,a));
   float rim=detail_span(b,376.1+.41*(a-528.),390.49+.38*(a-528.),2.37)*detail_span(a,527.21,545.,1.56);
   vec3 low=detail_plate(art,vec2(160.17,206.42));
   vec3 clear=mix(low,vec3(.995,.877,.778),smoothstep(527.26,541.92,a));
   float notch=1.-smoothstep(.64,1.41,length((pos-vec2(531.36,377.92))/vec2(2.8,2.05)));
   rim=max(rim,notch);
   result=mix(result,clear,rim*advance);
   result=arc683(art,result,pos.yx,vec4(373.33,387.68,522.93,544.67),vec4(396.62,.68,.84,1.2),advance);
   float arrival=mix(smoothstep(.024,.177,shut),smoothstep(.095,.347,shut)*showable,smoothstep(525.21,531.83,a));
   result=arc683(art,result,pos.yx,vec4(394.78,406.57,521.49,536.17),vec4(411.97,-.84,.8,1.19),arrival);
  }
 }
 if(iris_slot==683 && i==1 && p.x>222.4 && p.x<278.7 && p.y>147.8 && p.y<180.9) {
  vec2 loc=p*vec2(1.80070343,1.8)+vec2(239.218643,-.5);
  // Rows intersecting the lash contain a mixture of hair and ink. Carry
  // the colour profile just above that intersection down each lock along
  // its own axis. Hair gaps retain the lighting on the original plate.
  float reach=smoothstep(.037,.238,shut)*showable;
  float permanent=smoothstep(.0,.117,shut);
  float a=loc.x;
  float b=loc.y;
  if(a>641. && a<665. && b>289.) {
   // The long inner lock is a pair, with different ends and highlights.
   float y=b-298.;
   float boundary=656.09-.486*max(y,0.)+.0052*y*y;
   float stem=(1.-smoothstep(boundary-.6,boundary+.81,a))*(1.-smoothstep(322.3,324.27,b));
   vec3 ink=detail_plate(art,p);
   result=mix(result,ink,stem*permanent);
   float side=mix(permanent,reach,smoothstep(297.4,301.85,b));
   result=arc683(art,result,loc,vec4(648.28,656.47,298.31,316.39),vec4(658.79,-.92,.68,1.44),side);
  }
  if(a>654. && a<688. && b>271.) {
   float start=mix(permanent,reach,smoothstep(283.67,291.29,b));
   result=arc683(art,result,loc,vec4(658.63,665.96,277.63,298.84),vec4(665.34,-.27,.61,1.19),start);
   start=mix(permanent,reach,smoothstep(281.58,286.19,b));
   result=arc683(art,result,loc,vec4(666.21,680.18,276.51,308.05),vec4(675.81,-.63,1.02,1.46),start);
  }
  float touch=mix(permanent,reach,smoothstep(276.,281.,b));
  if(a>684.) {
   result=arc683(art,result,loc,vec4(687.6,698.84,271.32,293.91),vec4(700.44,-.96,.43,1.24),touch);
   result=arc683(art,result,loc,vec4(704.78,713.79,274.65,290.83),vec4(714.23,-.69,.7,1.1),touch);
   result=arc683(art,result,loc,vec4(720.08,732.74,274.31,297.71),vec4(732.59,-.91,.55,1.22),mix(permanent,reach,smoothstep(277.69,286.25,b)));
  }
  if(a>672. && a<737. && b>267. && b<290.) {
   float weave=smoothstep(268.03,273.14,b)*(1.-smoothstep(280.68,286.06,b));
   weave*=detail_span(a,675.36,732.43,3.17);
   vec3 at=cap683(art,loc);
   float skin=smoothstep(.52,.827,at.r);
   float phase=smoothstep(.017,.138,shut);
   float beyond=mix(phase,reach,smoothstep(278.11,282.76,b));
   float safe=mix(phase,beyond,skin);
   result=mix(result,at,weave*safe);
  }
 }
 if(iris_slot==1111 && i==0 && p.x>488.8 && p.x<562.7 && p.y>151.73 && p.y<185.2) {
  if(p.x>537.21 && p.y>159.55) {
   vec2 local=(p-vec2(463.59,86.39))*vec2(1.8007,1.8);
   float xx=local.x-149.;
   float ridge=145.39+.737*xx+.0122*xx*xx;
   float distance_y=local.y-ridge;
   float zone=detail_span(distance_y,-4.2,5.8,4.24);
   zone*=detail_span(local.x,143.29,167.16,4.83);
   float surface=smoothstep(.626,.83,result.r);
   vec3 above=detail_plate(art,vec2(551.15,163.66));
   vec3 below=vec3(.996,.894,.8);
   vec3 lamp=mix(above,below,smoothstep(-5.1,11.4,distance_y));
   result=mix(result,lamp,zone*surface*smoothstep(.208,.458,shut));
  }
  // The hair is visible from its true root through the crease. Repeat
  // neither the open eyelash contour nor the original thin crease.
  float before=smoothstep(.011,.116,shut);
  float after=smoothstep(.123,.41,shut);
  float exposed=smoothstep(.096,.301,result.r);
  float show=mix(before,after,smoothstep(158.56,167.21,p.y))*exposed;
  result=warm_lock(art,result,p,vec2(498.53,501.98),154.18,vec2(493.61,167.98),show);
  result=warm_lock(art,result,p,vec2(506.86,512.11),154.12,vec2(502.61,167.69),show);
  result=warm_lock(art,result,p,vec2(517.29,530.39),154.42,vec2(512.24,170.51),show);
  result=warm_lock(art,result,p,vec2(533.79,544.33),154.27,vec2(523.32,172.22),show);
 }
 if(iris_slot==1111 && i==1 && p.x>637.2 && p.x<661.4 && p.y>231.2 && p.y<296.7) {
  // Keep only warm-red strands actually present at this same point.
  // Original dark iris, eyelashes and specular highlights are excluded.
  vec3 original=detail_plate(art,p);
  float warm=smoothstep(.004,.019,original.b-original.g)*smoothstep(.174,.302,original.r);
  warm*=1.-smoothstep(.469,.674,original.r);
  float edge=645.75+.266*(p.y-239.);
  edge=min(edge,657.14-.327*(p.y-264.));
  float near_side=smoothstep(edge-5.87,edge-.28,p.x);
  float anchor=smoothstep(233.68,239.12,p.y)*(1.-smoothstep(287.26,294.72,p.y));
  result=mix(result,original,warm*near_side*anchor*smoothstep(.016,.183,shut));
  // Follow the two curving sides of the temple, then recover their
  // native lock colours. Only the actually revealed skin can be replaced.
  if(p.x>638.42 && p.x<659.85 && p.y>236.41 && p.y<279.15) {
   float touch=smoothstep(.176,.537,shut)*showable;
   float u=p.x-640.7;
   float top=258.21-1.34*u-.0104*u*u;
   float bottom=258.21-.016*u*u;
   float cap=detail_span(p.y,top,bottom,.73)*smoothstep(-.31,1.95,u)*(1.-smoothstep(14.26,18.54,u));
   float v=clamp((p.y-top)/max(.28,bottom-top),0.,1.);
   vec3 paint=detail_plate(art,vec2(655.68,237.21+18.04*v));
   result=mix(result,paint,touch*cap);
   u=p.x-647.68;
   top=277.4-1.044*u-.022*u*u;
   bottom=277.4-.153*u+.017*u*u;
   touch*=smoothstep(.531,.818,shut);
   cap=detail_span(p.y,top,bottom,.72)*smoothstep(-.36,1.95,u)*(1.-smoothstep(11.22,14.4,u));
   v=clamp((p.y-top)/max(.28,bottom-top),0.,1.);
   paint=detail_plate(art,vec2(657.46,266.14+11.01*v));
   result=mix(result,paint,touch*cap);
  }
 }
 return result;
}
