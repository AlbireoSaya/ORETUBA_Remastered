extends Node
# Non-shipping Node loaded by the private Windows test host. No game scene,
# input, image creation, cache contents, dialogue or save bytes in the report.
const SessionCode = preload("res://formal/session.gd")
const Catalog = preload("res://formal/presentation_catalog.gd")
const Pictures = preload("res://formal/unified_picture_store.gd")
const Store = preload("res://formal/player_storage.gd")
const Domain = preload("res://formal/progress_domain.gd")
var checks := {}
var folder := ""


func _ready() -> void:
	call_deferred("_run")


func _run() -> void:
	folder = OS.get_environment("QA_OUT").replace("\\", "/").simplify_path()
	var profile := folder.path_join("roaming/Wingless/Candidate-20261212-RC02")
	if not folder.begins_with("X:/") or not folder.contains("/Wingless-FullMotion-20261219/formal/performance/logic-") \
			or OS.get_user_data_dir().replace("\\", "/").simplify_path() != profile \
			or AudioServer.get_driver_name() != "Dummy" or Store.save_root() != "user://formal-saves":
		get_tree().quit(3)
		return
	_steps()
	_file_integrity()
	_requests()
	_peek()
	_slot()
	var ok := checks.size() == 46 and not checks.values().has(false)
	var report := FileAccess.open(folder.path_join("logical.json"), FileAccess.WRITE)
	report.store_string(JSON.stringify({"pid":OS.get_process_id(),"ok":ok,"checks":checks}))
	report.close()
	get_tree().quit(0 if ok else 4)


func _steps() -> void:
	var session := SessionCode.new()
	var store = session._store
	var target := {"source":"OT","scene":"dest","step":"next"}
	var scene := {"source":"OT","scene":"demo","steps":[
		{"id":"ref","kind":"line"},
		{"id":"choice","kind":"choice","options":[{"id":"go","target":target}]},
		{"id":"ref","kind":"blocked"},
		{"id":"branch","kind":"branch","cases":[{"id":"go","target":target}]},
		{"id":"jump","kind":"jump","target":target},
		{"id":"return","kind":"return"},{"id":"stop","kind":"end"}]}
	session._scene = scene
	checks.tail = store.step_at(scene,"stop").kind == "end"
	checks.first = is_same(store.step_at(scene,"ref"),scene.steps[0])
	checks.forward = store.next_reference(scene,"ref") == {"source":"OT","scene":"demo","step":"choice"}
	checks.choice = store.next_reference(scene,"choice","go") == target
	checks.choice_error = store.next_reference(scene,"choice","bad").is_empty() and store.last_error.begins_with("Choice needs")
	checks.branch = store.next_reference(scene,"branch","go") == target
	checks.branch_error = store.next_reference(scene,"branch","bad").is_empty() and store.last_error.begins_with("Branch needs")
	checks.control = store.next_reference(scene,"return").is_empty() and store.last_error.begins_with("Host control")
	var jump: Dictionary = store.next_reference(scene,"jump")
	jump.step = "changed"
	checks.target_detached = target.step == "next" and store.next_reference(scene,"jump").step == "next"
	checks.missing = store.step_at(scene,"gone").is_empty() and store.last_error == "Unknown step: gone"
	checks.end = store.next_reference(scene,"stop").is_empty() and store.last_error.is_empty()
	var other := {"source":"OTA","scene":"demo","steps":[{"id":"ref","kind":"action"},{"id":"other","kind":"end"}]}
	checks.foreign = store.next_reference(other,"ref").step == "other" and store.step_at(scene,"ref").kind == "line"
	session._scene = other
	checks.visit = store.step_at(other,"ref").kind == "action" and store.next_reference(scene,"ref").step == "choice"
	var fresh := scene.duplicate(true)
	fresh.steps.reverse()
	session._scene = fresh
	checks.reentered = store.step_at(fresh,"ref").kind == "blocked" and store.step_at(scene,"ref").kind == "line"
	var np := {"source":"NP","scene":"demo","np_r10_sha256":store.NP_R10_SHA,
		"steps":[{"id":"ref","kind":"line","np_next":target}]}
	session._scene = np
	checks.np = store.next_reference(np,"ref") == target
	session._scene = {}
	checks.unload = store._live_steps.is_empty() and store._first_step.is_empty() and store._indexed_until == 0


func _write_fixture(name: String, value: String) -> void:
	var file := FileAccess.open(folder.path_join(name),FileAccess.WRITE)
	file.store_string(value)
	file.close()


func _file_integrity() -> void:
	var store = SessionCode.new()._store
	var doc := {"schema":"vn-execution/1","source":"OT","scene":"demo","entry":"a",
		"steps":[{"kind":"action","id":"a"},{"kind":"end","id":"b"}]}
	var raw := JSON.stringify(doc)
	var changed := raw.replace('"b"', '"c"')
	_write_fixture("a.json",raw)
	_write_fixture("b.json",changed)
	store._pack_root = folder
	store._scene_files = {"OT":{"demo":{"file":"a.json","sha256":raw.sha256_text()}}}
	var one: Dictionary = store.load_scene("OT","demo")
	store.bind_live_steps(one)
	checks.valid_source = not one.is_empty() and store.step_at(one,"b").kind == "end"
	store._scene_files.OT.demo.file = "b.json"
	# _validate_scene reports its own identity error for the denied empty
	# dictionary. Verify the underlying hash failure separately, before it runs.
	checks.digest_failure = store._read_object(folder.path_join("b.json"),raw.sha256_text()).is_empty() \
			and store.last_error.contains("digest mismatch")
	checks.same_length_rejected = changed.length() == raw.length() and changed != raw \
			and store.load_scene("OT","demo").is_empty() and store.last_error.contains("Scene identity differs")
	store._scene_files.OT.demo.file = "missing.json"
	checks.missing_file = store.load_scene("OT","demo").is_empty()
	store._scene_files.OT.demo.file = "a.json"
	var two: Dictionary = store.load_scene("OT","demo")
	checks.fresh_read = two == one and not is_same(two,one) and not is_same(two.steps,one.steps)
	doc.steps[1].id = "a"
	checks.duplicate_schema_rejected = store._validate_scene(doc,"OT","demo","demo").is_empty()


func _requests() -> void:
	var pictures := Pictures.new()
	pictures._root = folder
	var all_found := true
	var all_ordered := true
	var guarded := true
	var deep_copy := true
	for i in range(8):
		var scene := "site-" + str(i)
		var name := scene + ".json"
		var rows := []
		for j in range(3):
			var req := {"source":"OT","scene":scene,"site":2 if j<2 else "2","asset_key":"station",
				"use_id":40+j,"role":"overlay"}
			rows.append({"request":req,"gate_policy":{"kind":"refused"},"status":"restricted"})
		var raw := JSON.stringify({"schema":Pictures.SCENE_SCHEMA,"source":"OT","scene":scene,"selections":rows})
		_write_fixture(name,raw)
		pictures._scene_pins[Pictures._scene_key("OT",scene)] = {"rows":3,"file":name,"sha256":raw.sha256_text()}
		var got := pictures.exact_requests_at("OT",scene,2.0,"station")
		all_found = all_found and got.size() == 2 and pictures.exact_requests_at("OT",scene,"2","station").size()==1
		if got.size()!=2:
			continue
		all_ordered = all_ordered and got[0].use_id == 40 and got[1].use_id == 41
		guarded = guarded and pictures.selection(got[0],{"original_site_admitted":true}).is_empty()
		got[0].asset_key = "changed"
		deep_copy = deep_copy and pictures.exact_requests_at("OT",scene,2,"station").size()==2
	checks.site_types = all_found
	checks.site_order = all_ordered
	checks.grant = guarded
	checks.detached = deep_copy
	checks.lru = pictures._loaded_scenes.size()==Pictures.SCENES_LIMIT and pictures._request_sites.size()==Pictures.SCENES_LIMIT \
			and not pictures._request_sites.has(Pictures._scene_key("OT","site-0"))
	checks.reload = pictures.exact_requests_at("OT","site-0",2,"station").size()==2 and pictures._request_sites.size()==Pictures.SCENES_LIMIT
	checks.request_source = pictures.exact_requests_at("OTA","site-0",2,"station").is_empty()


func _peek() -> void:
	var instance := Catalog.new()
	var pictures = instance._pictures
	instance.root = folder
	instance.publish_prepared()
	pictures._configured = true
	var fake := "qa".sha256_text()
	var key := "sha256:" + fake
	# A shape-only AtlasTexture carries no image or atlas pixels.
	var tex := AtlasTexture.new()
	tex.region = Rect2(0,0,6,7)
	var size := Vector2i(tex.get_size())
	pictures._textures[key] = weakref(tex)
	checks.no_proof = Catalog.cached_motion_texture(folder,fake,size) == null
	tex.set_meta(Pictures.VERIFIED_RASTER_ID,key)
	checks.warm_hit = size.x > 0 and size.y > 0 and is_same(Catalog.cached_motion_texture(folder,fake,size),tex)
	var script_ref := load("res://formal/presentation_catalog.gd") as Script
	checks.resource_call = script_ref.has_method("cached_motion_texture") and is_same(script_ref.call("cached_motion_texture",folder,fake,size),tex)
	checks.wrong_root = Catalog.cached_motion_texture(folder.path_join("old"),fake,size) == null
	checks.wrong_size = Catalog.cached_motion_texture(folder,fake,size+Vector2i.ONE) == null
	checks.wrong_sha = Catalog.cached_motion_texture(folder,"other".sha256_text(),size)==null
	checks.no_promote = pictures._order.is_empty() and pictures._recent.is_empty()
	tex = null
	checks.expired = Catalog.cached_motion_texture(folder,fake,size) == null


func _slot() -> void:
	var before := Store.read_slot("slot-01",{},"personal")
	var ref: Dictionary = before.get("payload",{}).get("bookmark",{}).get("runtime",{}).get("reference",{})
	checks.old_slot = ref.get("source")=="OT" and ref.get("scene")=="s01_02a.sob" and ref.get("step")=="line-938"
	ref["step"] = "bad"
	var reread := Store.read_slot("slot-01",{},"personal")
	checks.detached_slot = reread.get("payload",{}).get("bookmark",{}).get("runtime",{}).get("reference",{}).get("step")=="line-938"
	checks.unrelated_domain = Store.read_slot("slot-01",{},"cleared").is_empty() and not Store.write("slot-24",{"v":1},{},"cleared")
	checks.first_write = Store.write("slot-20",{"v":1},{},"personal")
	var lease := Domain.acquire_write_lease(Store.save_root())
	checks.lease = not lease.is_empty()
	checks.busy = not Store.write("slot-20",{"v":2},{},"personal")
	if not lease.is_empty():
		Domain.release_write_lease(lease)
	checks.still_old = Store.read("slot-20","personal").get("v")==1
	checks.retry = Store.write("slot-20",{"v":3},{},"personal") and Store.read("slot-20","personal").get("v")==3
	checks.empty_rejected = not Store.write("slot-20",{},{},"personal") and Store.read("slot-20","personal").get("v")==3
