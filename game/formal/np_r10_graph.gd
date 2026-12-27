extends RefCounted
const FastTables := preload("res://fast/extra.gd")

const SHA256 := "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"
const INDEX_SHA256 := "0b640a57111918dbf94c0444b477222e9a9835737f7a91b7596859c8ff7b844b"
const DEFAULT_ROOT := "res://formal/np_r10_data"

var last_error := ""
var _root := ""
var _index: Dictionary = {}
var _delta: Dictionary = {}
var _uses: Dictionary = {}
var _scenes: Dictionary = {}
var _steps: Dictionary = {}


func configure(directory: String = DEFAULT_ROOT, menus_only := false) -> bool:
	_root = directory
	_index = {}
	_delta = {}
	_uses = {}
	_scenes.clear()
	_steps.clear()
	last_error = ""
	var index := _read("index.json", INDEX_SHA256)
	if index.is_empty():
		return false
	if index.get("schema") != "wingless-np-r10-host-graph/1" or index.get("graph_sha256") != SHA256:
		last_error = "NP 原位图版本无法核对。"
		return false
	# Route menus read choice steps and destination entries, never material
	# records. Authenticate both current packets before omitting their decode.
	# Overrides and unfamiliar data retain the full parser below.
	if menus_only and _packed_input("receipt-delta.json", index.receipt_delta_sha256) \
			and _packed_input("uses.json", index.materials_sha256):
		_index = index
		return true
	var supplement := _read("receipt-delta.json", str(index.get("receipt_delta_sha256", "")))
	if supplement.is_empty():
		return false
	var uses := _read("uses.json", str(index.get("materials_sha256", "")))
	if uses.is_empty():
		return false
	_index = index
	_delta = supplement
	_uses = uses
	return true


func entry() -> Dictionary:
	return _index.get("entry", {}).duplicate()


func _packed_input(file: String, pin: String) -> bool:
	var path := _root.path_join(file)
	if _root != DEFAULT_ROOT or FileAccess.file_exists(path) or FastTables.GRAPH.get(path) != pin:
		return false
	var row: Array = FastTables.ROWS.get(pin, [])
	if row.size() != 4 or row[2] <= 0 or row[2] > FastTables.Data.LIMIT:
		return false
	return not FastTables.Data._stream_path("res://fast/extra.bin", row[0], row[1], row[3]).is_empty()


# Only for the route map. Gameplay must still load and validate the scene.
func menu_entry(scene: String) -> String:
	var data: Dictionary = _index.get("scenes", {}).get(scene, {})
	if not data.is_empty() and _packed_input(data.file, data.sha256):
		return data.entry
	return load_scene(scene).get("entry", "")


func load_scene(scene: String) -> Dictionary:
	if _scenes.has(scene):
		return _scenes[scene]
	var data: Dictionary = _index.get("scenes", {}).get(scene, {})
	if data.is_empty():
		last_error = "无法找到 NP 原位场次 %s。" % scene
		return {}
	var doc := _read(data["file"], data["sha256"])
	if doc.is_empty():
		return {}
	if (doc.get("schema") != "vn-execution/1" or doc.get("source") != "NP"
			or doc.get("scene") != scene or doc.get("np_r10_sha256") != SHA256 or doc.get("entry") != data.get("entry")):
		last_error = "NP 原位场次身份不符 %s。" % scene
		return {}
	var steps := {}
	for step: Dictionary in doc.get("steps", []):
		steps[step.id] = step
	if not steps.has(doc.entry):
		last_error = "NP 原位场次缺少入口 %s。" % scene
		return {}
	_scenes[scene] = doc
	_steps[scene] = steps
	return doc


func ref_for_node(node_id: String) -> Dictionary:
	var owner := node_id.get_slice("/", 0)
	if node_id == "system/root_return":
		owner = "start_oretuba"
	elif node_id == "scrmain/FILE/658":
		owner = "end_oretuba"
	var scene: String = _index.get("members", {}).get(owner, "")
	if scene.is_empty() or load_scene(scene).is_empty() or not _steps[scene].has(node_id):
		return {}
	return {"source": "NP", "scene": scene, "step": node_id}


func node(node_id: String) -> Dictionary:
	var ref := ref_for_node(node_id)
	if ref.is_empty():
		return {}
	return _steps[ref.scene][node_id]["np_node"].duplicate(true)


func step_record(node_id: String) -> Dictionary:
	var ref := ref_for_node(node_id)
	if ref.is_empty():
		return {}
	return _steps[ref.scene][node_id].duplicate(true)


func material(use_id: int) -> Dictionary:
	return _uses.get(str(use_id), {}).duplicate(true)


func date_media(work_3: Variant) -> Dictionary:
	if not work_3 is int and not work_3 is float:
		return {}
	return _delta.get("date_media", {}).get(str(int(work_3)), {}).duplicate(true)


func _read(file: String, fingerprint: String) -> Dictionary:
	var path := _root.path_join(file)
	if _root==DEFAULT_ROOT and not FileAccess.file_exists(path) and FastTables.GRAPH.has(path):
		var graph:Variant=FastTables.graph(path,fingerprint)
		if graph is Dictionary:return graph
		last_error="NP 原位文件缺失或指纹不符 %s。"%path
		return {}
	if fingerprint.length() != 64 or FileAccess.get_sha256(path) != fingerprint:
		last_error = "NP 原位文件缺失或指纹不符 %s。" % path
		return {}
	var result: Variant = FastTables.parse_bytes(FileAccess.get_file_as_bytes(path))
	if not result is Dictionary:
		last_error = "NP 原位文件无法读取 %s。" % path
		return {}
	return result
