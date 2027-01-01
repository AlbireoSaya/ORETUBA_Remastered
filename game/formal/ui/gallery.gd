extends "res://gallery/gallery.gd"
const FastArt := preload("res://fast/art.gd")

const AgeRating := preload("res://formal/age_rating.gd")
const Catalog := preload("res://formal/gallery_catalog.gd")
const DataPaths := preload("res://formal/data_paths.gd")

var _originals := Catalog.new()
var _stills := preload("res://formal/hd_gallery.gd").new()
var _rating := AgeRating.new()
var _profile := Callable()
var _progress_mode := Callable()
var _visited := Callable()
var _age_mode := Callable()
var _active_profile := {}
var _active_mode := ""
var _all_ages := false


func bind_profile(profile: Callable, progress_mode: Callable, visited := Callable()) -> void:
	_profile = profile
	_progress_mode = progress_mode
	_visited = visited


func bind_age_mode(read_all_ages: Callable) -> void:
	_age_mode = read_all_ages


func open_gallery() -> void:
	_refresh_access()
	var root := DataPaths.root()
	var rows: Array[Dictionary] = []
	if _originals.configure(root):
		_rating.configure(root)
		rows = _visible_rows(_originals.rows())
	configure_catalog(rows, _originals.texture_for, _allowed_card)
	super()
	if rows.is_empty() and _tab in ["cg","recall"]:
		_status.text = "鉴赏资料暂不可用"


func age_mode_changed() -> void:
	if not is_open():
		return
	if _viewer!=null or _movie!=null or _photo!=null:
		_resume()
	_sound.stop()
	_scan+=1
	_voices_ready=false
	_voice_entries.clear()
	_refresh_access()
	configure_catalog(_visible_rows(_originals.rows()), _originals.texture_for, _allowed_card)


func recall_entry(id: String) -> Dictionary:
	_refresh_access()
	var found := _originals.recall(id)
	return found.duplicate(true) if not found.is_empty() and _allowed_card(found) and _originals.present(found) else {}


func _refresh_access() -> void:
	_active_profile = _profile.call() if _profile.is_valid() else {}
	_active_mode = _progress_mode.call() if _progress_mode.is_valid() else ""
	_all_ages = _age_mode.is_valid() and _age_mode.call() == true
	configure_access(_active_profile,_active_mode,_visited)


func _allowed_card(row: Dictionary) -> bool:
	return _allowed_by_rating(row) and _originals.entitled(row, _active_profile, _active_mode, _visited)


func _viewer_upgrade(row: Dictionary, native: Texture2D) -> Texture2D:
	return _stills.texture(_originals, row, native, _allowed_card)


func _resource_present(row: Dictionary) -> bool:
	return _originals.present(row)


func _allowed_by_rating(row: Dictionary) -> bool:
	if not _all_ages:
		return true
	var kind := "recall" if row.kind == "recall" else "picture"
	return _rating.allows_gallery_entry(row.id, kind)


func _visible_rows(rows: Array[Dictionary]) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var cg_positions: Array[int] = []
	var ordinary_cg: Array[Dictionary] = []
	var adult_cg: Array[Dictionary] = []
	for row: Dictionary in rows:
		if not _allowed_by_rating(row):
			continue
		if row.kind == "cg":
			cg_positions.append(result.size())
			if _rating.is_adult_gallery_entry(row.id):
				adult_cg.append(row)
			else:
				ordinary_cg.append(row)
		result.append(row)
	ordinary_cg.append_array(adult_cg)
	for index: int in cg_positions.size():
		result[cg_positions[index]] = ordinary_cg[index]
	return result


func _warm_album(start: int, slot: int) -> void:
	FastArt.poll()
	for i in range(start + slot, mini(_items.size(), start + mini(slot + 3, PAGE_SIZE))):
		var item: Dictionary = _items[i]
		if item.variants.is_empty():
			continue
		var row: Dictionary = item.variants[_highlight(item)]
		if not _cache.has(row.id) and _allowed_card(row) and _resource_present(row):
			FastArt.warm(_originals._root.path_join(row.image.file))


func _warm_nearby(index:int,variant:int) -> void:
	if not is_instance_valid(_viewer) or not _viewer.visible or _tab!="cg":
		return
	FastArt.poll()
	var groups:Array=_viewer._items
	var variations:Array=groups[index].variants
	if variations.size()>1:
		_warm_picture(variations[wrapi(variant+1,0,variations.size())])
	if groups.size()>1:
		var forward:Dictionary=groups[wrapi(index+1,0,groups.size())]
		_warm_picture(forward.variants[_highlight(forward)])
		if variations.size()==1:
			var back:Dictionary=groups[wrapi(index-1,0,groups.size())]
			_warm_picture(back.variants[_highlight(back)])


func _warm_picture(row:Dictionary) -> void:
	if _allowed_card(row) and _resource_present(row):
		FastArt.warm(_originals._root.path_join(row.image.file))
