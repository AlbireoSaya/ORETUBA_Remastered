extends "res://gallery/gallery.gd"

const AgeRating := preload("res://formal/age_rating.gd")
const Catalog := preload("res://formal/gallery_catalog.gd")
const DataPaths := preload("res://formal/data_paths.gd")

var _originals := Catalog.new()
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
