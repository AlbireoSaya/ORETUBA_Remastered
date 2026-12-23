"""Follow the two different locks at the KOB16 outer corner."""
from arc import curved_rows, finished, edit, publish
from speck import NEXT

# The outermost section of old ink lies outside the uploaded chart. Its
# endpoints are on one nearly vertical dark hair, not on the tan strand.
START=' vec4 b=texelFetch(cg_lookup,ivec2(i,6),0);'
KOB16=""" if(iris_slot==579 && i==1 && p.x>207.25 && p.x<211.97 && p.y>129.31 && p.y<134.87) {
  float warmth=smoothstep(207.25,208.54,p.x)*(1.-smoothstep(210.93,211.97,p.x));
  warmth*=smoothstep(129.31,131.63,p.y)*(1.-smoothstep(133.32,134.87,p.y));
  vec3 part_top=textureLod(plate,(vec2(p.x-.1,129.49)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  vec3 part_bottom=textureLod(plate,(vec2(p.x+.1,134.93)-cg_sheet.xy)/cg_sheet.zw,0.).rgb;
  vec3 lock=mix(part_top,part_bottom,smoothstep(129.46,134.86,p.y));
  return mix(source,lock,warmth*smoothstep(.029,.381,shut));
 }
"""

POST=' result=mix(result,fill.rgb,fringe);'
SLENDER="""
 if(iris_slot==579 && i==1) {
  float lock_x=200.02+.184*(p.y-127.5);
  float lock_width=mix(1.12,.16,smoothstep(127.68,134.12,p.y));
  float taper_lock=1.-smoothstep(lock_width-.51,lock_width+.6,abs(p.x-lock_x));
  taper_lock*=smoothstep(126.96,129.89,p.y)*(1.-smoothstep(133.08,134.86,p.y));
  vec3 lock_ink=textureLod(iris_patch,(vec2(200.46,127.53)-iris_crop.xy)/iris_crop.zw,0.).rgb;
  result=mix(result,lock_ink,.86*taper_lock*smoothstep(.045,.345,t));
 }"""


def feather_rows():
    rows=curved_rows()
    rows.append(edit([579],'soft_lids',START,KOB16+START))
    rows.append(edit([579],'soft_lids',POST,POST+SLENDER))
    return rows


FIX=NEXT.copy()
FIX[(193,8557)]=FIX[(193,8557)]+[('s',6,65.53,27.63,4.81,4.87,62,28,.978,'middle')]

if __name__=='__main__':
    publish('r13',feather_rows(),finished(FIX))
