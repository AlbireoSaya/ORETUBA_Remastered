extends RefCounted
## Isolated audition of the admitted opening music pair inside the normal host.

const SCENE := "np-v101-bgi1539:data01100.arc:a01_a0"
const LEGACY_CUE := "g08:np_a01_a0:bgmCue[0]"
const ORIGINAL_CUE := "a01_a0/CODE/584"
const GRAPH_HASH := "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"
const MEDIA_HASH := "4ea07d7ee280cec1b1e9aaeed3cd79a4d1e0cd851414541bd11e7198eecfe58b"


static func owns(location: Dictionary, command: String) -> bool:
	return command == "audio.bgm_play" and location.get("source") == "NP" \
		and location.get("scene") == SCENE and location.get("step") == LEGACY_CUE


static func start(host) -> Dictionary:
	var root := OS.get_environment("NP_R01_PAIR_INPUT")
	if not root.is_absolute_path():
		return _fail("np_pair_contract_path")
	var graph_path := root.path_join("正式原位图.json")
	var media_path := root.path_join("素材用点.json")
	if FileAccess.get_sha256(graph_path) != GRAPH_HASH or FileAccess.get_sha256(media_path) != MEDIA_HASH:
		return _fail("np_pair_contract_hash")
	var graph: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(graph_path))
	var media: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(media_path))
	var node: Dictionary = graph.nodes.get(ORIGINAL_CUE, {})
	var semantic: Dictionary = node.get("semantics", {})
	var pair: Dictionary = semantic.get("pair", {})
	if semantic.get("rule") != "paired_audio" or node.get("next") != "a01_a0/CODE/656" \
			or pair.get("physical_lane") != 0 or int(pair.get("intro_use_id", -1)) != 724951 \
			or int(pair.get("loop_use_id", -1)) != 724952 or semantic.get("source_push_order", []).size() != 6:
		return _fail("np_pair_contract_binding")
	var accepted: Array[String] = []
	var durations: Array[float] = []
	var ids: Array = [pair.intro_use_id, pair.loop_use_id]
	for value: Variant in ids:
		var use_id := int(value)
		var resource: Dictionary = media.by_use_id.get(str(use_id), {})
		var ref := {"source": "NP", "scene": SCENE, "step": "native-584"}
		var row: Dictionary = host._catalog.find(ref, {"use_id": use_id, "asset_key": resource.get("asset_key")}, "audio", true)
		var path: String = row.get("files", {}).get("main", "")
		var file: String = host._catalog._local_media_file(path, path.trim_prefix("res://"))
		var parts: Array = resource.get("parts", [])
		var expected_hash: String = parts[0].get("byte_sha256", "") if parts.size() == 1 else ""
		if resource.get("selection_status") != "selected_original" or row.get("status") != "staged" \
				or file.is_empty() or expected_hash.is_empty() or FileAccess.get_sha256(file) != expected_hash:
			return _fail("np_pair_media_identity")
		var stream: AudioStream = host._catalog.audio(path)
		if stream == null or stream.get_length() <= 0.0:
			return _fail("np_pair_media_decode")
		durations.append(stream.get_length())
		accepted.append(path)
	var volume := linear_to_db(float(semantic.source_push_order[4]) / 100.0)
	var playing: AudioStreamPlayer = host._start_sound("bgm", accepted[0], false, 0.0, volume)
	if playing == null:
		return _fail("np_pair_enable_failed")
	playing.set_meta("np_r01_pair", true)
	host.set("_bgm_successor", accepted[1])
	return {"ok": true, "status": "prepared_and_enabled", "site": ORIGINAL_CUE, "use_ids": [724951, 724952],
		"fd_lanes": [0, 0], "paths": accepted, "duration_s": durations}


static func _fail(status: String) -> Dictionary:
	return {"ok": false, "status": status, "site": ORIGINAL_CUE}
