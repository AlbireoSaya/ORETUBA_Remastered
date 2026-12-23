"""Keep a failed donor local to the layer that required it."""
def adapt(files,sub,span,plug):
    f='motion/faces/face.gd'
    s=files[f].decode()
    s=span(s,'\tvar reg: Vector3 = LID_MAP.get(facial.get("id",""),Vector3.ZERO)','\tvar lips: Dictionary = facial.get("mouth",{})',
           '\t_bind_story_eyes(facial,texture_size)\n')
    s=sub(s,'func bind(node: CanvasItem,',plug('hold.gdpart')+'\n\nfunc bind(node: CanvasItem,')
    s=span(s,'\t\tif not _profile_lips.is_empty():','\tapply_frame({})','''\t\tvar patch := _original.get_node("Expression") as Polygon2D
\t\tvar edges := patch.polygon
\t\tfor i in edges.size():
\t\t\tedges[i].y = minf(edges[i].y,148.0)
\t\tpatch.polygon = edges
\t\t_can_speak = not _profile_lips.is_empty()
\t\tif _can_speak:
\t\t\tnode.material = _paint
\t\telse:
\t\t\t_paint = null
''')
    files[f]=s.encode()
    f='motion/faces/companion.gd'
    s=files[f].decode()
    s=sub(s,'static func fringe(','''static func requires_lid(id: String) -> bool:
\t_load_rows()
\treturn _pairs.is_empty() or _pairs.has(id)


static func fringe(''')
    files[f]=s.encode()
    f='motion/faces/speech.gd'
    s=files[f].decode()
    permitted=["portrait:"+stem+suffix for stem,variants in [("mar01","abcd"),("men01","ab"),("men02","ab"),("saw01","abc")] for suffix in ["",*variants]]
    import json
    s=sub(s,'const N := 128','const N := 128\nconst LOCAL_LIPS := '+json.dumps(permitted))
    s=sub(s,'\tvar kind := 3.0 if native' ,'''\t# A registered donor is mandatory. Self-painted cavities and the original
\t# profile types without a donor use their existing drawing.
\tvar required := str(row.get("donor",""))
\tif not native and (donor != required or (donor.is_empty() and id not in LOCAL_LIPS)):
\t\treturn {}
\tvar kind := 3.0 if native''')
    files[f]=s.encode()
