"""Corrections to the actual temporal side, in rev12 chart coordinates."""
from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
def item(shader,slots,before,after):
 return dict(slots=sorted(slots),files=[shader+'.gdshader'],before=before,after=after)
def branch(version,emit):
 # All paired registrations retain a single eye-coordinate frame.
 base=b.HERE/'paired/r02'
 root=b.HERE/'paired'/version
 data=b.load(base/'edits.json')
 target=' float gap=side*smoothstep(upper-.19*w-aa,upper-.015*w+aa,y);'
 data.append(item('paired',{627},target,""" if(iris_slot==627) {
  float sideward=clamp(abs((x+1.51)/44.86),0.,1.);
  float round_edge=1.-sideward*sideward;
  float late=smoothstep(.522,.677,t);
  float shape=mix(round_edge,round_edge*round_edge*(.62+.38*round_edge),late);
  float width_cap=.186*w+shape*45.*(1.-smoothstep(.281,.927,t));
  float pinch=smoothstep(.378,.673,t)*(1.-smoothstep(.738,.91,t));
  lower=mix(lower,min(lower,upper+width_cap),pinch);
 }
"""+target))
 # At this point the donor's original fold crosses the tip of a dark lock.
 target=' if(abs(distance_to_fold)>3.21*sigma) {return result;}'
 # This is an anchor in our own generated source. Fold it into the same edit.
 src=data[0]['after']
 assert src.count(target)==1
 add=""" if(iris_slot==627 && px.x>500.5 && px.x<513.8 && px.y>213.84 && px.y<223.4) {
  float ridge=216.82+.289*(px.x-504.68);
  float strip=1.-smoothstep(.92,2.73,abs(px.y-ridge));
  strip*=smoothstep(500.62,504.1,px.x)*(1.-smoothstep(510.06,513.58,px.x));
  strip*=smoothstep(214.11,216.25,px.y)*smoothstep(.17,.58,result.r);
  strip*=1.-smoothstep(-.94,-.50,(y-upper)/bounds.z);
  vec3 warm=from_patch(vec2(px.x,ridge+3.66)).rgb;
  result=mix(result,max(result,warm),coverage*strip);
 }
"""
 # Keep the shader body amendment isolated from the shared sample code.
 data[0]['after']=src.replace(target,add+target)
 soft=(b.HERE/'front.gdshader.inc').read_text(encoding='utf-8')
 anchor='void fragment() {'
 data.append(item('soft_lids',{683,1111},anchor,soft+'\n'+anchor))
 anchor='vec3 finish_eye(sampler2D plate, vec3 source, vec2 p, int i, float shut) {'
 data.append(item('soft_lids',{683,1111},anchor,anchor.replace('float shut) {','float shut, out float fr_readable) {')+'\n fr_readable=1.;'))
 anchor=' float dist=abs(y-center);'
 data.append(item('soft_lids',{658,683,1111},anchor,anchor+"""
 if(iris_slot==658 || iris_slot==683 || iris_slot==1111) {
  float crossed=smoothstep(radius+.03*w,radius+max(.46*w,1.85),center-y);
  float after=smoothstep(.18*w,.62*w,y-bottom)*smoothstep(.494,.891,t);
  fr_readable=max(crossed,after)*(1.-smoothstep(.002,.093,eye));
  fr_readable=max(fr_readable,smoothstep(.79,.957,t));
 }"""))
 anchor=' result=mix(result,fill.rgb,fringe);'
 data.append(item('soft_lids',{658},anchor,""" if(iris_slot==658) {fringe*=fr_readable;}
"""+anchor))
 anchor='            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);'
 data.append(item('soft_lids',{683,1111},anchor,"""            float fr_reveal=1.;
            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut,fr_reveal);
            texel.rgb = restore_tips(TEXTURE,texel.rgb,p,i,shut,fr_reveal);"""))
 anchor=' float bottom=max(center,mouth);'
 data.append(item('soft_lids',{1111},anchor,anchor+"""
 if(iris_slot==1111) {
  // The source lower rim reaches the nasal wing sharply. Contract its
  // visible area towards the current lash, so it cannot form an upright spur.
  float near_nose=(i==1?-s:s);
  float gate=smoothstep(.53,.83,near_nose)*smoothstep(.037,.265,t);
  float limit=center+min(height,midspan)*max(.0,1.-near_nose*near_nose)*remaining;
  bottom=mix(bottom,min(bottom,limit),gate);
 }"""))
 anchor=' float eye=max(reveal,lower_keep);'
 data.append(item('soft_lids',{1111},anchor,""" if(iris_slot==1111) {
  float wing_side=(i==1?-s:s);
  float smooth_tip=smoothstep(.52,.79,wing_side)*smoothstep(.046,.29,t);
  lower_keep*=1.-smooth_tip*smoothstep(bottom-.11*w,bottom+.094*w,y);
 }
"""+anchor))
 anchor=' lower*=smoothstep(.52*w,1.43*w,bottom-center);'
 data.append(item('soft_lids',{1111},anchor,anchor+"""
 if(iris_slot==1111) {
  float inner=(i==1?-s:s);
  lower*=1.-smoothstep(.48,.78,inner);
 }"""))
 if version>='r05':
  patch=(b.HERE/'registration.gdshader.inc').read_text(encoding='utf-8')
  anchor=' if(closed.a<.004) {return base;}'
  data.append(item('paired',{209,210,211,613},anchor,anchor+'\n'+patch))
  anchor=' vec3 strip=mix(max(closed.rgb,adjacent),adjacent,body);'
  data.append(item('paired',{627},anchor,anchor+"""
 if(iris_slot==627 && y>curve.y-.76*w) {
  // The same radial reference applies to both the old lower edge and the
  // illuminated skin. An RGB threshold here would trace every lash fibre.
  vec4 below=from_patch(px+normal*(curve.y+1.56*w-y));
  vec3 cheek=clamp(below.rgb,adjacent-vec3(.032,.094,.094),adjacent+vec3(.028,.088,.076));
  float depth=smoothstep(-.76,.84,(y-curve.y)/w);
  float span=1.-smoothstep(34.4,49.3,abs(x+1.4));
  strip=mix(strip,cheek,.84*span*depth*smoothstep(.4,.88,below.a));
 }"""))
  anchor='vec3 paired_eye(vec3 base, vec2 p, vec2 px, int i, float shut) {'
  data.append(item('paired',{209,210,211,613},anchor,anchor.replace('paired_eye(', 'paired_eye(sampler2D art, ')))
  anchor='texel.rgb=paired_eye(texel.rgb,p,px,i,shut);'
  data.append(item('paired',{209,210,211,613},anchor,anchor.replace('paired_eye(', 'paired_eye(TEXTURE, ')))
  anchor=' vec4 closed=from_patch(px);'
  data.append(item('paired',{209,210,211},anchor,anchor+"""
 if(iris_slot>=209 && iris_slot<=211 && i==0 && px.x>452.5 && px.x<475.1 && px.y>198.2 && px.y<226.9) {
  // A hairline at this corner belongs to both source plates. Continue the
  // warm ramp from the outside of the arc, including the edge AA.
  float v=px.y-205.;
  float ridge=458.08+.645*v-.0043*v*v;
  float keep=(1.-smoothstep(1.76,3.36,abs(px.x-ridge)))*smoothstep(200.47,204.23,px.y)*(1.-smoothstep(222.88,226.71,px.y));
  vec3 skin=textureLod(art,vec2(ridge+5.83,px.y)/cg_raster,0.).rgb;
  closed.rgb=mix(mix(base,closed.rgb,smoothstep(.005,.18,closed.a)),skin,keep);
  closed.a=max(closed.a,keep);
 }"""))
  anchor=' vec4 curve=contour_at(x,i);'
  data.append(item('paired',{209,210,211},anchor,anchor+"""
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
 }"""))
 if version>='r08':
  import fringes
  fringes.append(data,item)
 if version>='r13':
  anchor='\tCOLOR = texel;'
  patch=(b.HERE/'edge683.gdshader.inc').read_text(encoding='utf-8')
  data.append(item('soft_lids',{683},anchor,patch+anchor))
 if version>='r16':
  anchor=' float sigma=guide.z;'
  data.append(item('paired',{769,771,772},anchor,anchor+"""
 bool long_fringe=(iris_slot==769 || iris_slot==771 || iris_slot==772) && i==1;
 float ai_gain=smoothstep(.176,.524,t)*(1.-smoothstep(.78,.94,t));
 if(long_fringe) {sigma+=.101*ai_gain;}"""))
  anchor=' float visibility=min(on_skin,mix(1.,not_hair,onset));'
  data.append(item('paired',{769,771,772},anchor,anchor+"""
 if(long_fringe) {
  // Very pale, narrow spaces between wisps also receive the travelling
  // line. Do not use the donor's dark endpoint ink as a fringe matte.
  float face=smoothstep(.27,.64,result.r)*smoothstep(.21,.46,result.g);
  float loose=smoothstep(.19,.46,plate.r);
  visibility=mix(visibility,max(visibility,face*loose),ai_gain);
  contrast*=1.+.19*ai_gain;
 }"""))
  anchor='  result=mix(result,mix(base,closed.rgb,closed.a*t),guard);'
  data.append(item('paired',{1073},anchor,"""  float veil=t;
  if(iris_slot==1073 && i==1) {
   // The white under this translucent fringe should follow the narrowing
   // opening. The dense outer half stays on the same strands throughout.
   float hidden=max(smoothstep(-.42*w,.19*w,upper-y),smoothstep(-.33*w,.26*w,y-lower));
   veil=max(veil,smoothstep(.053,.361,t)*hidden);
  }
  result=mix(result,mix(base,closed.rgb,closed.a*veil),guard);"""))
  anchor='  result=mix(result,base,bare*smoothstep(.27,1.10,(y-curve.z)/w));'
  data.append(item('paired',{1073},anchor,anchor+"""
  // Continue the original warm cheek light outside the lower lash.
  float depth=smoothstep(287.,297.,px.y)*(1.-smoothstep(309.,317.,px.y));
  float span=smoothstep(520.,531.,px.x)*(1.-smoothstep(581.,588.,px.x));
  float warm=smoothstep(.86,.979,result.r)*smoothstep(.804,.871,result.g);
  vec3 cheek=textureLod(art,vec2(clamp(px.x,526.,583.),315.74)/cg_raster,0.).rgb;
  vec3 high=mix(vec3(1.,.943,.857),vec3(1.,.934,.842),smoothstep(530.,579.,px.x));
  float clear=smoothstep(.81,.932,cheek.g);
  vec3 bed=mix(high,cheek,smoothstep(291.,315.74,px.y));
  result=mix(result,bed,span*warm*clear*depth*smoothstep(.084,.302,t));
"""))
 if version>='r18':
  anchor=' vec3 now=mix(base,value,smoothstep(0.,.116,t)*closed.a*(1.-edge));'
  all_pairs={s for s in b.g1 if 'paired' in b.patterns[s]}
  assert len(all_pairs)==24
  data.append(item('paired',all_pairs,anchor,""" float native_exposure=smoothstep(0.,.116,t);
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
 vec3 now=mix(base,value,native_exposure*closed.a*(1.-edge));"""))
  anchor=' vec4 closed=from_patch(px);'
  data.append(item('paired',{1073},anchor,anchor+"""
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
 }"""))
 if version>='r19':
  import seamwork
  seamwork.edits(data,item)
 if version>='r25':
  import donor_edges
  donor_edges.edits(data,item)
 b.save(root/'edits.json',b.pack(data),emit)
 if emit and not (root/'guides.json').exists():
  (root/'guides.json').hardlink_to(base/'guides.json')
 b.save(root/'guides.json',(base/'guides.json').read_bytes(),emit)
if __name__=='__main__':
 branch(sys.argv[1],'--emit' in sys.argv)
