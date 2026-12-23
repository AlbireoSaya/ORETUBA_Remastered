"""Only local, measured foreground repairs, in the chart's native UV."""
from collections import defaultdict
import inventory as b
# Local coordinates are measured on the original 1,080-pixel fit.
# They are converted to UV, independent of the viewport and presentation.
spec={}
def face(slot,eye,x,y,ops,ambient=''):
 spec[slot,eye]=('%.7f,%.7f,%.7f,%.7f'%(1440.5627441,1079.62769 if slot in (1079,1090,1094) else 1080,x+.781357,y+.5),ops,ambient)
# In the highlights of NAR02 the old painted transition is close to
# white. A bright forehead and a warm lower bed are one continuous ramp.
glaze="""
  if(fpos.x>99. && fpos.x<184. && fpos.y>120. && fpos.y<180.) {
   float dx=fpos.x-130.;
   float level=fpos.y-(142.66+.0046*dx*dx);
   float zone=fr_interval(level,-8.94,8.79,6.17);
   zone*=fr_interval(fpos.x,103.6,iris_slot==654?171.4:178.3,3.71);
   vec3 high=fr_art(TEXTURE,fref,vec2(min(fpos.x,174.),126.5));
   vec3 down=mix(vec3(.997,.893,.865),vec3(.997,.964,.932),smoothstep(102.,141.,fpos.x));
   float z=smoothstep(-10.23,13.16,level);
   vec3 ramp=mix(high,down,z);
   float colour=smoothstep(.68,.92,texel.r);
   float late=smoothstep(.236,.503,shut);
   texel.rgb=mix(texel.rgb,ramp,zone*colour*late);
  }
"""
face(654,0,603,288,[
 ('tip',62.44,83.13,124.,72.43,179.48,-1.06,.97),
 ('tip',96.51,102.12,125.,101.8,163.6,-1.18,.97),
 ('tip',189.31,192.17,121.,165.4,161.65,.78,.99),
 ('tip',196.22,206.84,123.,169.06,174.37,.6,.96),
 ('clean',56.87,173.31,4.37,8.75,55.83,147.37,-.52,.432)
],glaze)
face(656,0,603,275,[
 ('tip',61.73,83.57,130.,73.71,179.34,-1.53,.95),
 ('tip',96.47,102.84,125.,100.73,164.7,-.87,.98),
 ('clean',172.68,154.64,9.38,7.52,161.27,130.47,.53,.385),
 ('tip',190.2,195.47,130.24,168.61,166.89,.73,.94),
 ('tip',198.26,209.84,129.,173.16,181.03,.84,.98),
 ('clean',190.47,179.67,4.46,7.43,186.67,147.72,-.12,.415)
],glaze)
face(658,0,414,228,[
 ('tip',74.1,87.13,114.,102.55,142.23,-.2,.99),
],"""
  if(fpos.x>106. && fpos.x<154. && fpos.y>119. && fpos.y<170.) {
   float y=fpos.y-128.;
   float edge=113.20+.941*y-.00635*y*y;
   float original=smoothstep(edge-3.17,edge-1.16,fpos.x);
   texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,original);
  }
  if(fpos.x>44.4 && fpos.x<90. && fpos.y>116.1 && fpos.y<156.) {
   float ridge=122.51+.0113*(fpos.x-92.)*(fpos.x-92.);
   float d=fpos.y-ridge;
   float gate=fr_interval(d,-1.57,3.4,3.9)*fr_interval(fpos.x,49.5,82.1,5.4);
   gate*=smoothstep(.74,.925,texel.r)*smoothstep(.63,.793,texel.g);
   vec3 warm=mix(vec3(.996,.957,.853),vec3(.991,.912,.819),smoothstep(-5.,7.5,d));
   texel.rgb=mix(texel.rgb,warm,gate*smoothstep(.145,.39,shut));
  }
""")
face(658,1,560,108,[
 ('tip',37.15,60.13,120.7,76.7,169.34,2.31,.97),
 ('tip',70.27,82.88,113.78,95.41,147.7,1.32,.93),
 ('tip',94.39,115.93,115.6,130.79,153.87,1.78,.88)
])
face(1090,1,226,81,[
 ('tip',32.3,61.42,99.0,68.48,131.27,.16,.91),
 ('tip',61.64,79.33,95.2,85.31,120.04,.46,.94),
 ('tip',87.1,90.04,98.8,95.2,112.1,.36,.97),
 ('tip',93.7,97.7,99.8,101.4,110.48,.35,.96),
 ('tip',97.52,106.3,94.5,113.56,115.8,-.21,.97),
 ('side',101.24,93.84,123.04,146.6,113.55,126.0,.38,10.1),
 ('side',118.53,135.9,130.68,166.9,124.39,153.8,-.17,5.8)
])
face(1079,0,432,91,[
 ('tip',31.69,54.62,151.,65.3,201.46,1.36,.96),
 ('tip',55.49,73.93,130.,84.24,168.97,1.32,.97),
 ('tip',99.44,111.07,124.72,110.48,155.41,.83,.98),
 ('tip',114.68,119.48,123.8,119.31,151.6,1.02,.99),
 ('tip',126.92,143.58,137.1,129.26,182.8,2.34,.94)
])
face(490,1,342,0,[
 ('tip',7.2,23.1,35.07,41.32,66.18,.42,.94),
 ('tip',25.6,39.82,45.1,51.82,58.8,1.71,.93),
 ('tip',33.11,59.41,29.51,66.8,47.2,2.46,.91),
 ('tip',63.5,80.6,27.53,85.16,41.63,1.05,.9)
])
face(534,0,207,275,[
 ('tip',81.85,103.8,96.71,125.76,128.44,.4,.94),
 ('tip',40.2,56.48,104.13,75.13,140.8,1.34,.93)
])
face(498,1,355,147,[
 ('tip',52.42,61.14,111.62,65.99,142.71,.7,.91),
 ('tip',99.,105.47,99.12,109.95,120.91,.45,.94),
 ('side',118.5,85.1,144.81,139.2,117.55,85.06,.6,12.42)
])
face(496,0,180,242,[
 ('clean',127.19,95.53,8.21,6.98,133.75,96.65,.45,.387),
 ('clean',129.97,99.51,6.87,6.23,134.81,102.78,.44,.4),
 ('clean',80.24,108.73,3.7,3.83,77.79,98.14,.46,.38),
 ('clean',47.61,134.12,2.58,4.37,54.19,130.93,.46,.36)
])
face(496,1,317,178,[
 ('tip',100.16,105.84,78.88,109.74,94.02,.62,.93),
 ('clean',111.04,95.47,3.67,5.28,102.1,87.91,.38,.38)
])
face(618,1,511,44,[
 ('tip',90.1,108.6,124.02,113.17,171.47,.53,.92),
 ('tip',126.19,142.54,122.51,141.95,164.58,.61,.94),
 ('tip',152.27,186.02,122.19,180.44,175.23,1.36,.95)
],"""
  if(fpos.x>38. && fpos.x<218. && fpos.y>120. && fpos.y<204.) {
   float x=fpos.x-183.;
   float ridge=139.35+.00263*x*x;
   float dy=fpos.y-ridge;
   float tape=fr_interval(dy,-2.29,2.26,2.1)*fr_interval(fpos.x,51.2,213.95,3.26);
   float tangent=.16+.387*(1.-smoothstep(62.,149.,fpos.x));
   vec3 pigment=fr_art(TEXTURE,fref,vec2(fpos.x-tangent*(dy+5.17),ridge-5.17));
   float fibre=1.-smoothstep(.39,.64,max(texel.r,pigment.r));
   texel.rgb=mix(texel.rgb,pigment,tape*fibre*smoothstep(.014,.181,shut));
  }
""")
face(1094,0,302,241,[
 ('clean',113.47,112.31,6.97,11.34,119.36,94.44,.51,.39)
])
face(1094,3,1146,175,[
 ('tip',60.9,72.3,84.6,40.79,99.66,1.36,.98),
 ('clean',99.32,104.47,5.47,6.33,100.7,94.24,.51,.44)
],"""
  if(fpos.x>46. && fpos.x<122.5 && fpos.y>85. && fpos.y<134.) {
   float u=fpos.x-67.;
   float ridge=95.67+.078*u+.0093*u*u;
   float band=fr_interval(fpos.y-ridge,-2.3,4.3,4.8);
   float support=fr_interval(fpos.x,52.5,118.,5.8);
   float strength=band*support*smoothstep(.156,.449,shut);
   strength*=smoothstep(.75,.945,texel.r)*smoothstep(.715,.95,texel.g);
   vec3 face=mix(vec3(.982,.894,.787),vec3(.995,.846,.731),smoothstep(75.,123.,fpos.x));
   texel.rgb=mix(texel.rgb,face,strength);
  }
""")

face(992,1,1002,239,[],"""
  if(fpos.x>110. && fpos.x<175. && fpos.y>149. && fpos.y<216.) {
   // A reflected white line separates the ochre side lock and its ink.
   // The naturally drawn diagonal continues under the moving corner.
   float y=fpos.y;
   float edge=130.35-.818*(y-194.);
   float d=fpos.x-edge;
   float cap=smoothstep(-1.1,1.03,d)*smoothstep(176.3,185.8,y);
   float contact=smoothstep(182.6,188.39,y)*(1.-smoothstep(192.04,196.28,y));
   float inside=1.-smoothstep(4.91,7.4,d);
   vec3 adjacent=fr_art(TEXTURE,fref,vec2(127.28+d,197.76));
   vec3 raw=textureLod(TEXTURE,UV,0.).rgb;
   vec3 panel=mix(raw,adjacent,inside*contact);
   texel.rgb=mix(texel.rgb,panel,cap*mix(smoothstep(.092,.36,shut),1.,smoothstep(4.8,7.,d)));
   // Continue the actual temple edge upwards. A shorter painted pen
   // stroke used to remain in the lit gap next to this hair.
   float tangent=145.13+.123*(y-165.);
   float band=fr_interval(fpos.x,138.24,tangent,1.6)*fr_interval(y,153.79,179.68,2.87);
   vec3 warm=mix(vec3(.923,.825,.758),vec3(.902,.786,.72),smoothstep(tangent-3.,tangent+.34,fpos.x));
   band*=fr_clearance*smoothstep(.141,.438,shut);
   texel.rgb=mix(texel.rgb,warm,band);
  }
""")
face(672,0,810,233,[],"""
  if(fpos.x>58. && fpos.x<142. && fpos.y>82. && fpos.y<129.) {
   float x=fpos.x-60.;
   float ridge=89.99+.00227*x*x+.0000352*x*x*x;
   float slope=.00454*x+.0001056*x*x;
   float d=fpos.y-ridge;
   float gap=fr_interval(d,-1.67,2.18+2.49*smoothstep(109.,123.,fpos.x),1.58)*fr_interval(fpos.x,60.95,132.56,1.99);
   // Two genuine hair outlines are narrower than the fold and nearly
   // vertical. Do not use a sample across either line.
   float first=fr_interval(fpos.x,83.98+.2*(fpos.y-92.),89.72,.87);
   float second=fr_interval(fpos.x,107.16+.4*(fpos.y-92.),110.01+.21*(fpos.y-92.),.81);
   float shade=1.-max(first,second);
   vec2 bank=vec2(fpos.x+.088*slope,ridge-4.46);
   vec3 col=fr_art(TEXTURE,fref,bank);
   vec3 high=fr_art(TEXTURE,fref,vec2(74.1,85.2));
   col=mix(high,col,smoothstep(.73,.96,col.g));
   float after=smoothstep(.068,.213,shut);
   texel.rgb=mix(texel.rgb,col,gap*shade*after);
  }
""")
face(188,0,285,216,[],"""
  if(fpos.x>79. && fpos.x<132. && fpos.y>100. && fpos.y<133.) {
   float x=fpos.x-123.;
   float ridge=111.33+.0077*x*x;
   float off=fpos.y-ridge;
   float glaze=fr_interval(off,-1.81,2.5,1.83)*fr_interval(fpos.x,84.9,111.41,2.17);
   vec3 pigment=fr_art(TEXTURE,fref,vec2(fpos.x-.62*(off+6.1),ridge-6.1));
   float ink=1.-smoothstep(.208,.413,max(pigment.g,texel.g));
   texel.rgb=mix(texel.rgb,pigment,ink*glaze*smoothstep(.062,.284,shut));
  }
  if(fpos.x>54. && fpos.x<113. && fpos.y>121. && fpos.y<172.) {
   float zone=fr_interval(fpos.x,61.,110.,3.5);
   zone*=fr_interval(fpos.y,151.-.56*(fpos.x-63.),174.-.61*(fpos.x-63.),2.74);
   vec3 orig=textureLod(TEXTURE,UV,0.).rgb;
   float moved=1.-smoothstep(.004,.183,fr_clearance);
   float stationary=smoothstep(.065,.17,texel.r)*(1.-smoothstep(.25,.39,texel.r));
   texel.rgb=mix(texel.rgb,orig,zone*moved*stationary*(1.-smoothstep(.17,.38,shut)));
  }
""")

# Fine position corrections follow each drawing's own incident light.
face(992,0,859,140,[],"""
  if(fpos.x>104. && fpos.x<138. && fpos.y>119. && fpos.y<158.) {
   float x=fpos.x-75.;
   float ridge=120.61+.00723*x*x+.0000156*x*x*x;
   float dist=fpos.y-ridge;
   float reach=fr_interval(fpos.x,108.67,133.1,3.93)*fr_interval(dist,-3.12,4.86,3.31);
   vec3 daylight=fr_art(TEXTURE,fref,vec2(fpos.x,ridge-6.63));
   vec3 peach=mix(vec3(1.,.905,.846),vec3(.999,.939,.855),smoothstep(107.,129.,fpos.x));
   vec3 tone=mix(daylight,peach,smoothstep(-6.68,5.91,dist));
   reach*=smoothstep(.81,.94,daylight.g)*smoothstep(.779,.921,texel.g);
   texel.rgb=mix(texel.rgb,tone,reach*smoothstep(.091,.31,shut));
  }
""")
face(672,1,981,254,[],"""
  // A separate short stroke is visible between the forward locks.
  if(fpos.x>45. && fpos.x<99. && fpos.y>108. && fpos.y<127.) {
   float dx=fpos.x-69.;
   float ridge=115.32+.00604*dx*dx;
   float off=fpos.y-ridge;
   float strip=fr_interval(off,-1.91,1.65,1.58)*fr_interval(fpos.x,51.,94.44,2.03);
   vec3 prior=fr_art(TEXTURE,fref,vec2(fpos.x+.81*(off+4.79),ridge-4.79));
   float strand=1.-smoothstep(.185,.41,min(prior.g,texel.g));
   vec3 face=mix(vec3(.982,.862,.839),vec3(.996,.897,.874),smoothstep(50.,90.,fpos.x));
   vec3 lift=mix(face,prior,strand);
   float sup=strip*smoothstep(.049,.207,shut);
   texel.rgb=mix(texel.rgb,lift,sup);
  }
""")
face(618,0,286,183,[],"""
  if(fpos.x>62. && fpos.x<144. && fpos.y>105. && fpos.y<155.) {
   float x=fpos.x-132.;
   float ridge=122.61-.086*x+.00445*x*x;
   float err=fpos.y-ridge;
   float a=fr_interval(err,-4.26,5.38,3.93)*fr_interval(fpos.x,70.17,104.5,5.12);
   vec3 light=fr_art(TEXTURE,fref,vec2(fpos.x,ridge-8.2));
   vec3 down=mix(vec3(1.,.843,.739),vec3(1.,.881,.787),smoothstep(70.,108.,fpos.x));
   vec3 gradual=mix(light,down,smoothstep(-7.92,8.44,err));
   a*=smoothstep(.816,.929,texel.r)*smoothstep(.711,.856,texel.g);
   texel.rgb=mix(texel.rgb,gradual,a*smoothstep(.12,.411,shut));
  }
""")
def vector(a):
 return 'vec%d('%len(a)+','.join(str(float(x)) for x in a)+')'
def post(slot):
 result=[]
 for (s,i),(numbers,ops,extra) in spec.items():
  if s!=slot:continue
  result.append(' if(iris_slot==%d && i==%d) {'%(s,i))
  result.append('  vec4 fref=vec4('+numbers+');')
  result.append('  vec2 fpos=UV*fref.xy-fref.zw;')
  if extra:result.append(extra)
  for name,*a in ops:
   assert name in ['tip','side','clean'] and len(a)==(7 if name=='tip' else 8)
   phase='min(shut,fr_clearance)' if name=='tip' and s in (490,534,618,1079,1090) else 'shut'
   if s==658 and name=='tip':phase='min(shut,fr_reveal)'
   result.append('  texel.rgb=fr_'+('temple' if name=='side' else name)+'(TEXTURE,fref,fpos,texel.rgb,'+phase+','+vector(a[:-4])+','+vector(a[-4:])+');')
  result.append(' }')
 return '\n'.join(result)
def append(data,item):
 helper=(b.HERE/'fringes.gdshader.inc').read_text(encoding='utf-8')
 for name in ['soft_lids','paper','custom']:
  slots={s for s,i in spec if name in b.patterns[s]}
  anchor='void fragment() {'
  data.append(item(name,slots,anchor,helper+'\n'+anchor))
  if name in ('paper','custom'):
   limited=slots&{188,490,534,618,992,1079,1090}
   anchor='vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut) {'
   data.append(item(name,limited,anchor,anchor.replace('float shut) {','float shut, out float fr_clear) {')+'\n    fr_clear=1.;'))
   anchor='                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);'
   data.append(item(name,limited,anchor,'                float fr_clearance=1.;\n'+anchor.replace('i,shut);','i,shut,fr_clearance);')))
   anchor='    float radius=max(.23,.5*width);'
   data.append(item(name,limited,anchor,anchor+"""
    if(iris_slot==490||iris_slot==534||iris_slot==618||iris_slot==1079||iris_slot==1090) {
        fr_clear=smoothstep(radius+.26*aa,radius+1.66*aa,center-y);
        fr_clear=max(fr_clear,smoothstep(.57,.87,shut));
    }
    if((iris_slot==188 && i==0)||(iris_slot==618 && i==1)||(iris_slot==992 && i==1)) {
        fr_clear=smoothstep(radius+.44*aa,radius+2.16*aa,center-y);
    }"""))
   anchor='        result=mix(result,bridge,front);'
   data.append(item(name,{188,618},anchor,"""        if((iris_slot==618 && i==1)||(iris_slot==188 && i==0)) {
            front*=fr_clear;
        }
"""+anchor))
   anchor='        result=mix(result,pigment.rgb,lock*smoothstep(.0,.125,shut));'
   data.append(item(name,{618},anchor,"""        if(iris_slot==618 && i==1) {
            lock*=fr_clear;
        }
"""+anchor))
  for s in sorted(slots):
   anchor='if(iris_slot==981 && (i==1 || i==2)) {'
   if name=='soft_lids':
    anchor='            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut,fr_reveal);'
    after=anchor+'\n'+post(s)
   else:
    after=post(s)+'\n                '+anchor
   data.append(item(name,{s},anchor,after))
