shader_type canvas_item;
render_mode unshaded, blend_disabled;
// Approximate sampling only. Full source pages are composed once. R8 mask is
// exact original index texture, sampled nearest at unscaled source coordinate.
uniform sampler2D old_page : filter_linear, repeat_disable;
uniform sampler2D new_page : filter_linear, repeat_disable;
uniform sampler2D index_mask : filter_nearest, repeat_disable;
uniform bool preserve_detail = false;
uniform int recipe_kind = 0; // cross=0, rule=1, strips86=2, scroll=3, filter=4
uniform float phase = 0.0;
uniform int extent = 32;
uniform int edge_rows = 0;
uniform int new_columns = 0;
uniform bool from_center = false;
uniform int scroll_direction = 2;
uniform int filter_type = 0;
uniform int filter_mode = 0;
uniform int filter_a = 0;
uniform int filter_b = 0;
const float PI2 = 6.28318530718;
bool outside(vec2 uv) {
 return any(lessThan(uv,vec2(0.0))) || any(greaterThan(uv,vec2(1.0)));
}
vec4 old_at(vec2 uv) { return outside(uv)?vec4(0.0,0.0,0.0,1.0):texture(old_page,uv); }
vec4 new_at(vec2 uv) { return outside(uv)?vec4(0.0,0.0,0.0,1.0):texture(new_page,uv); }
vec4 scroll_at(sampler2D page,ivec2 cell,vec2 offset_uv) {
 return preserve_detail ? texture(page,offset_uv) : texelFetch(page,cell,0);
}
vec4 filtered(vec2 uv,float t,vec4 a,vec4 b) {
 // Source helper family and mode retained; exact leaf pixel kernels are
 // not claimed. Fixed sample counts bound GPU work regardless of radius.
 float tri = 1.0-abs(1.0-2.0*t);
 float eps=0.000001;
 if(filter_type==0) {
  // Horizontal split/zoomflip; opposite source unfold directions.
  if(filter_mode==2) {
   if(uv.x<1.0-t)return old_at(vec2(uv.x/max(1.0-t,eps),uv.y));
   return new_at(vec2((uv.x-(1.0-t))/max(t,eps),uv.y));
  }
  if(uv.x<t)return new_at(vec2(uv.x/max(t,eps),uv.y));
  return old_at(vec2((uv.x-t)/max(1.0-t,eps),uv.y));
 } else if(filter_type==1) {
  float frequency=max(1.0,float(filter_a)/256.0);
  float amplitude=float(filter_b)/800.0*tri;
  float dx=sin(PI2*(uv.y*frequency+t))*amplitude;
  if(filter_mode==1)return mix(a,new_at(uv+vec2(dx,0.0)),t);
  if(filter_mode==3)return mix(old_at(uv+vec2(dx,0.0)),new_at(uv+vec2(-dx,0.0)),t);
  return mix(old_at(uv+vec2(dx,0.0)),new_at(uv+vec2(dx,0.0)),t);
 } else if(filter_type==2) {
  float block=max(1.0,floor(max(1.0,float(filter_b))*tri));
  vec2 pix=uv*vec2(800.0,600.0);
  vec2 pos=(floor(pix/block)*block+vec2(block*0.5))/vec2(800.0,600.0);
  return t<0.5?old_at(pos):new_at(pos);
 } else if(filter_type==3) {
  // Exact midpoint black; old/new source page selected around midpoint.
  float width=abs(1.0-2.0*t);
  if(width<eps)return vec4(0.0,0.0,0.0,1.0);
  vec2 pos=uv;
  if(filter_mode==0)pos.x=(uv.x-(1.0-width))/width;
  else if(filter_mode==1)pos.x=uv.x/width;
  else if(filter_mode==2)pos.y=(uv.y-(1.0-width))/width;
  else pos.y=uv.y/width;
  return t<0.5?old_at(pos):new_at(pos);
 } else if(filter_type==4) {
  // Center rotation scale variants; source recurrence mode2 is deliberately
  // deterministic rather than dependent on previous-frame sample density.
  if(filter_mode==2)return mix(a,b,t*t*(3.0-2.0*t));
  float scale=filter_mode==0?t:1.0-t;
  float angle=PI2*(filter_mode==0?1.0-t:t);
  float c=cos(angle);float sn=sin(angle);
  vec2 q=(uv-vec2(0.5))/max(scale,eps);
  vec2 pos=vec2(c*q.x-sn*q.y,sn*q.x+c*q.y)+vec2(0.5);
  if(filter_mode==0)return outside(pos)?a:new_at(pos);
  return outside(pos)?b:old_at(pos);
 } else if(filter_type==5) {
  if(filter_mode==1)return vec4(min(b.rgb+vec3(1.0-t),vec3(1.0)),1.0);
  return vec4(min(a.rgb+vec3(t),vec3(1.0)),1.0);
 } else {
  float radius=float(clamp(filter_b & 255,1,127));
  float amount=filter_mode==1?(1.0-t):tri;
  vec4 sum=vec4(0.0);
  for(int tap=-4;tap<=4;tap++){
   float offset=float(tap)*radius*amount/(4.0*800.0);
   vec2 q=uv+vec2(offset,0.0);
   q=clamp(q,vec2(0.0),vec2(1.0));
   sum+=filter_mode==1 || t>=0.5?texture(new_page,q):texture(old_page,q);
  }
  sum/=9.0;
  return filter_mode==1?mix(a,sum,t):sum;
 }
}
void fragment() {
 ivec2 sz=ivec2(800,600);
 ivec2 q=clamp(ivec2(floor(UV*vec2(sz))),ivec2(0),sz-ivec2(1));
 vec2 uv=preserve_detail?UV:(vec2(q)+vec2(0.5))/vec2(sz);
 vec4 a=texture(old_page,uv);
 vec4 b=texture(new_page,uv);
 vec4 out_color=b;
 if (phase<=0.0) {out_color=a;}
 else if (phase>=1.0) {out_color=b;}
 else if(recipe_kind==0) {out_color=mix(a,b,phase);}
 else if(recipe_kind==1) {
  float mask=float(int(floor(texelFetch(index_mask,q,0).r*255.0+0.5)));
  float threshold=(256.0+float(extent))*phase;
  float weight=clamp((threshold-mask)/max(1.0,float(extent)),0.0,1.0);
  out_color=mix(a,b,weight);
 } else if(recipe_kind==2) {
  int half_h=sz.y/2;
  bool upper=q.y<edge_rows;
  bool lower=q.y>=sz.y-edge_rows;
  if(upper || lower) {
   int sy=upper?half_h-edge_rows:edge_rows-half_h;
   vec2 src=uv+vec2(0.0,float(sy)/float(sz.y));
   out_color=from_center?texture(old_page,src):texture(new_page,src);
  } else {out_color=from_center?b:a;}
 } else if(recipe_kind==3) {
  int old_columns=sz.x-new_columns;
  if(scroll_direction==2) {
   if(q.x<old_columns){out_color=scroll_at(old_page,ivec2(q.x+new_columns,q.y),uv+vec2(float(new_columns)/float(sz.x),0.0));}
   else {out_color=scroll_at(new_page,ivec2(q.x-old_columns,q.y),uv-vec2(float(old_columns)/float(sz.x),0.0));}
  } else {
   if(q.x<new_columns){out_color=scroll_at(new_page,ivec2(q.x+old_columns,q.y),uv+vec2(float(old_columns)/float(sz.x),0.0));}
   else {out_color=scroll_at(old_page,ivec2(q.x-new_columns,q.y),uv-vec2(float(new_columns)/float(sz.x),0.0));}
  }
 } else {out_color=filtered(uv,phase,a,b);}
 COLOR=vec4(out_color.rgb,1.0);
}
