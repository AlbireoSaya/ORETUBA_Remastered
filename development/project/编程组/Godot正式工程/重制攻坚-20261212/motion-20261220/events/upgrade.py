"""Prepare the second private diagnostic without changing seat01."""
from measure import HERE,I,OUT,checked
from build import replace_once

ADD='''var _viewer: Variant
var _grant := true
var _older: Variant
var _confirm := Control.new()
var _navigation := Control.new()
var _quick_load_owner := 0
var _ui := {"pending_quick_load":null}
var _help := Control.new()
var _hub: Variant

func _allowed_card(row:Dictionary) -> bool:
	return _grant and age.allows_gallery_entry(row.id,"picture") and catalog.entitled(row,{"ot_flags":{"249":1}},"personal",_visit)

func _resource_present(row:Dictionary) -> bool:
	return catalog.present(row)

func _pause(target: Variant, on: bool) -> void:
	_hub._nodes={"events":target}
	_help.visible=on
	_hub._sync_pause()

func _capture(who: String) -> void:
	if who not in ["ai_07","asu61","ota_yy_01","mis72a"]:
		return
	var output:=OS.get_environment("EVENT_OUTPUT")
	var pixels:=get_viewport().get_texture().get_image()
	_check(pixels!=null and pixels.save_png(output.path_join(who+".png"))==OK,"frame "+who)

func _old(current: Dictionary) -> void:
	_older=load("res://old_events.gd").new()
	add_child(_older)
	_older.setup(self)
	_older.configure({"mode":"standard","events":true,"ambient_hz":24})
	var old:=TextureRect.new()
	old.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	old.stretch_mode=TextureRect.STRETCH_SCALE
	old.size=Vector2(800,600)
	add_child(old)
	old.texture=catalog.texture_for(current)
	_older.gallery(old,current)
	await _frames(4)
	_check(_older.active_count()==1,"old initial grant")
	_pause(_older,true)
	_pause(_older,false)
	await _frames()
	_check(_older.active_count()==0 and _older._live.is_empty(),"reproduced old lost resume")
	old.queue_free()
	_older.queue_free()
	_older=null
	await _frames()

func _help_cycle(screen: Variant, sheet: TextureRect) -> void:
	var key:=sheet.get_instance_id()
	var before: float=effects._live[key].time
	var token:=sheet.texture.get_instance_id()
	var layer: Variant=sheet.get_node_or_null(Hooks.LAYER)
	_pause(effects,true)
	await _frames(4)
	_check(effects._live.has(key) and effects._live[key].time==before and effects.active_count()==0,"clock held")
	_pause(effects,false)
	_check(effects._live.has(key) and effects._live[key].time==before,"resume at same time")
	await _frames(5)
	_check(effects.active_count()==1 and sheet.texture.get_instance_id()==token and effects._live[key].time>before and sheet.get_node_or_null(Hooks.LAYER)==layer,"same drawing resumes")
	_pause(effects,true)
	_grant=false
	_pause(effects,false)
	await _frames()
	_check(effects.active_count()==0 and not sheet.has_node(Hooks.LAYER),"revoked while covered")
	_grant=true
	screen._show(0,0)
	await _frames()
	_pause(effects,true)
	screen._show(0,0)
	await _frames()
	_pause(effects,false)
	await _frames()
	_check(effects.active_count()==0,"changed variant generation")
	screen._show(0,0)
	await _frames()
	_pause(effects,true)
	effects.reset("domain")
	_pause(effects,false)
	await _frames()
	_check(effects.active_count()==0 and effects._live.is_empty(),"different domain")
	screen._show(0,0)
	await _frames()
	_pause(effects,true)
	screen.hide()
	_viewer=null
	await _frames()
	_pause(effects,false)
	_check(effects._live.is_empty(),"closed while covered")

func _otv_native(tex: Texture2D, ref: Dictionary) -> void:
	var record: Variant=JSON.parse_string(FileAccess.get_file_as_string("res://otv_sample.json"))
	var stage: Variant=load(OTV).new()
	add_child(stage)
	stage.set_process(false)
	stage.size=Vector2(1280,960)
	stage._entry=ref
	stage.show()
	var bind: Dictionary=stage._binding(record,["stage-background"])
	var actual: Dictionary=stage._new_sprite(record,bind,tex,stage._front,false)
	var live: Sprite2D=actual.node
	await _frames(5)
	var layer: Variant=live.get_node_or_null(Hooks.LAYER)
	if _check(layer!=null and effects.active_count()==1 and live.position==Vector2(480,362),"OTV real sprite"):
		_check(layer.position==live.get_rect().position and layer._mesh.texture==tex,"OTV sprite anchor")
		_capture("mis72a")
		live.material.set_shader_parameter("use_rule",true)
		await _frames()
		_check(effects.active_count()==0,"OTV rule")
		live.material.set_shader_parameter("use_rule",false)
		await _frames()
		_check(effects.active_count()==1,"OTV rule released")
	stage.queue_free()
	await _frames()

'''
HOLD='''func _held_breath(links: Dictionary) -> void:
	# Geometry and closure only. No side image, and no real image of these
	# subjects enters the scene or the graphics cache in this fixture.
	var blank := PlaceholderTexture2D.new()
	blank.size = Vector2(1,1)
	var matched := 0
	for id: String in ["cg:cg_miy05","cg:kob27","cg:kob28","cg:nar13","cg:nar25"]:
		var found := false
		for row: Dictionary in links.story.values():
			if row.id != id:
				continue
			if not _check(row.mode=="breath" and effects._prepare(id),"held entry "+id):
				break
			var layer: Variant = effects._surface.new()
			layer.hide()
			add_child(layer)
			var card: Dictionary = effects._items[id].duplicate(false)
			card.rect = row.rect
			layer.bind_art(card,blank)
			for t: float in [0.,1.10,1.36,2.15,3.70]:
				layer.apply_frame({"t":t,"closure":0.0},-10.0)
				var info: Dictionary=layer.details()
				var still: bool=info.closed_brush.is_empty() and info.lid_us==0
				for channel: Dictionary in info.channels:
					still = still and channel.closure==0.
				_check(still and layer._mesh.texture==blank,"no auxiliary "+id)
			layer.queue_free()
			found=true
			break
		if found:
			matched+=1
	_check(matched==5,"held five")

'''

def make():
    raw=checked(HERE/'probe.gd','f5a213a71f5f604c995af0a5db045b8625dcb5630f8cda6c2c95f7d2270cacd8').decode()
    def sub(old,new):
        nonlocal raw
        raw=replace_once(raw,old,new)
    sub('84597,717536]','84597,717536,82595]')
    sub('func _ready() -> void:',ADD+HOLD+'func _ready() -> void:')
    sub('return effects if key', 'if _help.visible:return null\n\tif _older!=null:return _older\n\treturn effects if key')
    sub('var tex := store.texture_for(native)','''var tex: Texture2D
	if id==82595:
		tex=store.verified_texture(OS.get_environment("EVENT_ROOT").path_join("media/08/"+pick.sha+".png"),pick.sha,3292855,[1934,1450])
	else:
		tex=store.texture_for(native)''')
    sub('proof.append({"id":pick.id,','''if req.source!="OTV":_capture(pick.id.trim_prefix("cg:"))
		proof.append({"id":pick.id,''')
    sub('target.queue_free()\n\teffects.reset','''target.queue_free()
	await _frames()
	if req.source=="OTV":await _otv_native(tex,ref)
	effects.reset''')
    sub('var screen: Variant=viewer_code.new()','await _old(current)\n\tvar screen: Variant=viewer_code.new()\n\t_viewer=screen')
    sub('_check(fixture==', 'if effects.active_count()==1:await _help_cycle(screen,sheet)\n\telse:_check(false,"help precondition")\n\t_check(fixture==')
    sub('set_meta(Bridge.OWNER,self)','''set_meta(Bridge.OWNER,self)
	_confirm.hide()
	_navigation.hide()
	_help.hide()
	_hub=Bridge.new()
	_hub._host=self
	_hub._sheet=_help
	_hub._scope="gallery"
	_hub._live={"events":true}''')
    sub('checked_story==439','checked_story==440')
    sub('for id: int in ALLOWED:', '_held_breath(links)\n\tfor id: int in ALLOWED:')
    sub('remove_meta(Bridge.OWNER)','''remove_meta(Bridge.OWNER)
	_hub._live={}
	_hub._nodes={}
	_hub._host=null
	_hub.free()
	_help.free()
	_confirm.free()
	_navigation.free()''')
    sub('proof.size()==5','proof.size()==6')
    return raw.encode()
