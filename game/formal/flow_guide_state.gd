extends RefCounted
## Per-domain UI state. Never lives inside a save slot or an atlas preview.
const Domain := preload("res://formal/progress_domain.gd")
const HEROES := ["asuka","kyo","hiyoko","naru","ai","kobato","misaki"]
const JOINT := "OT:s04_05i.sob"
const SCHEMA := "wingless-guide/1"
var phase := 0
var hero := ""
var mapped := {}
var folds := {}
var domain := ""
var _rev := 0
var _dirty := false

func bind(history) -> void:
	domain = history.progress_mode
	var record := _latest()
	_rev = int(record.get("rev",0))
	phase = int(record.get("phase",0))
	hero = record.get("hero","")
	folds = record.get("folds",{})
	var saved:Variant=record.get("plan",{})
	mapped=saved if permits_auto() and hero in HEROES and _valid_map(saved) else {}
	_dirty = false
	inherit_history(history)

func inherit_history(history) -> void:
	if phase == 2 or history.progress_mode != domain:
		return
	var evidence: Dictionary = history.route_traversal_index().get(JOINT,{})
	if evidence.has("OT:s04_06j1.sob") or evidence.has("OT:s04_06j2.sob"):
		advance(2)
	elif history._visits.has(JOINT) or history._frames.has(JOINT):
		advance(1)

func advance(next: int) -> void:
	if next > phase and next in [1,2]:
		phase = next
		if phase == 2 and domain != Domain.CLEARED:
			folds.clear()
		_dirty = true
		save()

func select(target: String) -> bool:
	if not target.is_empty() and target not in HEROES:
		return false
	if hero != target:
		hero = target
		mapped={}
		_dirty = true
	return save()

# Cleared mode grants access to the map controls, never to story or guide progress.
func _can_fold(page: String) -> bool:
	return (domain == Domain.CLEARED or phase == 2) and (page == "common" or page in HEROES)

func fold(page: String, mode: String) -> bool:
	if not _can_fold(page) or mode not in ["expanded","middle","folded"]:
		return false
	folds[page] = mode
	_dirty = true
	return save()

func display_mode(page: String, section: String) -> String:
	if section != "main" or not _can_fold(page):
		return "none"
	return folds.get(page,"folded")

func _latest() -> Dictionary:
	var root := Domain.save_root(domain)
	if Domain.directory_status(root) != "directory":
		return {}
	var dir := DirAccess.open(root)
	var best := {}
	for suffix: String in ["a","b"]:
		var leaf := "route-guide.%s.dat" % suffix
		if dir == null or dir.is_link(leaf) or not dir.file_exists(leaf):
			continue
		var file := FileAccess.open(root.path_join(leaf),FileAccess.READ)
		if file == null or file.get_length()>4096:
			continue
		var lines := file.get_as_text().split("\n",false)
		if lines.size() != 2 or lines[0].sha256_text() != lines[1]:
			continue
		var row: Variant = JSON.parse_string(lines[0])
		if not row is Dictionary or row.get("schema") != SCHEMA or row.get("domain") != domain \
				or not row.get("rev") is float or row.rev != floor(row.rev) or row.rev > 2147483647 \
				or row.rev <= best.get("rev",0) or not row.get("phase") is float or row.phase != floor(row.phase) or int(row.phase) not in [0,1,2] \
				or row.get("hero") not in HEROES+[""] or not row.get("folds") is Dictionary:
			continue
		if row.folds.keys().all(func(k: String)->bool:
			return k in HEROES+["common"] and row.folds[k] in ["expanded","middle","folded"]):
			best = row
	return best

func save() -> bool:
	if not _dirty:
		return true
	if domain.is_empty() or Domain.begin_write(domain).is_empty():
		return false
	var root := Domain.save_root(domain)
	var lease := Domain.acquire_write_lease(root)
	if not lease.is_empty():
		_dirty = not _publish(root)
		Domain.release_write_lease(lease)
	Domain.finish_write()
	if _dirty:
		push_warning("攻略设置尚未写入，将在下次保存进度时重试。")
	return not _dirty

func _publish(root: String) -> bool:
	if _rev != int(_latest().get("rev",0)) or _rev >= 2147483647:
		return false
	var dir := DirAccess.open(root)
	var leaf := "route-guide.%s.dat" % ("a" if _rev%2==0 else "b")
	if dir == null or dir.is_link(leaf) or dir.dir_exists(leaf):
		return false
	var file := FileAccess.open(root.path_join(leaf),FileAccess.WRITE)
	if file == null:
		return false
	var body := JSON.stringify({"schema":SCHEMA,"domain":domain,"rev":_rev+1,"phase":phase,"hero":hero,"folds":folds,"plan":mapped})
	var ok := file.store_string(body+"\n"+body.sha256_text()+"\n")
	file.flush()
	ok = ok and file.get_error()==OK
	file.close()
	if not ok or int(_latest().get("rev",0)) != _rev+1:
		return false
	_rev += 1
	return true


# Catalog permission is not evidence that chapter 166 was played.
func permits_auto() -> bool:
	return domain == Domain.CLEARED or (domain == Domain.PERSONAL and phase == 2)

# The route guide lives in its own progress-domain record. It must never
# overwrite real choice history, including on a failed write or cancelled jump.
func stage(rows: Dictionary) -> bool:
	if not rows.is_empty() and (not permits_auto() or hero not in HEROES or not _valid_map(rows)):
		return false
	var old_rows:=mapped
	var old_folds:=folds
	var dirty:=_dirty
	mapped=rows.duplicate()
	if not rows.is_empty():
		folds=folds.duplicate()
		folds["common"]="folded"
		folds[hero]="folded"
	_dirty=true
	if save():return true
	mapped=old_rows
	folds=old_folds
	_dirty=dirty
	return false

static func _valid_map(rows: Variant)->bool:
	if not rows is Dictionary or rows.size()>32:return false
	for group: Variant in rows:
		if not group is String or group.length()>125 or not ("@" in group):return false
		var value: Variant=rows[group]
		if not value is String or not value.begins_with("row-") or not value.substr(4).is_valid_int() or value.length()>7:return false
	return true
