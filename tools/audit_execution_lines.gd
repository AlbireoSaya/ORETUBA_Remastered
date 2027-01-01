extends SceneTree
## Compare complete reads of the beta1 execution pack across builds. OTA
## includes the overlay, so these counts include repeated lines. No playback.
const Paths := preload("res://formal/data_paths.gd")
const Story := preload("res://formal/vendor/execution_store.gd")
const Trial := preload("res://formal/trial_ota_store.gd")
const Prelude := preload("res://prelude_full_flow_shell.gd")
const Opening := preload("res://formal/prelude_opening.gd")
const EXPECTED := {
	"story": [722, 124892, 85848],
	"ota": [187, 55151, 18007],
	"prelude": [55, 59156, 9002],
}
var _totals := {}
var _failures := 0
var _digest := HashingContext.new()


func _initialize() -> void:
	_digest.start(HashingContext.HASH_SHA256)
	_story(Story.new(), "story")
	_story(Trial.new(), "ota")
	_prelude()
	for pack in EXPECTED:
		if _totals.get(pack) != EXPECTED[pack]:
			_fail("Unexpected coverage in " + pack)
	print("Execution lines ", JSON.stringify(_totals), " failures ", _failures,
			" digest ", _digest.finish().hex_encode())
	quit(1 if _failures else 0)


func _story(store: Story, pack: String) -> void:
	if not store.open_manifest(Paths.manifest_path(), Paths.text_root()):
		_fail(store.last_error)
		return
	for source: String in store._scene_files:
		if pack == "ota" and source != "OTA":
			continue
		for scene: String in store._scene_files[source]:
			_walk(store, store.load_scene(source, scene), pack)


func _prelude() -> void:
	var paths := Opening.roots(Paths.root())
	var shell := Prelude.new()
	if paths.is_empty() or not shell.configure(paths.source, paths.source.path_join(Opening.REGISTRY)):
		_fail("Cannot configure Prelude registry")
		return
	for scene: String in shell.scene_index:
		if shell.register(scene).get("ok") != true:
			_fail("Cannot register Prelude scene " + scene)
			continue
		_walk(shell.store, shell.document, "prelude")


func _walk(store: RefCounted, scene: Dictionary, pack: String) -> void:
	if scene.is_empty():
		_fail(store.last_error)
		return
	var counts: Array = _totals.get_or_add(pack, [0, 0, 0])
	counts[0] += 1
	counts[1] += scene.steps.size()
	_digest.update((scene.source + "/" + scene.scene + "\n").to_utf8_buffer())
	for step: Dictionary in scene.steps:
		if step.kind != "line":
			continue
		var line: Dictionary = store.read_line(scene, step)
		if line.is_empty():
			_fail("%s/%s/%s" % [scene.source, scene.scene, step.id])
			continue
		counts[2] += 1
		_digest.update((step.id + " " + JSON.stringify(line) + "\n").to_utf8_buffer())


func _fail(message: String) -> void:
	_failures += 1
	if _failures <= 10:
		printerr("Execution line check failed ", message)
