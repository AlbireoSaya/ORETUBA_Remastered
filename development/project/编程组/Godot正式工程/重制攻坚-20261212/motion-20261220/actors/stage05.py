"""#43 eye registration only. Compose on the archived actor layer; no in-place edits."""
import assemble as m
from assemble import A,F,B,I,ROOT,D,U,UA,files,digest,read,sub,span,plug,Path
import json,re,zipfile,collections

R04='4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667'
ARCHIVE='2a791a72422bb24ca0daa2a726d081bf6a783cc8bd11246e30c3930d41ca3d77'
ISSUE='0c8d071693eb677066753953e57d1ec454ceb033ef079738b67205bd6b1487a6'
EYE=I.parent/'speech/renderer/eyes'
CHANGED={'motion/faces/'+k for k in ('companion.gd','face.gd','eyes.gdshaderinc','portrait.gdshader','lids.json','joins.json')}


def baseline():
    archive=D/'versions/r04.zip'
    assert digest(archive.read_bytes())==ARCHIVE
    files.clear()
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==105 and not z.testzip()
        sig=z.read('seals/r04.json')
        assert digest(sig)==R04
        expected=json.loads(sig)['files']
        data=json.loads(z.read('inputs.json'))
        m.sources.clear()
        m.sources.update(data['sources'])
        for name,record in expected.items():
            raw=z.read('project/'+name)
            assert digest(raw)==record['sha256']==data['project'][name]
            files[name]=raw
        assert m.manifest()==z.read('inputs.json')
    return files.copy()


def qualify():
    manifest=EYE/'full02.json'
    assert digest(manifest.read_bytes())==ISSUE
    document=json.loads(read(manifest))
    record=json.loads(read(EYE/'full02-installed.json'))
    assert record['verified'] and record['candidate']==ISSUE
    assert set(document['candidate'])==CHANGED|{'motion/faces/speech.gd','motion/portraits/index.json'}
    for name,v in document['candidate'].items():
        payload=(U/'project'/name).read_bytes()
        assert digest(payload)==v['after']==record['actual'][name]
        assert len(payload)==v['bytes']
    # The portrait profiles are issued by identity, never embedded here.
    return document['candidate']


def donor_controls(raw):
    text=raw.decode()
    intro=plug('hold.gdpart').split('func _bind_story_eyes(')[0]
    text=sub(text,'func bind(node: CanvasItem,',intro+'func bind(node: CanvasItem,')
    start=text.index('\tvar reg: Vector3 = LID_MAP.get(facial.get("id",""),Vector3.ZERO)')
    end=text.index('\tvar lips: Dictionary = facial.get("mouth",{})',start)
    original=text[start:end]
    # Keep the complete #43 physical binding. Only intervene on a failed
    # reference; never drop the 25 spectacle profiles that do not use joins.
    body=sub(original,'\tif shut and fringe:', '''\tif ORIGINAL.has(story_id) and texture_size == Vector2(946,1082):
\t\t_hold_eyes()
\t\treturn
\tif reg.x > 0.0 and _blink_eyes == 2 and (not shut or not fringe):
\t\t_hold_eyes()
\t\treturn
\tif shut and fringe:''')
    body=sub(body,'\t\t_closed = Companion.bind_material(_paint,facial,texture_size)','''\t\t_closed = Companion.bind_material(_paint,facial,texture_size)
\t\tif _closed.is_empty() and Companion.requires_lid(story_id):
\t\t\t_hold_eyes()
\t\t\treturn''')
    body=sub(body,'\t\t_bind_joins(str(facial.get("id","")),facial,texture_size)','''\t\t_bind_joins(str(facial.get("id","")),facial,texture_size)
\t\tif not _closed.is_empty() and (_fringe_status == "held" or _joins.is_empty()):
\t\t\t_hold_eyes()''')
    assert 'motion_spectacles' in body and 'portrait:asu02g' in body and '_can_speak' not in body
    helper='func _bind_story_eyes(facial: Dictionary, texture_size: Vector2) -> void:\n\tvar story_id := str(facial.get("id",""))\n'+body
    text=text[:start]+'\t_bind_story_eyes(facial,texture_size)\n'+text[end:]
    text=sub(text,'func bind(node: CanvasItem,',helper+'\n\nfunc bind(node: CanvasItem,')
    assert 'minf(edges[i].y,148.0)' in text and 'IO.small(SHUT)' in text
    return text.encode()


def bridge_face(prev):
    files.clear()
    # Reuse the sole admitted image loader. It unwraps real profiles,
    # validates the supplied parts and reads exactly the requested rectangle.
    m.face()
    path='motion/faces/'
    for key in files:
        if key.startswith('motion/actors/') or key==path+'speech.json':
            assert files[key]==prev[key]
    speech=files[path+'speech.gd'].decode()
    old=prev[path+'speech.gd'].decode()
    lips=json.loads(old.split('const LOCAL_LIPS := ')[1].splitlines()[0])
    assert len(lips)==15 and lips==json.loads(speech.split('const LOCAL_LIPS := ')[1].split('static var')[0].strip())
    # The existing strict donor check is a superset of safe02. All other
    # executable lines must be byte-equivalent before reusing the original.
    def common(s):
        s=span(s,'const N := 128','static var _profiles','')
        s=span(s,'\tvar donor := _donor','\tvar kind := 3.0 if native','')
        return s.strip()
    assert common(speech)==common(old)
    assert 'donor != required' in old and 'if not native and donor.is_empty()' in speech
    files[path+'speech.gd']=prev[path+'speech.gd']
    files[path+'face.gd']=donor_controls(files[path+'face.gd'])
    comp=files[path+'companion.gd'].decode()
    comp=sub(comp,'static func fringe(','''static func requires_lid(id: String) -> bool:
\t_load_rows()
\treturn _pairs.is_empty() or _pairs.has(id)


static func fringe(''')
    assert comp.count('IO.region(')==2 and 'IO.image(' not in comp
    assert 'shift-Vector2(box.position)' in comp and 'offset-Vector2(box.position)' in comp
    files[path+'companion.gd']=comp.encode()
    # Native base samples use the registered atlas transform. A reference
    # lid, fringe, tear guide or mouth patch keeps its own local coordinates.
    eyes=files[path+'eyes.gdshaderinc'].decode()
    header=prev[path+'eyes.gdshaderinc'].decode().split('#endif\n',1)[0]+'#endif\n'
    assert eyes.count('texture(src,')==2
    files[path+'eyes.gdshaderinc']=(header+eyes.replace('texture(src,','story_read(src,')).encode()
    assert files[path+'speech.gdshaderinc'].replace(b'texture(src,',b'story_read(src,')==prev[path+'speech.gdshaderinc']
    files[path+'speech.gdshaderinc']=prev[path+'speech.gdshaderinc']
    before=files[path+'portrait.gdshader'].decode()
    p=sub(before,'#include "res://motion/faces/eyes.gdshaderinc"','#define WINGS_NATIVE_PORTRAIT\n'+plug('remap.gdshaderpart')+'#include "res://motion/faces/eyes.gdshaderinc"')
    p=sub(p,'texture(TEXTURE,UV)','story_read(TEXTURE,UV)')
    assert p.count('texture(source,')==4
    p=p.replace('texture(source,','story_read(source,')
    assert not re.search(r'\btexture\(\s*(?:TEXTURE|source|src)\s*,',p)
    assert '#include "res://motion/faces/speech.gdshaderinc"' in p
    for term in ('motion_closed_map.yz','motion_cover_map.yz','texture(motion_closed,','texture(motion_cover,','texture(motion_joins,'):
        assert before.count(term)>0 and before.count(term)==p.count(term),term
    files[path+'portrait.gdshader']=p.encode()
    files.update({k:v for k,v in prev.items() if k not in files})
    assert {k for k,v in files.items() if prev[k]!=v}==CHANGED
    assert set(prev)==set(files)


def staged():
    old=baseline()
    qualify()
    bridge_face(old)
    m.parse_all(files)
    out=D/'r05dev'
    for name in sorted(CHANGED):
        p=out/'project'/name
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists() or p.read_bytes()!=files[name]:p.write_bytes(files[name])
    (out/'inputs.json').write_bytes(m.manifest())
    delta={name:digest(files[name]) for name in sorted(CHANGED)}
    (out/'delta.json').write_text(json.dumps(delta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('stage05',len(old),digest(m.manifest()),delta)
    return out


if __name__=='__main__':
    staged()
