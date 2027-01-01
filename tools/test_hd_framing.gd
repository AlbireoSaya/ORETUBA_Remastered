extends SceneTree
## Test the actual fixed six-source inventory, including every integer sample
## of the PC camera travel. This test opens the gallery index, not its media.
const Catalog := preload("res://formal/gallery_catalog.gd")
const Paths := preload("res://formal/data_paths.gd")
const HD := preload("res://formal/hd_framing.gd")
const PACKS := {"OT":"OT:PIC.LPK/", "OTA":"ota:pic.lpk:", "OTR":"OTR:pic.lpk:", "Prelude":"Prelude:PIC.LPK/"}
const EPS := 0.001
var failed := 0
var samples := 0
var zoom_samples := 0


func _initialize() -> void:
	var gallery := Catalog.new()
	if not gallery.configure(Paths.root()):
		printerr("Cannot open gallery inventory")
		quit(2)
		return
	var counts := {"static":0, "horizontal":0, "vertical":0, "protected":0}
	var calls := {}
	var crops := {}
	for row: Dictionary in gallery._rows:
		if row.kind != "background" or "OTV" in row.sources or "NP" in row.sources:
			if HD.preview(row).has_area():
				_fail(row.label, "non-PC preview")
			continue
		var size := Vector2(row.image.size[0], row.image.size[1])
		var wide: bool = row.label.begins_with("BG")
		if not wide:
			counts.protected += 1
		elif size.x > 800:
			counts.horizontal += 1
		elif size.y > 600:
			counts.vertical += 1
		else:
			counts.static += 1
		for source: String in row.sources:
			var path: String = PACKS[source] + row.label.to_lower() + ".elg"
			var asset := {"asset_key":path}
			if not wide:
				if HD.backdrop(asset, HD.NORMAL) != HD.NORMAL or HD.preview(row).has_area():
					_fail(path, "unreviewed background cropped")
				continue
			calls[source] = calls.get(source, 0) + 1
			if not HD.preview(row).is_equal_approx(HD.backdrop(asset,Rect2(Vector2.ZERO,size))):
				_fail(path,"gallery mismatch")
			var restored := HD.still(asset,size*2)
			if not restored.grow(EPS).encloses(HD.GATE) or not is_equal_approx(restored.size.aspect(),size.aspect()):
				_fail(path,"bitmap-only restore")
			if size.x == 798 and not HD.backdrop(asset,Rect2(Vector2(1,0),size)).grow(EPS).encloses(HD.GATE):
				_fail(path,"inset compensation")
			var family := HD.family(HD.key(asset))
			if family != row.label.substr(2,2) or HD.key({"image_selection_request":asset}) != HD.key(asset):
				_fail(path, "lookup")
			if size.y == 600 and size.x <= 800:
				var top := HD.pan_uv(asset, size, Vector2.ZERO).position.y * size.y
				var expected := float(HD.TOP.get(family, 75.0)) * (size.y - size.x*9.0/16.0) / 150.0
				if absf(top - expected) > EPS:
					_fail(path, "vertical alignment")
				if size.x == 800:
					if absf(float(crops.get(family,top)) - top) > EPS:
						_fail(path, "inconsistent lighting variants")
					crops[family] = top
			_travel(asset, size)
			_zoom(asset, size)
	if counts != {"static":229, "horizontal":17, "vertical":19, "protected":17} \
			or calls != {"OT":210, "OTA":149, "OTR":78, "Prelude":95}:
		_fail("gallery", "coverage")
	for key in ["OT:PIC.LPK/asu01.elg", "ota:pic.lpk:yy_01.elg", "other/bg01.elg", "OT:CHR.LPK/bg01.elg"]:
		if HD.backdrop({"asset_key":key}, HD.NORMAL) != HD.NORMAL:
			_fail(key, "non-background crop")
	if HD.backdrop({"solid_color":0}, HD.NORMAL) != HD.GATE:
		_fail("solid", "uncovered frame")
	print("Inventory ",counts," appearances ",calls," camera samples=",samples," failures=",failed)
	print("Zoom samples=",zoom_samples)
	quit(int(failed != 0))


func _fail(path: String, reason: String) -> void:
	failed += 1
	printerr("FAIL ",path," ",reason)


func _zoom(asset: Dictionary, size: Vector2) -> void:
	for factor in [1.0, 1.4, 2.0, 2.67, 4.0]:
		var crop: Vector2 = HD.PC / factor
		for anchor in [Vector2.ZERO, Vector2.ONE, Vector2(0.5,0.5), Vector2(0,1), Vector2(1,0)]:
			var origin: Vector2 = (size - crop).max(Vector2.ZERO) * anchor
			var box := HD.zoomed(asset, size, Rect2(origin,crop))
			zoom_samples += 1
			if not box.grow(EPS).encloses(HD.GATE) or not is_equal_approx(box.size.aspect(),size.aspect()):
				_fail(asset.asset_key,"exposed zoom or stretch")
				return
			if factor == 1.0 and box.position.distance_to(HD.backdrop(asset,Rect2(-origin,size)).position) > EPS:
				_fail(asset.asset_key,"jump entering zoom")
				return


func _travel(asset: Dictionary, size: Vector2) -> void:
	var end := (size - HD.PC).max(Vector2.ZERO)
	var steps := int(maxf(end.x, end.y))
	var previous := Vector2.ZERO
	for tick in steps + 1:
		var at := end * (float(tick) / maxi(steps, 1))
		var box := HD.backdrop(asset, Rect2(-at, size))
		var uv := HD.pan_uv(asset, size, at)
		samples += 1
		if not box.grow(EPS).encloses(HD.GATE) or not is_equal_approx(box.size.aspect(),size.aspect()):
			_fail(asset.asset_key, "exposure or stretch at " + str(at))
			return
		if not Rect2(Vector2.ZERO,Vector2.ONE).grow(EPS).encloses(uv) or \
				(uv.position * box.size + box.position).distance_to(HD.GATE.position) > EPS or \
				(uv.size * box.size).distance_to(HD.GATE.size) > EPS:
			_fail(asset.asset_key, "shader mismatch at " + str(at))
			return
		if (uv.position.x < previous.x - EPS or uv.position.y < previous.y - EPS) or \
				(steps > 0 and tick == 0 and uv.position.length() > EPS) or \
				(steps > 0 and tick == steps and uv.end.distance_to(Vector2.ONE) > EPS):
			_fail(asset.asset_key, "direction or endpoint")
			return
		previous = uv.position
