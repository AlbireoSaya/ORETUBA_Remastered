"""Reconcile native stage clocks with the one portrait clock. No persistence changes."""
from assemble import B, files, mount, put, plug, sub, span

def stage(s):
    s=sub(s,'\t_event_target(node)\n\tnode.texture = texture','''\tvar previous := PortraitHooks.Pages.previous(node)
\tif previous.is_empty():
\t\tprevious = _portrait_transfer.get(key,{})
\tPortraitHooks.Pages.cancel(node)
\t_event_target(node)
\tnode.texture = texture''')
    s=sub(s,'\t_actor_target(node,asset,key)','\t_actor_target(node,asset,key,previous)')
    s=sub(s,'\t\tnode.modulate.a = 0.0\n\t\t_fade_sprite(key, target, duration)','''\t\tif previous.is_empty() or PortraitHooks.classify(self,previous,node,asset) != "pose":
\t\t\tnode.modulate.a = 0.0
\t\t_fade_sprite(key, target, duration)''')
    s=sub(s,'''func _actor_target(node: TextureRect, asset: Dictionary, key: String) -> void:
\tPortraitHooks.offer(self,node,asset,key,"stage",_canvas_clip_shader)''','''var _portrait_transfer := {}


func _actor_target(node: TextureRect, asset: Dictionary, key: String, previous := {}) -> void:
\tPortraitHooks.publish_rows(self,{key:{"node":node,"asset":asset}},
\t\t{key:previous} if not previous.is_empty() else {},"stage",_canvas_clip_shader)


func _portrait_rows() -> Dictionary:
\tvar result := {}
\tfor key: String in _sprite_nodes:
\t\tresult[key] = {"node":_sprite_nodes[key],"asset":_sprite_data[key].asset}
\treturn result''')
    return s

def chapter():
    # Known original bookmark fallback still dispatches the 83 s01_02a actors.
    name='formal/chapter01_visual.gd'
    s=mount(name)
    s=sub(s,'\tfor slot: String in _stage._sprite_nodes.keys():\n\t\t_stage._destroy_sprite(slot)','''\t_stage._portrait_transfer.clear()
\tfor slot: String in _stage._sprite_nodes.keys():
\t\tif frame.layers.has(slot):
\t\t\t_stage._portrait_transfer[slot] = PortraitHooks.Pages.previous(_stage._sprite_nodes[slot])
\t\t_stage._destroy_sprite(slot)''')
    s=sub(s,'if not _stage._show_sprite("stage.sprite_show", args, original["asset"], catalog):\n\t\t\treturn false\n\t_layouts', '''if not _stage._show_sprite("stage.sprite_show", args, original["asset"], catalog):
\t\t\t_stage._portrait_transfer.clear()
\t\t\treturn false
\t_stage._portrait_transfer.clear()
\t_layouts''')
    s=sub(s,'\tfor entry: Dictionary in layers:\n\t\t_add_former(entry["asset"], entry, catalog)','''\tvar former := {}
\tfor entry: Dictionary in layers:
\t\tvar count := _former_nodes.size()
\t\t_add_former(entry["asset"], entry, catalog)
\t\tif _former_nodes.size() > count:
\t\t\tvar slot := str(_prior.layers.find_key(entry))
\t\t\tformer[slot] = {"node":_former_nodes[-1],"asset":entry.asset}''')
    s=sub(s,'\tlayout()\n\t_set_transition_phase(start)','\tlayout()\n\tPortraitHooks.mirror_rows(_stage,former,_stage._portrait_rows())\n\t_set_transition_phase(start)')
    put(name,s)

def np(s):
    s=sub(s,'func _capture_world() -> void:', '''var _portrait_old := {}
var _portrait_before := {}


func _capture_world() -> void:''')
    s=sub(s,'\t\t_retired_layers.add_child(retained)','''\t\t_retired_layers.add_child(retained)
\t\t_portrait_old[key] = {"node":retained,"asset":_actors[key].row}
\t\t_portrait_before[key] = PortraitHooks.Pages.previous(actor,_actors[key].row)''')
    s=sub(s,'func _clear_captured() -> void:\n','func _clear_captured() -> void:\n\t_portrait_before.clear()\n\t_portrait_old.clear()\n')
    s=sub(s,'\tvar complete := await _dissolve_retired(duration, mask)','''\tif duration > 0.0 and not _portrait_old.is_empty():
\t\tvar current := {}
\t\tfor slot: String in _actor_nodes:
\t\t\tcurrent[slot] = {"node":_actor_nodes[slot],"asset":_actors[slot].row}
\t\tPortraitHooks.mirror_rows(self,_portrait_old,current)
\tvar complete := await _dissolve_retired(duration, mask)''')
    s=sub(s,'\t_set_picture(actor, row, texture, _point(spec.point))','''\tvar previous := PortraitHooks.Pages.previous(actor)
\tif previous.is_empty():
\t\tprevious = _portrait_before.get(key,{})
\tPortraitHooks.Pages.cancel(actor)
\t_set_picture(actor, row, texture, _point(spec.point))''')
    s=sub(s,'\tPortraitHooks.offer(self,actor,row,key,"np")','''\tPortraitHooks.publish_rows(self,{key:{"node":actor,"asset":row}},{key:previous},"np",null,null,
\t\t_portrait_old.has(key))''')
    return s

def ota(s):
    s=sub(s,'\t\tnode.texture = image\n\t\tvar request:','''\t\tvar previous := PortraitHooks.Pages.previous(node) if node.texture != image else {}
\t\tif not previous.is_empty():
\t\t\tPortraitHooks.Pages.cancel(node)
\t\tnode.texture = image
\t\tvar request:''')
    s=sub(s,'\t\t_actor_row(index,key,node,asset,raw_row)','\t\t_actor_row(index,key,node,asset,raw_row,previous)')
    s=sub(s,'\t\t_actor_page(index)\n','\t_actor_page()\n')
    s=s[:s.index('func _actor_page(index: int)')] + plug('ota.gdpart')
    return s

def otv(s):
    s=sub(s,'    if not _open(table,parent,item.child,item.texture,staged,f):','''    var old_key:=str(int(item.child.actor_instance))
    var previous:=PortraitHooks.Pages.previous(table[old_key].node) if table.has(old_key) and not staged else {}
    if not _open(table,parent,item.child,item.texture,staged,f):''')
    s=sub(s,'if not staged:_bind_story(table[key],row,_admission.scene)','if not staged:_bind_story(table[key],row,_admission.scene,previous)')
    s=sub(s,' c.a*=float(a.fade_gain);n.modulate=c',''' # Keep native entrance/departure timing; never fade a replacement arm.
 if n.has_meta(&"_same_actor_cut") and (a.fade.is_empty() or a.fade.get("delete",false)):
  n.remove_meta(&"_same_actor_cut")
 if not n.has_meta(&"_same_actor_cut"):c.a*=float(a.fade_gain)
 n.modulate=c''')
    s=sub(s,'func _bind_story(a:Dictionary,row:Dictionary,scene:String):','func _bind_story(a:Dictionary,row:Dictionary,scene:String,previous:Dictionary={}):')
    s=sub(s,' PortraitHooks.offer(self,a.node,request,str(a.actor_instance),"otv",shade)',''' var key:=str(int(a.actor_instance))
 var pose:=not previous.is_empty() and PortraitHooks.classify(self,previous,a.node,request)=="pose"
 PortraitHooks.publish_rows(self,{key:{"node":a.node,"asset":request}},{key:previous},"otv",shade)
 if pose and not a.fade.is_empty() and not a.fade.get("delete",false):
  a.node.set_meta(&"_same_actor_cut",true)
  _draw(a)''')
    return s

def adapt():
    for name,fn in [('presentation_stage',stage),('ota_original_stage',ota),('np_r10_presentation',np),('otv_character_stage',otv)]:
        p='formal/'+name+'.gd'
        files[p]=fn(files[p].decode()).encode()
    chapter()
    key='formal/otv_character_stage.gd'
    files[key]=span(files[key].decode(),'func adopt_staged_logical()->Dictionary:', 'func finish_adoption(',plug('vita.gdpart')).replace('func retire_display() -> void:\n','func retire_display() -> void:\n _pose_elapsed_ms=0\n').encode()
    key='formal/otr_aya06_runtime.gd'
    files[key]=otr(files[key].decode()).encode()


def otr(s):
    s=sub(s,'extends RefCounted\n','extends RefCounted\nconst PortraitHooks := preload("res://motion/actors/hooks.gd")\n')
    s=sub(s,'func _surface(frame: Dictionary, host)', 'func _surface(frame: Dictionary, host, actors: Dictionary)')
    s=sub(s,'\thost._stage.add_child(viewport)\n','''\t\tvar slot := str(frame.layers.find_key(layers[i]))
\t\tactors[slot] = {"node":viewport.get_child(-1),"asset":layers[i].asset}
\thost._stage.add_child(viewport)
''')
    s=sub(s,'\tvar a := _surface(_frame(int(render.from)),host)', '\tvar before := {}\n\tvar after := {}\n\tvar a := _surface(_frame(int(render.from)),host,before)')
    s=sub(s,'else _surface(_frame(int(render.to)),host)','else _surface(_frame(int(render.to)),host,after)')
    s=sub(s,'\t_overlay.texture = a.get_texture()','\t_begin_poses(host,before,after)\n\t_overlay.texture = a.get_texture()')
    s=sub(s,'\tvar spec: Dictionary = _active.effect\n','\tif _clock-float(_active.start) >= 150.0:\n\t\t_cut_poses()\n\tvar spec: Dictionary = _active.effect\n')
    s=sub(s,'\t_active = {}\n\t_drop_overlay()\n\treturn _install(next,host)', '''\tvar ages := {}
\tfor key: String in _pose_pairs:
\t\tages[key] = maxi(0,floori(_clock-float(_active.start)+0.0001))
\t_active = {}
\t_drop_overlay()
\tif ages.is_empty():
\t\treturn _install(next,host)
\thost._stage.set_meta(&"_portrait_publish_ms",ages)
\tvar done := _install(next,host)
\thost._stage.remove_meta(&"_portrait_publish_ms")
\treturn done''')
    s=sub(s,'func _drop_overlay() -> void:\n','func _drop_overlay() -> void:\n\t_pose_pairs.clear()\n')
    s+='\n\n'+plug('otr.gdpart')
    return s
