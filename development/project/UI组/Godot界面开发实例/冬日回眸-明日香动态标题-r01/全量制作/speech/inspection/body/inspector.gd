extends RefCounted
## Read-only observer of the single stage already rendered by the shared runner.
## The binary file contains only mesh coordinates and one alpha sample per vertex.
const Sheet := preload("res://actor/rig/sheet.gd")
const Mapped := preload("res://motion/actors/mapped.gd")
const KEEP := "ai_01 ai_01b aki03 aki04 ari01 ari01d asu02 asu02a asu02b asu02f asu02j asu05c ban01 bok01 chi01 chi01d cit001 dab01 eri01 extra_asu_037 extra_kaz_015 extra_kaz_016 extra_kaz_017 extra_kob_019_v775 extra_mas_001 extra_mis_001 extra_miy_001 extra_pre_kur01 extra_pre_kur02 extra_pre_nar01 har01 hiy07c hiy_e10s kaa01 kaa02 kab01 kab01a kab02 kab02a kan01 kaz02 kaz03b kaz04 kaz04f kaz06b kin01 kob05 kur03 kyo01 lr201 lr201d lr201e lr201f mar01 men02 min01 mit01 miy01 nar06a nar06b nar06c nar06n pon01 pur01a sak01 saw01 ten02 y0301 yuu01"
const PAIRS := "ai_01 asu02a asu02b asu02j asu05c ban01 extra_asu_037 extra_kaz_015 hiy07c kaa01 kaz02 kaz04f mit01 nar06c"
var _mesh: FileAccess
var _seen := {}
var _keep := KEEP.split(" ")
var _compare := PAIRS.split(" ")
var _owner := ""
var _head := {}
var _band := Rect2i()


func keep(id: String, t: float) -> bool:
	var code := id.trim_prefix("portrait:")
	return (is_equal_approx(t, 3.7) and code in _keep) or (is_equal_approx(t, 0.85) and code in _compare)


func _digest(data: PackedByteArray) -> String:
	var h := HashingContext.new()
	h.start(HashingContext.HASH_SHA256)
	h.update(data)
	return h.finish().hex_encode()


func _store(bytes: PackedByteArray) -> int:
	var pos := _mesh.get_position()
	_mesh.store_buffer(bytes)
	return pos


func _alpha(raw: Image, at: Vector2) -> int:
	var x := clampi(int(at.x), 0, raw.get_width()-1)
	var y := clampi(int(at.y), 0, raw.get_height()-1)
	return raw.get_pixel(x, y).a8


func prepare(host: SceneTree, stage: Control, row: Dictionary) -> void:
	if not _mesh:
		_mesh = FileAccess.open(host.out + "/body.mesh", FileAccess.WRITE)
	_owner = ""
	_head = {}
	_band = Rect2i()
	var s: Dictionary = stage.call("snapshot")
	if not _mesh or not s.get("ready") or s.get("id") != row.id or s.get("mode") != "dynamic":
		_head.error = "no_dynamic_mesh"
		return
	var slot: Variant = stage.get("_slots")[0]
	var rig: Variant = slot._rig
	var art: Variant = slot._shown
	var body: Dictionary = art.body
	var kind := "mapped" if rig is Mapped else ("sheet" if rig is Sheet else "body")
	var key := _digest(JSON.stringify([kind, slot._raised, body]).to_utf8_buffer())
	var uv: PackedVector2Array = rig.uv
	var cells: Vector2 = Sheet.CELLS if rig is Sheet else rig.cells
	var faces: PackedInt32Array = rig.indices
	if not _seen.has(key):
		_seen[key] = row.id
	_owner = _seen[key]
	_head = {"group":key, "kind":kind, "size":[int(art.native.x),int(art.native.y)], "z":art.zoom,
		"cells":[int(cells.x),int(cells.y)], "uv":_digest(uv.to_byte_array()), "n":uv.size(),
		"indices":_digest(faces.to_byte_array()), "m":faces.size(), "raised":slot._raised,
		"mapped_pivot":[slot.position.x,slot.position.y], "recipe":art.recipe}
	var source: Image = art._sprite.texture.get_image() if art._sprite else null
	if not source or source.is_empty() or source.is_compressed() or source.get_size() != Vector2i(art.native):
		_head.error = "no_native_texture"
		return
	var extent := source.get_used_rect()
	_head.ink = [extent.position.x,extent.position.y,extent.size.x,extent.size.y]
	var hands := []
	for pin: Dictionary in body.hands:
		var at := Vector2(pin.center[0],pin.center[1])
		var r := Vector2(pin.radius[0],pin.radius[1])
		var covered := 0
		for y in range(-2,3):
			for x in range(-2,3):
				if _alpha(source,at+r*Vector2(x,y)*0.30) >= 64:
					covered += 1
		hands.append(covered)
	_head.contact = hands
	if _owner == row.id:
		_head.uv_at = _store(uv.to_byte_array())
		var visible := PackedByteArray()
		visible.resize(uv.size())
		for i in uv.size():
			visible[i] = _alpha(source, uv[i]*art.native)
		_head.alpha_at = _store(visible)
	# Sample the rendered body below both the neck and the full expression
	# bounds, leaving 22 screen pixels for motion and interpolation.
	var y_source := maxf(float(body.neck[1]), float(art.region.end.y))
	var y0 := ceili(float(slot.position.y) + y_source*float(art.zoom)) + 22
	var x0 := floori(float(slot.position.x) + float(extent.position.x)*float(art.zoom))
	var width := ceili(float(extent.size.x)*float(art.zoom))
	_band = Rect2i(x0, y0, width, 152).intersection(Rect2i(0,0,1440,1080))
	_head.band = [_band.position.x,_band.position.y,_band.size.x,_band.size.y]


func inspect(_host: SceneTree, stage: Control, row: Dictionary, t: float, info: Dictionary, im: Image) -> Dictionary:
	if _owner.is_empty() or _head.has("error"):
		return {"ok":false,"error":_head.get("error","no_slot")}
	var slot: Variant = stage.get("_slots")[0]
	var pts: PackedVector2Array = slot._rig.points
	var buf := pts.to_byte_array()
	var state: Dictionary = slot._last
	var pivot: Vector2 = slot._shown.pivot
	var foot: Vector2 = stage.call("stage_at", pivot)
	var drift := foot.distance_to(slot.anchor)
	var valid: bool = info.get("id") == row.id and not info.get("pose_pending",false) and not info.get("original",false)
	var rec := {"ok": bool(valid) and is_equal_approx(t,float(info.t)) and drift < 0.001,
		"group_id":_owner,"sha":_digest(buf),"drift":drift,"breath":state.breath,"lean":state.lean,"wind":state.wind}
	if not _head.is_empty():
		rec.meta = _head
		_head = {}
	if row.id == _owner:
		rec.at = _store(buf)
	if im and _band.has_area():
		rec.body_pixels = _digest(im.get_region(_band).get_data())
	return rec


func finish() -> void:
	if _mesh:
		_mesh.close()
		_mesh = null
