"""Post-story checks. Original diagnostics and actors r02 remain immutable."""
from assemble import *
import build_turns as base
def entry():
    old=(A/'tests/turns.gd').read_bytes()
    assert digest(old)=='f6e12b4104d723a5dd951bcd7a081f5d528ad058fd5a79871b149a98a355473c'
    s=old.decode()
    prog=json.loads((base.lib/'character-program.candidate.json').read_bytes())
    rows=[r for j in prog['scenes'] if j['scene']=='M01_03' for r in j['rows'] if r['source_site']['offset'] in (4684,5841)]
    assert [r['children'][0]['pose_binding']['use_id'] for r in rows]==[100588,100590]
    pins=[]
    for r in rows:
        c=r['children'][0]
        assert c['actor_instance']==100
        p={k:r[k] for k in ('source_site','source_fields','id','kind','task')}
        p["children"]=[{k:v for k,v in c.items() if k!='raw_fields'}]
        pins.append(p)
    classes={}
    for p in sorted((A/'project').glob('candidate_stage*.gd')):
        parent=(B/p.name).read_text('utf8').split('"')[1]
        assert p.read_bytes().startswith((B/p.name).read_bytes()) and b'\t' not in p.read_bytes()
        classes[p.name]=parent
    assert len(classes)==10
    s=span(s,'class Clock extends Node:', 'func _ten(',plug('lifecycle.gdpart')+'\n\n')
    s=sub(s,'const Prelude := preload("res://candidate_stage_02.gd")',
        'const TEN_CLASSES := '+json.dumps(classes,ensure_ascii=False,separators=(',',':'))+'\nconst VITA_PAIR := '+json.dumps(pins,ensure_ascii=False,separators=(',',':')))
    s=sub(s,'var stage := Prelude.new()', 'var stage: Variant = load("res://candidate_stage_02.gd").new()')
    s=sub(s,'\tvar result := {"scenes":_scene_checks()}','''\tvar result := {"scenes":_scene_checks(),"classes":_loaded_stages()}
\tif not result.classes.get("candidate_stage_02.gd",{}).get("instantiated",false):
\t\treturn result''')
    s=sub(s,'\tboard.add_child(gate)','\tboard.add_child(gate)\n\tgate.set_process(false)')
    s=sub(s,'\tresult.pages=pages','''\tresult.pages=pages
\tresult["lifecycle"]=[]
\tfor missing in [false,true]:
\t\tfor front: int in 2:
\t\t\tresult.lifecycle.append(await _lifecycle(host,gate,a,b,front,missing))
\tif player._presentation and player._presentation._catalog:
\t\tresult["fade"]=_vita_fade(gate,player._presentation._catalog)
\t\tresult["otr"]=await _retail(host,gate,player._presentation._catalog)
\telse:
\t\t_errors.append("routes/catalog-unavailable")''')
    s+=plug("routes03.gdpart")
    return s.encode('utf8')
if __name__=="__main__":
    data=entry()
    parse_all({'turns03.gd':data})
    path=A/'tests/turns03.gd'
    if not path.exists():
        path.write_bytes(data)
    assert path.read_bytes()==data
    print(digest(data),len(data))
