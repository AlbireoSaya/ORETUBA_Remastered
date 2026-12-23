extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## Exact source audio replacement for legacy product steps that reproduce
## the original sound request in the same two confirmed dialogue boundaries.
const AudioSettingsProjection = preload("res://formal/otr_audio_reference_projection.gd")
const Program = preload("res://formal/otr_audio_source_program.gd")
const FILE := "presentation-otr-stock-audio-r01.json"
const SHA := "a4afa610856a8c5ec4f83dc67ceb5af44b6a15a13e6de351bb444492a8634cbe"
var _attempted_root := ""
var _sounds: Dictionary = {}


func _load(root: String) -> void:
	if root == _attempted_root:
		return
	_attempted_root = root
	_sounds = {}
	var path := root.path_join(FILE)
	if not FastArchive.file_exists(path) or FastArchive.get_sha256(path) != SHA:
		return
	var value: Variant = JSON.parse_string(FastArchive.get_file_as_string(path))
	if value is Dictionary and value.get("schema") == "wingless-otr-route-stock-audio/1" \
			and value.get("scene_tree_sha256") == Program.TREE and value.get("se") is Dictionary:
		_sounds = value.se


func _source_context(location: Dictionary, row: Dictionary, scope: Dictionary) -> Dictionary:
	return {
		"schema": "otr-source-audio-context/1", "source": "OTR", "scene": row.scene,
		"epoch": location.epoch, "visit_id": location.visit_id, "source_owner": scope.source_owner,
		"source_pc": row.origin_site.start, "record_sha256": row.origin_site.sha256,
		"source_owner_admitted": true,
	}


func _provider(source: Dictionary, host, provider: Variant) -> Dictionary:
	var current: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	if not current is Dictionary:
		return {}
	var settings: Dictionary = current.get("otr_mixed_product_audio", {})
	var fx: Dictionary = current.get("effects_reference", {})
	var projected := AudioSettingsProjection.from_product(settings, fx, {"otr_source_audio_context": source}, not host._paused)
	if projected.is_empty():
		return {}
	return source.merged(projected.otr_source_audio_live, true).merged({"settings": projected.otr_audio_settings}, true)


func run(runtime, host, location: Dictionary, action: Dictionary, provider: Variant) -> Dictionary:
	var scope: Dictionary = action.get("otr_stock_audio_scope", {})
	if action.get("command") != "audio.se_play" or location.get("source") != "OTR" \
			or scope.get("schema") != "otr-stock-audio-visit/1" or scope.get("scene") != location.get("scene") \
			or scope.get("epoch") != location.get("epoch") or scope.get("visit_id") != location.get("visit_id") \
			or str(scope.get("source_owner", "")).is_empty() or action.get("id") != location.get("step"):
		return {}
	_load(host._catalog.root)
	var stock: Dictionary = _sounds.get(location.step, {})
	if stock.is_empty() or stock.scene != location.scene or stock.before != scope.get("previous_line") \
			or stock.stock_asset != action.get("media", {}).get("product_asset"):
		return {}
	var row: Dictionary = runtime.program.lookup(stock.id)
	if row.is_empty() or row.scene != stock.scene or row.method != "otr_se_request":
		return {}
	var source := _source_context(location, row, scope)
	if _provider(source, host, provider).is_empty() or not runtime.bind_owner(scope.epoch, scope.source_owner):
		return {}
	if runtime.consumed.has("%s:%s" % [location.visit_id, stock.id]):
		return {"ok": true, "status": "retained", "source_program_id": stock.id, "source_already_consumed": true}
	var resolved := location.merged({"step": stock.id}, true)
	var result: Dictionary = await runtime.run(host, resolved, stock.id, Callable(self, "_provider").bind(source, host, provider))
	if not result.get("ok", false):
		return {}
	result["stock_step"] = location.step
	return result
