// Artist coordinates use the registered face crop before breathing, so this
// layer is shared by story and gallery even when their screen scales differ.
float fr_interval(float q,float a,float b,float e) {
 return smoothstep(a-e,a+e,q)*(1.-smoothstep(b-e,b+e,q));
}
vec3 fr_art(sampler2D art,vec4 transform,vec2 q) {
 return textureLod(art,(q+transform.zw)/transform.xy,0.).rgb;
}
vec3 fr_tip(sampler2D art,vec4 origin,vec2 p,vec3 shown,float shut,vec3 stem,vec4 end) {
 float dt=(p.y-stem.z)/(end.y-stem.z);
 if(dt<0. || dt>1.06) {return shown;}
 float turn=4.*dt*(1.-dt);
 float left=mix(stem.x,end.x,dt)+turn*(end.z-.024*(stem.y-stem.x));
 float right=mix(stem.y,end.x,dt)+turn*(end.z+.019*(stem.y-stem.x));
 float lock=fr_interval(p.x,left,right,1.09)*smoothstep(0.,.24,dt)*(1.-smoothstep(end.y-.58,end.y+.68,p.y));
 if(lock<.001) {return shown;}
 float along=clamp((p.x-left)/max(.17,right-left),0.,1.);
 float from=mix(stem.x+.51,stem.y-.56,along);
 vec3 native=fr_art(art,origin,vec2(from,stem.z));
 float line=1.-smoothstep(.11,1.83,min(p.x-left,right-p.x));
 native*=1.-.143*line*smoothstep(.03,.49,dt);
 float fr_gate=smoothstep(.011,.207,shut)*max(smoothstep(.142,.442,shut),smoothstep(.18,.48,shown.r));
 return mix(shown,native,lock*fr_gate*end.w);
}
vec3 fr_temple(sampler2D art,vec4 origin,vec2 p,vec3 shown,float shut,vec4 bounds,vec4 section) {
 float t=(p.y-bounds.y)/(bounds.w-bounds.y);
 if(t<0. || t>1.) {return shown;}
 float border=mix(bounds.x,bounds.z,t)+4.*t*(1.-t)*section.z;
 float d=p.x-border;
 float area=fr_interval(sign(section.w)*d,.0,abs(section.w),1.24);
 area*=smoothstep(.0,.184,t)*(1.-smoothstep(.81,1.,t));
 if(area<.001) {return shown;}
 vec3 pigment=fr_art(art,origin,vec2(section.x+d,section.y));
 float fr_gate=smoothstep(.037,.255,shut)*max(smoothstep(.179,.413,shut),smoothstep(.173,.39,shown.r));
 return mix(shown,pigment,area*fr_gate);
}
vec3 fr_clean(sampler2D art,vec4 origin,vec2 p,vec3 shown,float shut,vec4 win,vec4 bank) {
 vec2 d=p-win.xy;
 d.x-=d.y*bank.z;
 float r=length(d/win.zw);
 if(r>1.0) {return shown;}
 vec3 col=fr_art(art,origin,bank.xy+d*vec2(.24,.29));
 float power=smoothstep(.081,bank.w,shut)*(1.-smoothstep(.36,1.,r));
 return mix(shown,col,power);
}
