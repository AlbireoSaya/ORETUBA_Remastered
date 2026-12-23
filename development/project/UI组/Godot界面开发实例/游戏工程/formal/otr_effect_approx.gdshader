shader_type canvas_item;
render_mode unshaded;
// OTR original family and raw operands retained. Numerical GPU sampling and
// raster projection approximate; old/new complete pages at exactly 0/1.
uniform sampler2D old_page : filter_linear, repeat_disable;
uniform sampler2D new_page : filter_linear, repeat_disable;
uniform sampler2D rule_mask : filter_nearest, repeat_disable;
uniform float source_edge_word = 500.0;
uniform bool mix_86_reverse = false;
uniform int effect_type = 0;
uniform int effect_subtype = 0;
uniform float source_a = 0.0;
uniform float source_b = 0.0;
uniform float phase = 0.0;
const float PI2=6.28318530718;
bool outside(vec2 q){return any(lessThan(q,vec2(0.0)))||any(greaterThan(q,vec2(1.0)));}
vec4 pa(vec2 q){return outside(q)?vec4(0.0,0.0,0.0,1.0):texture(old_page,q);}
vec4 pb(vec2 q){return outside(q)?vec4(0.0,0.0,0.0,1.0):texture(new_page,q);}
void fragment(){
 vec2 uv=UV;float t=clamp(phase,0.0,1.0);float tri=1.0-abs(2.0*t-1.0);float eps=0.0001;
 vec4 a=pa(uv);vec4 b=pb(uv);vec4 c=b;
 if(t<=0.0)c=a;
 else if(t>=1.0)c=b;
 else if(effect_type==-1){c=mix(a,b,t);}
 else if(effect_type==-2){float v=texture(rule_mask,uv).r;float edge=clamp(source_edge_word/1000.0,0.001,1.0);float weight=clamp(((1.0+edge)*t-v)/edge,0.0,1.0);c=mix(a,b,weight);}
 else if(effect_type==-3){float y=abs(uv.y-.5)*2.0;float weight=mix_86_reverse?step(1.0-t,y):step(y,t);c=mix(a,b,weight);}
 else if(effect_type==0){
  if(effect_subtype==5){vec2 q=(uv-vec2(.5))/max(abs(1.0-2.0*t),eps)+vec2(.5);c=t<.5?pa(q):pb(q);}
  else if(effect_subtype==2){c=uv.x<1.0-t?pa(vec2(uv.x/max(1.0-t,eps),uv.y)):pb(vec2((uv.x-(1.0-t))/max(t,eps),uv.y));}
  else{c=uv.x<t?pb(vec2(uv.x/max(t,eps),uv.y)):pa(vec2((uv.x-t)/max(1.0-t,eps),uv.y));}
 }else if(effect_type==1){
  // Wave phase-step and amplitude source words, bounded realtime sampling.
  float freq=max(1.0,abs(source_b)/256.0);float amplitude=clamp(abs(source_a)/1600.0,0.0,.35)*tri;
  float dx=sin(PI2*(uv.y*freq+t))*amplitude;
  vec2 d=vec2(dx,0.0);
  if(effect_subtype==3)c=mix(pa(uv+d),pb(uv-d),t);
  else if(effect_subtype==1)c=mix(a,pb(uv+d),t);
  else c=mix(pa(uv+d),pb(uv+d),t);
 }else if(effect_type==2){
  float block=max(1.0,floor(max(1.0,abs(source_a))*tri));
  vec2 native=uv*vec2(800.0,600.0);vec2 pos=(floor(native/block)*block+vec2(block*.5))/vec2(800.0,600.0);
  c=t<.5?pa(pos):pb(pos);
 }else if(effect_type==3){
  float extent=abs(1.0-2.0*t);vec2 pos=uv;
  if(extent<eps)c=vec4(0.0,0.0,0.0,1.0);
  else{
   if(effect_subtype==0)pos.x=(uv.x-(1.0-extent))/extent;
   else if(effect_subtype==1)pos.x=uv.x/extent;
   else if(effect_subtype==2)pos.y=(uv.y-(1.0-extent))/extent;
   else pos.y=uv.y/extent;
   c=t<.5?pa(pos):pb(pos);
  }
 }else if(effect_type==4){
  float scale=effect_subtype==0?t:1.0-t;float angle=PI2*(effect_subtype==0?1.0-t:t);
  if(effect_subtype==2){scale=abs(1.0-2.0*t);angle=PI2*t;}
  vec2 q=(uv-vec2(.5))/max(scale,eps);float co=cos(angle);float sn=sin(angle);vec2 p=vec2(co*q.x-sn*q.y,sn*q.x+co*q.y)+vec2(.5);
  if(effect_subtype==0)c=outside(p)?a:pb(p);else if(effect_subtype==1)c=outside(p)?b:pa(p);else c=t<.5?pa(p):pb(p);
 }else if(effect_type==5){
  c=effect_subtype==1?vec4(min(b.rgb+vec3(1.0-t),vec3(1.0)),1.0):vec4(min(a.rgb+vec3(t),vec3(1.0)),1.0);
 }else if(effect_type==6){
  float radius=clamp(abs(source_a),1.0,127.0);float amount=effect_subtype==1?1.0-t:tri;vec4 sum=vec4(0.0);
  for(int i=-4;i<=4;i++){vec2 q=clamp(uv+vec2(float(i)*radius*amount/(4.0*800.0),0.0),vec2(0.0),vec2(1.0));sum+=effect_subtype==1||t>=.5?texture(new_page,q):texture(old_page,q);}
  sum/=9.0;c=effect_subtype==1?mix(a,sum,t):sum;
 }else if(effect_type==7){
  vec2 dir=effect_subtype==0?vec2(-1.0,0.0):(effect_subtype==2?vec2(1.0,0.0):vec2(0.0,1.0));
  vec2 incoming=uv-dir*(1.0-t);vec2 outgoing=uv+dir*t;
  c=outside(incoming)?pa(outgoing):pb(incoming);
 }
 COLOR=c;
}
