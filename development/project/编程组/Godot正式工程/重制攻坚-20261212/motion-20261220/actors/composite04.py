"""A single physical pose on the two sides of verified full-page blends."""
from revision import sub,span,plug,edit


def hooks(s):
    s=sub(s,'kind: String, clip: Shader = null, page: CanvasItem = null) -> void:','kind: String, clip: Shader = null, page: CanvasItem = null, scene_cut := false) -> void:')
    s=sub(s,'service.display(node,link)','service.display(node,link,scene_cut)')
    return s+'\n'+plug('scene_tracks.gdpart')


def actors(s):
    s=sub(s,'func display(node: CanvasItem, link: Dictionary) -> void:', '''# Preserve animation phase only for a two-sided, pre-verified unique handoff.
func move_for_scene(node: CanvasItem, owner: Node, kind: String, next_key: String) -> void:
\tvar entry: Dictionary = _actors.get(node.get_instance_id(),{})
\tif not entry.is_empty() and entry.link.owner.get_ref() == owner and entry.link.kind == kind:
\t\tentry.track = "%s/%s/%s" % [owner.get_instance_id(),kind,next_key]


func display(node: CanvasItem, link: Dictionary, scene_cut := false) -> void:''')
    return sub(s,'\tslot.request(row,data,not slot.is_ready_to_draw(),{"source":source,"published_ms":published})','''\tif scene_cut:
\t\tpublished = maxi(published,150)
\tslot.request(row,data,not slot.is_ready_to_draw(),{"source":source,"published_ms":published})''')


def ota(s):
    s=sub(s,'\t_front = _incoming_page()\n\t_job.clear()','''\t_advance_wave(1.0)
\t_release_wave()
\t_front = _incoming_page()
\t_job.clear()''')
    s=sub(s,'\t_mix.set_shader_parameter("phase", phase)','''\tif not _scene_pairs.is_empty() or _scene_pending:
\t\t_advance_wave(phase)
\t_mix.set_shader_parameter("phase", phase)''')
    s=sub(s,'func clear() -> void:\n\t_serial += 1','''func clear() -> void:
\tPortraitHooks.release_scene(_scene_pairs)
\t_scene_pending=false
\t_scene_changed=false
\t_serial += 1''')
    s=sub(s,'\tvar old := _portrait_rows(1-incoming)\n\tvar before := {}','''\tvar old := _portrait_rows(1-incoming)
\t_prepare_wave(old,current)
\tfor pair: Array in _scene_pairs.values():
\t\told.erase(pair[0].key)
\t\tcurrent.erase(pair[1].key)
\tvar before := {}''')
    s=sub(s,'\tif index == _incoming_page() and not raw.has(ActorAmbient.AMBIENT_STYLE)', '''\tfor pair: Array in _scene_pairs.values():
\t\tif node == pair[0].node or node == pair[1].node:
\t\t\treturn
\tif index == _incoming_page() and not raw.has(ActorAmbient.AMBIENT_STYLE)''')
    return s+'\n'+plug('ota_cross.gdpart')


def np_stage(s):
    s=span(s,'\t\tvar waiting: Dictionary = _pending.get(key,{}).get("row",{})','\t\t_portrait_old[key] =','')
    s=span(s,'\tif rule != "draw_bg":\n\t\tfor id: String in _actor_nodes:','\t\t_clear_actors()', '''\t# A generated backdrop is below both actor layers. A deferred actor is
\t# not visible until this call and must not participate in a prior request.
\tvar paired_scene := rule == "draw_scene" and row.is_empty() and mask == null and duration > 0.0
\tif rule != "draw_bg":
''')
    s=sub(s,'if not _install_actor(key, _pending[key]):','if not _install_actor(key, _pending[key],paired_scene):')
    s=sub(s,'func _install_actor(key: String, spec: Dictionary) -> bool:', 'func _install_actor(key: String, spec: Dictionary, staging := false) -> bool:')
    s=sub(s,'\t_actors[key] = spec\n\tPortraitHooks.publish_rows','\t_actors[key] = spec\n\tif staging:\n\t\treturn true\n\tPortraitHooks.publish_rows')
    s=sub(s,'\tif duration > 0.0 and not _portrait_old.is_empty():','\tif paired_scene or duration > 0.0 and not _portrait_old.is_empty():')
    s=sub(s,'\t\tPortraitHooks.mirror_rows(self,_portrait_old,current)','''\t\tif paired_scene:
\t\t\t_scene_pairs=PortraitHooks.scene_pairs(PortraitHooks.Motion.stock_context(self),_portrait_old,current,false)
\t\t\tfor keys: String in _scene_pairs:
\t\t\t\tPortraitHooks.scene_actor(self,_scene_pairs[keys],"np",null,false)
\t\t\t\tcurrent.erase(keys)
\t\t\tPortraitHooks.publish_rows(self,current,_portrait_before,"np",null,null,true)
\t\tPortraitHooks.mirror_rows(self,_portrait_old,current)''')
    s=sub(s,'var _portrait_before := {}','''var _portrait_before := {}
var _scene_pairs := {}
var _scene_changed := false''')
    s=sub(s,'\t_portrait_before.clear()\n\t_portrait_old.clear()','''\tfor pair: Array in _scene_pairs.values():
\t\tif is_instance_valid(pair[0].node):
\t\t\tPortraitHooks.drop(pair[0].node,false)
\t\tif not _scene_changed and is_instance_valid(pair[1].node):
\t\t\tPortraitHooks.Pages.cancel(pair[1].node)
\t_scene_pairs.clear()
\t_scene_changed=false
\t_portrait_before.clear()
\t_portrait_old.clear()''')
    return sub(s,'\t\treturn await _animate(duration, func(p: float) -> void: _retired_layers.modulate.a = 1.0 - p)','''\t\treturn await _animate(duration, func(p: float) -> void:
\t\t\tif p >= 0.5 and not _scene_changed and not _scene_pairs.is_empty():
\t\t\t\t_scene_changed=true
\t\t\t\tfor pair: Array in _scene_pairs.values():
\t\t\t\t\tPortraitHooks.scene_actor(self,pair,"np",null,true)
\t\t\t_retired_layers.modulate.a = 1.0 - p)''')


def adapt():
    edit('motion/actors/hooks.gd',hooks)
    edit('motion/actors.gd',actors)
    edit('formal/ota_original_stage.gd',ota)
    edit('formal/np_r10_presentation.gd',np_stage)
