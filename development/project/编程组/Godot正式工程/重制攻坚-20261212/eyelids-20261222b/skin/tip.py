"""Keep the original cheek and its shadow under the moving AI_06 lashes."""
from pathlib import Path
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas import ROOT, TEMP, ORIGINAL, digest, read, write, frozen

PARENT='r11'
REV=sys.argv[1] if len(sys.argv)>1 else 'r13'
PROOF='526a2f640bf309f5657e0e05f38308f471f922f5c24d3f0e87429dccfb9ea2aa'
ANCHOR=' vec3 result=mix(now,mix(base,rest,closed.a),smoothstep(.942,1.,t));'
ADDITION=""" if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
  float d_crest=px.y-341.03+.231*(px.x-251.);
  float cone=smoothstep(241.,248.,px.x)*(1.-smoothstep(260.,270.,px.x));
  cone*=smoothstep(-6.6,-2.3,d_crest)*(1.-smoothstep(2.69,5.03,d_crest));
  float rose=smoothstep(.015,.076,base.g-base.b)*smoothstep(.814,.933,base.g);
  float common=(1.-smoothstep(.012,.044,distance(base,closed.rgb)));
  common*=smoothstep(.81,.956,base.r)*smoothstep(.72,.79,base.g);
  float clear_skin=smoothstep(.859,1.163,level)*smoothstep(.732,.847,result.g);
  float passing=smoothstep(.179,.478,t)*(1.-smoothstep(.688,.92,t));
  result=mix(result,base,.946*cone*max(rose,common)*clear_skin*passing);
 }"""
WING=""" if((iris_slot==180||iris_slot==181||iris_slot==182) && i==0) {
  float wing_window=smoothstep(314.5,321.1,px.x)*(1.-smoothstep(331.,334.8,px.x));
  wing_window*=smoothstep(270.1,275.8,px.y)*(1.-smoothstep(298.2,303.45,px.y));
  float warm=smoothstep(.034,.083,base.g-base.b)*smoothstep(.883,.962,base.g);
  float beyond=smoothstep(.87,1.17,abs(level))*smoothstep(.79,.895,result.g);
  float pause=smoothstep(.179,.472,t)*(1.-smoothstep(.688,.92,t));
  result=mix(result,base,.89*wing_window*warm*beyond*pause);
 }"""


def build():
    src,dst=ROOT/PARENT,ROOT/REV
    meta=read(src/'measure.json',PROOF)
    changes=read(src/'edits.json',meta['edits'])
    pair,=[e for e in changes if e['files']==['paired.gdshader'] and e['before']==ANCHOR]
    assert (ORIGINAL/'paired.gdshader').read_text('utf-8').count(ANCHOR)==1
    assert pair['slots']==[180,181,182]
    # Append after both existing fixes. It is essential to distinguish
    # pale skin from the white sclera on the narrower alternate pose.
    pair['after']+='\n'+ADDITION
    if REV=='r13':
        pair['after']+='\n'+WING
    write(dst/'edits.json',changes)
    write(dst/'patch.json',read(src/'patch.json',meta['table']))
    assert digest((dst/'patch.json').read_bytes())==meta['table']
    section=Path('project/motion/events/iris.bin')
    old=TEMP/PARENT/section
    new=TEMP/REV/section
    new.parent.mkdir(parents=True,exist_ok=True)
    assert digest(old.read_bytes())==meta['atlas']
    if not new.exists():
        try:
            os.link(old,new)
        except OSError:
            frozen(new,old.read_bytes())
    assert digest(new.read_bytes())==meta['atlas']
    meta['edits']=digest((dst/'edits.json').read_bytes())
    write(dst/'measure.json',meta)
    print(REV,digest((dst/'measure.json').read_bytes()),'shared atlas',old.samefile(new))


if __name__=='__main__':
    assert __debug__ and sys.dont_write_bytecode and REV in ('r12','r13')
    build()
