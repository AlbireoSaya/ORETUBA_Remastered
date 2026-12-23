"""r07 reuses prior samples only if its exact new five-slot predicate evaluates false on the card."""
from pathlib import Path
import sys
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
import coverage_v3 as c
six=c.unpack('eyelids06')
assert six['pin']=='5d7d822f1c1188c09c3ac387e0e9c8f339f2cfd7f6d22ede6dcbd70212a243c3'
prior=c.unchanged_path
def decision(a,b,shader,p):
 if a[shader]==b[shader]:return 'identical_shader'
 link=prior(a,six,shader,p)
 if not link:return None
 if six[shader]==b[shader]:return link
 if shader not in (c.E+'basic.gdshader',c.E+'custom.gdshader',c.E+'paper.gdshader'):return None
 slot=p.get('iris_slot')
 if not isinstance(slot,int) or slot<=0 or slot in {546,547,550,552,1071}:return None
 original=b'    if(!donor){result=mix(result,source,same*below*smoothstep(.64,.92,depth));}'
 revised=b'''    // These five patches already contain the painted blush down to the
    // outer edge. Mixing in the open drawing would reintroduce old nibs.
    bool baked_cheek=iris_slot==546||iris_slot==547||iris_slot==550||iris_slot==552||iris_slot==1071;
    if(!donor&&!baked_cheek){result=mix(result,source,same*below*smoothstep(.64,.92,depth));}'''
 if six[shader].count(original)!=1 or six[shader].replace(original,revised)!=b[shader]:return None
 if b'_mat.set_shader_parameter(&"iris_slot", int(card.get("iris_slot",0)))' not in six[c.E+'surface.gd']:return None
 return link+' / 07_baked_cheek_false_'+str(slot)
if __name__=='__main__':
 c.unchanged_path=decision
 c.main()
