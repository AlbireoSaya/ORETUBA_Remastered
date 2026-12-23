"""Reconcile the original 1,501 eye windows with the MIY05-only native retake."""
import difflib
from evidence import *

LID='routes/eyes/lid.gdshader'
CLASS='actor/face/portrait.gdshader'
TRACE='routes/eyes/traces.gd'
PINS={
'stageblink10':('c14765c30af9cbf77b620a42483d9920dd3439e75b9e2873a990ec6f8c46c349',
              '2f9d89e0ef2206e061ea5acdd369042f5c7aaa99ff2f68338bd893cb0122ecf9',
              '701d40cf1c37f144b00a82171b0da621a311f953d2598f7e89bb256e16186672',1501),
'stageblink11':('81727dda00665508ad432f092309f28b1f864e7ae186e1d5f494932bd8137c87',
              '23029e31b7b4075b7e4be56b8574bf25886ef2505f945b255fe5ab56548e2a28',
              '6af127d289dba32d0f8de6bc917a4b338984fe8b088b6fcb900bc10c07d7d12c',55)}
TITLE_TOOL='3675fefed11ec1ef067cd99926dbd90b3fb4968ed9c6c96fb9e117eea327bc20'
PATCH_TOOL='1ace039891ac62fc25bb068c2924fc701d125fb0e1cf4ce8bb766b9455dba7cc'
CLASSROOM='60f8dd83ccdb4bfda25d153cb881d6999eeafc45a8f67954de63aa746c2b9952'
TASKS={'motion/cg/paper.gdshader','motion/cg/surface.gd','motion/faces/companion.gd','motion/faces/eyes.gdshaderinc',
        'motion/faces/face.gd','motion/faces/joins.json','motion/faces/lids.json','motion/faces/portrait.gdshader',
        'motion/faces/speech.gd','motion/portraits/index.json'}

def read_part(label,stage):
    d=U/label
    tested,observed,lid,count=PINS[label]
    assert sha(d/'result.json')==tested and sha(d/'probe.json')==observed
    receipt=run(label,{'stageblink'})
    src=read(d/'result.json')['after']
    now=stage['source']
    assert now[LID]==PINS['stageblink11'][2] and src[LID]==lid
    assert src[CLASS]==now[CLASS]==CLASSROOM
    assert src.keys()==now.keys()
    diff={k for k,v in src.items() if v!=now[k]}
    assert diff<=(TASKS|{LID})
    assert src[TRACE]==now[TRACE]=='897f4786572e8869fc1fc3041a163c8699e899062eb9d2d61e93fd6307969d8c'
    helper=read(d/'actual.json')['helpers']
    assert helper['inspection/stage/blink-lines/continuous.gd']==TITLE_TOOL
    info=read(d/'probe.json')['details']['stageblink']
    assert info['sha256']==sha(d/'stageblink.jsonl') and info['ok'] and not info['failures'] and info['total']==count
    rows={}
    for i,row in enumerate(lines(d/'stageblink.jsonl')):
        key=row['file']
        assert key==Path(key).name and key not in rows
        f=d/key
        assert f.resolve()==f and physical(f) and sha(f)==row['sha256']
        rows[key]=(i,row)
    assert len(rows)==count and set(rows)=={p.name for p in d.glob('*.png')}
    return rows,dict(probe=observed,receipt=tested,log=info['sha256'],lid=lid,
                     classroom=CLASSROOM,helper=helper['tests/opening.gd'],other=sorted(diff-{LID}))

def inspect(stage):
    regular=U/'scripts'/(TITLE_TOOL+'.gd')
    single=U/'stageblink11/miy_probe.gd'
    assert sha(regular)==TITLE_TOOL and sha(single)==PATCH_TOOL
    assert regular.read_text('utf8').split('func _classroom')[0]==single.read_text('utf8').split('func run')[0]
    rows,ref=read_part('stageblink10',stage)
    edit,new=read_part('stageblink11',stage)
    assert set(edit)=={k for k,(_,r) in rows.items() if r['scene']=='miy05'}
    assert {r['mode'] for _,r in edit.values()}=={'B','art','auto'}
    trace=(SRC/TRACE).read_text('utf8')
    assert trace.count('"style": 2,')==1 and '"style": 2, "shut": "miy05a"' in trace
    text=[]
    for key in ('stageblink10','stageblink11'):
        lid=U.parent/'inspection/stage/blink-lines'/('r'+key[-2:])/LID
        assert sha(lid)==PINS[key][2]
        text.append(lid.read_text('utf8').splitlines())
    op=[v for v in difflib.SequenceMatcher(None,*text,autojunk=False).get_opcodes()if v[0]!='equal']
    assert op==[('insert',293,293,293,298)] and 'if (style_id == 2)' in text[0][289]
    mapping=[]
    changed=[]
    for k,(n,r) in rows.items():
        j,s=edit[k] if k in edit else (n,r)
        assert all(r[a]==s[a] for a in r.keys()-{'sha256'}) and r.keys()==s.keys()
        if r['sha256']!=s['sha256']:changed.append(k)
        mapping.append(['stageblink11' if k in edit else 'stageblink10',j,k,s['sha256']])
    assert len(mapping)-len(edit)==1446 and len(edit)==55
    return dict(stage=stage['tag'],pack=stage['pack'],verified=1501,reused=1446,retaken=55,
                old_source=ref,retake_source=new,clock=TITLE_TOOL,retake=PATCH_TOOL,
                updated_files=changed,rows=mapping,scope='Prior direct runs. The package was not used to generate these PNGs.')

