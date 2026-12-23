from pathlib import Path
import struct,hashlib,json,sys,re
assert __debug__ and sys.dont_write_bytecode
P=Path(__file__).resolve().parent
R=next(q for q in P.parents if (q/'Galgame.md').is_file())
E='motion/events/'
pck=R/'临时/Wingless-PortraitReuse-20261220/release2/portrait02/Wingless.pck'
def sha(raw):return hashlib.sha256(raw).hexdigest()
seal='09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
assert sha(pck.read_bytes())==seal
def sources():
 with pck.open('rb')as f:
  header=f.read(112);assert header[:4]==b'GDPC'
  f.seek(struct.unpack_from('<Q',header,32)[0])
  for _ in range(struct.unpack('<I',f.read(4))[0]):
   name=f.read(struct.unpack('<I',f.read(4))[0]).rstrip(b'\0').decode()
   off,n,digest,flags=struct.unpack('<QQ16sI',f.read(36))
   if name in {E+t+'.gdshader'for t in ['basic','custom','paper']}:
    ix=f.tell();f.seek(off+112);raw=f.read(n);f.seek(ix)
    assert not flags and hashlib.md5(raw).digest()==digest
    yield name,raw
def change(original,key):
 count=2 if key.endswith('/paper.gdshader')else 1
 s=original.decode()
 def sub(before,after,n=count):
  nonlocal s
  assert s.count(before)==n,(key,before,s.count(before))
  s=s.replace(before,after)
 if key.endswith('/basic.gdshader'):
  # The steep outer canthus of this eye bends back through one painted strand.
  # Use a fixed axis for the taper and a one-to-one source abscissa. Never
  # magnify the narrow tip back over several dark and pale bands of the root.
  sub("float t = clamp((root+.045*width)/max(.5,extent),0.,1.);",
      """vec2 eye_home=texelFetch(cg_lookup,ivec2(i,5),0).xy;
        bool outer_lock=abs(knot.x-47.48)<.06 && abs(knot.y-77.52)<.06
            && abs(knot.z-77.52)<.06 && abs(knot.w-32.856)<.06
            && distance(eye_home,vec2(246.,195.))<.05;
        float strand_depth=root;
        if(outer_lock) {
            float root_chord=mix(-31.65,-7.47,clamp((pt.x-knot.x)/(knot.y-knot.x),0.,1.));
            strand_depth=pt.y-root_chord;
        }
        float t = clamp((strand_depth+.045*width)/max(.5,extent),0.,1.);""",1)
  sub("float top = contour_at(sx,i).x;",
      """if(outer_lock) { sx=clamp(pt.x,knot.x,knot.y); }
        float top = contour_at(sx,i).x;""",1)
  sub("tone *= 1.-.074*(1.-smoothstep(.0,1.25,rim));",
      """if(outer_lock) { tone=mix(tone,dye,.72*smoothstep(.02,.83,t)); }
        tone *= 1.-.074*(1.-smoothstep(.0,1.25,rim));""",1)
 if not key.endswith('/paper.gdshader'):
  mask="""
    // Identity and coordinates are in the original calibrated eye chart.
    // Heal only the stationary, very thin remainder outside the moving lid.
    vec2 home_xy=texelFetch(cg_lookup,ivec2(i,5),0).xy;
    float remnant=0.;
    vec3 tint=texelFetch(cg_lookup,ivec2(i,11),0).rgb;
"""
  if key.endswith('/custom.gdshader'):
   mask+="""
    if(distance(home_xy,vec2(478.5,177.5))<.06 && abs(b.x+54.)<.06 && abs(b.y-46.)<.06) {
        // XX_67, eye 3. The outer sclera extends beyond the last two columns.
        float t=clamp((diff.y+31.)/44.,0.,1.);
        float rim_x=31.+30.*t-6.2*t*t;
        float arc=1.-smoothstep(3.1,5.9,abs(diff.x-rim_x));
        remnant=arc*smoothstep(-34.,-29.,diff.y)*(1.-smoothstep(14.,18.,diff.y));
        tint=nearby_ink(plate,vec2(49.,31.),i);
    }
"""
  else:
   mask+="""
    if(distance(home_xy,vec2(221.5,158.5))<.06 && abs(b.x+44.)<.06 && abs(b.y-45.)<.06) {
        // HIY14, eye 2. Leave the painted lock above the inner corner in place.
        float t=clamp((diff.y-1.)/21.,0.,1.);
        float rim_x=-43.25-8.*t+11.1*t*t;
        float arc=1.-smoothstep(3.45,5.7,abs(diff.x-rim_x));
        arc*=smoothstep(-.6,3.2,diff.y)*(1.-smoothstep(20.2,23.1,diff.y));
        float speck=1.-smoothstep(2.2,4.6,length(diff-vec2(-15.6,44.1)));
        remnant=max(arc,speck);
        tint=mix(nearby_ink(plate,vec2(-39.,17.),i),nearby_ink(plate,vec2(-34.,41.),i),speck);
    }
    if(distance(home_xy,vec2(470.32058,151.03448))<.07 && abs(b.x+142.)<.06 && abs(b.y-137.2)<.06) {
        // HIY71, eye 2. Only a bright antialias halo and the separate canthus.
        float h=point.y-contour_at(point.x,i).x;
        float inner=smoothstep(-151.,-143.,point.x)*(1.-smoothstep(-123.,-104.,point.x));
        float pale=smoothstep(.895,.944,source.g)*smoothstep(.953,.998,source.r);
        float rim=smoothstep(-10.,-5.8,h)*(1.-smoothstep(.3,4.,h));
        float outer=smoothstep(-117.,-99.,point.x)*(1.-smoothstep(133.,137.,point.x));
        remnant=rim*max(inner,pale*outer);
        tint+=vec3(0.,.004,.010);
    }
"""
  mask+="""
    if(remnant>0.) {
        source=mix(source,tint,remnant*smoothstep(.069,.247,shut));
    }
"""
  sub("float u = (point.x-b.x)/(b.y-b.x);",mask+"    float u = (point.x-b.x)/(b.y-b.x);",1)
 # Finish the lower lid under the lash, not a sliver below its edge.
 sub("float available=1.73*slit.z*(1.-smoothstep(.0,.923,shut));",
     """float available=1.73*slit.z*(1.-smoothstep(.0,.923,shut));
        available*=1.-smoothstep(.655,.795,shut);""")
 sub("float recess=smoothstep(.651,.827,shut)*2.1*feather;",
     "float recess=smoothstep(.651,.795,shut)*2.1*feather;")
 # Cover the vacated band right up to the core, not to the bottom of the
 # antialiased ink. Only the ink edge may attenuate the underlying iris.
 sub("float top = 1.-smoothstep(center+width*.5-aa,center+width*.5+aa,y);",
     """// Keep the skin/iris seam inside the opaque core, even on an oblique face.
    float core_aa=min(aa,max(.24,width*.27));
    float top = 1.-smoothstep(center-core_aa,center+core_aa,y);""")
 s,n=re.subn(r'    if \(tracked && shut<\.158\) \{.+?\n    \}\n\s*float cover = max\(top,bottom\);',
 """    // The uncovered iris always samples its original UV. Only lash ink travels.
    float cover = max(top,bottom);""",s,flags=re.S)
 assert n==count,(key,n)
 sub("float strength = smoothstep(.0,.155,shut)*side",
     """// The narrow canthus loses its original ink only once the new tip reaches it.
    float tip_release=smoothstep(.0,.075+.34*smoothstep(.75,.99,wing),shut);
    float strength = tip_release*side""")
 sub("float fine_pen=mix(rim,.47*nib,smoothstep(.58,.751,shut));","float fine_pen=rim*(1.-smoothstep(.51,.70,shut));")
 sub("float crease = (1.-smoothstep(.35,1.85,abs(y-center+weight*1.54)))*(1.-smoothstep(.54,.89,wing));","float crease = 0.;")
 # Retain native colour and thickness variation inside the moving stroke.
 # Avoid the original white/iris outside the measured upper eyelash.
 sub("vec3 line_colour=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,.60)),i);",
 """float band_t=clamp(.54+.54*(y-center)/max(1.,width),.25,.81);
        vec3 line_colour=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,.56)),i);
        vec3 moving_detail=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,band_t)),i);
        line_colour+=.38*clamp(moving_detail-line_colour,vec3(-.044),vec3(.044));""",1)
 sub("vec3 pigment=mix(ink,line_colour,confidence*(.45+.22*tip));",
     "vec3 pigment=mix(ink,line_colour,confidence*(.76-.15*close));",1)
 if not key.endswith('/basic.gdshader'):
  sub("vec3 pigment=mix(ink,line_colour,confidence*(.76-.15*close));",
      """vec3 pigment=mix(ink,line_colour,confidence*(.76-.15*close));
        if(finish_code==6) {
            // One slanted lash crosses a much lighter painted lock and a black brow.
            // Sample only the measured ink range so the lock cannot travel in the lash.
            vec3 dark=clamp(line_colour,vec3(.005),vec3(.051,.033,.037));
            pigment=mix(dark,ink,.16+.36*tip);
        }""",1)
 if count==2:
  sub("out_rgb = mix(out_rgb,ink,lash*strength);",
      """float band_t=clamp(.54+.54*(y-center)/max(1.,width),.25,.81);
    vec3 native_lash=nearby_ink(plate,vec2(clamp(point.x,b.x,b.y),mix(curve.x,curve.y,.56)),i);
    vec3 moving_detail=nearby_ink(plate,vec2(clamp(point.x,b.x,b.y),mix(curve.x,curve.y,band_t)),i);
    native_lash+=.38*clamp(moving_detail-native_lash,vec3(-.044),vec3(.044));
    float ink_weight=1.-smoothstep(.26,.53,max(max(native_lash.r,native_lash.g),native_lash.b));
    out_rgb=mix(out_rgb,mix(ink,native_lash,.66*ink_weight),lash*strength);""",1)
 assert 'y-dy)'not in s and 'shut<.158'not in s
 assert original.decode().split('void vertex()')[0]==s.split('void vertex()')[0]
 return s.encode()
def build(save=False):
 files=[]
 for k,old in sources():
  new=change(old,k);f=P/'project'/k
  if save:
   f.parent.mkdir(parents=True,exist_ok=True)
   with f.open('xb')as g:g.write(new)
  assert new==f.read_bytes()
  files.append(dict(path=k,base=sha(old),sha=sha(new)))
 assert len(files)==3
 blob=(json.dumps(dict(pack=seal,files=files),indent=1)+'\n').encode()
 if save:
  with (P/'manifest.json').open('xb')as g:g.write(blob)
 assert blob==(P/'manifest.json').read_bytes()
 print(sha(blob))
if __name__=='__main__':build(sys.argv[1:]==['--make'])
