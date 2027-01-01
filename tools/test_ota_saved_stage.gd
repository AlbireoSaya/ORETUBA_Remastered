extends SceneTree
## Validate all OTA chapter tickets and damage a copy of one in-flight
## transition. Reject it before clearing either of the live story pages.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Host := preload("res://formal/presentation.gd")
var host := Host.new()
var checks := 0
var errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, label: String) -> void:
	checks += 1
	if not value:
		errors += 1
		printerr("OTA saved stage failed ", label)


func _run() -> void:
	var menu := Menu.new()
	root.add_child(host)
	host.size = Vector2(800, 600)
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not host.configure(Paths.root(), true):
		host.free()
		quit(2)
		return
	var total := 0
	var pages := 0
	var running := 0
	var fixture := {}
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("OTA:"):
			continue
		var row: Dictionary = menu._bookmarks._entries[id]
		var mark: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
		var shot: Dictionary = mark.presentation
		total += 1
		_check(host.is_valid_snapshot(shot), "valid ticket " + id)
		if not shot.get("ota_visual", {}).is_empty():
			pages += shot.ota_visual.pages.size()
			if not shot.ota_visual.display.is_empty():
				running += 1
		if id == "OTA:24_1b":
			fixture = mark
	_check(total == 162 and pages == 308 and running == 16, "beta1 ticket coverage")
	if not fixture.is_empty():
		_try_restore(fixture.presentation, fixture.runtime.reference)
	else:
		_check(false, "missing 24_1b ticket")
	host.free()
	print("OTA saved stage ", checks, " checks, errors ", errors)
	quit(1 if errors else 0)


func _try_restore(shot: Dictionary, ref: Dictionary) -> void:
	var stage = host._ota_stage()
	if not host.restore(shot, false, {}, ref):
		_check(false, "initial restore")
		return
	var before: Dictionary = stage.snapshot()
	_check(not before.is_empty() and not before.display.is_empty(), "missing transition")
	var generation: int = host._generation
	var original := var_to_bytes(shot)
	var visual: Dictionary = shot.ota_visual
	var legacy := shot.duplicate(true)
	legacy.ota_visual.schema = 1
	legacy.ota_visual.display.erase("outgoing")
	legacy.ota_visual.erase("foreground_order_revision")
	_check(host.is_valid_snapshot(legacy), "schema 1")
	for change in [
		{"front": 2}, {"schema": -1}, {"pages": [visual.pages[0]]},
		{"display": visual.display.merged({"outgoing": 3}, true)},
		{"display": visual.display.merged({"incoming": -1}, true)},
		{"display": visual.display.merged({"duration": 0.0}, true)},
		{"display": visual.display.merged({"elapsed": NAN}, true)}
	]:
		_reject(shot, visual.merged(change, true), ref, str(change.keys()), true)
	_reject(shot, 12, ref, "visual type", true)
	_check(host._generation == generation and stage.snapshot() == before, "lost live transition")
	for key in ["front", "schema", "display", "pages", "actor_light", "quake", "particles", "opening_ops"]:
		_reject(shot, visual.merged({key: "broken"}, true), ref, key)
	for index in 2:
		for key in ["color", "camera", "background", "effects", "rows", "adopted_background_box", "pan"]:
			var bad := visual.duplicate(true)
			bad.pages[index][key] = "broken"
			_reject(shot, bad, ref, str(index) + " " + key)
		for rows in [{0: {}}, {"0": null}, {"1": {"asset": 1}}, {"2": {"job": {}}}, {"3": {"rect": [1]}}]:
			var bad := visual.duplicate(true)
			bad.pages[index].rows = rows
			_reject(shot, bad, ref, str(index) + " row " + str(rows.keys()))
	_check(original == var_to_bytes(shot), "source ticket was mutated")
	_check(host.restore(shot, false, {}, ref) and stage.snapshot() == before, "subsequent restore")


func _reject(shot: Dictionary, visual: Variant, ref: Dictionary, label: String, attempt := false) -> void:
	var bad := shot.merged({"ota_visual": visual}, true)
	_check(not host.is_valid_snapshot(bad), "validation " + label)
	_check(host._prepare_restore_value(bad, ref).is_empty(), "preflight " + label)
	if attempt:
		_check(not host.restore(bad, false, {}, ref), "restore " + label)
