"""Small eye-only shader substitutions on rev12. Keep the final fold anchor."""
from reference import *


def edits():
    result=[]
    def add(slots,names,anchor,new):
        assert set(slots)<=set(selected) and anchor!=new
        files=[n+'.gdshader' for n in names]
        for file in files:
            assert payload(file).decode().count(anchor)==1
        result.append(dict(slots=slots,files=files,before=anchor,after=new))
    # Expose the pointed continuation only behind the trailing edge of the
    # moving ink. Do not replace the complete moving lash with a dark patch.
    anchor='        result=mix(result,bridge,front);'
    from restore import add_program
    for names,slots in [(['basic'],[933,977,1068]),(['paper'],[776,777,935,996,997]),(['custom'],[776,777,996])]:
        add_program(add,names,slots)
        test='||'.join(f'iris_slot=={s}' for s in slots)
        stage='''        if(%s) {
            float tip_depth=(y-center)/max(.001,weight);
            float uncovered=1.-smoothstep(-1.08,-.28,tip_depth);
            float hair_value=max(pigment.r,pigment.g);
            float fibre=1.-smoothstep(.39,.80,hair_value);
            // The reflected rim on the auburn locks is lighter than the core.
            if(iris_slot==996||iris_slot==997) {
                fibre=max(fibre,(1.-smoothstep(.58,.77,pigment.g))*(1.-smoothstep(.85,.986,pigment.r)));
            }
            front=fibre*uncovered*(1.-smoothstep(.46,.82,depth));
            bridge=pigment.rgb;
        }
'''%test
        add(slots,names,anchor,stage+anchor)
    anchor='    vec3 result=mix(source,skin,cover);'
    add([977],['basic'],anchor,'''    if(iris_slot==977) {
        // Both far eyes meet an almost vertical side lock. Taper the
        // exposed white against it as the moving rim overtakes the corner.
        float lateral=smoothstep(.57,.95,outer);
        float joining=smoothstep(.116,.396,shut);
        float lip=(y-center-radius)/max(.01,weight);
        float trim=joining*lateral*smoothstep(-.3,.46,lip);
        cover=max(cover,trim);
    }
'''+anchor)
    anchor=' result=mix(result,fill.rgb,fringe);'
    add_program(add,['soft_lids'],[994,1070])
    add([994,1070],['soft_lids'],anchor,''' if(iris_slot==994 || iris_slot==1070) {
  float edge_lift=1.-smoothstep(-1.04,-.34,(y-center)/w);
  float hair_value=1.-smoothstep(.46,.80,max(fill.r,fill.g));
  if(iris_slot==994) {
   hair_value=max(hair_value,(1.-smoothstep(.64,.815,fill.g))*smoothstep(-.062,.014,fill.b-fill.g));
  }
  fringe=hair_value*edge_lift*(1.-smoothstep(.27,.68,(y-top)/max(w,low-top)));
 }
'''+anchor)
    return result
