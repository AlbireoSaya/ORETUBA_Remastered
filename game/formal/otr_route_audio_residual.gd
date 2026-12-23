extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## The source decoder and execution manifest provide both dialogue
## boundaries and the stock audio anchors. Specialized source blocks run
## first. This owner consumes only still-pending exact source records.
const ProductProjection = preload("res://formal/otr_audio_reference_projection.gd")
const FILE := "presentation-otr-route-audio-r02.json"
const SHA := "813e30ff1165193f199f4f46500dd8b5d00a573cffd8a0fce13ee16aa2ae7873"
const BODY_FILE := "presentation-otr-route-audio-body-r03.json"
const BODY_SHA := "1fd6b9f92dbd7ecc2a57c6064aaa073b6aa203f5ff9f59f890f277fc0ee2a851"
const COMMAND := "otr.route_audio"
const VISIT := "otr-residual-audio-visit/1"
var _scenes: Dictionary = {}
var _visit_key: Array = []
var _offered: Dictionary = {}


func configure(data_root: String, manifest: Dictionary) -> bool:
	_scenes = {}
	_visit_key = []
	_offered = {}
	var pins := {}
	for scene: Dictionary in manifest.get("scenes",[]):
		if scene.get("source") == "OTR":
			pins[scene.scene] = scene.sha256
	var tree: String = manifest.get("scene_tree_sha256","")
	_scenes = _read_plan(data_root.path_join(FILE),SHA,"wingless-otr-route-residual-audio/1",tree,pins)
	if _scenes.is_empty():
		return false
	var optional := data_root.path_join(BODY_FILE)
	if FastArchive.file_exists(optional):
		var body := _read_plan(optional,BODY_SHA,"wingless-otr-route-body-audio-extension/1",tree,pins)
		for scene: String in body:
			if not _scenes.has(scene):
				_scenes[scene]=body[scene]
				continue
			for anchor: String in body[scene].anchors:
				var rows: Array = _scenes[scene].anchors.get(anchor,[])+body[scene].anchors[anchor]
				rows.sort_custom(func(a,b):return a.pc<b.pc)
				_scenes[scene].anchors[anchor]=rows
	return true


func _read_plan(path: String, sha: String, schema: String, tree: String, pins: Dictionary) -> Dictionary:
	if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=sha:
		return {}
	var value: Variant = JSON.parse_string(FastArchive.get_file_as_string(path))
	if not value is Dictionary or value.get("schema")!=schema or value.get("scene_tree_sha256")!=tree \
			or not value.get("scenes") is Dictionary:
		return {}
	for scene: String in value.scenes:
		var pinned: Dictionary = value.scenes[scene]
		if pins.get(scene) != pinned.get("scene_sha256") or not pinned.get("anchors") is Dictionary:
			return {}
	return value.scenes


func take(reference: Dictionary, step: Dictionary, visit: Dictionary, previous: Dictionary) -> Dictionary:
	if reference.get("source") != "OTR" or not _scenes.has(reference.get("scene")) \
			or reference.get("step") != step.get("id") or visit.get("scene") != reference.get("scene") \
			or str(visit.get("epoch","")).is_empty() or str(visit.get("visit_id","")).is_empty() \
			or str(visit.get("source_owner","")).is_empty():
		return {}
	var visit_key := [visit.epoch,visit.visit_id,visit.scene,visit.source_owner]
	if visit_key != _visit_key:
		_offered = {}
		_visit_key = visit_key
	var anchor: String = reference.step
	if _offered.has(anchor):
		return {}
	var records: Array = _scenes[visit.scene].anchors.get(anchor,[])
	if records.is_empty():
		return {}
	var same_visit: bool = previous.get("scene") == visit.scene and previous.get("epoch") == visit.epoch \
		and previous.get("visit_id") == visit.visit_id
	var previous_line: String = previous.get("step","") if same_visit else ""
	var selected := records.filter(func(row):return row.previous_line==previous_line)
	if selected.is_empty():
		return {}
	_offered[anchor] = true
	return {"id":"otr-route-audio:%s:%s" % [visit.scene,anchor],"kind":"action","command":COMMAND,
		"wait":"complete","args":{},
		"otr_route_audio_scope":{"schema":VISIT,"source":"OTR","scene":visit.scene,
			"epoch":visit.epoch,"visit_id":visit.visit_id,"source_owner":visit.source_owner,"anchor":anchor,"records":selected}}


static func _sample(source: Dictionary, host, provider: Variant) -> Dictionary:
	var current: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	if not current is Dictionary:
		return {}
	var settings: Dictionary = current.get("otr_mixed_product_audio",{})
	var fx: Dictionary = current.get("effects_reference",{})
	var projected := ProductProjection.from_product(settings,fx,{"otr_source_audio_context":source},not host._paused)
	if projected.is_empty():
		return {}
	return source.merged(projected.otr_source_audio_live,true).merged({"settings":projected.otr_audio_settings},true)


static func execute(runtime, host, location: Dictionary, action: Dictionary, provider: Variant) -> Dictionary:
	var scope: Dictionary = action.get("otr_route_audio_scope",{})
	var receipts: Array[Dictionary] = []
	if action.get("command") != COMMAND or scope.get("schema") != VISIT \
			or location.get("source") != "OTR" or scope.get("scene") != location.get("scene") \
			or scope.get("epoch") != location.get("epoch") or scope.get("visit_id") != location.get("visit_id") \
			or scope.get("anchor") != location.get("step") or not scope.get("records") is Array:
		return {"ok":true,"status":"otr_route_audio_held","reason":"same_original_visit_unproved"}
	for pin: Dictionary in scope.records:
		var row: Dictionary = runtime.program.lookup(pin.id)
		var site: Dictionary = row.get("origin_site",{})
		if row.get("scene") != scope.scene or site.get("start") != pin.pc \
				or site.get("native") != pin.native or site.get("sha256") != pin.record_sha256:
			return {"ok":true,"status":"otr_route_audio_held","reason":"original_audio_record_unproved","source_receipts":receipts}
		if runtime.consumed.has("%s:%s" % [scope.visit_id,pin.id]):
			receipts.append({"op":pin.native,"pc":pin.pc,"result":{"status":"otr_route_audio_already_consumed"}})
			continue
		var source := {
			"schema":"otr-source-audio-context/1","source":"OTR","scene":scope.scene,"epoch":scope.epoch,
			"visit_id":scope.visit_id,"source_owner":scope.source_owner,"source_pc":pin.pc,
			"source_owner_admitted":true,"record_sha256":pin.record_sha256,
		}
		if pin.has("se_wait_preceding_request"):
			source["se_wait_preceding_request"] = pin.se_wait_preceding_request
		var sample := Callable(func() -> Dictionary:return _sample(source,host,provider))
		if sample.call().is_empty() or not runtime.bind_owner(scope.epoch,scope.source_owner):
			return {"ok":true,"status":"otr_route_audio_held","reason":"original_audio_owner_or_settings_unproved","source_receipts":receipts}
		var source_location := location.merged({"step":pin.id},true)
		var result: Dictionary = await runtime.run(host,source_location,pin.id,sample)
		receipts.append({"op":pin.native,"pc":pin.pc,"result":result})
		if not result.get("ok",false):
			return {"ok":true,"status":"otr_route_audio_held","reason":result.status,"source_receipts":receipts}
	return {"ok":true,"status":"otr_route_audio_completed","source_receipts":receipts}
