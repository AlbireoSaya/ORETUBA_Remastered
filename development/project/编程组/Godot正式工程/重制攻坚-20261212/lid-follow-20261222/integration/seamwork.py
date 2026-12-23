"""Corrections at measured tapers and at residual resting ink on the same strand."""
import inventory as b
from collections import defaultdict
from fringes import vector

# Coordinates refer to the original artwork at the measured canvas scale.
# They do not depend on window, scene or the frame-to-frame displacement.
helpers="""
// Use an undisturbed transverse section from the same lock. Track the
// light and dark sides of the lock along its axis before returning either
// of them to a place where the original ink crossed it.
vec3 fr_bend(sampler2D art,vec4 frame,vec2 p,vec3 col,float phase,vec4 shape,vec4 footprint,vec4 feed) {
 if(p.x<footprint.x-3.1 || p.x>footprint.y+3.1) {return col;}
 float x=p.x-shape.x;
 float line=shape.y+x*x*(shape.z+x*shape.w);
 float dy=p.y-line;
 if(abs(dy)>footprint.z+footprint.w) {return col;}
 float bend=mix(feed.y,feed.z,smoothstep(footprint.x,footprint.y,p.x));
 float centre=feed.x+dy*.125;
 vec3 sample1=fr_art(art,frame,vec2(p.x-bend*(dy+centre),line-centre));
 float edge=fr_interval(p.x,footprint.x,footprint.y,2.38);
 float zone=1.-smoothstep(footprint.z,footprint.z+footprint.w,abs(dy));
 float gain=smoothstep(.031,.143,phase);
 // Extremely narrow samples wholly on the lit forehead can replace the
 // one-pixel dark centre of a stroke even in a 1:1 unfiltered presentation.
 float safety=1.;
 if(feed.w>1.) {
  safety=smoothstep(.68,.86,sample1.r);
 } else if(feed.w>0.) {
  float value=abs(sample1.r-col.r);
  safety=1.-smoothstep(.21,.48,value);
 } else {
  safety=1.-smoothstep(.39,.63,max(sample1.r,col.r));
 }
 return mix(col,sample1,zone*gain*edge*safety*min(1.,abs(feed.w)));
}
"""
faces=defaultdict(list)
def bend(s,i,arc,zone,tangent):
 assert len(arc)==len(zone)==len(tangent)==4
 faces[s,i].append("texel.rgb=fr_bend(TEXTURE,fref,fpos,texel.rgb,shut,%s,%s,%s);"%(vector(arc),vector(zone),vector(tangent)))
def op(s,i,func,*nums,gate='shut'):
 faces[s,i].append('texel.rgb=fr_'+func+'(TEXTURE,fref,fpos,texel.rgb,'+gate+','+vector(nums[:-4])+','+vector(nums[-4:])+');')
def add(s,i,src):
 faces[s,i].append(src)
def tips(s,i,*rows,gate='shut'):
 for line in rows:
  op(s,i,'tip',*line,gate=gate)
def ink(s,i,*rows):
 for line in rows:
  op(s,i,'clean',*line)


# Three independent sections follow a lock's shaft, shoulder and point.
# Use the original shaft colours (including painted rim and cast light)
# without crossing the separate pencil eyebrow above it.
def profile(s,i,stem,mid,end,gate,edge=1.21,strength=.992):
 for j in (stem,mid):assert len(j)==3
 assert stem[2]<mid[2]<end[1] and stem[0]<stem[1] and mid[0]<mid[1]
 w=(mid[2]-stem[2])/(end[1]-stem[2])
 bends=[(t-(start*(1.-w)+w*end[0]))/(4*w*(1-w)) for t,start in zip(mid[:2],stem)]
 add(s,i,"""
  if(fpos.y>%.6f && fpos.y<%.6f) {
   float t=clamp((fpos.y-%.6f)/%.6f,0.,1.);
   vec2 q=mix(vec2(%.6f,%.6f),vec2(%.6f),t)+4.*t*(1.-t)*vec2(%.6f,%.6f);
   float a=fr_interval(fpos.x,q.x,q.y,%.6f)*smoothstep(.0,.172,t)*(1.-smoothstep(.983,1.,t));
   if(a>.0003) {
    float m=clamp((fpos.x-q.x)/max(.14,q.y-q.x),.0,1.);
    float x=mix(%.6f,%.6f,m);
    vec3 shade=fr_art(TEXTURE,fref,vec2(x,%.6f));
    float rim=(1.-smoothstep(.01,1.92,min(q.y-fpos.x,fpos.x-q.x)))*smoothstep(.22,.47,t);
    shade*=1.-rim*.156;
    float use_it=%s;
    texel.rgb=mix(texel.rgb,shade,%.6f*a*use_it);
   }
  }"""%(stem[2],end[1],stem[2],end[1]-stem[2],*stem[:2],end[0],*bends,edge,stem[0]+.53,stem[1]-.53,stem[2],gate,strength))


# Each expression places the fold at a different height. The dark, higher
# line crossing this area in NAR02B is the eyebrow and remains in place.
for s,base in [(654,422.61),(656,408.13)]:
 arc=(977.52,base,.00462,.000004)
 bend(s,0,arc,(899.9,946.5,1.45,1.75),(4.94,-.08,-.013,.99))
 bend(s,0,arc,(945.7,1014.9,1.97,1.97),(5.49,-.006,.08,1.1))
 bend(s,0,arc,(1011.3,1041.,1.49,1.49),(5.23,-.52,-.63,.98))
 if s==656:
  ink(s,0,(975.39,418.16,11.45,2.82,974.71,400.63,.026,.268),
           (1006.2,424.03,4.16,5.93,1003.81,403.37,.79,.29))
 else:
  ink(s,0,(937.2,429.4,2.86,4.9,936.11,418.24,-.051,.33))
 arc2=(1202.11 if s==654 else 1198.4,473.39 if s==654 else 460.06,.00552,-.000003 if s==654 else -.000002)
 bend(s,1,arc2,(1163.5,1210.6,1.53,1.82),(5.85,-.57,-.32,.96))
 bend(s,1,arc2,(1209.5,1253.83,1.78,1.82),(5.03,-.38,-.54,.98))
 if s==654:
  bend(s,1,arc2,(1252.3,1310.9,1.93,2.03),(5.16,-.55,-.61,.975))
  tips(s,1,(1194.3,1214.5,464.3,1187.2,501.14,-.66,.926),
        (1224.9,1242.9,465.74,1215.72,499.82,.31,.947),
        (1273.1,1298.62,479.1,1263.8,524.82,-.39,.892),gate='shut*smoothstep(.112,.43,shut)')
  ink(s,1,(1174.67,481.27,7.56,3.8,1179.87,470.72,-.94,.221),
      (1182.34,479.78,5.11,4.32,1180.54,470.75,-.68,.234),
      (1164.82,497.24,3.93,5.43,1166.18,491.43,-.574,.383))
 else:
  # In the B pose the raised eyebrow crosses this last piece of the
  # outer fold. Its upper bank follows the same strand from below.
  ink(s,1,(1179.2,479.44,4.04,7.91,1175.2,476.62,-.68,.302),
     (1185.8,464.21,6.24,3.9,1182.06,471.87,-.89,.216),
     (1180.16,467.97,3.1,3.86,1179.29,474.53,-.36,.278))
  bend(s,1,(1199.3,459.99,.00561,-.000002),(1251.1,1303.7,1.25,1.86),(-4.25,-.42,-.54,.96))
  tips(s,1,(1202.4,1221.,450.24,1185.39,488.88,.38,.92),
        (1231.7,1248.77,455.85,1217.44,491.42,-.56,.91),gate='shut*smoothstep(.142,.45,shut)')

for s in (652,653):
 add(s,0,"""
  if(fpos.x>685. && fpos.x<754. && fpos.y>411. && fpos.y<478.) {
   float x=fpos.x-768.;
   float off=fpos.y-(419.22+.00608*x*x-.0000034*x*x*x);
   float span=fr_interval(fpos.x,689.3,746.7,3.9)*fr_interval(off,-2.1,3.4,3.1);
   vec3 skin=fr_art(TEXTURE,fref,vec2(713.42+.22*(fpos.x-700.),418.15+off*.31));
   span*=smoothstep(.718,.912,texel.r);
   texel.rgb=mix(texel.rgb,skin,span*smoothstep(.067,.215,shut));
  }""")
 bend(s,1,(946.3,307.04,.00559,-.000016),(863.76,899.15,1.76,1.83),(5.03,.59,.37,.936))
 bend(s,1,(946.3,307.04,.00559,-.000016),(898.65,968.64,1.77,1.94),(5.32,.49,.52,.937))
 ink(s,1,(862.59,362.74,3.02,9.64,870.65,357.98,-.105,.341),
     (867.34,346.67,3.48,7.45,863.46,343.82,-.43,.278),
     (990.96,320.73,2.97,4.5,992.22,308.15,.367,.478))
 tips(s,1,(912.55,924.01,293.38,934.4,332.14,.61,.99),
        (936.67,943.13,299.41,947.13,322.69,.32,.986),
        (956.4,985.2,307.,988.8,339.37,-.034,.923),gate='shut*smoothstep(.098,.388,shut)')
 tips(s,0,(744.2,755.52,417.27,767.62,456.17,.71,.986),
        (760.7,774.5,416.87,779.28,470.17,1.76,.979),gate='shut*smoothstep(.094,.39,shut)')
 add(s,0,"""
  if(fpos.x>773. && fpos.x<801. && fpos.y>431. && fpos.y<477.) {
   float d=fpos.y-423.;
   float bound=774.91+.212*d-.00251*d*d;
   float temporal=smoothstep(bound-.43,bound+1.53,fpos.x);
   vec3 native=textureLod(TEXTURE,UV,0.).rgb;
   float skin=smoothstep(.583,.864,native.r);
   float released=smoothstep(.026,.171,shut)*(1.-smoothstep(.503,.798,shut));
   float ymask=fr_interval(fpos.y,435.45,471.09,3.23);
   texel.rgb=mix(texel.rgb,native,temporal*skin*released*ymask);
  }""")
 # The two foreground tips must cross in front of the outer part of the
 # moving lash. Do not extend the tips into the visible iris.
 add(s,0,"""
  if(fpos.x>746. && fpos.x<783. && fpos.y>424. && fpos.y<469.) {
   float v=fpos.y-423.;
   float open_edge=427.9+.24*(fpos.x-750.);
   float unmask=1.-smoothstep(open_edge+23.*shut,open_edge+5.5+36.*shut,fpos.y);
   float left=747.12+.681*v-.00069*v*v;
   float right=757.7+.428*v-.00314*v*v;
   float strand=fr_interval(fpos.x,left,right,1.21);
   left=764.02+.525*v-.00383*v*v;
   right=775.03+.206*v-.0024*v*v;
   float weight=max(strand,fr_interval(fpos.x,left,right,1.17));
   vec3 ink=fr_art(TEXTURE,fref,vec2(mix(767.57,749.3,strand),415.18));
   float hold=weight*unmask*smoothstep(.008,.154,shut)*smoothstep(424.3,429.,fpos.y);
   hold*=smoothstep(.014,.095,texel.g)+.91*(1.-smoothstep(.014,.095,texel.g));
   texel.rgb=mix(texel.rgb,ink,hold);
  }""")
 if s==653:
  tips(s,0,(659.94,672.66,468.06,695.61,511.27,-.37,.957),
          (646.1,654.25,495.,690.66,537.89,-.15,.961),gate='shut*smoothstep(.104,.528,shut)')

add(658,0,"""
  if(fpos.x>695. && fpos.x<742. && fpos.y>341. && fpos.y<392.) {
   float x=fpos.x-753.;
   float off=fpos.y-(346.41+.00909*x*x-.000034*x*x*x);
   float span=fr_interval(fpos.x,700.6,733.5,3.02)*fr_interval(off,-2.82,3.1,2.91);
   vec3 skin=fr_art(TEXTURE,fref,vec2(716.47+.17*(fpos.x-713.),348.87+off*.15));
   skin=mix(skin,vec3(1.,.919,.829),smoothstep(-5.1,6.85,off));
   span*=smoothstep(.707,.912,texel.r)*smoothstep(.629,.817,texel.g);
   texel.rgb=mix(texel.rgb,skin,span*smoothstep(.069,.24,shut));
  }""")
tips(658,0,(662.88,675.05,374.11,716.18,404.22,.41,.96),
            (667.33,679.29,398.26,708.16,428.37,-.17,.923),gate='min(shut,fr_reveal)*smoothstep(.153,.474,shut)')
bend(658,1,(902.37,231.57,.00649,-.000012),(843.76,922.08,1.52,2.23),(4.41,.76,.38,.94))
tips(658,1,(820.71,830.47,238.06,850.96,286.24,.93,.989),
      (878.29,890.26,233.84,896.67,257.8,.12,.943),
      (906.31,919.69,236.64,932.55,262.29,.32,.94),gate='min(shut,fr_reveal)*smoothstep(.085,.318,shut)')
ink(658,1,(846.89,291.34,4.99,4.92,855.18,311.77,.306,.54))
add(658,1,"""
 if(fpos.x>938. && fpos.x<962. && fpos.y>234. && fpos.y<281.) {
  float v=fpos.y-237.;
  float edge=940.31+.558*v-.00381*v*v;
  float p0=smoothstep(edge-.92,edge+.78,fpos.x);
  vec3 native=textureLod(TEXTURE,UV,0.).rgb;
  float lock=1.-smoothstep(.422,.587,native.r);
  texel.rgb=mix(texel.rgb,native,p0*lock*smoothstep(.027,.174,shut));
 }""")
# ASU55 has two overlapping locks on the audience-right side. Carry their
# original red/brown meches to the moving lid only as the iris clears.
tips(1111,0,(1153.67,1161.47,272.83,1144.04,301.36,-.24,.938),
     (1175.15,1199.54,272.88,1163.13,305.63,-.33,.919),
     (1204.53,1221.36,272.56,1183.46,309.17,-.08,.964),gate='min(shut,fr_reveal)*smoothstep(.073,.294,shut)')
tips(1111,1,(1352.37,1368.77,408.31,1331.51,428.37,-.19,.97),
     (1373.87,1393.62,406.37,1356.92,431.3,.21,.91),
     (1402.03,1420.62,410.1,1380.65,442.21,.36,.968),gate='min(shut,fr_reveal)*smoothstep(.093,.372,shut)')
add(1111,1,"""
  if(fpos.x>1384. && fpos.x<1444. && fpos.y>415. && fpos.y<537.) {
   vec3 orig=textureLod(TEXTURE,UV,0.).rgb;
   float fg=smoothstep(.004,.013,orig.b-orig.g)*smoothstep(.129,.29,orig.r);
   fg*=1.-smoothstep(.445,.66,orig.r);
   float stable=smoothstep(1408.76,1415.38,fpos.x);
   texel.rgb=mix(texel.rgb,orig,stable*fg*smoothstep(.016,.114,shut));
   float u=466.7-fpos.y;
   if(u>0. && u<44.1) {
    float left=1389.62+.631*u+.00218*u*u;
    float right=1389.62+9.77*sqrt(u);
    float hair=fr_interval(fpos.x,left,right,1.45);
    float sample_x=clamp(fpos.x+.77*(fpos.y-439.72),1408.07,1436.13);
    vec3 from=fr_art(TEXTURE,fref,vec2(sample_x,439.72));
    float revealed=smoothstep(.234,.542,texel.r);
    float w=hair*revealed*smoothstep(.11,.302,shut)*smoothstep(.0,2.27,u);
    w*=smoothstep(422.64,431.67,fpos.y);
    texel.rgb=mix(texel.rgb,from,w);
   }
   u=505.42-fpos.y;
   if(u>0. && u<35.6) {
    float left=1400.16+.816*u+.0034*u*u;
    float right=1400.16+10.83*sqrt(u);
    float hair=fr_interval(fpos.x,left,right,1.46);
    vec3 from=fr_art(TEXTURE,fref,vec2(clamp(1423.+.6*(fpos.x-left),1423.,1437.),486.71));
    float exposed=smoothstep(.375,.72,texel.r);
    float w=hair*exposed*smoothstep(.17,.529,shut)*smoothstep(.0,2.66,u);
    w*=smoothstep(470.,481.,fpos.y);
    texel.rgb=mix(texel.rgb,from,w);
   }
   if(fpos.y>500. && fpos.y<535.) {
    float face_edge=1411.54-.52*(fpos.y-505.);
    float side=smoothstep(face_edge-.65,face_edge+1.68,fpos.x);
    float band=fr_interval(fpos.y,505.3,531.2,3.33);
    float glow=smoothstep(.208,.533,texel.r)*smoothstep(.146,.367,orig.r);
    texel.rgb=mix(texel.rgb,orig,glow*side*band*smoothstep(.321,.741,shut));
   }
  }""")



# These pinched shafts are directed down-left, unlike the vertical lid.
# Their final few pixels only appear above an already uncovered lid.
sun='smoothstep(.021,.187,shut)*max(min(fr_reveal,1.),smoothstep(.201,.457,shut))'
profile(1111,0,(1141.1,1144.8,271.16),(1134.17,1137.54,288.12),(1129.82,298.13),sun)
profile(1111,0,(1155.36,1162.62,270.68),(1148.69,1154.77,288.52),(1142.23,302.41),sun)
profile(1111,0,(1174.86,1200.89,271.83),(1166.11,1188.96,287.59),(1161.73,306.8),sun)
profile(1111,0,(1204.89,1223.47,271.63),(1194.51,1210.17,290.64),(1181.62,310.59),sun)
profile(1111,1,(1353.79,1374.24,404.62),(1340.73,1357.41,415.67),(1330.15,429.57),sun)
profile(1111,1,(1376.42,1397.91,403.82),(1366.97,1380.19,415.59),(1356.14,430.72),sun)
profile(1111,1,(1407.34,1426.51,403.87),(1392.63,1408.8,418.42),(1380.47,443.16),sun)
add(1111,1,"""
 if(fpos.x>1383. && fpos.x<1442. && fpos.y>408. && fpos.y<512.) {
  float u=fpos.x-1418.;
  float upper=464.16-.645*u-.01164*u*u;
  float lower=477.89-1.076*u+.00452*u*u;
  // Use the warm, original underlight in the narrow gap. The outside
  // edge of the taper is independently sampled from the red/brown lock.
  float transfer=smoothstep(1405.22,1421.6,fpos.x);
  float strip=fr_interval(fpos.y,upper-2.7,lower+2.8,3.08);
  float source_x=1423.73+.284*u;
  float rr=source_x-1418.;
  float floor_y=464.16-.645*rr-.01164*rr*rr;
  float roof_y=477.89-1.076*rr+.00452*rr*rr;
  float off=clamp((fpos.y-upper)/max(.65,lower-upper),-.58,1.36);
  vec3 cut=fr_art(TEXTURE,fref,vec2(source_x,mix(floor_y,roof_y,off)));
  float top=smoothstep(.011,.196,shut);
  float side=transfer*strip*(1.-smoothstep(1425.,1431.,fpos.x));
  texel.rgb=mix(texel.rgb,cut,side*top);
  // Remove the vertical transition between the forehead point and the
  // leg of the lock below it, including in the first half of a blink.
  float w=fr_interval(fpos.x,1397.7,1418.17,3.13);
  float edge=1407.4-.817*(fpos.y-435.);
  float band=fr_interval(fpos.y,426.15,457.52,4.03)*smoothstep(edge-1.,edge+1.,fpos.x);
  vec3 light=fr_art(TEXTURE,fref,vec2(1411.21+.43*(fpos.x-edge),435.44));
  float hand=fr_reveal*top;
  texel.rgb=mix(texel.rgb,light,band*w*hand);
 }
""")

# The light stroke on HIY24B runs down-right over the entire cheek. The
# lid hides only a part of its thickness, so recover its transverse colour
# profile from just past the outer corner. Keep the painted edge intact.
add(534,0,"""
 if(fpos.x>452. && fpos.x<524. && fpos.y>444. && fpos.y<496.) {
  float across=fpos.x-fpos.y-.007*(fpos.y-462.);
  float u=fr_interval(across,6.47,28.95,1.41)*fr_interval(fpos.y,450.97,486.72,4.78);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  float cut=smoothstep(8.89,12.21,across)*smoothstep(451.32,460.17,fpos.y);
  float line=484.37+.147*(fpos.y-468.);
  vec3 under=fr_art(TEXTURE,fref,vec2(line+across+.31,line));
  // The pale reflection and the dark edge are independent of the lash.
  vec3 paint=mix(raw,under,cut);
  texel.rgb=mix(texel.rgb,paint,u*smoothstep(.006,.116,shut));
 }
 if(fpos.x>506. && fpos.x<585. && fpos.y>357. && fpos.y<414.) {
  float v=fpos.y-380.;
  float lower=518.64+1.61*v+.01442*v*v;
  float higher=556.87+1.03*v-.00573*v*v;
  float t=clamp((fpos.x-lower)/max(.31,higher-lower),0.,1.);
  float pigment_x=487.42+49.39*t;
  vec3 tone=fr_art(TEXTURE,fref,vec2(pigment_x,355.66));
  float border=1.-smoothstep(.17,1.92,min(fpos.x-lower,higher-fpos.x));
  tone*=1.-.254*border;
  float brow=375.11-.454*(fpos.x-525.);
  float cleared=smoothstep(.33,.75,fr_clearance);
  float visible=smoothstep(.052,.215,shut);
  visible*=max(cleared,smoothstep(.234,.477,shut));
  float full=visible*smoothstep(brow+2.6,brow+8.3,fpos.y);
  full*=smoothstep(376.44,382.6,fpos.y)*(1.-smoothstep(408.1,410.74,fpos.y));
  float taper=fr_interval(fpos.x,lower,higher,1.12);
  texel.rgb=mix(texel.rgb,tone,taper*full);
 }
""")
ink(534,0,(569.48,379.71,4.4,2.11,565.98,373.83,.14,.271),
           (573.67,387.17,4.17,3.43,578.37,395.54,.44,.344))
add(534,1,"""
 if(fpos.x>641. && fpos.x<702. && fpos.y>257. && fpos.y<303.) {
  float x=fpos.x-687.57;
  float d=fpos.y-(265.93+.01129*x*x-.000054*x*x*x);
  float zone=fr_interval(d,-2.41,2.2,2.71)*fr_interval(fpos.x,646.62,697.18,2.56);
  vec3 source=fr_art(TEXTURE,fref,vec2(677.12+.19*x,259.3+.105*d));
  vec3 warm=mix(vec3(.998,.943,.839),vec3(.998,.827,.727),smoothstep(675.,695.,fpos.x));
  vec3 light=mix(source,warm,smoothstep(-3.59,4.91,d));
  float skin=smoothstep(.65,.841,texel.r);
  float protect=smoothstep(658.41,662.58,fpos.x)+(1.-smoothstep(649.,651.03,fpos.x));
  texel.rgb=mix(texel.rgb,light,skin*min(1.,protect)*zone*smoothstep(.059,.201,shut));
 }
""")
tips(534,1,(648.6,654.36,265.8,663.92,289.69,.194,.963),
            (630.42,635.98,274.49,646.69,304.68,.265,.916),gate='shut*smoothstep(.077,.33,shut)')
# ASU01A. The warm space between the locks is uninterrupted apart from
# the moving eyelid. The outer edge of the longer lock is independently
# tapered to meet the original outline as the lash descends.
add(188,0,"""
 if(fpos.x>588. && fpos.x<682. && fpos.y>315. && fpos.y<386.) {
  float v=fpos.y-330.;
  float x=fpos.x-649.52;
  float d=fpos.y-(327.38+.00728*x*x-.000012*x*x*x);
  float zone=fr_interval(d,-2.21,2.86,2.11)*fr_interval(fpos.x,596.3,676.,2.31);
  float warm=smoothstep(.579,.816,texel.r);
  vec3 skin=mix(vec3(.992,.745,.642),vec3(.95,.734,.656),smoothstep(610.,660.,fpos.x));
  float outer=fr_interval(fpos.x,661.2+.29*v,677.45+.25*v,2.4)*fr_interval(fpos.y,327.24,355.02,3.42);
  outer*=smoothstep(.09,.355,shut);
  texel.rgb=mix(texel.rgb,skin,max(outer,warm*zone*smoothstep(.06,.24,shut)));
  float d1=fr_interval(fpos.x,606.+.758*(v+1.),637.8-.075*v,1.73);
  float d2=fr_interval(fpos.x,650.42+.52*v,658.29+.43*v,1.31);
  float area=fr_interval(d,-2.18,3.4,1.87)*max(d1,d2);
  vec3 head=fr_art(TEXTURE,fref,vec2(621.78+.3*(fpos.x-628.),319.56));
  texel.rgb=mix(texel.rgb,head,area*smoothstep(.021,.139,shut)*(1.-smoothstep(.26,.57,texel.r)));
 }
""")
tips(188,0,(580.57,588.89,341.41,596.74,394.05,2.11,.98),
      (614.25,637.36,331.65,634.84,364.29,1.67,.98),
      (649.74,658.25,330.81,661.84,344.05,.29,.988),gate='shut*smoothstep(.083,.316,shut)')
profile(188,0,(592.47,631.42,316.14),(613.03,638.74,341.38),(634.11,366.21),
        'smoothstep(.027,.18,shut)*max(1.-smoothstep(.249,.642,t),smoothstep(.096,.393,shut))')
profile(188,0,(642.08,653.58,316.13),(650.72,658.04,330.06),(660.83,344.85),
        'smoothstep(.025,.184,shut)')
bend(188,1,(796.37,256.49,.00704,.000003),(756.9,825.6,1.92,1.91),(6.05,.216,.103,.99))
tips(188,1,(752.67,758.41,253.48,759.82,288.4,.83,.986),
      (767.16,790.93,253.41,783.61,281.57,.82,.99),
      (802.53,811.77,253.53,809.01,273.87,.81,.963),gate='shut*smoothstep(.062,.294,shut)')
ink(188,1,(756.46,292.87,3.73,4.81,765.46,308.84,.238,.372))
# HIY12. Shallow angles with separate light and shade on the strands.
tips(490,0,(535.6,546.23,111.82,568.22,128.41,.88,.942),
     (552.31,563.31,111.86,583.87,122.29,.32,.928),gate='min(fr_clearance,shut)*smoothstep(.085,.329,shut)')
tips(490,1,(611.43,633.71,20.27,648.75,47.18,.53,.928),
     (642.86,657.75,26.76,665.41,38.63,-.13,.961),gate='min(fr_clearance,shut)*smoothstep(.091,.324,shut)')
add(490,1,"""
 if(fpos.x>636. && fpos.x<665. && fpos.y>25. && fpos.y<46.) {
  float h=fpos.y-28.;
  float span=fr_interval(fpos.x,645.04+1.29*h,661.92+.58*h,1.18);
  vec3 tone=fr_art(TEXTURE,fref,vec2(clamp(fpos.x-.83*h,648.38,659.39),27.91));
  texel.rgb=mix(texel.rgb,tone,span*fr_interval(fpos.y,30.87,37.3,1.55)*smoothstep(.133,.472,shut));
 }
""")
# HIY14A. Use only the original cream forehead just above the slanted
# lash. The upper fine eyebrow crosses the hair and must never translate.
add(496,0,"""
 if(fpos.x>507. && fpos.x<552. && fpos.y>317. && fpos.y<352.) {
  float x=fpos.x-547.;
  float dy=fpos.y-(329.26+.00745*x*x);
  float shade=fr_interval(fpos.x,514.61,546.48,2.04)*fr_interval(dy,-1.6,1.88,1.68);
  vec3 body=vec3(1.,.956,.833);
  float held=smoothstep(.731,.92,texel.r);
  float angle=fr_interval(fpos.x,538.57,549.1,1.74)*fr_interval(fpos.y,336.35,345.32,1.91);
  angle*=smoothstep(.092,.267,shut);
  texel.rgb=mix(texel.rgb,body,max(angle,held*shade*smoothstep(.074,.28,shut)));
 }
""")
tips(496,3,(1167.78,1181.58,166.37,1179.73,193.7,-.21,.98),
     (1190.48,1202.18,162.34,1205.34,182.74,-.51,.958),gate='shut*smoothstep(.086,.298,shut)')
# The edge on HIY15 is the blue temple, not the white of the eye.
add(498,1,"""
 if(fpos.x>705. && fpos.x<755. && fpos.y>227. && fpos.y<305.) {
  float t=fpos.y-248.;
  float edge=718.89+.5481*t-.00186*t*t;
  float mask=smoothstep(edge-1.11,edge+1.09,fpos.x);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  float blue=smoothstep(.074,.131,raw.b-raw.r);
  vec3 tone=fr_art(TEXTURE,fref,vec2(724.48+.65*(fpos.x-edge),248.96));
  vec3 lock=mix(tone,raw,blue);
  mask*=fr_interval(fpos.y,244.46,293.15,4.03);
  texel.rgb=mix(texel.rgb,lock,mask*smoothstep(.011,.181,shut));
 }
""")
bend(185,1,(768.1,291.64,.0072,-.000011),(701.41,773.4,2.5,2.11),(5.67,.61,.39,.929))
tips(185,1,(702.63,714.53,306.51,709.95,351.37,1.58,.947),
     (717.36,723.44,292.41,719.62,321.56,1.45,.918),
     (724.86,731.46,286.61,728.57,313.27,1.85,.921),gate='shut*smoothstep(.136,.324,shut)')


# MIS51. Carry separate strips of sky light, salmon shadow and graphite
# down each lock. Do not infer a face edge from the eye's bounding box.
ink(618,0,(613.2,419.75,3.97,4.89,618.21,422.06,.014,.592))
add(618,1,"""
 if(fpos.x>781. && fpos.x<992. && fpos.y>172. && fpos.y<254.) {
  float x=fpos.x-928.1;
  float d=fpos.y-(182.79+.00251*x*x-.0000011*x*x*x);
  float band=fr_interval(d,-2.04,2.21,2.07)*fr_interval(fpos.x,787.78,955.78,3.23);
  float width=smoothstep(.051,.156,shut)*band;
  float u=clamp((fpos.x-804.)/161.,0.,1.);
  float slope=.651-.42*u;
  vec3 native=fr_art(TEXTURE,fref,vec2(fpos.x-slope*(d+6.7),fpos.y-d-6.7));
  vec3 peach=mix(vec3(.998,.913,.797),vec3(.999,.841,.728),u);
  float fibre=1.-smoothstep(.29,.63,max(texel.r,native.r));
  float face=smoothstep(.673,.874,texel.r);
  float visible=max(face,fibre);
  texel.rgb=mix(texel.rgb,mix(peach,native,fibre),visible*width);
  // The dark line in the first two strands is a continuation of the
  // painted fold across the lock. Recover the lock's own pencil edges.
  float top=fr_interval(d,2.91,7.52,2.09)*fr_interval(fpos.x,795.93,848.23,3.51);
  texel.rgb=mix(texel.rgb,native,top*fibre*smoothstep(.003,.169,shut));
  float v=fpos.y-178.;
  float temporal=953.04+.35*v+.00391*v*v;
  float axis=fr_interval(fpos.x,temporal,993.,1.48)*fr_interval(fpos.y,178.5,234.33,5.89);
  float inward=fpos.x-temporal;
  vec3 lock=fr_art(TEXTURE,fref,vec2(951.79+min(31.,inward),174.52));
  float scale=smoothstep(.019,.178,shut)*smoothstep(-.08,2.98,inward);
  float shade=1.-smoothstep(.009,.079,texel.g-texel.r);
  texel.rgb=mix(texel.rgb,lock,axis*scale*shade);
 }
""")
tips(618,1,(797.82,830.28,187.91,840.41,235.78,1.61,.968),
      (846.61,862.33,183.76,864.44,218.23,1.4,.943),
      (875.41,893.33,175.52,894.71,211.55,1.94,.957),
      (902.51,936.27,173.28,933.92,218.88,1.53,.96),gate='min(shut,fr_clearance)*smoothstep(.051,.323,shut)')

# NAR10B. Keep the warm face/cream highlight break. There are two
# narrow independent near-parallel pieces on the temporal end.
add(672,0,"""
 if(fpos.x>1150. && fpos.x<1188. && fpos.y>320. && fpos.y<364.) {
  float x=fpos.x-1121.8;
  float off=fpos.y-(323.31+.00522*x*x+.00004*x*x*x);
  float w=fr_interval(off,-2.54,4.77,2.44)*fr_interval(fpos.x,1155.57,1183.9,3.2);
  vec3 lit=mix(vec3(.999,.954,.857),vec3(.999,.965,.86),smoothstep(1158.,1183.,fpos.x));
  float gate=smoothstep(.691,.864,texel.r);
  texel.rgb=mix(texel.rgb,lit,w*gate*smoothstep(.137,.343,shut));
 }
""")
tips(672,0,(1099.51,1112.45,312.08,1104.23,339.91,.46,.978),
            (1131.4,1138.76,313.51,1138.95,337.62,.33,.982),gate='shut*smoothstep(.081,.372,shut)')
add(672,1,"""
 if(fpos.x>1267. && fpos.x<1378. && fpos.y>353. && fpos.y<416.) {
  float x=fpos.x-1287.6;
  float off=fpos.y-(369.36+.00623*x*x-.0000091*x*x*x);
  float w=fr_interval(off,-2.56,2.36,2.18)*fr_interval(fpos.x,1273.9,1374.,3.72);
  float skin=smoothstep(.688,.856,texel.r);
  vec3 tone=mix(vec3(.998,.906,.849),vec3(.998,.831,.819),smoothstep(1263.,1350.,fpos.x));
  texel.rgb=mix(texel.rgb,tone,w*skin*smoothstep(.084,.312,shut));
 }
""")
tips(672,1,(1324.34,1347.73,363.31,1310.34,389.84,.31,.93),
     (1367.41,1386.72,389.24,1354.44,407.14,.38,.94),gate='shut*smoothstep(.072,.347,shut)')

# YY_02. Project the unbroken thin shadow at the side of the nose.
# The brow and the ochre line on the other side are left exactly as drawn.
add(729,0,"""
 if(fpos.x>968. && fpos.x<992. && fpos.y>135. && fpos.y<184.) {
  float v=fpos.y-162.53;
  float rim=983.13-.02289*v*v;
  float u=fpos.x-rim;
  float visible=smoothstep(-.85,.08,u)*fr_interval(fpos.y,141.2,177.64,3.77);
  float belt=smoothstep(-2.79,-.56,u)*(1.-smoothstep(-.47,.16,u));
  vec3 actual=textureLod(TEXTURE,UV,0.).rgb;
  vec3 ochre=mix(vec3(.916,.69,.551),vec3(.754,.483,.315),smoothstep(-2.78,-.26,u));
  float hold=fr_interval(fpos.y,147.72,170.3,2.81);
  float gain=smoothstep(.005,.171,shut);
  texel.rgb=mix(texel.rgb,ochre,belt*hold*gain);
  texel.rgb=mix(texel.rgb,actual,visible*gain);
 }
""")
# AI_33A. The directional white light ends at the brown outer fringe.
add(992,0,"""
 if(fpos.x>1202. && fpos.x<1244. && fpos.y>259. && fpos.y<303.) {
  float x=fpos.x-1173.29;
  float dy=fpos.y-(259.84+.00739*x*x+.0000097*x*x*x);
  float width=fr_interval(dy,-2.93,2.61,2.27)*fr_interval(fpos.x,1208.56,1233.41,3.37);
  vec3 light=mix(vec3(1.,.961,.857),vec3(1.,.923,.869),smoothstep(-3.64,5.74,dy));
  float skin=smoothstep(.608,.819,texel.r);
  texel.rgb=mix(texel.rgb,light,width*skin*smoothstep(.069,.232,shut));
 }
""")
tips(992,1,(1315.94,1333.32,327.,1296.57,362.57,.62,.914),
             (1341.05,1359.26,323.71,1324.87,369.13,.78,.919),
             (1361.46,1384.94,340.65,1340.9,380.13,-.73,.96),
             (1374.75,1387.65,349.37,1364.71,380.5,.9,.97),
             (1387.22,1396.64,359.22,1374.1,382.31,.61,.93),gate='min(shut,fr_clearance)*smoothstep(.056,.329,shut)')

# MIS79. The white space in the original is a lit strand gap. Continue
# each narrow pencil stroke independently and keep the gap unpainted.
tips(1094,2,(1297.66,1304.9,206.4,1296.38,228.28,.78,.94),
      (1312.43,1319.26,206.12,1312.9,227.61,-.92,.97),
      (1326.35,1329.41,204.19,1325.53,227.56,.02,.973),
      (1337.32,1341.48,206.24,1340.56,231.11,-.19,.96),
      (1345.72,1364.69,206.66,1352.48,240.65,-.51,.956),gate='shut*smoothstep(.187,.516,shut)')
tips(1094,1,(752.33,766.72,373.51,744.44,391.6,.23,.951),
      (769.91,789.2,374.76,755.82,403.33,-.04,.942),
      (797.57,816.88,372.68,781.11,399.62,.08,.96),
      (807.47,823.55,375.54,793.92,400.57,.14,.935),gate='shut*smoothstep(.125,.411,shut)')


# Finish only the one- and two-pixel ink fragments between the tips.
# Each entry gives the measured tangent, the length and the incident
# colour at each end of the stroke. These are NOT the moving lashes.
def film(s,i,p0,p1,radius,tone1,tone2=None,turn=0.,phase=(.065,.271),gate='1.'):
 if tone2 is None:tone2=tone1
 lo=min(p0[0],p1[0])-radius-3.1;hi=max(p0[0],p1[0])+radius+3.1
 add(s,i,"""
  if(fpos.x>%.5f && fpos.x<%.5f) {
   vec2 v=%s;
   vec2 w=%s-v;
   float t=clamp(dot(fpos-v,w)/dot(w,w),.0,1.);
   vec2 q=v+w*t+vec2(0.,%.6f)*4.*t*(1.-t);
   float reach=1.-smoothstep(%.6f,%.6f,length(fpos-q));
   vec3 pigment=mix(%s,%s,t)/255.;
   float gate=smoothstep(%.5f,%.5f,shut)*reach*(%s);
   texel.rgb=mix(texel.rgb,pigment,gate);
  }"""%(lo,hi,vector(p0),vector(p1),turn,radius*.42,radius+1.12,vector(tone1),vector(tone2),*phase,gate))

# NAR10B. Film-size marks against very light skin remain resolvable
# under the story renderer's point-sampling mode.
film(672,0,(1163.7,333.96),(1178.74,343.35),1.56,(255,245,221),(255,246,221),-.84,gate='smoothstep(.48,.732,texel.r)')
film(672,1,(1275.48,373.57),(1292.72,370.79),1.62,(255,229,215),(255,228,213),-.36)
film(672,1,(1262.64,390.22),(1277.72,382.55),1.42,(255,234,213),(255,225,208),-.56,phase=(.124,.368))
film(672,1,(1307.23,373.05),(1315.52,374.12),1.69,(255,221,214),(255,220,211),.26)
film(672,1,(1363.99,404.33),(1372.93,413.21),1.52,(255,214,210),(255,213,210),-.43)
# MIS72. Follow the sharp neutral breaks at the ends of the fine blue locks.
film(1079,0,(754.23,229.8),(772.01,224.68),1.41,(255,225,212),(255,225,211),-1.32,gate='smoothstep(.644,.849,texel.r)')
film(1079,0,(792.67,229.81),(799.17,232.35),1.05,(255,226,212),(255,223,209),-.31,gate='smoothstep(.649,.858,texel.r)')
film(1079,1,(1147.9,117.57),(1163.12,109.7),1.54,(255,229,212),(255,230,211),-.21)
profile(1079,1,(1146.82,1156.41,71.02),(1141.84,1147.66,99.66),(1135.59,128.11),
        'smoothstep(.022,.225,shut)*max(smoothstep(.059,.302,shut),1.-smoothstep(.68,.9,t))',1.22,.919)
# MIS77. Extend the two short oblique tapers beside the near brow.
profile(1090,0,(405.04,422.58,255.44),(418.7,428.57,263.26),(438.73,278.48),
        'smoothstep(.026,.254,shut)*max(min(fr_clearance,1.),smoothstep(.322,.7,shut))',1.01,.936)
profile(1090,1,(489.84,499.71,177.81),(502.13,510.49,192.18),(523.96,208.74),
        'smoothstep(.107,.357,shut)*max(min(fr_clearance,1.),smoothstep(.441,.745,shut))',1.08,.886)

film(618,1,(836.52,202.76),(846.61,198.76),1.63,(255,239,221),(255,239,218),-.14,phase=(.03,.178),gate='smoothstep(.692,.877,texel.r)')
film(618,1,(866.71,191.93),(877.31,188.61),1.75,(255,228,208),(255,225,208),-.31,phase=(.041,.173),gate='smoothstep(.667,.86,texel.r)')
film(618,1,(895.77,185.8),(904.77,184.37),1.63,(255,221,202),(255,218,201),-.18,phase=(.044,.158),gate='smoothstep(.69,.861,texel.r)')
profile(618,1,(760.84,796.84,196.18),(772.27,805.53,212.79),(817.43,247.71),
        'smoothstep(.043,.282,shut)*max(fr_clearance,smoothstep(.382,.732,shut))',1.02,.916)
# The shadow along the outer lock lies in front of the endpoint of
# the lash. Preserve the shoulder line without moving the entire eye.
add(618,1,"""
 if(fpos.x>969. && fpos.x<1003. && fpos.y>187. && fpos.y<238.) {
  float t=fpos.y-178.;
  float axis=969.92+.341*t-.00169*t*t;
  float side=fr_interval(fpos.x-axis,-2.19,7.81,2.64)*fr_interval(fpos.y,194.66,228.93,5.31);
  vec3 tone=fr_art(TEXTURE,fref,vec2(968.26+fpos.x-axis,175.13));
  texel.rgb=mix(texel.rgb,tone,side*smoothstep(.021,.161,shut));
 }
""")
# In NAR01 the dark outer end of the moving lash meets two separate
# foreground strands. Keep the small triangular skin gap between them
# open exactly until the lash descends below the last tip.
for s in (652,653):
 add(s,0,"""
 if(fpos.x>747. && fpos.x<783. && fpos.y>428. && fpos.y<474.) {
  float d=fpos.y-423.;
  float l=747.19+.688*d-.00083*d*d;
  float r=757.37+.441*d-.00349*d*d;
  float left=764.58+.515*d-.00357*d*d;
  float right=775.48+.195*d-.00207*d*d;
  float a=fr_interval(fpos.x,l,r,1.10)*(1.-smoothstep(454.91,456.36,fpos.y));
  float b=fr_interval(fpos.x,left,right,1.01)*(1.-smoothstep(468.45,470.59,fpos.y));
  float wake=smoothstep(.006,.103,shut);
  float lower=min(469.3,446.74+44.23*shut);
  float mask=smoothstep(429.31,433.75,fpos.y)*(1.-smoothstep(lower-.36,lower+2.95,fpos.y));
  float gate=wake*mask*(1.-smoothstep(.606,.829,shut));
  float fin=459.07+1.06*(fpos.x-766.);
  float valley=fr_interval(fpos.x,min(r,767.51)-.36,left+.28,1.07);
  valley*=1.-smoothstep(fin-1.68,fin+1.31,fpos.y);
  vec3 skin=fr_art(TEXTURE,fref,vec2(779.73+.14*(fpos.x-769.),435.4));
  vec3 warm=fr_art(TEXTURE,fref,vec2(780.25,449.6));
  skin=mix(skin,warm,smoothstep(435.,458.,fpos.y));
  texel.rgb=mix(texel.rgb,skin,gate*valley);
  float shaft=max(a,b);
  vec3 guide=mix(vec3(.193,.144,.207),vec3(.232,.189,.263),a);
  guide*=.83+.17*smoothstep(.1,1.22,max(min(r-fpos.x,fpos.x-l),min(right-fpos.x,fpos.x-left)));
  texel.rgb=mix(texel.rgb,guide,shaft*gate);
  // The far lock already exists in the original painting below the last
  // red fold. Preserve that thickness and its AA where clearance ends.
  float down=fpos.y-449.;
  float outer=773.1+.395*down-.00648*down*down;
  float through=fr_interval(fpos.x,outer,781.5,1.28)*fr_interval(fpos.y,446.33,464.71,3.41);
  vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
  texel.rgb=mix(texel.rgb,raw,through*(1.-smoothstep(.537,.797,shut)));
 }
 """)
# Preserve the hand-inked eyebrow in the visible gap of HIY24B and the
# highlight as it narrows between the two strands at the opposite corner.
add(534,0,"""
 if(fpos.x>489. && fpos.x<517. && fpos.y>371. && fpos.y<403.) {
  float u=fpos.x-500.;
  float brow=386.52-.572*u+.0033*u*u;
  float height=1.-smoothstep(2.71,4.32,abs(fpos.y-brow));
  float keep=height*fr_interval(fpos.x,493.08,512.48,3.11);
  texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,keep);
 }
 if(fpos.x>553. && fpos.x<585. && fpos.y>370. && fpos.y<403.) {
  float u=fpos.y-380.;
  float l=557.51+1.034*u-.00573*u*u;
  float r=570.26+.77*u-.00381*u*u;
  float face=fr_interval(fpos.x,l,r,1.33)*fr_interval(fpos.y,374.8,396.98,3.45);
  float t=clamp((fpos.x-l)/max(.1,r-l),0.,1.);
  vec3 rose=fr_art(TEXTURE,fref,vec2(556.51,374.06));
  vec3 light=fr_art(TEXTURE,fref,vec2(569.11,382.44));
  vec3 soft=mix(rose,light,smoothstep(374.5,385.7,fpos.y-.71*t));
  vec3 edge=fr_art(TEXTURE,fref,vec2(575.19,382.47));
  soft=mix(soft,edge,.35*smoothstep(.69,.99,t));
  texel.rgb=mix(texel.rgb,soft,face*smoothstep(.023,.191,shut));
 }
""")
add(188,0,"""
 if(fpos.x>631. && fpos.x<657. && fpos.y>318. && fpos.y<337.) {
  float v=fpos.y-327.;
  float l=637.57+.413*v;
  float r=647.39+.616*v;
  float area=fr_interval(fpos.x,l,r,1.46)*(1.-smoothstep(1.91,4.21,abs(v+.033*(fpos.x-639.))));
  float along=clamp((fpos.x-l)/(r-l),0.,1.);
  vec3 tone=fr_art(TEXTURE,fref,vec2(637.53+4.57*along,321.51));
  texel.rgb=mix(texel.rgb,tone,area*smoothstep(.033,.145,shut));
 }
""")
# The detached rusty triangle in ASU55 is from the open eyelash on a
# pink shadow, not from the left lock. Its slant is opposite to the tip.
add(1111,1,"""
 if(fpos.x>1323. && fpos.x<1349. && fpos.y>404. && fpos.y<430.) {
  float d=fpos.y-415.;
  float centre=1334.7-.834*d+.022*d*d;
  float under=1342.95-.97*d;
  float span=1.-smoothstep(3.87,6.64,abs(fpos.x-centre));
  float safe=1.-smoothstep(under-1.54,under-.19,fpos.x);
  float film=span*safe*fr_interval(fpos.y,409.76,423.58,1.97);
  vec3 shade=fr_art(TEXTURE,fref,vec2(1330.52,411.28));
  vec3 tint=fr_art(TEXTURE,fref,vec2(1320.21,421.16));
  vec3 shell=mix(shade,tint,smoothstep(411.,420.4,fpos.y));
  texel.rgb=mix(texel.rgb,shell,film*smoothstep(.022,.151,shut));
 }
 if(fpos.x>1337. && fpos.x<1370. && fpos.y>520. && fpos.y<548.) {
  float u=fpos.x-1355.14;
  float v=fpos.y-538.22-.60*u;
  float mark=1.-smoothstep(.73,1.46,length(vec2(u/6.01,v/2.76)));
  vec3 skin=fr_art(TEXTURE,fref,vec2(1358.34+.23*u,544.12+.35*v));
  texel.rgb=mix(texel.rgb,skin,mark*smoothstep(.224,.468,shut));
 }
 if(fpos.x>1390. && fpos.x<1429. && fpos.y>486. && fpos.y<510.) {
  float d=fpos.y-496.;
  float left=1408.52-.913*d-.0132*d*d;
  float right=1425.71-.782*d-.0331*d*d;
  float wing=fr_interval(fpos.x,left,right,1.08)*fr_interval(fpos.y,489.24,504.36,2.91);
  float t=clamp((fpos.x-left)/max(.1,right-left),0.,1.);
  vec3 tip=fr_art(TEXTURE,fref,vec2(1422.42+8.77*t,486.03));
  tip*=.76+.24*smoothstep(.03,.21,t);
  float reveal=smoothstep(.29,.68,shut);
  texel.rgb=mix(texel.rgb,tip,wing*reveal);
 }
""")

# MIS51. The moving lash used to uncover a triangular tip of its old
# rust-colour ink in the blue side light before the early guide settled.
add(618,1,"""
 if(fpos.x>977. && fpos.x<1003. && fpos.y>198. && fpos.y<226.) {
  float d=fpos.y-214.;
  float dx=fpos.x-994.4-.287*d;
  float area=fr_interval(dx,-6.53,4.41,1.21)*fr_interval(fpos.y,205.8,220.06,2.19);
  float done=smoothstep(.012,.146,shut)*(1.-smoothstep(.326,.501,shut));
  float u=fpos.x-.223*d;
  vec3 top=fr_art(TEXTURE,fref,vec2(u-3.54,197.85));
  vec3 foot=fr_art(TEXTURE,fref,vec2(u+2.23,224.47));
  vec3 at=mix(top,foot,smoothstep(197.85,224.47,fpos.y));
  float join=fr_interval(dx,-4.61,3.68,2.09)*fr_interval(d,-3.08,4.38,2.33);
  float warm=smoothstep(.006,.061,texel.r-texel.b);
  texel.rgb=mix(texel.rgb,at,max(join,warm*area)*done);
 }
 if(fpos.x>801. && fpos.x<827. && fpos.y>203. && fpos.y<227.) {
  float d=fpos.y-216.12+.67*(fpos.x-811.73);
  float area=fr_interval(fpos.x,807.8,816.58,2.04)*fr_interval(d,-1.21,1.56,1.13);
  float pink=smoothstep(.17,.32,texel.r-texel.g);
  vec3 tint=fr_art(TEXTURE,fref,vec2(810.28+.25*(fpos.x-812.),211.9));
  texel.rgb=mix(texel.rgb,tint,area*pink*smoothstep(.011,.121,shut));
 }
 if(fpos.x>858. && fpos.x<912. && fpos.y>178. && fpos.y<199.) {
  float z=fpos.x-904.02;
  float off=fpos.y-185.62+.092*z-.0024*z*z;
  float left=fr_interval(fpos.x,867.01,876.47,2.78);
  float right=fr_interval(fpos.x,902.48,906.2,1.23);
  float line=fr_interval(off,-1.52,1.47,1.24);
  float red=smoothstep(.173,.29,texel.r-texel.g);
  vec3 warm=fr_art(TEXTURE,fref,vec2(mix(872.92,903.45,right),mix(186.49,181.38,right)));
  texel.rgb=mix(texel.rgb,warm,red*line*(left+right)*smoothstep(.012,.14,shut));
 }
""")
# MIS79. The narrow right lock remains a foreground layer, including its
# boundary over the moving stroke. The centre filament leans to the left.
add(1094,2,"""
 if(fpos.x>1355. && fpos.x<1376. && fpos.y>227. && fpos.y<269.) {
  float d=fpos.y-244.;
  float rim=1359.23+.014*d+.00524*d*d;
  float edge=smoothstep(rim-.92,rim+.56,fpos.x);
  float cap=fr_interval(fpos.y,235.32,264.24,2.11);
  vec3 native=textureLod(TEXTURE,UV,0.).rgb;
  texel.rgb=mix(texel.rgb,native,edge*cap);
 }
 if(fpos.x>1316. && fpos.x<1336. && fpos.y>202. && fpos.y<231.) {
  float d=fpos.y-212.;
  float centre=1326.64-.161*d+.0047*d*d;
  float span=1.51-.078*d;
  float hold=1.-smoothstep(span-.49,span+.83,abs(fpos.x-centre));
  float height=fr_interval(fpos.y,208.1,222.04,1.63);
  vec3 edge=fr_art(TEXTURE,fref,vec2(1327.+.7*(fpos.x-centre),208.73));
  float gain=smoothstep(.022,.171,shut);
  texel.rgb=mix(texel.rgb,edge,hold*height*gain);
 }
""")

# MIS51. The fork above the outer end of the fold remains visible in
# the clear gap between two bangs. Slide the upper fork off with the
# main line, carrying both the peach shadow and its slanted rim light
# along the axis of the original hair. Leave the foreground intact.
add(618,0,"""
 if(fpos.x>646. && fpos.x<672. && fpos.y>297. && fpos.y<308.) {
  float x=fpos.x-664.41;
  float track=302.03+.00968*x*x;
  float reach=1.-smoothstep(1.41,3.12,abs(fpos.y-track));
  float edge=fr_interval(fpos.x,649.78,668.24,1.58);
  float turn=mix(.589,.733,smoothstep(651.4,663.8,fpos.x));
  float along=297.43+(fpos.y-track)*.28;
  vec3 top=fr_art(TEXTURE,fref,vec2(fpos.x-turn*(fpos.y-along),along));
  float gap=smoothstep(.481,.702,texel.r)*smoothstep(.568,.867,top.r);
  texel.rgb=mix(texel.rgb,top,reach*edge*gap*smoothstep(.016,.128,shut));
 }
""")

# ARI01. The end of the crease forks across the unshaded area on the
# right of the red fringe. Work before the moving pen pass to keep that
# pen continuous where it first separates from the original short fork.
# The guide can restore a one-pixel edge from its two source banks.
# Return the same light only once the moving brush has gone past it.
add(185,0,"""
 if(fpos.x>603. && fpos.x<639. && fpos.y>=409. && fpos.y<=420.) {
  float a=fpos.x-624.6;
  float upper=411.54-.131*a+.0105*a*a;
  float low=414.89-.082*a+.00589*a*a;
  float ridge=1.-smoothstep(1.75,3.67,abs(fpos.y-upper));
  float wing=1.-smoothstep(1.92,3.91,abs(fpos.y-low));
  float gain=smoothstep(.13,.246,shut)*ridge*(1.-smoothstep(627.3,634.1,fpos.x));
  float delay=mix(.091,.46,smoothstep(605.6,636.,fpos.x));
  gain=max(gain,smoothstep(delay,delay+.109,shut)*wing);
  gain*=fr_interval(fpos.x,605.8,636.6,2.36)*fr_interval(fpos.y,410.25,418.62,1.44);
  vec3 light=fr_art(TEXTURE,fref,vec2(fpos.x,407.14+.11*(fpos.y-low)));
  light+=vec3(.009,.0065,.009)*smoothstep(410.1,418.3,fpos.y);
  texel.rgb=mix(texel.rgb,light,gain);
 }
""")
def edits(data,item):
 for name in ('paper','custom'):
  anchor='    vec2 axis = chart.zw;'
  data.append(item(name,{185},anchor,"""    if(iris_slot==185 && i==0) {
        vec2 ari_uv=(p-cg_sheet.xy)/cg_sheet.zw;
        vec2 face=ari_uv*vec2(1440.5627441,1080.)+vec2(239.218643,-.5);
        if(face.x>601. && face.x<640. && face.y>406. && face.y<422.) {
            float dx=face.x-624.6;
            float top=411.36-.131*dx+.0105*dx*dx;
            float low=414.75-.082*dx+.00589*dx*dx;
            float fork1=1.-smoothstep(1.37,2.98,abs(face.y-top));
            float fork2=1.-smoothstep(1.51,2.82,abs(face.y-low));
            fork1*=1.-smoothstep(627.35,632.8,face.x);
            fork2*=1.-smoothstep(631.8,639.1,face.x);
            float dxhair=face.x-(602.28+.817*(face.y-419.));
            float fringe=smoothstep(.18,2.17,dxhair)*smoothstep(601.72,604.7,face.x);
            float amount=max(fork1,fork2)*fringe*smoothstep(.025,.121,shut);
            vec2 ref=vec2(ari_uv.x,(407.64+.11*(face.y-low))/1080.);
            vec3 reflected=textureLod(plate,ref,0.).rgb;
            reflected+=vec3(.009,.0065,.009)*smoothstep(410.1,418.3,face.y);
            source=mix(source,reflected,amount);
        }
    }
"""+anchor))
 for name in ('soft_lids','paper','custom'):
  slots={s for (s,i) in faces if name in b.patterns[s]}
  anchor='void fragment() {'
  data.append(item(name,slots,anchor,helpers+'\n'+anchor))
  for s in sorted(slots):
   parts=[]
   for (slot,i),ops in faces.items():
    if slot!=s:continue
    parts.append(" if(iris_slot==%d && i==%d) {"%(s,i))
    height='1079.62769' if s in (1079,1090,1094) else '1080.'
    parts.append("  vec4 fref=vec4(1440.5627441,"+height+",-239.218643,.5);")
    parts.append("  vec2 fpos=UV*fref.xy-fref.zw;")
    parts.extend('  '+a for a in ops)
    parts.append(' }')
   block='\n'.join(parts)
   if name=='soft_lids':
    anchor='            texel.rgb = restore_tips(TEXTURE,texel.rgb,p,i,shut,fr_reveal);'
    data.append(item(name,{s},anchor,anchor+'\n'+block))
   else:
    anchor='if(iris_slot==981 && (i==1 || i==2)) {'
    data.append(item(name,{s},anchor,block+'\n                '+anchor))
