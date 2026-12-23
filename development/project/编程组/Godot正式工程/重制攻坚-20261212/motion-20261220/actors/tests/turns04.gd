extends RefCounted
const Hooks := preload("res://motion/actors/hooks.gd")
const Art := preload("res://motion/asset_io.gd")
const Paths := preload("res://formal/data_paths.gd")
const TEN := {"5400":{"request":{"asset_key":"Prelude:CHR.LPK/ten01a.elg","role":"character_image","scene":"02_02a.sob","site":{"coordinate":"CODE","pc":5400},"source":"Prelude","use_id":null},"geometry":{"native_origin":[187,-26],"native_size":[495,626]},"sha256":"6d9e621a49001e55ee0fe3d6cc78c84862e10dfed4846d7cd58f5d7e34dc09fe","size":[1980,2504]},"5744":{"request":{"asset_key":"Prelude:CHR.LPK/ten01b.elg","role":"character_image","scene":"02_02a.sob","site":{"coordinate":"CODE","pc":5744},"source":"Prelude","use_id":null},"geometry":{"native_origin":[187,-26],"native_size":[479,626]},"sha256":"f88ca54a0cccbcb43a2b1a7e5f04777deaf31b91cf8dde85d92186dcde46b240","size":[2395,3130]}}
const People := preload("res://motion/actors.gd")
const Pages := preload("res://motion/actors/pages.gd")
const Modes := preload("res://motion/actors/poses.gd")
const VitaActors := preload("res://formal/otv_character_stage.gd")
var _errors := []

func _check(ok: bool, label: String) -> void:
	if not ok and _errors.size() < 48:
		_errors.append(label)


class Clock extends "res://motion/bridge.gd":
	var actors: Node
	var active := false
	var _stage_canvas: Node
	var _playing := true
	var _progress_modes := {"busy":false}
	var _confirm := {"visible":false}
	var _navigation := {"visible":false}
	var _overlay: Node
	var _age_rating := {"ready":true}
	var _ui := {"mode":"","pending_quick_load":null}
	var _state := {"kind":"line"}
	var _progress_epoch := 2
	var _restoring := false
	var _applying_route := false
	var _prelude_restore_pending := false
	var _quick_load_owner := 0
	var _force_skip_keys := []
	var _chapter_modifier_keys := []
	var _np_fast_input := []

	func _init() -> void:
		_host = self
		_accepted = true
		_accepted_epoch = _progress_epoch
		_accepted_state = _state
		_row = {"source":"Prelude","scene":"02_02a.sob","step":"test","epoch":2,"visit_id":"after-home"}

	func _stock_context(cut := false, stage: Node = null) -> Dictionary:
		# This isolated host cannot claim a production OT stage.
		return _row.duplicate() if not cut and stage == null and _stock_clock() == 1 else {}

	func _story_live() -> bool:
		return active

	func _request(key: String) -> Variant:
		return actors if active and key == "actors" else null


func _lifecycle(host: Node, gate: Clock, a: Dictionary, b: Dictionary, front: int, missing: bool, recover := false) -> Dictionary:
	var stage: Variant = load("res://candidate_stage_02.gd").new()
	stage.size = Vector2(800,600)
	gate.active = missing
	gate.add_child(stage)
	stage.set_process(false)
	# Both physical orders must resolve in the same process frame.
	stage.front = front
	var header := int(Art._header_state)
	if missing:
		Art._header_state = -1
	stage._actor(front,0,a)
	stage._copy()
	stage._actor(1-front,0,b)
	stage._start_transition(300,"cross")
	if not missing or recover:
		Art._header_state = header
	var current: TextureRect = stage._portrait_rows(stage.front)["0"].node
	var former: TextureRect = stage._portrait_rows(1-stage.front)["0"].node
	var delay: Variant = current.get_node_or_null(Pages.HOLD)
	var mirror: Variant = former.get_node_or_null(Pages.ECHO)
	var label := ("recovered" if recover else ("unavailable" if missing else "static"))+str(front)
	var report := {"front":front,"missing":missing,"start":gate._stock_nodes.size()}
	_check(delay!=null and mirror!=null and gate._stock_nodes.size()==2,label+"/registered")
	_check(not gate.is_processing() and not current.has_node(Hooks.CHILD) and not former.has_node(Hooks.CHILD),label+"/idle")
	if delay==null or mirror==null:
		Art._header_state=header
		stage.free()
		return report
	_check(delay.process_priority<mirror.process_priority,label+"/process-priority")
	delay.born = -1
	delay._process(0.050)
	gate._overlay = stage
	gate._sync_pause()
	delay._process(0.300)
	_check(is_equal_approx(delay.remaining,0.100) and delay.stock_paused and mirror.stock_paused,label+"/pause")
	report.paused_ms = roundi(delay.remaining*1000)
	await RenderingServer.frame_post_draw
	gate._overlay = null
	gate._sync_pause()
	delay._process(0.099)
	_check(delay.is_inside_tree() and delay.remaining>0 and mirror.base==a.texture and not current.has_node(Hooks.CHILD),label+"/149")
	report["at_149"]=[delay.is_inside_tree(),roundi(delay.remaining*1000),current.has_node(Hooks.CHILD)]
	var before := _sha_here(stage.viewports[stage.front])
	_check(before==_sha_here(stage.viewports[1-stage.front]),label+"/before")
	# At the next complete engine process the last millisecond expires.
	# Read immediately at post_draw, before any second process or settling frame.
	await host.get_tree().process_frame
	await RenderingServer.frame_post_draw
	var after := _sha_here(stage.viewports[stage.front])
	var target: Texture2D = current.texture
	var live: Variant = current.get_node_or_null(Hooks.CHILD)
	var source_ok: bool = (live!=null and live.snapshot().id=="portrait:ten01b" and not live.pending()
		and mirror.rig==live._rig and mirror.base==live._shown.base) if recover else (live==null and mirror.base==target)
	_check(not current.has_node(Pages.HOLD) and source_ok and gate._stock_nodes.size()==1,label+"/first-frame")
	report["recovered"]=recover
	report["live_on_first_frame"]=live!=null
	report["one_source"]=source_ok
	Art._header_state=header
	_check(before!=after and after==_sha_here(stage.viewports[1-stage.front]),label+"/same-render")
	report["frames"] = [before,after]
	stage._finish_transition()
	_check(gate._stock_nodes.is_empty(),label+"/after-finish")
	for mode: String in ["fast","restore","replacement","missed-fast"]:
		stage._copy()
		stage._actor(1-stage.front,0,a if current.texture==b.texture else b)
		if missing:
			Art._header_state = -1
		stage._start_transition(300,"cross")
		Art._header_state = header
		current = stage._portrait_rows(stage.front)["0"].node
		former = stage._portrait_rows(1-stage.front)["0"].node
		delay = current.get_node_or_null(Pages.HOLD)
		_check(delay!=null and former.has_node(Pages.ECHO),label+"/"+mode+"/before")
		if mode=="fast":
			gate.enter_fast()
		elif mode=="restore":
			gate._stock_changed(true)
		elif mode=="replacement":
			gate._release("test-reset")
		else:
			gate._ui.mode="快进"
			if delay:
				delay._process(0.2)
			var old_layer: Variant = former.get_node_or_null(Pages.ECHO)
			if old_layer:
				old_layer._process(0.2)
			gate._ui.mode=""
		var clean: bool = gate._stock_nodes.is_empty() and not current.has_node(Pages.HOLD) \
			and not former.has_node(Pages.ECHO) and current.self_modulate.a==1 and former.self_modulate.a==1
		_check(clean,label+"/"+mode+"/closed")
		report[mode]=clean
		stage._finish_transition()
	stage.free()
	gate.active=false
	_check(gate._stock_nodes.is_empty() and not gate.is_processing(),label+"/inactive")
	return report


func _ten(pc: String) -> Dictionary:
	var fixture: Dictionary = TEN[pc]
	var sha: String = fixture.sha256
	var path := Paths.root().path_join("image-library/objects/"+sha.left(2)+"/"+sha+".png")
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != sha:
		return {}
	var image := Image.new()
	if image.load_png_from_buffer(FileAccess.get_file_as_bytes(path)) != OK:
		return {}
	if image.get_size() != Vector2i(fixture.size[0],fixture.size[1]):
		return {}
	var extent: Array = fixture.geometry.native_size
	var point: Array = fixture.geometry.native_origin
	return {"source_bookmark_picture":{"request":fixture.request},"asset_key":fixture.request.asset_key,
		"origin":Vector2(point[0],point[1]),"size":Vector2(extent[0],extent[1]),"texture":ImageTexture.create_from_image(image)}


func _sha_here(board: SubViewport) -> String:
	var value: Image = board.get_texture().get_image()
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(value.get_data())
	return hash.finish().hex_encode()



const Mix05Adapter = preload("res://formal/ot_approx_transition_adapter.gd")

class Mix05Stage extends Control:
	var _eye_top := Control.new()
	var _pending := {}
	var observed: Array = []
	var success := true

	func _init() -> void:
		add_child(_eye_top)

	func _chapter_visual() -> Control:
		return self

	func _scaled_rect(rect: Rect2, _canvas: Vector2) -> Rect2:
		return rect

	func _install(_page: Dictionary, _catalog: Variant) -> bool:
		observed.append(get_meta(&"_portrait_publish_ms",{}).duplicate())
		return success


func _mix05() -> Dictionary:
	var sandbox := Mix05Stage.new()
	var adapter := Mix05Adapter.new(sandbox)
	var body := {"canvas":[800,600],"rect":[0,0,1,1],"opacity":1.0}
	var checks := {}
	for pair: Array in [[[800,20,445,580],true],[[-99,20,445,580],false],[[800,100,255,500],true],
			[[280,100,251,500],false],[[-445,0,445,580],true],[[-444,0,445,580],false],
			[[799,599,2,2],false],[[0,600,1,2],true],[[790,-20,80,160],false]]:
		body.rect = pair[0]
		checks["rect"+str(pair[0])] = adapter._outside_page(body) == pair[1]
	body.opacity = 0.0
	checks["transparent"] = adapter._outside_page(body)
	body.opacity = 1.0 / 255.0
	checks["visible_fraction"] = not adapter._outside_page(body)
	adapter.active = {"owner":7,"old_frame":{},"new_frame":{}}
	adapter._install_pose({"slots":[],"entries":["0"],"midpoint":false,"pure":false},{},{},{"duration_ms":300})
	adapter.material = ShaderMaterial.new()
	adapter.material.shader = Mix05Adapter.BasicShader
	var sample := {"elapsed_ms":87,"duration_ms":300,"recipe":{"kind":"cross"}}
	adapter._material_sample(sample)
	checks["native_phase"] = adapter._pose_slots.is_empty() and adapter._entry_slots == ["0"] \
			and is_equal_approx(float(adapter.material.get_shader_parameter("phase")),87.0 / 300.0)
	adapter._pose_slots.assign(["1"])
	for age: int in [0,87,150,299,331]:
		adapter._pose_age = age
		var event := {"owner":7,"event":"physical_swap","reason":"fixture"}
		var ok: bool = adapter._apply_event(event,null)
		checks["publish"+str(age)] = ok and sandbox.observed.back() == {"0":maxi(age,150),"1":age} \
				and adapter._pose_age == age and not sandbox.has_meta(&"_portrait_publish_ms")
	sandbox.set_meta(&"_portrait_publish_ms",{"outer":43})
	sandbox.success = false
	adapter.active.owner = 8
	var now := {"owner":8,"event":"physical_swap","reason":"immediate_H250"}
	checks["immediate_failure"] = not adapter._apply_event(now,null,["0"]) and sandbox.observed.back() == {"0":150} \
			and sandbox.get_meta(&"_portrait_publish_ms") == {"outer":43}
	sandbox.success = true
	checks["immediate_success"] = adapter._apply_event(now,null,["0"]) and sandbox.observed.back() == {"0":150} \
			and sandbox.get_meta(&"_portrait_publish_ms") == {"outer":43}
	adapter.reset()
	checks["cleared"] = adapter._entry_slots.is_empty() and adapter._pose_slots.is_empty()
	sandbox.free()
	for label: String in checks:
		_check(checks[label], "mix05-"+label)
	return {"ok":not checks.values().has(false),"checks":checks}


const VITA_SCENES := {"8277":{"source_site":{"coordinate":"PSV_BYTE","offset":8277,"end":8998,"line":391,"site_sha256":"54e41639f24f6acfa3c15537ce3a2ba0d4ebcc7050a4eabdfeeee02de62e9ead"},"source_fields":{"SpriteMax":3},"id":"otv-character:M03_01:8277","kind":"CharacterOpenBS","task":"Task540","children":[{"slot":"Chara0","fields":{"Number":[4,0,7,0,0],"Position":[1044,0],"Priority":9,"Grayscale":1},"source_number":[4,0,7,0,0],"copy":0,"actor_instance":4,"pose_binding":{"use_id":101562,"asset_key":"CHR.cpk::ST_MIY07.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[473,630],"raster_size":[473,630]},"path":"res://media/a5/a5e47fa1cd7d8a3574495763f3ce76cf24af5280ee3c65a0744763f2efa02392.png","sha256":"a5e47fa1cd7d8a3574495763f3ce76cf24af5280ee3c65a0744763f2efa02392","bytes":192043,"source_catalog_use_id":101561,"source_catalog_asset_key":"SCRIPT.cpk::chr004.txt","source_native_request":{"cache_key":98000000,"line":384,"member":"chr004.txt","native_request_group":980,"part":0,"pose":[0,7,0,0],"texture_id":979},"source_slot_condition":{"copy":0,"owner":4,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Grayscale":1,"Number":[4,0,7,0,0],"Priority":9},"slot_line":396,"source_fields":{"SpriteMax":3},"source_number":[4,0,7,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[0,0,1,0,0],"Position":[640,0],"Priority":7,"Grayscale":1},"source_number":[0,0,1,0,0],"copy":0,"actor_instance":0,"pose_binding":{"use_id":101564,"asset_key":"CHR.cpk::ST_ASU01.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[473,630],"raster_size":[473,630]},"path":"res://media/84/84820c3b87c014158de9ef982a1d238242749ec2310010431750b3713d79b284.png","sha256":"84820c3b87c014158de9ef982a1d238242749ec2310010431750b3713d79b284","bytes":263600,"source_catalog_use_id":101563,"source_catalog_asset_key":"SCRIPT.cpk::chr000.txt","source_native_request":{"cache_key":16600000,"line":9,"member":"chr000.txt","native_request_group":166,"part":0,"pose":[0,1,0,0],"texture_id":165},"source_slot_condition":{"copy":0,"owner":0,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Grayscale":1,"Number":[0,0,1,0,0],"Priority":7},"slot_line":403,"source_fields":{"SpriteMax":3},"source_number":[0,0,1,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara2","fields":{"Number":[101,0,1,0,0],"Position":[236,0],"Priority":8,"Grayscale":1},"source_number":[101,0,1,0,0],"copy":0,"actor_instance":101,"pose_binding":{"use_id":101566,"asset_key":"CHR.cpk::ST_KUR01.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/81/819e7152c19a52280074efa7928cde45590f98de090e25918c8ccc28bea47475.png","sha256":"819e7152c19a52280074efa7928cde45590f98de090e25918c8ccc28bea47475","bytes":215654,"source_catalog_use_id":101565,"source_catalog_asset_key":"SCRIPT.cpk::chr101.txt","source_native_request":{"cache_key":75700000,"line":9,"member":"chr101.txt","native_request_group":757,"part":0,"pose":[0,1,0,0],"texture_id":756},"source_slot_condition":{"copy":0,"owner":101,"ready_gate":"original pose/material availability","slot":"Chara2","slot_fields":{"Grayscale":1,"Number":[101,0,1,0,0],"Priority":8},"slot_line":410,"source_fields":{"SpriteMax":3},"source_number":[101,0,1,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"10664":{"source_site":{"coordinate":"PSV_BYTE","offset":10664,"end":11198,"line":515,"site_sha256":"69ece3030187a07eb379e6148479b04a24cdcdaeafa86e49e896729ebe5be254"},"source_fields":{"SpriteMax":2},"id":"otv-character:M03_01:10664","kind":"CharacterOpenBS","task":"Task660","children":[{"slot":"Chara0","fields":{"Number":[4,0,7,7,0],"Position":[944,0],"Priority":9},"source_number":[4,0,7,7,0],"copy":0,"actor_instance":4,"pose_binding":{"use_id":101572,"asset_key":"CHR.cpk::ST_MIY07G.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[473,630],"raster_size":[473,630]},"path":"res://media/14/14caf25fb567ec43bb087b02f28ea4836662c757281739b8e7a1536f8b8605da.png","sha256":"14caf25fb567ec43bb087b02f28ea4836662c757281739b8e7a1536f8b8605da","bytes":217991,"source_catalog_use_id":101571,"source_catalog_asset_key":"SCRIPT.cpk::chr004.txt","source_native_request":{"cache_key":98700000,"line":419,"member":"chr004.txt","native_request_group":987,"part":0,"pose":[0,7,7,0],"texture_id":986},"source_slot_condition":{"copy":0,"owner":4,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Number":[4,0,7,7,0],"Priority":9},"slot_line":520,"source_fields":{"SpriteMax":2},"source_number":[4,0,7,7,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[101,0,1,7,0],"Position":[336,0],"Priority":8},"source_number":[101,0,1,7,0],"copy":0,"actor_instance":101,"pose_binding":{"use_id":101574,"asset_key":"CHR.cpk::ST_KUR01G.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/1c/1c13668a00c7ec3cdace2768ebe2c067f4cf90a4360182fef7f31e36c0837ace.png","sha256":"1c13668a00c7ec3cdace2768ebe2c067f4cf90a4360182fef7f31e36c0837ace","bytes":211223,"source_catalog_use_id":101573,"source_catalog_asset_key":"SCRIPT.cpk::chr101.txt","source_native_request":{"cache_key":76400000,"line":44,"member":"chr101.txt","native_request_group":764,"part":0,"pose":[0,1,7,0],"texture_id":763},"source_slot_condition":{"copy":0,"owner":101,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Number":[101,0,1,7,0],"Priority":8},"slot_line":526,"source_fields":{"SpriteMax":2},"source_number":[101,0,1,7,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"8718":{"source_site":{"coordinate":"PSV_BYTE","offset":8718,"end":9103,"line":393,"site_sha256":"83b6a81ab571792bcb2b4d1841265370658385a9861dc1b27d5cf9731289c977"},"source_fields":{"SpriteMax":1,"Fade":0,"FadeWait":1},"id":"otv-character:M06_02:8718","kind":"CharacterOpen","task":"Task510","children":[{"slot":"Chara0","fields":{"Number":[211,0,2,8,0],"Position":[640,0]},"source_number":[211,0,2,8,0],"copy":0,"actor_instance":211,"pose_binding":{"use_id":102602,"asset_key":"CHR.cpk::ST_SAK02H.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[556,630],"raster_size":[556,630]},"path":"res://media/b3/b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e.png","sha256":"b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e","bytes":193118,"source_catalog_use_id":102601,"source_catalog_asset_key":"SCRIPT.cpk::chr211.txt","source_native_request":{"cache_key":111100000,"line":99,"member":"chr211.txt","native_request_group":1111,"part":0,"pose":[0,2,8,0],"texture_id":1110},"source_slot_condition":{"copy":0,"owner":211,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Number":[211,0,2,8,0]},"slot_line":398,"source_fields":{"Fade":0,"FadeWait":1,"SpriteMax":1},"source_number":[211,0,2,8,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"10325":{"source_site":{"coordinate":"PSV_BYTE","offset":10325,"end":10875,"line":468,"site_sha256":"0d7599b7f5301031658315456c63f077d5fff348cdb37b1356fb7c4a3ecb2983"},"source_fields":{"SpriteMax":2},"id":"otv-character:M06_02:10325","kind":"CharacterOpenBS","task":"Task580","children":[{"slot":"Chara0","fields":{"Number":[211,0,1,0,0],"Position":[336,0],"Priority":8,"Grayscale":1},"source_number":[211,0,1,0,0],"copy":0,"actor_instance":211,"pose_binding":{"use_id":102607,"asset_key":"CHR.cpk::ST_SAK01.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[556,630],"raster_size":[556,630]},"path":"res://media/0d/0dc97501ce899e19586856967ad1730b8d4ab1c5c9b197f036fd412a2d3b7356.png","sha256":"0dc97501ce899e19586856967ad1730b8d4ab1c5c9b197f036fd412a2d3b7356","bytes":206731,"source_catalog_use_id":102606,"source_catalog_asset_key":"SCRIPT.cpk::chr211.txt","source_native_request":{"cache_key":109300000,"line":9,"member":"chr211.txt","native_request_group":1093,"part":0,"pose":[0,1,0,0],"texture_id":1092},"source_slot_condition":{"copy":0,"owner":211,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Grayscale":1,"Number":[211,0,1,0,0],"Priority":8},"slot_line":473,"source_fields":{"SpriteMax":2},"source_number":[211,0,1,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[4,0,4,2,0],"Position":[944,0],"Priority":9,"Grayscale":1},"source_number":[4,0,4,2,0],"copy":0,"actor_instance":4,"pose_binding":{"use_id":102609,"asset_key":"CHR.cpk::ST_MIY04B.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[520,630],"raster_size":[520,630]},"path":"res://media/ef/eff63715090ab3bc1a5796e4912c12fbb3f036eb61e1c8e1ccb680a431462c57.png","sha256":"eff63715090ab3bc1a5796e4912c12fbb3f036eb61e1c8e1ccb680a431462c57","bytes":272895,"source_catalog_use_id":102608,"source_catalog_asset_key":"SCRIPT.cpk::chr004.txt","source_native_request":{"cache_key":95200000,"line":244,"member":"chr004.txt","native_request_group":952,"part":0,"pose":[0,4,2,0],"texture_id":951},"source_slot_condition":{"copy":0,"owner":4,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Grayscale":1,"Number":[4,0,4,2,0],"Priority":9},"slot_line":480,"source_fields":{"SpriteMax":2},"source_number":[4,0,4,2,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"11962":{"source_site":{"coordinate":"PSV_BYTE","offset":11962,"end":12339,"line":554,"site_sha256":"00a26198ff8cbc6f6913f77111e6aaac223fbec7420b1fc5e21070a9ba9c20f1"},"source_fields":{"SpriteMax":1},"id":"otv-character:M06_02:11962","kind":"CharacterOpenBS","task":"Task670","children":[{"slot":"Chara0","fields":{"Number":[211,0,2,8,0],"Position":[640,0],"Priority":9},"source_number":[211,0,2,8,0],"copy":0,"actor_instance":211,"pose_binding":{"use_id":102613,"asset_key":"CHR.cpk::ST_SAK02H.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[556,630],"raster_size":[556,630]},"path":"res://media/b3/b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e.png","sha256":"b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e","bytes":193118,"source_catalog_use_id":102612,"source_catalog_asset_key":"SCRIPT.cpk::chr211.txt","source_native_request":{"cache_key":111100000,"line":99,"member":"chr211.txt","native_request_group":1111,"part":0,"pose":[0,2,8,0],"texture_id":1110},"source_slot_condition":{"copy":0,"owner":211,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Number":[211,0,2,8,0],"Priority":9},"slot_line":559,"source_fields":{"SpriteMax":1},"source_number":[211,0,2,8,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"43402":{"source_site":{"coordinate":"PSV_BYTE","offset":43402,"end":43811,"line":2090,"site_sha256":"8b487ed1ff0d9eb496fbd0c34f0f6bab62ddc4146f850d64e2e0c1e8659ab4a5"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M08_01:43402","kind":"CharacterOpen","task":"Task2340","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,5,0],"Position":[640,0],"Color":[255,236,220,255]},"source_number":[1,0,1,5,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103159,"asset_key":"CHR.cpk::ST_HIY01E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/e5/e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831.png","sha256":"e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831","bytes":217413,"source_catalog_use_id":103158,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38200000,"line":34,"member":"chr001.txt","native_request_group":382,"part":0,"pose":[0,1,5,0],"texture_id":381},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Color":[255,236,220,255],"Number":[1,0,1,5,0]},"slot_line":2094,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[1,0,1,5,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"45069":{"source_site":{"coordinate":"PSV_BYTE","offset":45069,"end":45679,"line":2160,"site_sha256":"c2cd00fb26b197b3daa7654e44741f849ed52cd08648a5c7e5bd52b73ac5fb4b"},"source_fields":{"SpriteMax":2},"id":"otv-character:M08_01:45069","kind":"CharacterOpenBS","task":"Task2400","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,9,0],"Position":[336,0],"Priority":8,"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[1,0,1,9,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103162,"asset_key":"CHR.cpk::ST_HIY01I.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/11/1123f7980d203493859a874f3a2e6c4423f21e821afd783e5a72267e851b048b.png","sha256":"1123f7980d203493859a874f3a2e6c4423f21e821afd783e5a72267e851b048b","bytes":220557,"source_catalog_use_id":103161,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38600000,"line":54,"member":"chr001.txt","native_request_group":386,"part":0,"pose":[0,1,9,0],"texture_id":385},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[1,0,1,9,0],"Priority":8},"slot_line":2165,"source_fields":{"SpriteMax":2},"source_number":[1,0,1,9,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[100,0,2,4,0],"Position":[944,0],"Priority":9,"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[100,0,2,4,0],"copy":0,"actor_instance":100,"pose_binding":{"use_id":103164,"asset_key":"CHR.cpk::ST_KAA02D.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/94/94b9ec0f3efadd10dc7adf8e0ffadae97767f18f591fa3b2bedadb84bbc9648a.png","sha256":"94b9ec0f3efadd10dc7adf8e0ffadae97767f18f591fa3b2bedadb84bbc9648a","bytes":173335,"source_catalog_use_id":103163,"source_catalog_asset_key":"SCRIPT.cpk::chr100.txt","source_native_request":{"cache_key":49600000,"line":79,"member":"chr100.txt","native_request_group":496,"part":0,"pose":[0,2,4,0],"texture_id":495},"source_slot_condition":{"copy":0,"owner":100,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[100,0,2,4,0],"Priority":9},"slot_line":2173,"source_fields":{"SpriteMax":2},"source_number":[100,0,2,4,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"47325":{"source_site":{"coordinate":"PSV_BYTE","offset":47325,"end":47770,"line":2257,"site_sha256":"3d11bff47d17c9b2cbc15d4e63dfbd2618e1a20d7b1679e73c0b1d78ac7536b5"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M08_01:47325","kind":"CharacterOpen","task":"Task2470","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,4,0],"Position":[336,0],"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[1,0,1,4,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103172,"asset_key":"CHR.cpk::ST_HIY01D.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/ec/ec98c9bd0233a1b415d361f29a74d7ec44bb6a7ded42d3faadafc436a5eaf920.png","sha256":"ec98c9bd0233a1b415d361f29a74d7ec44bb6a7ded42d3faadafc436a5eaf920","bytes":221138,"source_catalog_use_id":103171,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38100000,"line":29,"member":"chr001.txt","native_request_group":381,"part":0,"pose":[0,1,4,0],"texture_id":380},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[1,0,1,4,0]},"slot_line":2261,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[1,0,1,4,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"48005":{"source_site":{"coordinate":"PSV_BYTE","offset":48005,"end":48452,"line":2284,"site_sha256":"33c4b668971ad4aa72b264c7e1ddc1fed0a5ebdf105d772f6dc65214de67cf95"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M08_01:48005","kind":"CharacterOpen","task":"Task2490","children":[{"slot":"Chara0","fields":{"Number":[100,0,2,5,0],"Position":[944,0],"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[100,0,2,5,0],"copy":0,"actor_instance":100,"pose_binding":{"use_id":103175,"asset_key":"CHR.cpk::ST_KAA02E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/68/688a0afc0de8b0eeca2158ee647fce71fa4a78ec578acc4ba8a1a2ba957b4c5f.png","sha256":"688a0afc0de8b0eeca2158ee647fce71fa4a78ec578acc4ba8a1a2ba957b4c5f","bytes":167044,"source_catalog_use_id":103174,"source_catalog_asset_key":"SCRIPT.cpk::chr100.txt","source_native_request":{"cache_key":49700000,"line":84,"member":"chr100.txt","native_request_group":497,"part":0,"pose":[0,2,5,0],"texture_id":496},"source_slot_condition":{"copy":0,"owner":100,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[100,0,2,5,0]},"slot_line":2288,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[100,0,2,5,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"49281":{"source_site":{"coordinate":"PSV_BYTE","offset":49281,"end":49678,"line":2333,"site_sha256":"2a7c69461ac728b6b04c7da975b96f8699e9a40c4d28dd826376fb3b3e94d30b"},"source_fields":{"SpriteMax":1},"id":"otv-character:M08_01:49281","kind":"CharacterOpenBS","task":"Task2530","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,5,0],"Position":[640,0],"Color":[255,236,220,255]},"source_number":[1,0,1,5,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103178,"asset_key":"CHR.cpk::ST_HIY01E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/e5/e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831.png","sha256":"e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831","bytes":217413,"source_catalog_use_id":103177,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38200000,"line":34,"member":"chr001.txt","native_request_group":382,"part":0,"pose":[0,1,5,0],"texture_id":381},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Color":[255,236,220,255],"Number":[1,0,1,5,0]},"slot_line":2338,"source_fields":{"SpriteMax":1},"source_number":[1,0,1,5,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]}}

# Direct, post-route tests of real owners. These calls do not advance story.
func execute(host: Node, player: Variant) -> Dictionary:
	if not is_instance_valid(host) or not is_instance_valid(player) or player._playing:
		return {"ok":false,"errors":["story-not-retired"]}
	var first := Time.get_ticks_msec()
	var result := {"lifecycle":[],"adoption":[],"np":[],"mix05":_mix05()}
	var old := str(Art.stats().mode)
	if old=="static":
		Art.configure("standard")
	var a := _ten("5400")
	var b := _ten("5744")
	if Art.available() and not a.is_empty() and not b.is_empty() and player._presentation and player._presentation._catalog:
		var board := SubViewport.new()
		board.size=Vector2i(1280,720)
		board.disable_3d=true
		board.render_target_update_mode=SubViewport.UPDATE_ALWAYS
		host.add_child(board)
		var gate := Clock.new()
		board.add_child(gate)
		gate.set_process(false)
		gate.set_meta(&"_wingless_motion_owner",gate)
		gate.actors=People.new()
		gate.add_child(gate.actors)
		gate.actors.setup(gate)
		gate.actors.configure({"actors":true,"mode":"standard"})
		for front: int in 2:
			for condition: int in 3:
				result.lifecycle.append(await _lifecycle(host,gate,a,b,front,condition>0,condition==2))
		var catalog: Variant=player._presentation._catalog
		for sequence: Array in [
				["M06_02",["8718"],"10325","211",133,true,false],
				["M06_02",["10325"],"11962","211",133,false,true],
				["M08_01",["43402"],"45069","1",250,false,false],
				["M08_01",["47325","48005"],"49281","1",250,true,true]]:
			result.adoption.append(_repeat_vita(gate,catalog,sequence))
		for setting: String in ["static","missing","dynamic"]:
			result.np.append(await _np_cross(host,board,gate,catalog,setting))
		gate.remove_meta(&"_wingless_motion_owner")
		board.free()
		await host.get_tree().process_frame
	else:
		_errors.append("media-unavailable")
	if old=="static":
		Art.configure(old)
	return {"ok":_errors.is_empty(),"errors":_errors,"elapsed_ms":Time.get_ticks_msec()-first,"turns":result}


func _mount_vita(people: Variant, scene: String, slots: Array, parent: Node2D, staged: bool) -> bool:
	for id: String in slots:
		var row: Dictionary = VITA_SCENES[id]
		people._pins[row.id]={"scene":scene,"row":row}
		for child: Dictionary in row.children:
			var tex: Texture2D=people._texture(child.pose_binding,row,scene)
			var table: Dictionary=people._staged if staged else people._actors
			if tex==null or not people._open(table,parent,child,tex,staged,row.source_fields):
				return false
			var actor: Dictionary=table[str(int(child.actor_instance))]
			actor.saved_origin={"scene":scene,"id":row.id,"use_id":child.pose_binding.use_id,
				"fingerprint":people.saved_texture_fingerprint}
			if not staged:
				people._bind_story(actor,row,scene)
	return true


func _match_owner(real: CanvasItem, passive: CanvasItem, dynamic: bool) -> bool:
	var echo: Variant=passive.get_node_or_null(Pages.ECHO)
	var live: Variant=real.get_node_or_null(Hooks.CHILD)
	if not echo or echo.donor!=real or passive.has_node(Hooks.CHILD) or passive.has_meta(Hooks.META) \
			or real.has_node(Pages.HOLD) or passive.has_node(Pages.HOLD) or passive.self_modulate.a!=0.0:
		return false
	echo.refresh()
	if dynamic:
		return live!=null and live.snapshot().ready and not live.pending() and echo.base==live._shown.base \
			and echo.rig==live._rig and real.self_modulate.a==0.0 and echo.material==live.material \
			and (passive.get_transform()*echo.transform).is_equal_approx(real.get_transform()*live.transform)
	return live==null and echo.base==real.get("texture") and echo.rig==null \
		and (passive.get_transform()*echo.transform).is_equal_approx(real.get_transform())


func _repeat_vita(gate: Clock,catalog: Variant, seq: Array) -> Dictionary:
	var scenario: String=seq[0]
	var key: String=seq[3]
	var delayed: int=seq[4]
	var active: bool=seq[5]
	var cancelled: bool=seq[6]
	var label: String="vita/"+seq[2]
	gate.active=active
	gate._row={"source":"OTV","scene":scenario,"step":seq[2],"epoch":"otv-test","visit_id":"after-home"}
	var people := VitaActors.new()
	var front := Node2D.new()
	var spare := Node2D.new()
	for part: Node in [people,front,spare]:
		gate.add_child(part)
	people.set_process(false)
	people._catalog=catalog
	var opened := _mount_vita(people,scenario,seq[1],front,false) and _mount_vita(people,scenario,[seq[2]],spare,true)
	var report := {"pc":seq[2],"scene":scenario,"dynamic":active,"cancelled":cancelled,"handoff":delayed}
	_check(opened,label+"/open")
	if opened and people._actors.has(key) and people._staged.has(key):
		people._process(0.6)
		var first: Sprite2D=people._actors[key].node
		var last: Sprite2D=people._staged[key].node
		var original := [first.get_transform(),last.get_transform(),first.material,last.material]
		gate.actors.set_process(false)
		people.begin_pose_pages()
		people.set_pose_elapsed(float(delayed-1)/1000.0)
		report["initial"]=_match_owner(first,last,active)
		_check(report.initial,label+"/before-handoff")
		people.set_pose_elapsed(8.0/60.0 if delayed==133 else 0.25)
		var previous := people.adopt_staged_logical()
		gate.actors.set_process(false)
		report["adopted"]=_match_owner(last,first,active)
		_check(report.adopted and not people._native_handoff and people._pose_elapsed_ms==0,label+"/instant")
		_check(original==[first.get_transform(),last.get_transform(),first.material,last.material],label+"/transforms")
		if not cancelled:
			people.finish_adoption(previous,spare,front)
			_check(front.get_child_count()==0 and spare.get_child_count()>0 and people._outgoing_actors.is_empty(),label+"/accepted")
	else:
		_errors.append(label+"/missing-slot")
	people.retire_display()
	_check(spare.get_child_count()+front.get_child_count()==0 and gate._stock_nodes.is_empty(),label+"/clear")
	gate.actors.reset(label)
	for part: Node in [people,front,spare]:
		part.free()
	gate.active=false
	return report

const NativePage := preload("res://formal/ota_original_stage.gd")
const NP := preload("res://formal/np_r10_presentation.gd")
const NP_PATH := "res://formal/np_r10_data/a03_a0.json"


func _np_records() -> Dictionary:
	if FileAccess.get_sha256(NP_PATH)!="1a5681bfb1eacdd9ad854e5b518a978c308a615a74e04d8411f0702861d7449b":
		return {}
	var raw: Variant=JSON.parse_string(FileAccess.get_file_as_string(NP_PATH))
	var chosen := {}
	for step: Dictionary in raw.steps:
		var pc := str(int(step.origin.site.CODE))
		if pc in ["14980","46548","47264","47400"]:
			chosen[pc]=step.np_node.semantics
	return chosen


func _np_command(np: Variant, row: Dictionary, result: Dictionary) -> void:
	var rows: Array[Dictionary]=[]
	for index: Variant in row.asset_uses:
		var material: Dictionary=np._media.material(int(index))
		if material.is_empty():
			result["error"]="missing-"+str(index)
			return
		rows.append(material)
	var answer: Dictionary
	if row.rule=="draw_bustshot":
		answer=await np._actor_call({},row.rule,row.source_push_order,rows,{})
	else:
		answer=await np._draw_scene({},row.rule,row.source_push_order,rows,{})
	result["done"]=answer.get("ok",false)
	result["status"]=answer.get("status","")


func _np_frame(host: Node, np: Variant, gate: Clock, now: int) -> void:
	np._clock_ms=now
	await host.get_tree().process_frame
	gate.actors.set_process(false)
	await RenderingServer.frame_post_draw


func _cross_admission(gate: Clock, pair: Array) -> Dictionary:
	var old := {"0":pair[0]}
	var live := {"1":pair[1]}
	var context := gate._row
	var extra := {"2":pair[0]}
	# Filter eligibility only. These nodes retain their original source;
	# no foreign texture is submitted to the OTA renderer.
	var host := Control.new()
	var page := NativePage.new(host)
	var row := {"asset":pair[0].asset,"rect":[0,0,1280,720]}
	page._actor_nodes.append({"0":pair[0].node})
	page._pages.append({"rows":{"0":row}})
	var accepted: bool=page._portrait_rows(0).has("0")
	row["actor_tone"]={"grayscale":1.0}
	var gray: bool=page._portrait_rows(0).is_empty()
	row.erase("actor_tone")
	row["actor_blur_radius"]=2.0
	var blur: bool=page._portrait_rows(0).is_empty()
	host.free()
	var foreign := context.merged({"scene":"another"},true)
	var checks := {"gray_guard":accepted and gray and blur,"crossed":Hooks.scene_pairs(context,old,live,true).has("1"),
		"reverse":Hooks.scene_pairs(context,live,old,true).has("0"),
		"moved":Hooks.scene_pairs(context,old,extra,true).is_empty(),
		"same_slot":Hooks.scene_pairs(context,old,live,false).is_empty(),
		"stale":Hooks.scene_pairs(foreign,old,live,true).is_empty(),
		"duplicate_old":Hooks.scene_pairs(context,old.merged(extra),live,true).is_empty(),
		"duplicate_new":Hooks.scene_pairs(context,live,old.merged(extra),true).is_empty(),
		"missing":Hooks.scene_pairs(context,{"0":{"node":null}},live,true).is_empty()}
	_check(not checks.values().has(false),"scene/identified")
	return checks


func _np_cross(host: Node, board: SubViewport, gate: Clock, catalog: Variant, setting: String) -> Dictionary:
	var rows := _np_records()
	var label := "np/"+setting
	if rows.size()!=4:
		_errors.append(label+"/records")
		return {}
	var backup := int(Art._header_state)
	if setting=="missing":
		Art._header_state=-1
	gate.active=setting!="static"
	gate._row={"source":"NP","scene":"np-v101-bgi1539:data01100.arc:a03_a0","step":"a03_a0/CODE/47264",
		"epoch":"np-test","visit_id":"after-home"}
	var dynamic := setting=="dynamic"
	var np := NP.new()
	np.size=Vector2(1280,720)
	gate.add_child(np)
	np._media.configure(catalog)
	np.show()
	np.set_process(false)
	var reading := {}
	_np_command(np,rows["14980"],reading)
	_check(reading.get("done",false) and np._pending.has("5") and np._actor_nodes.is_empty(),label+"/pending")
	var visible := {}
	_np_command(np,rows["46548"],visible)
	await _np_frame(host,np,gate,300)
	_check(visible.get("done",false) and np._actor_nodes.has("5") and np._pending.has("5"),label+"/old")
	var report := {"mode":setting,"deferred":reading,"before":visible,"frames":{}}
	var passage := {}
	_np_command(np,rows["47264"],passage)
	gate.actors.set_process(false)
	report["pair"]=np._scene_pairs.has("5")
	_check(report.pair and np._scene_pairs.size()==1 and np._pending.is_empty(),label+"/pair")
	if report.pair:
		var pair: Array=np._scene_pairs["5"]
		report["selection"]=_cross_admission(gate,pair)
		_check(int(pair[0].asset.use_id)==717515 and int(pair[1].asset.use_id)==717321,label+"/sources")
		var initial := [pair[0].node.position,pair[1].node.position,pair[0].node.z_index,pair[1].node.z_index]
		_check(initial==[Vector2(250,0),Vector2(50,0),0,10] and np._retired_layers.z_index==1136,label+"/layout")
		for ms: int in [0,374,375,376,749]:
			await _np_frame(host,np,gate,300+ms)
			var after := ms>=375
			var current: TextureRect=pair[1 if after else 0].node
			var shadow: TextureRect=pair[0 if after else 1].node
			var one := _match_owner(current,shadow,dynamic)
			var alpha: float=np._retired_layers.modulate.a
			_check(np._scene_changed==after and one and is_equal_approx(alpha,1.0-float(ms)/750.0),label+"/real/"+str(ms))
			_check(initial==[pair[0].node.position,pair[1].node.position,pair[0].node.z_index,pair[1].node.z_index],label+"/unchanged")
			var entries := 0
			if dynamic:
				gate.actors._advance_visible(0.016,gate._row,{"active":true,"character_id":"asu","mouth":0.76,"speech":1.0})
				for entry: Dictionary in gate.actors._actors.values():
					if entry.driven:
						entries+=1
				_check(entries==1 and gate.actors.active_count()==1,label+"/speaker/"+str(ms))
			report.frames[str(ms)]={"use":int(pair[1 if after else 0].asset.use_id),"alpha":alpha,
				"one_source":one,"drivers":entries,"viewport":_sha_here(board)}
	await _np_frame(host,np,gate,1050)
	report["complete"]=passage
	_check(passage.get("done",false) and np._scene_pairs.is_empty() and np._retired_layers.get_child_count()==0 \
			and np._actor_nodes.has("5") and not np._actor_nodes["5"].has_node(Pages.HOLD),label+"/completed")
	if np._actor_nodes.has("5"):
		var slot: Variant=np._actor_nodes["5"].get_node_or_null(Hooks.CHILD)
		_check((slot!=null and not slot.pending()) if dynamic else slot==null,label+"/settled")
	var next := {}
	_np_command(np,rows["47400"],next)
	await _np_frame(host,np,gate,1800)
	_check(next.get("done",false) and np._actor_nodes.is_empty() and np._retired_layers.get_child_count()==0,label+"/next")
	report["next"]=next
	np.reset()
	np.free()
	gate.actors.reset(label)
	gate.active=false
	Art._header_state=backup
	_check(gate._stock_nodes.is_empty() and gate.actors._actors.is_empty(),label+"/released")
	return report
