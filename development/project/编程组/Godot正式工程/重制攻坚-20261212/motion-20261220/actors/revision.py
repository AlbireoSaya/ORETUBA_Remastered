"""Formal actor overlay revision. Execute with -B -X utf8; no game process."""
import sys, re, zipfile
from pathlib import Path
import assemble as m
from assemble import A, B, D, digest, sub, span, plug, files, put, read

def edit(path, transform):
    files[path] = transform(files[path].decode('utf8')).encode('utf8')

def poses():
    p = 'motion/actors/slot.gd'
    f = files[p].decode()
    d = files['motion/actors/drawing.gd'].decode()
    names = f[f.index('# Close-ups'):f.index('const WAIT')]
    s = f[f.index('static func arm_pose('):f.index('func _registered(')]
    s = s.replace('func _same_body(a: Drawing, b: Drawing)','static func same_body(a: Variant, b: Variant)').replace('var fixed :=','var fixed: Variant =').replace('var peer :=','var peer: Variant =')
    pred = d.split('func is_pose(other: Variant) -> bool:\n\treturn ')[1].splitlines()[:2]
    check = re.sub(r'(?<!\.)(actor|pose|outfit|camera)\b', r'a.\1','\n'.join(pred)).replace('other.','b.')
    s = sub(s, 'a.is_pose(b)', check)
    g = 'static func annotate(item: Variant, row: Dictionary) -> void:\n'+f[f.index('\tif ARM_POSE.has(item.id)'):f.index('\tif item.animated and ARCH.has(item.id)')]
    h = 'extends RefCounted\nconst Identity := preload("res://motion/identity.gd")\n'+names+'\n\n'+plug('poses.gdpart')+'\n\n'+s+g
    assert digest(h.encode())=='fb5ae714661feaa0527fd66ad9175f5b446a4956452164cc86b3e827e60806cd'
    put('motion/actors/poses.gd',h)
    f = sub(f,names,'const Poses := preload("res://motion/actors/poses.gd")\n')
    f = span(f,'static func arm_pose(','func _registered(','''func _same_body(a: Drawing, b: Drawing) -> bool:
\treturn Poses.same_body(a,b)


''')
    f = span(f,'\tif ARM_POSE.has(item.id)','\tif item.animated and ARCH.has(item.id)','\tPoses.annotate(item,row)\n')
    f = sub(f,'\tif not immediate:\n\t\tif _shown and _shown.id == id:', '''\tvar elapsed := maxf(float(prepared.get("published_ms",0)),0.0)*0.001
\tif not immediate:
\t\tif _shown and _shown.id == id and _shown.source == prepared.get("source"):''')
    f = sub(f,'\t\tif _next and _next.id == id:\n\t\t\treturn','''\t\tif _next and _next.id == id and _next.source == prepared.get("source"):
\t\t\t_wait = minf(_wait,maxf(WAIT-elapsed,0.0))
\t\t\tif _wait <= EPS:
\t\t\t\t_commit(false)
\t\t\treturn''')
    f = sub(f,'''elif _registered(item, _shown):
\t\t_commit(true)
\telse:
\t\t_wait = remaining''','''elif item.id == _shown.id or elapsed + EPS >= CHANGE:
\t\t_commit(false)
\telif _registered(item, _shown):
\t\t_commit(true)
\t\tif _prior and elapsed > 0.0:
\t\t\t_age = maxf(_age,elapsed)
\t\t\t_present()
\telif elapsed + EPS >= WAIT:
\t\t_commit(false)
\telse:
\t\t_wait = minf(remaining,WAIT-elapsed)''')
    files[p] = f.encode()

def controller(s):
    s = sub(s,'const Identity :=', 'const Poses := preload("res://motion/actors/poses.gd")\nconst Identity :=')
    s = sub(s,'var data := Identity.resolve(link.asset,Vector2i(source.get_size()),context)','var data := Poses.resolve(context,link.asset,Vector2i(source.get_size()))')
    s = sub(s,'entry.epoch == context.get("epoch"):', 'entry.epoch == context.get("epoch") \\\n\t\t\tand entry.scene == context.get("scene") and entry.origin == context.get("source"):')
    s = sub(s,'entry.epoch != context.get("epoch")):', 'entry.epoch != context.get("epoch") \\\n\t\t\tor entry.origin != context.get("source") or entry.scene != context.get("scene")):')
    s = sub(s,'old.epoch == context.get("epoch"):', 'old.epoch == context.get("epoch") \\\n\t\t\t\tand old.scene == context.get("scene") and old.origin == context.get("source"):')
    s = sub(s,'"epoch":context.get("epoch"),"order":_sequence', '"epoch":context.get("epoch"),"origin":context.source,"scene":context.scene,"order":_sequence')
    s = sub(s,'slot.request(row,data,not slot.is_ready_to_draw(),{"source":source})', '''# Physical publication may follow a fully elapsed two-page transition.
\t# Never reveal the former drawing again at the end of that transfer.
\tvar published := int(owner.get_meta(&"_portrait_publish_ms",0)) if link.kind in ["stage","otv"] else 0
\tslot.request(row,data,not slot.is_ready_to_draw(),{"source":source,"published_ms":published})''')
    s = sub(s,'\tvar speaker := str(line.get("character_id"', '''\t_advance_visible(delta,current,line)


func _advance_visible(delta: float, current: Dictionary, line: Dictionary) -> void:
\tvar speaker := str(line.get("character_id"''')
    s = sub(s,'or current.get("epoch") != entry.epoch:', '''or current.get("epoch") != entry.epoch or current.get("source") != entry.origin \\
\t\t\t\tor current.get("scene") != entry.scene:''')
    s = sub(s,'\tif entry.is_empty():\n\t\t_sequence += 1','\tHooks.Pages.cancel(node)\n\tif entry.is_empty():\n\t\t_sequence += 1')
    return s

def otv(s):
    # The renderer restores front, staged and captured pages through _open.
    # Only the actual live dictionary entry can join the character service.
    s = sub(s,' if not a.staged and a.has("saved_origin") and not n.has_meta(PortraitHooks.META):',''' if not a.staged and a.has("saved_origin") and not n.has_meta(PortraitHooks.META) \\
   and is_same(_actors.get(str(int(a.actor_instance))),a):''')
    s = sub(s,' var old:=_actors\n _actors=_staged;', ''' var old:=_actors
 for retired:Dictionary in old.values():
  PortraitHooks.drop(retired.node,false)
 _actors=_staged;''')
    return s

def prelude():
    pinned = [p for p in files if p.startswith('prelude_stage')]
    assert len(pinned)==10
    for p in pinned:
        files.pop(p)
    paths = sorted(B.glob('candidate_stage_*.gd'))
    assert len(paths)==10
    for p in paths:
        raw = read(p)
        parent = raw.split('"')[1].removeprefix('res://')
        assert parent in pinned and 'func rerender(' not in raw
        pinned.remove(parent)
        source = read(B/parent)
        assert 'actor_rows.sort_custom(func(a:Dictionary,b:Dictionary)->bool:return int(a.rank)<int(b.rank))' in source
        suffix = plug('candidate.gdpart')
        if p.name == 'candidate_stage_buru234.gd':
            suffix=suffix.replace('pages[index].actors,0)', 'pages[index].actors,1 if paper_tasks.has(index) else 0)')
        put(p.name,raw+'\n\n'+suffix)
    assert not pinned

def hooks(s):
    s = sub(s,'const Motion :=','const Pages := preload("res://motion/actors/pages.gd")\nconst Motion :=')
    s = sub(s,'\tif not is_instance_valid(node) or not node.has_meta(META):','\tPages.cancel(node as CanvasItem)\n\tif not is_instance_valid(node) or not node.has_meta(META):')
    s = sub(s,'\tvar copy := node.duplicate()', '''\tvar delayed := node.get_node_or_null(Pages.HOLD)
\tvar mirror := node.get_node_or_null(Pages.ECHO)
\tfor layer: Node in [delayed,mirror]:
\t\tif layer:
\t\t\tnode.remove_child(layer)
\tvar copy := node.duplicate()
\tfor layer: Variant in [delayed,mirror]:
\t\tif layer:
\t\t\tnode.add_child(layer,false,Node.INTERNAL_MODE_BACK)
\t\t\t(copy as CanvasItem).self_modulate = layer.saved_tint''')
    s += '\n\n'+plug('publication.gdpart')
    return s

def match_view(s):
    return s+'''

func same_view(row: Dictionary, original: Texture2D) -> bool:
\tvar affine: Array = row.get("transform",[])
\treturn original == source and affine.size() == 4 \\
\t\tand factor == Vector2(affine[0],affine[1]) and offset == Vector2(affine[2],affine[3]) \\
\t\tand source_size == original.get_size()
'''

def adapt():
    poses()
    edit("motion/actors.gd",controller)
    edit("motion/actors.gd",lambda s:sub(s,'int(owner.get_meta(&"_portrait_publish_ms",0))','Hooks.age(owner,str(link.key))'))
    edit("motion/actors/drawing.gd",match_view)
    edit("motion/actors/drawing.gd",lambda s:sub(s,'var target := window.size.ceil().max(source_size)','''# The NP patch is drawn on the entire HD master. The trial head
\t\t# viewport may be much tighter and cannot add detail to that master.
\t\tvar target := source_size if data.get("view",{}).get("kind") == "np_sidecar" else window.size.ceil().max(source_size)'''))
    edit("motion/actors/drawing.gd",lambda s:sub(s,'if master.size() == 4:', """if data.get("view",{}).get("kind") == "np_sidecar":
\t\t\ttarget = Body.xy(data.view.master_size)
\t\telif master.size() == 4:"""))
    edit("motion/actors/slot.gd",lambda s:sub(sub(s,'_shown.source == prepared.get("source")','_shown.same_view(data,prepared.get("source"))'),'_next.source == prepared.get("source")','_next.same_view(data,prepared.get("source"))'))
    edit("formal/otv_character_stage.gd",otv)
    edit("motion/actors/hooks.gd",hooks)
    put("motion/actors/pages.gd",plug("pages.gd"))
    prelude()
    edit("candidate_stage_buru01.gd",lambda s:sub(sub(s,',rule_width:int=32,direction:int=2,from_center:bool=false',',from_center:bool=false'),'ms,kind,mask,rule_width,direction,from_center','ms,kind,mask,from_center'))
    if (A/'native_pages.py').is_file():
        import native_pages
        native_pages.adapt()

def staged():
    m.compose()
    adapt()
    m.parse_all(files)
    out = D/'r02dev'
    for name,data in files.items():
        file=out/'project'/name
        file.parent.mkdir(parents=True,exist_ok=True)
        if not file.exists() or file.read_bytes()!=data:
            file.write_bytes(data)
    (out/'inputs.json').write_bytes(m.manifest())
    (out/'production.txt').write_bytes(''.join(n+'\n' for n in sorted(files)).encode())
    print('staged',len(files),sum(map(len,files.values())),digest(m.manifest()))
    return out

if __name__=='__main__':
    staged()
