extends RefCounted
## Read the archived line's voice identity without restoring its bookmark or
## reusing the current stage's voice player.

const NPGraph := preload("res://formal/np_r10_graph.gd")
const NPAudio := preload("res://fast/history_voice.gd")

var _history_np_graph: NPGraph
var _history_np_graph_requested := false


func read_bookmark(bookmark: Dictionary, live_np_graph := Callable()) -> Dictionary:
	return from_bookmark(bookmark, null, _np_graph_for_history.bind(live_np_graph))


func _np_graph_for_history(live_np_graph: Callable) -> NPGraph:
	if live_np_graph.is_valid():
		var live := live_np_graph.call() as NPGraph
		if live != null:
			return live
	if not _history_np_graph_requested:
		_history_np_graph_requested = true
		var graph := NPGraph.new()
		if graph.configure():
			_history_np_graph = graph
	return _history_np_graph


static func from_bookmark(bookmark: Dictionary, np_graph: NPGraph = null, graph_provider := Callable()) -> Dictionary:
	var runtime := _dict(bookmark.get("runtime"))
	var reference := _dict(runtime.get("reference"))
	var event := _dict(runtime.get("event"))
	var state := _dict(bookmark.get("presentation"))
	if reference.is_empty() or event.get("kind") != "line":
		return {}
	if reference.get("source") == "NP" and event.has("np_line"):
		return _np_voice(runtime, _dict(event.get("np_line")), state, np_graph, graph_provider)
	var path: Variant = state.get("voice")
	if not path is String or not path.begins_with("res://media/"):
		return {}
	var chapter := _dict(state.get("ot_chapter_voice"))
	var volume := 0.0
	if chapter.get("source_chapter") == true and chapter.get("path") == path:
		volume = _number(chapter.get("volume_db"), 0.0)
	return {"kind": "presentation", "path": path, "reference": reference, "volume_db": volume}


static func _np_voice(runtime: Dictionary, line: Dictionary, state: Dictionary,
		graph: NPGraph, graph_provider: Callable) -> Dictionary:
	var use: Variant = line.get("voice_setup_use_id")
	if line.get("voice_policy") != "use_preceding_source_request_result" \
			or not (use is int or use is float) or use != int(use):
		return {}
	var reference := _dict(runtime.get("reference"))
	var audio := _dict(_dict(state.get("np_r10_visual")).get("audio"))
	var request := _dict(audio.get("last_voice"))
	if not _np_request_for_bookmark(request, audio, runtime):
		return {}
	var scene: String = reference.get("scene", "")
	var site := _np_site(request.node, scene)
	var print_site := _np_site(str(reference.get("step", "")), scene)
	if site.is_empty() or print_site.is_empty():
		return {}
	if graph == null and graph_provider.is_valid():
		graph = graph_provider.call() as NPGraph
	if graph == null:
		return {}
	var node := graph.node(request.node)
	var semantics := _dict(node.get("semantics"))
	var voice := _dict(semantics.get("voice"))
	var following := _dict(_dict(voice.get("following_print")).get("site"))
	if (node.get("node") != request.node or semantics.get("rule") != "voice_present"
			or _dict(semantics.get("presentation_receipt")).get("kind") != "voice.original_1a8"
			or voice.get("lane") != NPAudio.VOICE_LANE or voice.get("use_id") != use
			or following.get(print_site[1]) != print_site[2].to_int()):
		return {}
	var row := graph.material(int(use))
	if (row.get("use_id") != use or row.get("scene") != scene or _dict(row.get("site")).get(site[1]) != site[2].to_int()
			or row.get("source", "NP") != "NP" or row.get("kind") != "audio" or row.get("role") != "story_voice"
			or row.get("selection_status") != "selected_original"):
		return {}
	var operands: Variant = semantics.get("source_push_order")
	if not operands is Array or operands.size() != 4:
		return {}
	# Audio retains the accepted request after retiring a short voice at EOF.
	# Recover the original level from its pinned source operands in that case.
	var gain := _number(operands[2], -1.0) / 128.0
	var lanes := _dict(audio.get("lanes"))
	var lane_key := str(NPAudio.VOICE_LANE)
	if lanes.has(lane_key):
		var lane := _dict(lanes[lane_key])
		var rows: Variant = lane.get("rows")
		if lane.get("request") != request or lane.get("stage") != "voice" \
				or not rows is Array or rows.size() != 1 or not rows[0] is Dictionary:
			return {}
		var active: Dictionary = rows[0]
		for key: String in ["use_id", "asset_key", "scene", "site", "canonical_id", "parts", "selection_status"]:
			if active.get(key) != row.get(key):
				return {}
		gain = _number(lane.get("gain"), -1.0)
	if gain < 0.0:
		return {}
	return {"kind": "np", "row": row, "volume_db": linear_to_db(maxf(0.0001, gain))}


static func _np_request_for_bookmark(request: Dictionary, audio: Dictionary, runtime: Dictionary) -> bool:
	if (runtime.get("np_r10_sha256") != NPGraph.SHA256 or audio.get("graph_sha256") != NPGraph.SHA256
			or audio.get("schema") != NPAudio.SNAPSHOT_SCHEMA or not audio.get("lanes") is Dictionary
			or request.size() != NPAudio.REQUEST_KEYS.size() or request.get("graph_sha256") != NPGraph.SHA256):
		return false
	for key: String in NPAudio.REQUEST_KEYS:
		if not request.get(key) is String or (key != "frame_id" and request[key].is_empty()):
			return false
	var frames: Variant = runtime.get("stack")
	if not frames is Array or (not frames.is_empty() and not frames.back() is Dictionary):
		return false
	var frame_id: String = frames.back().get("stack_frame_id", "") if not frames.is_empty() else ""
	return (request.epoch == runtime.get("epoch") and request.visit_id == runtime.get("visit_id")
		and request.frame_id == frame_id and request.request.begins_with(request.epoch + "/"))


static func _np_site(node: String, scene: String) -> PackedStringArray:
	var site := node.split("/")
	if site.size() != 3 or site[0] != scene.get_slice(":", 2) or not site[2].is_valid_int():
		return PackedStringArray()
	return site


const DataPaths = preload("res://formal/data_paths.gd")
const Catalog = preload("res://formal/presentation_catalog.gd")
static var _cold_audio:Node

static func _prelude_audio(prelude:Object) -> Object:
	var live:Object = prelude.get("_audio") if is_instance_valid(prelude) else null
	if is_instance_valid(live):return live
	if is_instance_valid(_cold_audio):return _cold_audio
	var tree:=Engine.get_main_loop() as SceneTree
	if tree==null:return null
	var root:=DataPaths.root()
	var finish:=root.path_join("prelude-chapter-finish")
	var catalog=Catalog.open(root)
	if catalog==null or not catalog.error.is_empty():return null
	var resolve:=func(uri:String)->String:
		var path:String=catalog.physical_path(uri)
		if not path.is_empty():return path
		var hash_id:=uri.get_file().get_basename()
		if hash_id.length()!=64 or not hash_id.is_valid_hex_number(false):return ""
		var leaf:=hash_id.left(2).path_join(hash_id+".ogg")
		if uri!="res://media/"+leaf:return ""
		var chapter:=root.path_join("prelude-chapters/media").path_join(leaf)
		return chapter if FileAccess.file_exists(chapter) else finish.path_join("media").path_join(leaf)
	# Load the approved voice bindings only. Never create a Prelude session or
	# trust a file name from a saved checkpoint.
	var PreludeAudio=load("res://formal/prelude_audio_runtime.gd")
	if not PreludeAudio is GDScript or not PreludeAudio.can_instantiate():return null
	var candidate:Node=PreludeAudio.new()
	if not candidate.configure_and_bind_formal(root.path_join("audio-program.jsonl"),
		root.path_join("voice-roles.json"),finish.path_join("prelude-chapter-audio-bindings-r01.json"),
		PreludeAudio.AdmittedCatalog.BINDING_SHA,root.path_join("media"),resolve,true):
		candidate.free()
		return null
	_cold_audio=candidate
	tree.root.add_child(candidate)
	return candidate

static func from_prelude(checkpoint: Dictionary, prelude: Object) -> Dictionary:
	if checkpoint.is_empty():return {}
	var audio:Object = _prelude_audio(prelude)
	if not is_instance_valid(audio):
		return {}
	var reference := _dict(checkpoint.get("reference"))
	var identity := _dict(checkpoint.get("identity"))
	var lane := _dict(_dict(_dict(checkpoint.get("audio")).get("tracks")).get("5"))
	var sha: Variant = lane.get("sha256")
	var physical: Variant = lane.get("physical_sha256")
	if not sha is String or sha.length() != 64 or not physical is String or physical.length() != 64:
		return {}
	var bound: Dictionary = audio.lookup(str(reference.get("scene", "")), int(identity.get("display_pc", -1)))
	var media: Variant = bound.get("media")
	if bound.get("operation") != "voice_body" or not media is Array or media.is_empty() \
			or not media[0] is Dictionary or media[0].get("sha256") != sha:
		return {}
	return {"kind": "prelude", "pin": {"sha256": sha}, "physical_sha256": physical,
		"volume_db": _number(lane.get("gain"), 0.0)}


static func load_clip(voice: Dictionary, presentation: Object, prelude: Object) -> AudioStream:
	match voice.get("kind"):
		"presentation":
			if not is_instance_valid(presentation):
				return null
			var catalog: Object = presentation.get("_catalog")
			if not is_instance_valid(catalog):
				return null
			var owner: Dictionary = catalog.restored_page_voice_payload(voice.path, voice.reference)
			var part: Dictionary = catalog.payload_part(voice.path, owner) if not owner.is_empty() else {}
			return catalog.payload_stream(part) if not part.is_empty() else catalog.audio(voice.path)
		"np":
			if not is_instance_valid(presentation):
				return null
			var renderer: Object = presentation.get("_np_r10")
			var audio: Object = renderer.get("_audio") if is_instance_valid(renderer) else null
			return audio._stream(voice.row) if is_instance_valid(audio) else null
		"prelude":
			var audio:Object = _prelude_audio(prelude)
			if is_instance_valid(audio):
				var resolution: Dictionary = audio._resolution(voice.pin)
				if resolution.get("resolved_byte_sha256") == voice.physical_sha256:
					return audio.decode(voice.pin)
	return null


static func _dict(value: Variant) -> Dictionary:
	return value if value is Dictionary else {}


static func _number(value: Variant, fallback: float) -> float:
	return float(value) if (value is int or value is float) and is_finite(float(value)) else fallback
