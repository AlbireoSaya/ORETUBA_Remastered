from inspect_eyes import *
def shaders(tag):
 out=W/tag/'project/motion/events';out.mkdir(parents=True,exist_ok=True)
 for fn in ('soft_lids.gdshader','paired.gdshader'):
  raw=(C/fn).read_text('utf8')
  if fn.startswith('soft'):
   raw=raw[:raw.index('vec3 source_tone(')]+(W/'soft.frag').read_text('utf8')+raw[raw.index('void fragment()'):]
  else:
   raw=raw.replace('uniform vec4 cg_crop;', 'uniform int iris_fringe = 0;\nuniform int iris_slot = 0;\nuniform vec4 cg_crop;')
   raw=raw.replace('smoothstep(.39,1.,t)','smoothstep(.255,.94,t)')
   raw=raw.replace('float lower=mix(curve.z+w*.75,curve.y,smoothstep(.255,.94,t));','''// Progressively follow the native lower contour while the iris closes.
 // Keep the paired painting at rest and preserve the near-side fringe.
 float lower=mix(curve.z+w*.75,curve.y,smoothstep(.255,.94,t));''')
   raw=raw.replace('gap*=1.-smoothstep(.84,.985,t);','''gap*=1.-smoothstep(.84,.985,t);
 // Pull the outer corners in along the last visible part of the sclera.
 if(iris_slot>=180 && iris_slot<=182 && i==1) {
  gap*=1.-smoothstep(.65,.83,t)*smoothstep(23.,33.,x);
 }
 if(iris_slot==1073 && i==1) {
  gap*=1.-smoothstep(.44,.84,t)*smoothstep(27.,48.,x);
 }''')
   raw=raw.replace('detail*=max(center,deposit);','''detail*=max(center,deposit);
 if(iris_slot==613 && i==0) {
  // Never translate the intersection between the still lock and the
  // donor lashes as a second lock. Only carry the donor lash inside it.
  vec2 sample_at=px+normal*shift;
  float edge_x=278.+.835*(sample_at.y-326.);
  float blend_in=smoothstep(edge_x-1.,edge_x+5.,sample_at.x);
  detail*=mix(blend_in,1.,smoothstep(.85,.995,t));
 }''')
   raw=raw.replace(' return result;\n}\nvoid fragment()', ''' if(iris_slot==613 && i==0) {
  // This short lock exists in the real closed painting and crosses the lash.
  float tip_x=278.+.835*(px.y-326.);
  float angle=1.-smoothstep(tip_x-1.,tip_x+3.,px.x);
  float wave=smoothstep(294.,308.,px.y)*(1.-smoothstep(336.,345.,px.y));
  float fringe=smoothstep(.08,.57,t)*wave*angle*(1.-smoothstep(303.+37.*t,311.+37.*t,px.y));
  result=mix(result,mix(base,closed.rgb,closed.a),fringe);
 }
 if(iris_slot==1073 && i==1) {
  float bare=smoothstep(.85,.98,base.r)*smoothstep(.84,.98,closed.r);
  result=mix(result,base,bare*smoothstep(.27,1.10,(y-curve.z)/w));
 }
 return result;
}
void fragment()''')
   raw=raw.replace('float sweep_band=1.-smoothstep(.54,1.05,abs(level));','float sweep_band=1.-smoothstep(.53,.95,abs(level));')
   raw=raw.replace('vec3 value=mix(exposed,ink_over,detail);','''// Roll a soft shadow under the moving original lashes. Only the exposed
 // surface is shaded. The native lower lid and iris keep their original UV.
 float shadeable=smoothstep(.55,.92,exposed.r)*(1.-gap)*tip;
 float penumbra=1.-smoothstep(.34,1.28,abs(level-.12));
 exposed-=vec3(.014,.048,.043)*shadeable*penumbra*smoothstep(.1,.43,t)*(1.-smoothstep(.76,1.,t));
 vec3 value=mix(exposed,ink_over,detail);''')
   assert 'iris_slot==613' in raw and 'iris_slot==1073' in raw
  if (out/fn).exists():
   if (out/fn).read_bytes()!=raw.encode():raise RuntimeError('refused to overwrite a frozen shader: '+str(out/fn))
  else:
   with (out/fn).open('xb') as f:f.write(raw.encode())
if __name__=='__main__':shaders(sys.argv[1])
