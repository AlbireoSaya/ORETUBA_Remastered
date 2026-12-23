"""Native lash pairs. Protect the outer locks and the live cheek on the new seven only."""
import source as b

def apply(out):
    key=b.PREFIX+'paired.gdshader'
    src=out[key].decode()
    def insert(old,tail):
        nonlocal src
        assert src.count(old)==1
        src=src.replace(old,old+tail)
    insert('float detail=tip*sweep_band*swept.a;', '''
 if(iris_slot==912 || iris_slot==914 || iris_slot==915) {
  // The donor has a dark bang in front of the outer lash. Never transport
  // that bang as an extra section of the moving lash.
  vec2 sample_at=px+normal*shift;
  float side=i==0?smoothstep(573.9,579.1,sample_at.x):1.-smoothstep(676.9,681.4,sample_at.x);
  detail*=mix(side,1.,smoothstep(.835,.972,t));
 }
 if(iris_slot==616 || iris_slot==769 || iris_slot==771 || iris_slot==772) {
  float ink_gate=smoothstep(-.54,.045,level);
  float leading_edge=(1.-smoothstep(-1.18,-.13,level));
  detail*=1.-.26*leading_edge*(1.-smoothstep(.71,.962,t));
 }'''.replace('  float ink_gate=smoothstep(-.54,.045,level);\n',''))
    insert('float remove=fit*stationary*smoothstep(.01,.19*w,shift);','''
 if(iris_slot==912 || iris_slot==914 || iris_slot==915) {
  // Use the donor's dark temple pixels in place. The source's real fringe
  // emerges gradually, rather than against a straight eraser edge.
  float turn_side=i==0?1.-smoothstep(574.1,578.0,px.x):smoothstep(677.,681.8,px.x);
  remove*=1.-turn_side;
 }''')
    new='''
 if(iris_slot==616 || iris_slot==769 || iris_slot==771 || iris_slot==772 || iris_slot==912 || iris_slot==914 || iris_slot==915) {
  // Return from the eyelid paint to the original rosy cheek. Outside the
  // near-black stroke, the donor's glint and blush are not part of the blink.
  float inside=1.;
  float edge_y=1000.;
  if(iris_slot==616) {
   // The diagonal lower lash in the base must vanish completely.
   vec2 tail=vec2(141.1,195.1);
   float ridge=(px.x-tail.x)+.91*(px.y-tail.y);
   float cover=smoothstep(-1.,1.3,ridge)*(1.-smoothstep(1.31,4.8,ridge));
   cover*=smoothstep(132.,138.,px.x)*(1.-smoothstep(149.,155.,px.x));
   result=mix(result,closed.rgb,cover*closed.a*smoothstep(.18,.64,t));
  }
  if(iris_slot==769 || iris_slot==771 || iris_slot==772) {
   if(i==0) {
    edge_y=(iris_slot==772?162.6:165.5)+.127*(px.x-519.);
    float glint=1.-smoothstep(1.16,2.84,length(px-vec2(502.,161.9)));
    vec3 tone=from_patch(vec2(505.6,161.6)).rgb;
    result=mix(result,tone,glint*smoothstep(.268,.6,t));
   } else {
    edge_y=182.6+.238*(px.x-589.);
    float glint=1.-smoothstep(1.57,3.28,length(px-vec2(587.,180.8)));
    vec3 tone=from_patch(vec2(582.4,179.8)).rgb;
    result=mix(result,tone,glint*smoothstep(.298,.74,t));
   }
  }
  if(iris_slot==912 || iris_slot==914 || iris_slot==915) {
   if(i==0) {
    // Keep the temple strand contiguous all the way to its actual point.
    float tip_x=576.32-.072*(px.y-154.);
    float side=1.-smoothstep(tip_x-.84,tip_x+1.48,px.x);
    float cap=1.-smoothstep(161.76,167.11,px.y);
    float strand=smoothstep(.042,.48,t)*side*cap;
    result=mix(result,mix(base,closed.rgb,closed.a),strand);
    edge_y=(iris_slot==912?176.9:(iris_slot==914?180.9:184.1))+.26*(px.x-595.);
    edge_y=max(175.2,edge_y);
   } else {
    float hair_edge=687.92-.116*max(0.,px.y-180.)-.667*max(0.,px.y-196.);
    float stop=smoothstep(hair_edge-1.52,hair_edge+.31,px.x);
    float onhair=smoothstep(.017,.37,t)*stop;
    result=mix(result,mix(base,closed.rgb,closed.a),onhair);
    edge_y=(iris_slot==912?201.6:(iris_slot==914?205.9:209.8))+.386*(px.x-673.);
    edge_y=max(edge_y,190.7);
   }
  }
  float skin_pixel=smoothstep(.825,.958,base.r)*smoothstep(.015,.062,base.r-base.b);
  float retain=smoothstep(edge_y-3.6,edge_y+2.3,px.y);
  float tone_shift=smoothstep(.662,.806,result.r);
  float point_light=smoothstep(.906,.993,min(base.g,base.b))*smoothstep(edge_y-.42,edge_y+1.46,px.y);
  inside=1.-max(point_light,skin_pixel*retain)*tone_shift;
  result=mix(base,result,inside);
 }
'''
    assert src.count(' return result;\n}')==1
    out[key]=src.replace(' return result;\n}',new+' return result;\n}').encode()
