extends RefCounted
## Optional launcher probe. Never included in production.txt. No actor, rendering, stage or user data.
const Identity := preload("res://motion/identity.gd")


static func check() -> Dictionary:
	return _run(false)


static func check_all() -> Dictionary:
	return _run(true)


static func _assert(report: Dictionary, value: bool, label: String) -> void:
	if value:
		return
	report.ok = false
	if report.errors.size() < 16:
		report.errors.append(label)


static func _run(full: bool) -> Dictionary:
	var started := Time.get_ticks_usec()
	var summary := {"whole":0,"secondary":0,"legacy":0,"products":0,"negative":0,"variants":{}}
	var result := {"ok":true,"errors":[],"summary":summary}
	var chosen := {}
	for source: String in ["OT","OTA","OTR","OTV","NP","Prelude"]:
		var path := "res://motion/identity/source-" + source + ".json"
		if not FileAccess.file_exists(path):
			_assert(result,false,"missing " + source)
			continue
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
		if not data is Dictionary or not data.get("views") is Array:
			_assert(result,false,"bad source " + source)
			continue
		var assets: Array = data.views
		for scene: String in data.scenes:
			for compact: Array in data.scenes[scene]:
				var row: Array = assets[int(compact[3])]
				var tag := "%s/%s/%s" % [source,compact[2],row[6]]
				if chosen.has(tag) and not full:
					continue
				var q := {"source":source,"scene":scene,"asset_key":row[1],"site":compact[0],
					"role":compact[2],"use_id":compact[1]}
				var context := {"source":source,"scene":scene,"step":"probe"}
				var dims := Vector2i(int(row[2][0]),int(row[2][1]))
				var found := Identity.resolve(q,dims,context)
				_assert(result,found.get("id") == row[0] and found.get("face_only") == row[11],tag + " " + str(q.use_id))
				if row[11]:
					summary.secondary += 1
					_assert(result,found.get("eligible") == false,"secondary admitted")
				else:
					summary.whole += 1
					var profile := Identity.profile(row[0])
					_assert(result,found.get("transform") == row[3] and found.get("image_size") == profile.get("size")
						and found.get("body") is Dictionary and found.get("facial") is Dictionary and not str(found.get("character_id","")).is_empty(),tag + " profile")
				if chosen.has(tag):
					continue
				chosen[tag] = true
				var asset := {"image_selection_request":q}
				if source == "Prelude":
					asset = {"source_bookmark_picture":{"request":q}}
				elif row[6] == "pc_r16":
					asset["scoped_pc_portrait"] = {"recipe":row[12],"original_sha256":row[13],
						"native_size":row[4],"native_origin":row[5],"request":q}
				_assert(result,Identity.resolve(asset,dims,context).get("id") == row[0],tag + " wrapped")
				for field: String in ["scene","role","site","asset_key","source","use_id"]:
					var bad := q.duplicate(true)
					bad[field] = -1 if field == "use_id" else ".invalid"
					_assert(result,Identity.resolve(bad,dims,context).is_empty(),tag + " " + field)
					summary.negative += 1
				_assert(result,Identity.resolve(asset,dims + Vector2i(1,0),context).is_empty(),tag + " dimensions")
				summary.negative += 1
		var one := false
		for scene: String in data.media:
			for id: String in data.media[scene]:
				if one and not full:
					break
				var art := Identity.by_id(id)
				var size: Array = art.get("size",[0,0])
				var dims := Vector2i(int(size[0]),int(size[1]))
				var digest := str(art.get("sha256",""))
				var uri := "res://media/" + digest.left(2) + "/" + digest + ".png"
				var asset := {"operation":"file","files":{"main":uri},"geometry":{"raster_size":size},"runtime_binding":null}
				var context := {"source":source,"scene":scene,"step":"probe"}
				_assert(result,Identity.resolve(asset,dims,context).get("id") == id,"legacy " + id)
				if not one:
					_assert(result,Identity.resolve(asset,dims).is_empty(),"legacy without context")
					asset.files.main = "res://wrong/" + digest + ".png"
					_assert(result,Identity.resolve(asset,dims,context).is_empty(),"legacy URI")
					summary.negative += 2
				one = true
				summary.legacy += 1
			if one and not full:
				break
		for key: String in data.products:
			var record: Array = data.products[key]
			var proof: Dictionary = record[1]
			var asset := {"exact_product_actor_recipe":proof,"files":record[2],"geometry":record[3],"operation":"replace_rgba","runtime_binding":null}
			var context := {"source":source,"scene":proof.scene,"step":proof.step}
			var response := Identity.resolve(asset,Vector2i(810,998),context)
			_assert(result,response.get("id") == record[0],"product " + str(record[0]))
			summary.products += 1
			var invalid := asset.duplicate(true)
			invalid.geometry.patch_rect[0] += 1
			_assert(result,Identity.resolve(invalid,Vector2i(810,998),context).is_empty(),"product patch")
			summary.negative += 1
			if not full:
				break
	if full:
		_assert(result,summary.whole == 24456 and summary.secondary == 259 and summary.products == 60,"coverage")
	_assert(result,chosen.size() >= 12,"source/role coverage")
	summary.variants = chosen.keys()
	summary.usec = Time.get_ticks_usec() - started
	return result


const PROBE_SHA := "d08c98e7c4b36aabbf13f368e91d0e607bed68d23a69dcdcc55c75bb42892619"
const ISSUED := {"asu02":{"request":{"source":"OT","scene":"s01_04d.sob","site":2092,"use_id":6758,"role":"portrait_set","asset_key":"OT:CHR.LPK/asu02.elg"},"raster_size":[946,1082],"sha256":"1da0a9f351239883c794101d445839e9e306c90c6904ac710644586d8ff6bb37"},"asu02a":{"request":{"source":"OT","scene":"s01_04e.sob","site":8404,"use_id":6844,"role":"portrait_pose","asset_key":"OT:CHR.LPK/asu02a.elg"},"raster_size":[2365,2705],"sha256":"218d67091e716f05d7bbe1139eaa6fab2438bfd31477494aa211af958c98649a"},"asu02b":{"request":{"source":"OT","scene":"s01_07c.sob","site":12384,"use_id":9152,"role":"portrait_pose","asset_key":"OT:CHR.LPK/asu02b.elg"},"raster_size":[946,1082],"sha256":"d9e724c04f0f2b2ded6d4384366191a8e04c35b49351c52bc7aefb69c3f52086"},"asu02f":{"request":{"source":"OT","scene":"s01_04h.sob","site":10452,"use_id":7136,"role":"portrait_pose","asset_key":"OT:CHR.LPK/asu02f.elg"},"raster_size":[2365,2705],"sha256":"75d108b92e19664a01baf3a4792965438b4bea06ab2ffdfedefe52d0cc7958c2"},"asu02j":{"request":{"source":"OT","scene":"s01_04e.sob","site":12776,"use_id":6873,"role":"portrait_pose","asset_key":"OT:CHR.LPK/asu02j.elg"},"raster_size":[946,1082],"sha256":"3d2b4f81360ab268d303250702216baad47da680c543e07fe92b25647af90393"},"asu02c":{"request":{"source":"OT","scene":"s01_08c0.sob","site":9860,"use_id":9814,"role":"portrait_pose","asset_key":"OT:CHR.LPK/asu02c.elg"},"raster_size":[2365,2705],"sha256":"0cc4100ab20ebddc0b3398cf06a4a3763c53b6db0d62d7be765a6d39d997d5bd"},"asu02e":{"request":{"source":"OT","scene":"s01_04e.sob","site":10320,"use_id":6857,"role":"portrait_pose","asset_key":"OT:CHR.LPK/asu02e.elg"},"raster_size":[946,1082],"sha256":"d236ad66e6f9ddb4bced964e7b4e9b034d8fe3e1bf67d4d50955e03756af0df4"}}
## Only the isolated regression host loads this file, after finishing its real routes.
const Slot := preload("res://motion/actors/slot.gd")
const Hooks := preload("res://motion/actors/hooks.gd")
const Art := preload("res://motion/asset_io.gd")
const Paths := preload("res://formal/data_paths.gd")
const CORE := ["asu02","asu02a","asu02b","asu02f","asu02j"]
const BOX := Rect2(0,0,473,541)
var _images := {}
var _rows := {}
var _records := {}
var _errors := []
var _hashes := {}
var _pure := {}
var _elapsed := 0


func _check(ok: bool, label: String) -> void:
	if not ok and _errors.size() < 48:
		_errors.append(label)


func _approved() -> bool:
	for id: String in ISSUED:
		var fixture: Dictionary = ISSUED[id]
		var profile := Identity.by_id("portrait:"+id)
		var pixels: Array = fixture.raster_size
		var size := Vector2i(pixels[0],pixels[1])
		var record := Identity.resolve(fixture.request,size,{"source":"OT","scene":fixture.request.scene,"step":"qa"})
		if not profile.get("eligible",false) or record.get("id","") != "portrait:"+id or record.get("face_only",true):
			_errors.append(id+"/identity")
			return false
		var digest: String = fixture.sha256
		var path := Paths.root().path_join("image-library/objects/"+digest.left(2)+"/"+digest+".png")
		if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != digest:
			_errors.append(id+"/origin")
			return false
		var pixels_in := Image.new()
		if pixels_in.load_png_from_buffer(FileAccess.get_file_as_bytes(path)) != OK or pixels_in.get_size() != size:
			_errors.append(id+"/raster")
			return false
		_images[id] = ImageTexture.create_from_image(pixels_in)
		_rows[id] = profile
		_records[id] = record
	return true


func _mount(host: Node) -> Dictionary:
	var board := SubViewport.new()
	board.size = Vector2i(512,576)
	board.disable_3d = true
	board.gui_disable_input = true
	board.transparent_bg = true
	board.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	host.add_child(board)
	var actor := TextureRect.new()
	actor.position = Vector2(19,31)
	actor.size = BOX.size
	actor.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	actor.stretch_mode = TextureRect.STRETCH_SCALE
	actor.self_modulate.a = 0.0
	board.add_child(actor)
	var slot := Slot.new()
	slot.name = "MotionPortrait"
	slot.set_meta(&"_story_tint",Color.WHITE)
	actor.add_child(slot,false,Node.INTERNAL_MODE_BACK)
	slot.place(actor,BOX,null)
	return {"board":board,"actor":actor,"slot":slot}


func _select(pair: Dictionary, id: String, instant: bool, bare := false) -> void:
	var slot: Slot = pair.slot
	pair.actor.texture = null if bare else _images[id]
	slot.request(_rows[id],_records[id],instant,{"source":_images[id]})
	slot.place(pair.actor,BOX,null)
	_check(slot.is_ready_to_draw(),id+"/ready")


func _fingerprint(pair: Dictionary) -> String:
	var image: Image = pair.board.get_texture().get_image()
	if not image or image.is_empty() or image.get_used_rect().get_area() < 24000:
		_errors.append("empty-frame")
		return ""
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(image.get_data())
	return hash.finish().hex_encode()


func _stable(host: Node) -> void:
	await host.get_tree().process_frame
	await RenderingServer.frame_post_draw


func _compare(pair: Dictionary, reference: Dictionary, label: String, expected: String) -> void:
	var a := _fingerprint(pair)
	var b := _fingerprint(reference)
	_check(not a.is_empty() and a==b,label+"/complete-original")
	var info: Dictionary = pair.slot.snapshot()
	_check(info.id == "portrait:"+expected and info.expression_mix == 1.0,label+"/clock")
	_hashes[label] = [a,b]
	_pure[expected] = b


func _cuts(host: Node, pair: Dictionary, ref: Dictionary) -> void:
	for from_id: String in CORE:
		for to_id: String in CORE:
			if to_id == from_id:
				continue
			var label := from_id+"-"+to_id
			_select(pair,from_id,true)
			_select(pair,to_id,false)
			_select(ref,from_id,true,true)
			var slot: Slot = pair.slot
			slot.advance(0.149,0.54,0.93)
			ref.slot.advance(0.149,0.54,0.93)
			_check(absf(float(slot.snapshot().pose_wait)-0.001)<0.000001,label+"/149")
			await _stable(host)
			_compare(pair,ref,label+"/149",from_id)
			_select(ref,to_id,true,true)
			slot.advance(0.001,0.54,0.93)
			ref.slot.advance(0.150,0.54,0.93)
			_check(not slot.pending(),label+"/150")
			await _stable(host)
			_compare(pair,ref,label+"/150",to_id)
	_check(_hashes.size()==40 and _pure.size()==5,"twenty-directions")
	var seen := {}
	for digest: String in _pure.values():
		seen[digest] = true
	_check(seen.size()==5,"five-distinct-poses")


func _reverse(host: Node, pair: Dictionary) -> void:
	var slot: Slot = pair.slot
	_select(pair,"asu02",true)
	_select(pair,"asu02j",false)
	slot.advance(0.081,0.87,1)
	_select(pair,"asu02",false)
	slot.advance(0.170,0.0,0.0)
	_check(slot.label()=="portrait:asu02" and not slot.pending(),"cancel")
	_select(pair,"asu02j",false)
	slot.advance(0.082,0.0,1.0)
	_select(pair,"asu02c",false)
	_check(absf(float(slot.snapshot().pose_wait)-0.068)<0.000001,"pending-expression")
	slot.advance(0.068,0.65,0.8)
	_check(slot.label()=="portrait:asu02c" and not slot.pending(),"latest-wins")
	for ids: Array in [["asu02","asu02e"],["asu02j","asu02c"],["asu02c","asu02j"]]:
		for ms: int in [114,115,116]:
			_select(pair,ids[0],true)
			_select(pair,ids[1],false)
			slot.advance(ms/1000.0,0.7,1.0)
			var middle := slot.snapshot()
			var mix_value := float(middle.expression_mix)
			_check(not middle.pose_pending and is_equal_approx(mix_value,smoothstep(0.0,0.230,ms/1000.0)),"expression-clock")
			var pause := slot.snapshot()
			slot.advance(0,0.7,1.0)
			_check(pause.t == slot.snapshot().t and pause.expression_mix == slot.snapshot().expression_mix,"pause")
			await _stable(host)
			var before := _fingerprint(pair)
			_select(pair,ids[0],false)
			await _stable(host)
			var after := _fingerprint(pair)
			_check(not before.is_empty() and not after.is_empty(),"reverse-raster")
			_check(is_equal_approx(float(slot.snapshot().expression_mix),1.0-mix_value),"reverse-clock")
			slot.advance(ms/1000.0,0.0,0.0)
			_check(not slot.pending() and slot.snapshot().expression_mix==1.0,"reverse-finished")
	_select(pair,"asu02j",true)
	_select(pair,"asu02c",false)
	slot.advance(0.230,0,0)
	_check(not slot.pending() and slot.label()=="portrait:asu02c","expression-finished")
	var original := Hooks.still(pair.actor) as TextureRect
	_check(original.self_modulate==Color.WHITE and not original.has_node("MotionPortrait") and original.texture==pair.actor.texture,"native-capture")
	original.free()


func execute(host: Node, player: Variant) -> Dictionary:
	_elapsed = Time.get_ticks_msec()
	if not is_instance_valid(host) or not is_instance_valid(player) or player._playing:
		return {"ok":false,"errors":["story-not-retired"]}
	var identity := check()
	_check(identity.ok,"identity")
	var checks02 := {}
	var failures := {}
	var old := str(Art.stats().mode)
	if old == "static":
		Art.configure("standard")
	if Art.available() and _approved():
		failures = _resilience()
		checks02 = await _turns(host,player)
		var pair := _mount(host)
		var reference := _mount(host)
		await _cuts(host,pair,reference)
		await _reverse(host,pair)
		pair.board.queue_free()
		reference.board.queue_free()
		await host.get_tree().process_frame
		await host.get_tree().process_frame
	else:
		_errors.append("media-unavailable")
	_images.clear()
	_rows.clear()
	_records.clear()
	if old == "static":
		Art.configure(old)
	return {"ok":_errors.is_empty(),"errors":_errors,"elapsed_ms":Time.get_ticks_msec()-_elapsed,
		"turns":checks02,"resilience":failures,"identity":identity,"identity_sha":PROBE_SHA,"pairs":_hashes,"views":_pure}


# Optional, post-route memory-only resilience checks. The approved asset index
# and all sampled artwork remain byte-for-byte intact on disk.
const FaceCheck := preload("res://motion/faces/face.gd")


func _bind_status(face: RefCounted, sprite: Sprite2D, id: String) -> Dictionary:
	var row := Identity.profile("portrait:"+id)
	if row.is_empty():
		_errors.append(id+"/missing-profile")
		return {}
	var spec: Dictionary = row.facial.duplicate()
	spec.id = row.id
	face.bind(sprite,spec,Vector2(row["size"][0],row["size"][1]))
	face.apply_frame({"blink":1.0,"gaze":Vector2(0.8,0.5),"mouth":0.75,"speech":1.0})
	var state: Dictionary = face.snapshot()
	var mat := sprite.material as ShaderMaterial
	state["live_lid"] = mat != null and mat.get_shader_parameter(&"motion_closed") != null
	state["live_lip"] = mat != null and mat.get_shader_parameter(&"speech_path") != null
	return state


func _resilience() -> Dictionary:
	var checks := []
	if not Art.available():
		_errors.append("assets-unavailable")
		return {}
	var face := FaceCheck.new()
	var sprite := Sprite2D.new()
	# Spoil one expected strip checksum in the local test process only. IO must
	# reject the real bytes. No file is written and no alternative is supplied.
	for block: Array in [["ai_01","ai_01n","lid"],["ai_01","ai_01b","lip"],
			["aki01","aki01a","cover"],["asu02","asu02b","lip"]]:
		var id: String = block[0]
		var key: String = "portrait:"+block[1]
		var test: String = block[2]
		var original := _bind_status(face,sprite,id)
		var issued: Array = Art._table.regions.get(key,[])
		if issued.size()!=9 or original.is_empty():
			_errors.append(key+"/unregistered")
			continue
		var damaged := issued.duplicate()
		damaged[8] = "0".repeat(64)
		var faults_before := int(Art.stats().failures)
		Art._table.regions[key] = damaged
		var held := _bind_status(face,sprite,id)
		Art._table.regions[key] = issued
		var denied := int(Art.stats().failures)-faults_before
		_check(denied == 1,key+"/bad-block")
		_check(original.blink==1.0 and original.mouth>0 and original.speech==1.0,key+"/normal")
		if test=="lip":
			_check(not held.can_speak and held.mouth==0.0 and held.speech==0.0 and not held.live_lip,key+"/mouth-off")
			_check(held.closed_source==original.closed_source and held.blink==original.blink and held.gaze==original.gaze,key+"/eyes-only")
		else:
			_check(held.blink==0.0 and held.gaze==Vector2.ZERO and held.eyes==0 and held.fringe_status=="held",key+"/eyes-off")
			_check(held.speech_source==original.speech_source and held.live_lip and held.mouth==original.mouth and held.speech==original.speech,key+"/mouth-only")
		Art.clear()
		_check(Art.available(),key+"/reopen")
		var recovered := _bind_status(face,sprite,id)
		_check(recovered==original,key+"/rebind")
		checks.append({"owner":id,"failed":key,"kind":test,"denied":denied,
			"blink":held.blink,"mouth":held.mouth,"speech":held.speech,
			"recovered":recovered==original,"before_eye":original.closed_source,
			"before_lip":original.speech_source})
	var local := _bind_status(face,sprite,"men01")
	_check(local.get("speech_source","?")=="" and float(local.get("mouth",0))>0.0,"local-line")
	var own := _bind_status(face,sprite,"ai_01b")
	_check(own.get("speech_source","")=="portrait:ai_01b" and float(own.get("mouth",0))>0.0,"native-cavity")
	_check(checks.size()==4,"four-local-failures")
	face.clear()
	sprite.free()
	return {"cases":checks,"local_line":local.get("mouth",0.0),"native":own.get("mouth",0.0)}

const TEN := {"5400":{"request":{"asset_key":"Prelude:CHR.LPK/ten01a.elg","role":"character_image","scene":"02_02a.sob","site":{"coordinate":"CODE","pc":5400},"source":"Prelude","use_id":null},"geometry":{"native_origin":[187,-26],"native_size":[495,626]},"sha256":"6d9e621a49001e55ee0fe3d6cc78c84862e10dfed4846d7cd58f5d7e34dc09fe","size":[1980,2504]},"5744":{"request":{"asset_key":"Prelude:CHR.LPK/ten01b.elg","role":"character_image","scene":"02_02a.sob","site":{"coordinate":"CODE","pc":5744},"source":"Prelude","use_id":null},"geometry":{"native_origin":[187,-26],"native_size":[479,626]},"sha256":"f88ca54a0cccbcb43a2b1a7e5f04777deaf31b91cf8dde85d92186dcde46b240","size":[2395,3130]}}

const VITA := {"source_site":{"coordinate":"PSV_BYTE","offset":15217,"end":15642,"line":689,"site_sha256":"ac2bb0e0e39a9ca643024fd2e490f3d4044a49b03e245009d911531ebd395675"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M01_02:15217","kind":"CharacterOpen","task":"Task890","children":[{"slot":"Chara0","fields":{"Number":[12,0,3,7,0],"Position":[640,0],"Priority":8,"Color":[220,222,255,255]},"source_number":[12,0,3,7,0],"copy":0,"actor_instance":12,"pose_binding":{"use_id":100542,"asset_key":"CHR.cpk::ST_MIS03G.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[381,630],"raster_size":[381,630]},"path":"res://media/09/09201409c273c11048007241d4ea1ecc81313112e71505aee34b729f22e80211.png","sha256":"09201409c273c11048007241d4ea1ecc81313112e71505aee34b729f22e80211","bytes":176596,"source_catalog_use_id":100541,"source_catalog_asset_key":"SCRIPT.cpk::chr012.txt","source_native_request":{"cache_key":87900000,"line":194,"member":"chr012.txt","native_request_group":879,"part":0,"pose":[0,3,7,0],"texture_id":878},"source_slot_condition":{"copy":0,"owner":12,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Color":[220,222,255,255],"Number":[12,0,3,7,0],"Priority":8},"slot_line":694,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[12,0,3,7,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]}

const SITES := {"717804":{"q":{"source":"NP","scene":"np-v101-bgi1539:data01100.arc:a05_b0","site":{"CODE":11128,"FILE":11192,"coordinate":"CODE","offset":11128},"use_id":717804,"role":"bustshot","asset_key":"np-v101-bgi1539:data02100.arc:155"},"size":[1280,720]},"717827":{"q":{"source":"NP","scene":"np-v101-bgi1539:data01100.arc:a05_b0","site":{"CODE":15464,"FILE":15528,"coordinate":"CODE","offset":15464},"use_id":717827,"role":"bustshot","asset_key":"np-v101-bgi1539:data02100.arc:175"},"size":[2560,1440]},"717823":{"q":{"source":"NP","scene":"np-v101-bgi1539:data01100.arc:a05_b0","site":{"CODE":14904,"FILE":14968,"coordinate":"CODE","offset":14904},"use_id":717823,"role":"bustshot","asset_key":"np-v101-bgi1539:data02100.arc:176"},"size":[1936,1089]},"pc":{"q":{"source":"OT","scene":"s01_04c.sob","site":10788,"use_id":6668,"role":"portrait_pose","asset_key":"OT:CHR.LPK/kur01d.elg"},"size":[330,581]}}

# Isolated, post-route only. No API changes or authorizing calls in the game.
const People := preload("res://motion/actors.gd")
const Pages := preload("res://motion/actors/pages.gd")
const Modes := preload("res://motion/actors/poses.gd")
const TEN_CLASSES := {"candidate_stage_02.gd":"res://prelude_stage02_next.gd","candidate_stage_03.gd":"res://prelude_stage_03.gd","candidate_stage_03fill.gd":"res://prelude_stage_03_fill.gd","candidate_stage_buru01.gd":"res://prelude_stage_r03.gd","candidate_stage_buru234.gd":"res://prelude_stage_buru234_paper.gd","candidate_stage_p01.gd":"res://prelude_stage_p01.gd","candidate_stage_p020304.gd":"res://prelude_stage_chapters_wide.gd","candidate_stage_p04trans69.gd":"res://prelude_stage_trans69.gd","candidate_stage_p04zoom.gd":"res://prelude_stage_zoom.gd","candidate_stage_staff.gd":"res://prelude_stage_staff.gd"}
const VITA_PAIR := [{"source_site":{"coordinate":"PSV_BYTE","offset":4684,"end":5094,"line":211,"site_sha256":"edd6f1e0be31b478f0749ae526f89e2e764675ca1ad46affda395ca56ea8ae3c"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M01_03:4684","kind":"CharacterOpen","task":"Task320","children":[{"slot":"Chara1","fields":{"Number":[100,0,1,5,0],"Position":[944,0],"Color":[220,222,255,255]},"source_number":[100,0,1,5,0],"copy":0,"actor_instance":100,"pose_binding":{"use_id":100588,"asset_key":"CHR.cpk::ST_KAA01E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/80/80f5d1717ee1ec162e398aa4611d8afb1d419b4b5e4bff09e0c025005e938a34.png","sha256":"80f5d1717ee1ec162e398aa4611d8afb1d419b4b5e4bff09e0c025005e938a34","bytes":203196,"source_catalog_use_id":100587,"source_catalog_asset_key":"SCRIPT.cpk::chr100.txt","source_native_request":{"cache_key":48700000,"line":34,"member":"chr100.txt","native_request_group":487,"part":0,"pose":[0,1,5,0],"texture_id":486},"source_slot_condition":{"copy":0,"owner":100,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Color":[220,222,255,255],"Number":[100,0,1,5,0]},"slot_line":216,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[100,0,1,5,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},{"source_site":{"coordinate":"PSV_BYTE","offset":5841,"end":6251,"line":268,"site_sha256":"3f43e724e51b469b35074cedf722ac60109efe0c3506cc8fb140d2bb88a60cc7"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M01_03:5841","kind":"CharacterOpen","task":"Task390","children":[{"slot":"Chara1","fields":{"Number":[100,0,1,6,0],"Position":[944,0],"Color":[220,222,255,255]},"source_number":[100,0,1,6,0],"copy":0,"actor_instance":100,"pose_binding":{"use_id":100590,"asset_key":"CHR.cpk::ST_KAA01F.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/8c/8c881e9b6be0bdf196dee2f32edb89ac0216682c10cae20f5c442e2d9f43835a.png","sha256":"8c881e9b6be0bdf196dee2f32edb89ac0216682c10cae20f5c442e2d9f43835a","bytes":198851,"source_catalog_use_id":100589,"source_catalog_asset_key":"SCRIPT.cpk::chr100.txt","source_native_request":{"cache_key":48800000,"line":39,"member":"chr100.txt","native_request_group":488,"part":0,"pose":[0,1,6,0],"texture_id":487},"source_slot_condition":{"copy":0,"owner":100,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Color":[220,222,255,255],"Number":[100,0,1,6,0]},"slot_line":273,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[100,0,1,6,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]}]
const VitaActors := preload("res://formal/otv_character_stage.gd")
const VitaSave := preload("res://formal/otv_route_saved_stage.gd")
const Drawing := preload("res://motion/actors/drawing.gd")


# Isolated host for the post-story QA. Registration, pause, seek, reset and
# stock_state() all run on the shipped bridge with its actual Node lifecycle.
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

	func _stock_context() -> Dictionary:
		return _row.duplicate() if _stock_clock() == 1 else {}

	func _story_live() -> bool:
		return active

	func _request(key: String) -> Variant:
		return actors if active and key == "actors" else null


func _loaded_stages() -> Dictionary:
	var results := {}
	for entry: String in TEN_CLASSES:
		var resource := load("res://"+entry) as Script
		var loaded := resource != null and resource.can_instantiate()
		var stage: Variant = resource.new() if loaded else null
		var base: String = resource.get_base_script().resource_path if loaded and resource.get_base_script() else ""
		var ok: bool = loaded and stage is Control and stage.has_method(&"rerender") \
			and stage.has_method(&"execute_candidate_plan") and stage.has_method(&"_portrait_rows") \
			and stage.has_method(&"_start_transition") and base == TEN_CLASSES[entry]
		_check(ok,"template/"+entry)
		results[entry] = {"instantiated":ok,"base":base}
		if is_instance_valid(stage):
			stage.free()
	_check(results.size()==10,"all-subclasses")
	return results


func _lifecycle(host: Node, gate: Clock, a: Dictionary, b: Dictionary, front: int, missing: bool) -> Dictionary:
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
	Art._header_state = header
	var current: TextureRect = stage._portrait_rows(stage.front)["0"].node
	var former: TextureRect = stage._portrait_rows(1-stage.front)["0"].node
	var delay: Variant = current.get_node_or_null(Pages.HOLD)
	var mirror: Variant = former.get_node_or_null(Pages.ECHO)
	var label := ("unavailable" if missing else "static")+str(front)
	var report := {"front":front,"missing":missing,"start":gate._stock_nodes.size()}
	_check(delay!=null and mirror!=null and gate._stock_nodes.size()==2,label+"/registered")
	_check(not gate.is_processing() and not current.has_node(Hooks.CHILD) and not former.has_node(Hooks.CHILD),label+"/idle")
	if delay==null or mirror==null:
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
	_check(delay.is_inside_tree() and delay.remaining>0 and mirror.base==a.texture,label+"/149")
	var before := _sha_here(stage.viewports[stage.front])
	_check(before==_sha_here(stage.viewports[1-stage.front]),label+"/before")
	# At the next complete engine process the last millisecond expires.
	# Read immediately at post_draw, before any second process or settling frame.
	await host.get_tree().process_frame
	await RenderingServer.frame_post_draw
	var after := _sha_here(stage.viewports[stage.front])
	var target: Texture2D = current.texture
	_check(not current.has_node(Pages.HOLD) and mirror.base==target and gate._stock_nodes.size()==1,label+"/first-frame")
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


func _prelude_test(host: Node, board: SubViewport, gate: Clock, a: Dictionary, b: Dictionary,
		active: bool, duration: int) -> Dictionary:
	var stage: Variant = load("res://candidate_stage_02.gd").new()
	stage.size = Vector2(800,600)
	gate.active = active
	gate.add_child(stage)
	stage.set_process(false)
	stage._actor(0,0,a)
	stage._copy()
	stage._actor(1-stage.front,0,b)
	stage._start_transition(duration,"cross")
	gate.actors.set_process(false)
	var current: TextureRect = stage._portrait_rows(stage.front)["0"].node
	var former: TextureRect = stage._portrait_rows(1-stage.front)["0"].node
	var delay: Variant = current.get_node_or_null(Pages.HOLD)
	var slot: Variant = current.get_node_or_null(Hooks.CHILD)
	var label := ("active" if active else "stock") + str(duration)
	_check((active and slot != null and delay == null) or (not active and slot == null and delay != null),label+"/one-owner")
	_check(former.has_node(Pages.ECHO) and not former.has_node(Hooks.CHILD) and not former.has_meta(Hooks.META),label+"/former-quiet")
	if delay != null:
		delay.set_process(false)
		delay.born = -1
	var data := {}
	var last := 0
	for ms: int in [0,9,10,99,100,149,150,225,300,500]:
		if ms > maxi(duration,225):
			continue
		var step := float(ms-last)*0.001
		last = ms
		if slot != null:
			slot.advance(step,0.4,0.95)
			_check(slot.label()==("portrait:ten01a" if ms<150 else "portrait:ten01b"),label+"/label/"+str(ms))
		elif is_instance_valid(delay) and delay.is_inside_tree():
			delay._process(step)
		stage.clock_ms = float(ms)
		stage._update_transition()
		await _stable(host)
		var old_hash := _sha_here(stage.viewports[1-stage.front])
		var new_hash := _sha_here(stage.viewports[stage.front])
		var final_hash := _sha_here(board)
		var actor_count: int = gate.actors.active_count()
		_check(actor_count==int(active and ms>0) and gate.actors._actors.size()==int(active),label+"/visible/"+str(ms))
		var alpha: float = stage.displays[stage.front].modulate.a
		_check(is_equal_approx(alpha,minf(1.0,float(ms)/duration)),label+"/alpha/"+str(ms))
		if ms<duration:
			_check(old_hash==new_hash,label+"/two-pages/"+str(ms))
		else:
			_check(not former.has_node(Pages.ECHO),label+"/finished/"+str(ms))
		if not active and ms>0:
			var key := "0" if ms<150 else "150"
			if data.has(key):
				_check(data[key].new_hash==new_hash,label+"/endpoint/"+str(ms))
		data[str(ms)] = {"old_hash":old_hash,"new_hash":new_hash,"composite":final_hash,"alpha":alpha,"actors":actor_count}
	_check(data["149"].new_hash != data["150"].new_hash,label+"/changed")
	gate.actors.reset("turn")
	stage.queue_free()
	await host.get_tree().process_frame
	await host.get_tree().process_frame
	return data


func _scene_checks() -> Dictionary:
	var rows := {}
	for key: String in SITES:
		var s: Dictionary = SITES[key]
		var size := Vector2i(s.size[0],s.size[1])
		var q: Dictionary = s.q
		var context := {"source":q.source,"scene":q.scene,"step":"qa"}
		var entry := Modes.resolve(context,q,size)
		_check(not entry.is_empty(),key+"/real")
		_check(Modes.resolve(context.merged({"scene":"other"},true),q,size).is_empty(),key+"/scene")
		_check(Modes.resolve(context,q,size+Vector2i(1,0)).is_empty(),key+"/raster")
		if key=="pc":
			var malformed := {"scoped_pc_portrait":{"request":q,"recipe":"missing"}}
			_check(Modes.resolve(context,malformed,size).is_empty(),"pc/invalid")
		rows[key]=entry
	var first: Dictionary = rows["717823"]
	var next: Dictionary = rows["717827"]
	_check(first.id==next.id and first.transform!=next.transform,"np-different-view")
	var scratch := Drawing.new()
	scratch.source = _images.asu02
	scratch.source_size = scratch.source.get_size()
	scratch.factor = Vector2(first.transform[0],first.transform[1])
	scratch.offset = Vector2(first.transform[2],first.transform[3])
	_check(scratch.same_view(first,scratch.source) and not scratch.same_view(next,scratch.source) \
		and not scratch.same_view(first,_images.asu02j),"np-same-id-dedupe")
	scratch.free()
	var silent := {}
	var face := FaceCheck.new()
	var sprite := Sprite2D.new()
	for id: String in ["asu09","hiy08","kur04","ten03"]:
		var sent := _bind_status(face,sprite,id)
		_check(sent.get("mouth",-1)==0 and not sent.get("live_lip",true),id+"/occlusion")
		silent[id]=sent.get("mouth",-1)
	face.clear()
	sprite.free()
	return {"silent":silent,"first":first.transform,"next":next.transform,"reused_id":first.id}


func _voices(gate: Clock, asset: Dictionary) -> Array:
	gate.active = true
	var pair := []
	var evidence := []
	for i: int in 2:
		var node := TextureRect.new()
		node.texture = asset.texture
		node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		node.size = asset.size
		gate.add_child(node)
		Hooks.offer(gate,node,asset,str(i),"prelude")
		pair.append(node)
	gate.actors.set_process(false)
	for n: int in 3:
		if n==1:
			pair[1].hide()
		var line := {"active":true,"character_id":"ten" if n!=2 else "asu","mouth":1.0,"speech":1.0}
		gate.actors._advance_visible(0.02,gate._row,line)
		var opened := []
		for i: int in 2:
			var live: Variant = pair[i].get_node_or_null(Hooks.CHILD)
			if live and live.snapshot().mouth > 0:
				opened.append(i)
		_check(opened==[[1],[0],[]][n],"one-speaker/"+str(n))
		evidence.append(opened)
	for node: TextureRect in pair:
		Hooks.drop(node,false)
		node.free()
	_check(gate.actors.active_count()==0 and gate.actors._holding.is_empty(),"speech-release")
	gate.actors.reset("voices")
	return evidence


func _otv_capture(gate: Clock, player: Variant) -> Dictionary:
	if not player._presentation or not player._presentation._catalog:
		_errors.append("vita/catalog-unavailable")
		return {}
	gate.active=false
	var people := VitaActors.new()
	gate.add_child(people)
	people.set_process(false)
	people._catalog=player._presentation._catalog
	var pin := {"scene":"M01_02","row":VITA}
	people._pins[VITA.id]=pin
	var child: Dictionary = VITA.children[0]
	var slot := str(int(child.actor_instance))
	var texture := people._texture(child.pose_binding,VITA,pin.scene)
	if texture==null:
		_errors.append("vita/origin-unavailable")
		people.free()
		return {}
	var roots := []
	for i in 4:
		var node := Node2D.new()
		gate.add_child(node)
		roots.append(node)
	var sample := {}
	_check(people._open(sample,roots[0],child,texture,false,VITA.source_fields),"vita/open")
	sample[slot].saved_origin={"scene":pin.scene,"id":VITA.id,"use_id":child.pose_binding.use_id,
		"fingerprint":people.saved_texture_fingerprint}
	var saved := VitaSave._actors(sample)
	var host := {"actors":people}
	var results := {}
	var capture := {}
	var items := [people._actors,people._staged,capture]
	for i: int in 3:
		var ok := VitaSave._put_actors(host,saved,items[i],roots[i+1],i==1)
		_check(ok,"vita/recover/"+str(i))
		if not ok:continue
		var layer: Sprite2D = items[i][slot].node
		var bound := layer.has_meta(Hooks.META)
		_check(bound==(i==0) and layer.is_in_group(Hooks.GROUP)==bound and not layer.has_node(Hooks.CHILD) \
			and layer.self_modulate==Color.WHITE,"vita/class/"+str(i))
		results[["front","spare","captured"][i]]=bound
	var duplicate := Hooks.still(people._actors[slot].node) as Sprite2D
	_check(not duplicate.has_meta(Hooks.META) and not duplicate.is_in_group(Hooks.GROUP),"vita/first-capture")
	duplicate.free()
	var retired := people.adopt_staged_logical()
	_check(people._actors[slot].node.has_meta(Hooks.META) and not retired[slot].node.has_meta(Hooks.META) \
		and not capture[slot].node.has_meta(Hooks.META),"vita/adoption")
	results["after_adoption"]=people._actors[slot].node.has_meta(Hooks.META)
	people.free()
	for node: Node in roots:node.free()
	return results


func _turns(host: Node, player: Variant) -> Dictionary:
	var result := {"scenes":_scene_checks(),"classes":_loaded_stages()}
	if not result.classes.get("candidate_stage_02.gd",{}).get("instantiated",false):
		return result
	var a := _ten("5400")
	var b := _ten("5744")
	if a.is_empty() or b.is_empty():
		_errors.append("ten/original")
		return result
	var board := SubViewport.new()
	board.disable_3d=true
	board.size=Vector2i(800,600)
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
	_check(Modes.pair(gate._row,a,Vector2i(a.texture.get_size()),b,Vector2i(b.texture.get_size()))=="pose","ten/identity")
	result.vita=_otv_capture(gate,player)
	result.speakers=_voices(gate,a)
	var pages := {}
	for active in [false,true]:
		for duration: int in [300,10,100,500]:
			var key := ("dynamic" if active else "stock")+str(duration)
			pages[key]=await _prelude_test(host,board,gate,a,b,active,duration)
	result.pages=pages
	result["lifecycle"]=[]
	for missing in [false,true]:
		for front: int in 2:
			result.lifecycle.append(await _lifecycle(host,gate,a,b,front,missing))
	if player._presentation and player._presentation._catalog:
		result["fade"]=_vita_fade(gate,player._presentation._catalog)
		result["otr"]=await _retail(host,gate,player._presentation._catalog)
	else:
		_errors.append("routes/catalog-unavailable")
	gate.remove_meta(&"_wingless_motion_owner")
	board.queue_free()
	await host.get_tree().process_frame
	await host.get_tree().process_frame
	return result

const OtrLive := preload("res://formal/otr_visual_live_presentation.gd")
const StoryStage := preload("res://formal/presentation_stage.gd")


func _read_otr() -> Dictionary:
	var path := Paths.root().path_join("presentation-otr-aya-native-visual-r01/s03c_07a.tob.json")
	if FileAccess.get_sha256(path)!="c72e40689044fd6aad2bc25a2783061c69ae2c61163f7e2c93d676c4db0e2d9b":
		return {}
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if data is Dictionary and data.scene=="s03c_07a.tob":
		for route: Dictionary in data.programs:
			if route.raw_pcs==[4714.0] and route.aya_checkpoint_front.actors.size()==1 \
					and int(route.aya_checkpoint_front.actors[0].origin.origin_site.start)==4344:
				return route
	return {}


func _retail(host: Node, gate: Clock, catalog: Variant) -> Dictionary:
	var program := _read_otr()
	if program.is_empty():
		_errors.append("otr/pin")
		return {}
	var scene := "s03c_07a.tob"
	var stage := StoryStage.new()
	stage.size=Vector2(800,600)
	gate.add_child(stage)
	var original: Dictionary = gate._row
	gate.active=false
	gate._row={"source":"OTR","scene":scene,"step":"line-17","epoch":"isolated-otr","visit_id":"after-home"}
	var proxy := {"_catalog":catalog,"_stage":stage}
	var live := OtrLive.new()
	live.dispatcher=OtrLive.Dispatcher.new(stage,OtrLive.Actor.new(),catalog)
	var row := live._source_row(program.source_records[0],proxy,true)
	var owner := gate._row.merged({"actual_source_owner":true,"actual_source_cursor":true,
		"source_owner":"isolated-page-replay","source_pc":4714,"source_now_ms":0,
		"aya_native_route_delta":true,"source_settings":{"effects_enabled":true,"source_skip_latched":false},
		"record_sha256":program.source_records[0].origin_site.sha256})
	var ready := live._bind_compiled_front(program,program.aya_checkpoint_front,owner,proxy,true)
	_check(ready and not row.is_empty(),"otr/original-checkpoint")
	var reply := {}
	var result := {"ready":ready,"frames":{}}
	if ready and not row.is_empty():
		reply=live.dispatcher.run(row,owner)
		result["registration"]=reply.get("status","")
		_check(reply.get("ok",false),"otr/registration")
	var render: Variant = live.dispatcher.render
	if reply.get("ok",false) and not render.active.is_empty():
		var raw_a: Dictionary = render.active.old_frame
		var raw_b: Dictionary = render.active.new_frame
		var has_pair: bool = render._pose_pairs.has("0:0")
		result["pair"]=has_pair
		result["originals"]=[raw_a.layers["0:0"].asset.asset_key,raw_b.layers["0:0"].asset.asset_key]
		_check(has_pair and render._pose_pairs.size()==1,"otr/one-admitted-actor")
		_check(render.active.recipe.duration_ms==300 and render.active.recipe.source_native=="op103","otr/authored-time")
		for ms: int in [0,149,150,225,299,300]:
			var sample: Dictionary=render.sample(ms,owner,catalog)
			_check(sample.get("ok",false),"otr/sample/"+str(ms))
			await _stable(host)
			if ms<300 and render.preview._display_targets.size()==2:
				var first := _sha_here(render.preview._display_targets[0])
				var second := _sha_here(render.preview._display_targets[1])
				_check(first==second,"otr/pages/"+str(ms))
				_check(is_equal_approx(sample.get("phase",-1),float(ms)/300.0),"otr/phase/"+str(ms))
				if ms==149:
					_check(result.frames.get("0")==first,"otr/before")
				if ms==150:
					_check(result.frames.get("0")!=first,"otr/cut")
				if ms>150:
					_check(result.frames.get("150")==first,"otr/after")
				result.frames[str(ms)]=first
			elif ms==300:
				var committed: TextureRect = stage._sprite_nodes.get("0:0")
				_check(committed!=null and not committed.has_node(Pages.HOLD) and render.active.is_empty() \
					and render.preview._display_targets.is_empty() and render._pose_pairs.is_empty() \
					and not stage.has_meta(&"_portrait_publish_ms"),"otr/no-repeated-delay")
				result.frames["300"]=sample.get("status","")
			else:
				_errors.append("otr/layout")
	else:
		_errors.append("otr/incomplete")
	live.dispatcher.retire()
	stage.free()
	gate._row=original
	return result


func _vita_fade(gate: Clock, catalog: Variant) -> Dictionary:
	var original: Dictionary = gate._row
	gate.active=false
	gate._row={"source":"OTV","scene":"M01_03","step":"test-open","epoch":"saved-test","visit_id":"after-home"}
	var people := VitaActors.new()
	gate.add_child(people)
	people.set_process(false)
	people._catalog=catalog
	var root := Node2D.new()
	gate.add_child(root)
	var result := {}
	for row: Dictionary in VITA_PAIR:
		var pin := {"scene":"M01_03","row":row}
		people._pins[row.id]=pin
		var child: Dictionary = row.children[0]
		var slot := str(int(child.actor_instance))
		var texture := people._texture(child.pose_binding,row,pin.scene)
		var before := {}
		if people._actors.has(slot):
			before=Pages.previous(people._actors[slot].node)
		if texture==null or not people._open(people._actors,root,child,texture,false,row.source_fields):
			_errors.append("vita/fade-open")
			break
		var actor: Dictionary = people._actors[slot]
		actor.saved_origin={"scene":pin.scene,"id":row.id,"use_id":child.pose_binding.use_id,
			"fingerprint":people.saved_texture_fingerprint}
		people._bind_story(actor,row,pin.scene,before)
		if before.is_empty():
			_check(actor.node.modulate.a==0.0 and actor.fade.from==0.0,"vita/first-appearance")
			people._process(0.3)
			_check(actor.node.modulate.a==1.0 and actor.fade.is_empty(),"vita/first-end")
			continue
		_check(actor.node.has_node(Pages.HOLD) and actor.fade.from==1.0 and actor.fade_gain==1.0 \
			and is_equal_approx(actor.fade.duration,0.3),"vita/replacement")
		var last := 0
		for ms: int in [50,150,200,300]:
			people._process(float(ms-last)*0.001)
			last=ms
			var saved := VitaSave._actors(people._actors)
			var back := {}
			var ok := VitaSave._put_actors({"actors":people},saved,back,root,false)
			_check(ok,"vita/reload/"+str(ms))
			if ok:
				var draw: Sprite2D = back[slot].node
				_check(draw.modulate.a==actor.node.modulate.a and actor.node.modulate.a==1 and saved[slot].fade_gain==1.0 \
					and back[slot].fade==actor.fade and back[slot].fade.is_empty()==(ms==300),"vita/opacity/"+str(ms))
				result[str(ms)]=[actor.node.modulate.a,draw.modulate.a,actor.fade_gain,not actor.fade.is_empty()]
				draw.free()
	people.retire_display()
	people.free()
	root.free()
	gate._row=original
	return result
