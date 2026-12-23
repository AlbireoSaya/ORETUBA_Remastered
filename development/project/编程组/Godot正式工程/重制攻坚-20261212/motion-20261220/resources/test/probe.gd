extends Node
# Isolated diagnostic scene only. Never displays an image, queries a save, or plays media.
const Service := preload("res://motion/resources.gd")
const Assets := preload("res://motion/asset_io.gd")
var pool := Service.new()
var outputs: Dictionary = {}
var warm := 0


func _ready() -> void:
	add_child(pool)
	pool.setup(self)
	call_deferred("_check")


func finish(reason: String) -> void:
	pool.reset("end")
	outputs["result"] = reason
	outputs["pid"] = OS.get_process_id()
	outputs["after"] = pool.stats()
	var dir := OS.get_executable_path().get_base_dir().get_base_dir()
	if dir.replace("\\","/").contains("/formal/resources/") and not FileAccess.file_exists(dir.path_join("probe.json")):
		var file := FileAccess.open(dir.path_join("probe.json"),FileAccess.WRITE)
		if file:
			file.store_string(JSON.stringify(outputs))
			file.close()
	get_tree().quit(0 if reason == "ok" else 1)


func _check() -> void:
	if pool.available() or pool.active_count() != 0:
		finish("initial")
		return
	var policy := {"mode":"low","resources":true,"title":true,"title_id":"asu21"}
	pool.configure(policy)
	var index: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://motion/resources/index.json"))
	var expected: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://resource_check.json"))
	if not pool.available() or not Assets.digest_for("cg:no_such_id").is_empty():
		finish("registration")
		return
	for key: String in index.regions:
		var r: Array = index.regions[key]
		var row := {"eligible":true,"id":key,"size":index.sizes[key]}
		if int(r[1]) == 1:
			row["recipe_id"] = r[0]
		else:
			row["file"] = "res://motion/assets/" + str(r[0]) + ".blob"
			row["sha256"] = r[0]
		var box := Rect2i(int(r[2]),int(r[3]),int(r[4]),int(r[5]))
		var region := Assets.region(row,box)
		if region == null or region.get_size() != box.size or Assets._sha(region.get_data()) != expected[key]:
			finish("bad pixels " + key)
			return
		if Assets.region(row,Rect2i(box.position,box.size+Vector2i.ONE)) != null:
			finish("bounds")
			return
		var crop := Assets.region(row,Rect2i(box.position,Vector2i.ONE))
		if crop == null or crop.get_pixel(0,0) != region.get_pixel(0,0):
			finish("crop")
			return
		row["eligible"] = false
		if Assets.region(row,box) != null or pool.cache_bytes() > 8388608:
			finish("budget")
			return
		warm += 1
		if warm % 32 == 0:
			await get_tree().process_frame
	outputs["regions"] = warm
	outputs["warm"] = pool.stats()
	if Assets.small("res://art/actor/face/asu02n_face.png") == null or Assets.small("res://art/summer.png") != null:
		finish("face")
		return
	if Assets.small("res://art/actor/face/asu02.png") == null:
		finish("native")
		return
	var paths := ["res://art/summer.png","res://art/summer_a.png","res://art/summer_b.png"]
	if pool.request_title(["res://art/asuka.png"]) >= 0 or pool.request_title(paths.slice(0,2)) >= 0:
		finish("title gate")
		return
	var first := pool.request_title(paths)
	if first < 0 or pool.poll_title(first) != null:
		finish("dispatch")
		return
	pool.cancel_title(first)
	var next := pool.request_title(paths)
	if next <= first or pool.poll_title(first) != {}:
		finish("stale")
		return
	pool.set_paused(true)
	if pool.poll_title(next) != null:
		finish("pause")
		return
	pool.set_paused(false)
	var start := Time.get_ticks_msec()
	while Time.get_ticks_msec()-start < 10000:
		await get_tree().process_frame
		var result: Variant = pool.poll_title(next)
		if result == null:
			continue
		if not result is Dictionary or result.size() != 3:
			finish("decode")
			return
		for path: String in paths:
			if not result.get(path) is Texture2D or result[path].get_size() != Vector2(1934,1450):
				finish("title pixels")
				return
		outputs["title"] = pool.stats()
		pool.reset("close")
		if pool.active_count() != 0 or pool.cache_bytes() != 0 or pool.request_title(paths) >= 0:
			finish("reset")
			return
		finish("ok")
		return
	finish("timeout")
