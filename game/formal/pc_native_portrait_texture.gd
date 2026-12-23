extends Texture2D
## A source-native rectangle whose normal draw samples existing art directly.
## CPU consumers keep the original bitmap. Sprite state still owns transforms.

# The backing store is still in charge of the original gate, request and
# verified PNG. This list is only a cheap display-path filter.
const _DISPLAY_KEYS := ["OT:CHR.LPK/asu03.elg","OT:CHR.LPK/asu03g.elg","OT:CHR.LPK/asu03m.elg","OT:CHR.LPK/asu04.elg","OT:CHR.LPK/asu08a.elg","OT:CHR.LPK/asu08g.elg","OT:CHR.LPK/asu08i.elg","OT:CHR.LPK/kaz01h.elg","OT:CHR.LPK/mas01c.elg","OT:CHR.LPK/yuu02.elg","OT:CHR.LPK/yuu02m.elg","OTR:chr.lpk:chi01i.elg","OTR:chr.lpk:lr201e.elg","Prelude:CHR.LPK/eri01b.elg","Prelude:CHR.LPK/eri02.elg","Prelude:CHR.LPK/eri02a.elg","Prelude:CHR.LPK/eri02b.elg","Prelude:CHR.LPK/eri02c.elg","Prelude:CHR.LPK/eri02d.elg","Prelude:CHR.LPK/eri02e.elg","Prelude:CHR.LPK/eri02f.elg","Prelude:CHR.LPK/eri02g.elg","Prelude:CHR.LPK/eri02h.elg","Prelude:CHR.LPK/eri02i.elg","Prelude:CHR.LPK/eri02l.elg","Prelude:CHR.LPK/eri02n.elg","Prelude:CHR.LPK/eri03.elg","Prelude:CHR.LPK/eri03a.elg","Prelude:CHR.LPK/eri03b.elg","Prelude:CHR.LPK/eri03d.elg","Prelude:CHR.LPK/eri03e.elg","Prelude:CHR.LPK/eri03f.elg","Prelude:CHR.LPK/eri03g.elg","Prelude:CHR.LPK/eri03h.elg","Prelude:CHR.LPK/eri03i.elg","Prelude:CHR.LPK/eri03j.elg","Prelude:CHR.LPK/eri03k.elg","Prelude:CHR.LPK/eri03l.elg","Prelude:CHR.LPK/eri03n.elg","Prelude:CHR.LPK/hiy03.elg","Prelude:CHR.LPK/hiy03a.elg","Prelude:CHR.LPK/hiy03d.elg","Prelude:CHR.LPK/hiy03f.elg","Prelude:CHR.LPK/hiy03g.elg","Prelude:CHR.LPK/hiy03j.elg","Prelude:CHR.LPK/hiy03l.elg","Prelude:CHR.LPK/hiy03n.elg","Prelude:CHR.LPK/kur01.elg","Prelude:CHR.LPK/kur01a.elg","Prelude:CHR.LPK/kur01b.elg","Prelude:CHR.LPK/kur01c.elg","Prelude:CHR.LPK/kur01d.elg","Prelude:CHR.LPK/kur01e.elg","Prelude:CHR.LPK/kur01f.elg","Prelude:CHR.LPK/kur01g.elg","Prelude:CHR.LPK/kur01h.elg","Prelude:CHR.LPK/kur01i.elg","Prelude:CHR.LPK/kur02.elg","Prelude:CHR.LPK/kur02c.elg","Prelude:CHR.LPK/kur02d.elg","Prelude:CHR.LPK/kur02h.elg","Prelude:CHR.LPK/kur02i.elg","Prelude:CHR.LPK/nar01.elg","Prelude:CHR.LPK/nar01a.elg","Prelude:CHR.LPK/nar01b.elg","Prelude:CHR.LPK/nar01c.elg","Prelude:CHR.LPK/nar01d.elg","Prelude:CHR.LPK/nar01e.elg","Prelude:CHR.LPK/nar01f.elg","Prelude:CHR.LPK/nar01g.elg","Prelude:CHR.LPK/nar01h.elg","Prelude:CHR.LPK/nar01i.elg","Prelude:CHR.LPK/nar01j.elg","Prelude:CHR.LPK/nar01k.elg","Prelude:CHR.LPK/nar01l.elg","Prelude:CHR.LPK/nar01m.elg","Prelude:CHR.LPK/nar01n.elg","Prelude:CHR.LPK/yuu02.elg","Prelude:CHR.LPK/yuu02m.elg","ota:chr.lpk:aki02b.elg","ota:chr.lpk:asu03.elg","ota:chr.lpk:asu03b.elg","ota:chr.lpk:asu03g.elg","ota:chr.lpk:asu03l.elg","ota:chr.lpk:asu03m.elg","ota:chr.lpk:asu04.elg","ota:chr.lpk:ban01.elg","ota:chr.lpk:ban01b.elg","ota:chr.lpk:ban01c.elg","ota:chr.lpk:chi01.elg","ota:chr.lpk:chi01a.elg","ota:chr.lpk:chi01b.elg","ota:chr.lpk:chi01c.elg","ota:chr.lpk:chi01i.elg","ota:chr.lpk:kaz01h.elg","ota:chr.lpk:lr201e.elg","ota:chr.lpk:mis01h.elg","ota:chr.lpk:sak01.elg","ota:chr.lpk:sak01a.elg","ota:chr.lpk:sak01b.elg","ota:chr.lpk:sak01c.elg"]
var shared_extent := Vector2.ZERO


static func wants_view(asset: Dictionary) -> bool:
	if asset.has("scoped_pc_portrait"):
		return true
	var req: Variant = asset.get("image_selection_request")
	return req is Dictionary and req.get("asset_key") in _DISPLAY_KEYS


static func view_word(asset: Dictionary) -> int:
	var word: Variant = asset.get("ot_portrait_effect_word")
	if not (word is int or word is float) or not is_finite(float(word)) \
			or word != floorf(float(word)) or word < 1 or word > 6:
		return 0
	return int(word) if wants_view(asset) else 0


var _original_texture: Texture2D
var _native_size: Vector2i
var _original_loader: Callable
var _original_requested := false
var _derive_source := false
var _master: Texture2D
var _affine: Rect2
var _fragments: Array[Dictionary]
const OtaBan := preload("res://formal/ota_ban_native_policy.gd")
var _pieces: Array[Dictionary] = []

func _init(native_size: Vector2i, master: Texture2D, native_to_hd: Rect2, fragments: Array[Dictionary],
		original_loader: Callable, derive_source := false) -> void:
	_native_size = native_size
	_original_loader = original_loader
	_derive_source = derive_source
	if _derive_source:
		_master = master
		_affine = native_to_hd
		_fragments = fragments
	var extent := Rect2(Vector2.ZERO, Vector2(_native_size))
	var ratio := native_to_hd.size / extent.size
	var master_extent := Rect2(-native_to_hd.position / ratio, master.get_size() / ratio).intersection(extent)
	var tiles: Array[Rect2] = []
	if master_extent.has_area():
		tiles.append(master_extent)
	for patch: Dictionary in fragments:
		var cut: Rect2 = patch.rect
		var rest: Array[Rect2] = []
		for tile: Rect2 in tiles:
			_split(tile, cut, rest)
		tiles = rest
	for tile: Rect2 in tiles:
		_pieces.append({"logical": tile, "sampler": master, "sample": Rect2(
			native_to_hd.position + tile.position * ratio, tile.size * ratio)})
	for patch: Dictionary in fragments:
		_pieces.append({"logical": patch.rect, "sampler": patch.texture, "sample": patch.get("source", Rect2(Vector2.ZERO, patch.texture.get_size()))})


static func _split(tile: Rect2, cut: Rect2, rest: Array[Rect2]) -> void:
	var shared := tile.intersection(cut)
	if not shared.has_area():
		rest.append(tile)
		return
	var parts: Array[Rect2] = [
		Rect2(tile.position, Vector2(tile.size.x, shared.position.y - tile.position.y)),
		Rect2(Vector2(tile.position.x, shared.end.y), Vector2(tile.size.x, tile.end.y - shared.end.y)),
		Rect2(Vector2(tile.position.x, shared.position.y), Vector2(shared.position.x - tile.position.x, shared.size.y)),
		Rect2(Vector2(shared.end.x, shared.position.y), Vector2(tile.end.x - shared.end.x, shared.size.y)),
	]
	for part: Rect2 in parts:
		if part.has_area():
			rest.append(part)


func _original() -> Texture2D:
	if not _original_requested:
		_original_requested = true
		if _derive_source:
			_original_texture = OtaBan.synthesize(_master, _native_size, _affine, _fragments)
			_master = null
			_fragments = []
		else:
			_original_texture = _original_loader.call() if _original_loader.is_valid() else null
		_original_loader = Callable()
	return _original_texture


func _get_width() -> int:
	return _native_size.x


func _get_height() -> int:
	return _native_size.y


func _has_alpha() -> bool:
	return true


func _get_rid() -> RID:
	var native := _original()
	return native.get_rid() if native != null else RID()


func _draw(canvas_item: RID, pos: Vector2, modulate: Color, transpose: bool) -> void:
	_draw_rect(canvas_item, Rect2(pos, Vector2(_native_size)), false, modulate, transpose)


func _draw_rect(canvas_item: RID, rect: Rect2, tile: bool, modulate: Color, transpose: bool) -> void:
	if tile or transpose or rect.size.x < 0 or rect.size.y < 0:
		var native := _original()
		if native != null:
			native.draw_rect(canvas_item, rect, tile, modulate, transpose)
		return
	_draw_rect_region(canvas_item, rect, Rect2(Vector2.ZERO, Vector2(_native_size)), modulate, transpose, true)


func _draw_rect_region(canvas_item: RID, target: Rect2, source: Rect2, modulate: Color,
		transpose: bool, clip_uv: bool) -> void:
	if transpose or target.size.x < 0 or target.size.y < 0 or source.size.x <= 0 or source.size.y <= 0:
		var native := _original()
		if native != null:
			native.draw_rect_region(canvas_item, target, source, modulate, transpose, clip_uv)
		return
	var draw_ratio := target.size / source.size
	for piece: Dictionary in _pieces:
		var logical: Rect2 = piece.logical
		var visible := source.intersection(logical)
		if not visible.has_area():
			continue
		var sampler: Texture2D = piece.sampler
		var declared: Rect2 = piece.sample
		var ratio := declared.size / logical.size
		var sample := Rect2(declared.position + (visible.position - logical.position) * ratio, visible.size * ratio)
		var output := Rect2(target.position + (visible.position - source.position) * draw_ratio, visible.size * draw_ratio)
		RenderingServer.canvas_item_add_texture_rect_region(canvas_item, output, sampler.get_rid(), sample, modulate, false, false)
