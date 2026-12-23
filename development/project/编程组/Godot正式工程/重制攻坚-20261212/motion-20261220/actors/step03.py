"""Revise the isolated 39-member source set, never touch the original archive."""
from pathlib import Path
import json, zipfile
import revision as r
from revision import A,B,D,edit,files,put,sub,span,plug,read,digest,m

def pages(s):
    s=sub(s,'var frozen := false','var frozen := false\n\tvar stock_paused := false')
    s=sub(s,'process_priority = 120','''# Determine the donor first, independently of the two viewport indices.
\t\tprocess_priority = 120 if frozen else 121''')
    s=sub(s,'node.add_child(self,false,Node.INTERNAL_MODE_BACK)\n\t\trefresh()', '''node.add_child(self,false,Node.INTERNAL_MODE_BACK)
\t\tif rewatch():
\t\t\trefresh()

\tfunc rewatch() -> bool:
\t\tvar context := Motion.stock_context(target)
\t\tif not context.is_empty() and Motion.watch_stock(target,self,context):
\t\t\treturn true
\t\tclear()
\t\treturn false

\tfunc stock_status(status: int) -> void:
\t\tif status < 0:
\t\t\tclear()
\t\telse:
\t\t\tstock_paused = status == 0''')
    s=sub(s,'func clear() -> void:\n\t\tif is_instance_valid(target)', '''func clear() -> void:
\t\tif is_queued_for_deletion():
\t\t\treturn
\t\tif is_instance_valid(target)''')
    s=sub(s,'\t\tif frozen:\n\t\t\tif Engine.get_process_frames()', '''\t\tvar tick := Motion.stock_state(self)
\t\tif tick < 0:
\t\t\tclear()
\t\t\treturn
\t\tif tick == 0 or stock_paused:
\t\t\treturn
\t\tif frozen:
\t\t\tif Engine.get_process_frames()''')
    return s

def hooks(s):
    return sub(s,'(copy as CanvasItem).self_modulate = layer.saved_tint','''(copy as CanvasItem).self_modulate = layer.saved_tint
\t\t\tlayer.rewatch()''')

def vita(s):
    s=span(s,' # Keep native entrance/departure timing;',' n.modulate=c', ' c.a*=float(a.fade_gain)\n')
    s=sub(s,'  a.node.set_meta(&"_same_actor_cut",true)\n  _draw(a)','''  # Keep the native finite clock and persist the actual visible gain.
  # A subsequent departure starts at the same opacity, including after restore.
  a.fade_gain=1.0
  a.fade["from"]=1.0
  _draw(a)''')
    return s

def np_stage(s):
    # Deferred scene pictures must still be dispatched. An intervening immediate
    # drawing retired the association with the old actor, not the source queue.
    s=sub(s,'\t\t_portrait_old[key] = {"node":retained,"asset":_actors[key].row}', '''\t\tvar waiting: Dictionary = _pending.get(key,{}).get("row",{})
\t\tvar current: Dictionary = _actors[key].row
\t\tif waiting.get("scene") == current.get("scene") and waiting.get("source") == "NP" \\
\t\t\t\tand waiting.get("site") is Dictionary and current.get("site") is Dictionary \\
\t\t\t\tand int(waiting.site.get("CODE",-1)) >= 0 and int(current.site.get("CODE",-1)) > int(waiting.site.CODE):
\t\t\tcontinue
\t\t_portrait_old[key] = {"node":retained,"asset":_actors[key].row}''')

    s=sub(s,'\tif rule != "draw_bg":\n\t\t_clear_actors()', '\tif rule != "draw_bg":\n\t\tfor id: String in _actor_nodes:\n\t\t\tif not _portrait_old.has(id):\n\t\t\t\tPortraitHooks.drop(_actor_nodes[id],false)\n\t\t_clear_actors()')
    return s

def changes():
    for name in sorted(files):
        if name.startswith("candidate_stage_"):
            old=(B/name).read_bytes()
            assert files[name].startswith(old) and b"\t" not in old
            files[name]=old + files[name][len(old):].replace(b"\t",b" ")
            assert not any(line.startswith(b"\t") for line in files[name].splitlines())
    edit('motion/actors/pages.gd',pages)
    edit('motion/actors/hooks.gd',hooks)
    edit('formal/otv_character_stage.gd',vita)
    edit('formal/np_r10_presentation.gd',np_stage)
    name='formal/otr_visual_live_presentation.gd'
    put(name,sub(read(B/name),'res://formal/otr_visual_dispatcher.gd','res://motion/actors/otr_dispatcher.gd'))
    for script in ('otr_dispatcher.gd','otr_renderer.gd'):
        put('motion/actors/'+script,plug(script))

def staged():
    m.compose()
    r.adapt()
    seal = json.loads((A/'seals/r02.json').read_bytes())
    assert {name:digest(data) for name,data in files.items()}=={name:info['sha256'] for name,info in seal['files'].items()}
    changes()
    m.parse_all(files)
    out = D/'r03dev'
    for name,data in files.items():
        file=out/'project'/name
        file.parent.mkdir(parents=True,exist_ok=True)
        if not file.exists() or file.read_bytes()!=data:
            file.write_bytes(data)
    (out/'inputs.json').write_bytes(m.manifest())
    (out/'production.txt').write_bytes(''.join(n+'\n' for n in sorted(files)).encode())
    print('staged',len(files),sum(map(len,files.values())),digest(m.manifest()))
    print('delta',[(n,digest(f)[:8]) for n,f in files.items() if digest(f)!=seal['files'].get(n,{}).get('sha256')])
    return out

if __name__=='__main__':
    staged()
