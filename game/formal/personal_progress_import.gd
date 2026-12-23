extends Node

const Domain := preload("res://formal/progress_domain.gd")
var _storage: Script
var _failure := ""
const PLAYER_DIRECTORY := "Wingless/Candidate-20261212-RC02"
const RC01_OPTION := "--import-rc01-progress"
const RC01_DIRECTORY := "Candidate-20261212"
const IMPORT_OPTION := "--import-personal-progress"
const LEGACY_DIRECTORIES := [
	"Formal-Windows-Player",
	"Formal-Windows-Feedback-19788e232dc5", "Formal-Windows-Feedback-ef2c022a29ed",
	"Formal-Windows-Feedback-584eaa707012", "Formal-Windows-Feedback-3bd444d2323f",
	"Formal-Windows-TitleR04-Default-5f52aff7", "Formal-r07",
]
const IMPORT_ROOT := "user://.personal-import-v1"
const SOURCE_NOTE := ".personal-import-source"
const PENDING_RECEIPT := ".personal-import-receipt"
const PENDING_SETTINGS := ".personal-import-settings.cfg"
const SETTINGS := "settings.cfg"
const ARCHIVE := "before-row-history-v4"
const SAVE_DIRECTORY := "formal-saves"
const RECORD_KEYS := [
	"profile", "quick",
	"prelude-chapter-0", "prelude-chapter-1", "prelude-chapter-2", "prelude-chapter-3",
	"prelude-chapter-4", "prelude-chapter-5", "prelude-chapter-reads", "prelude-flow-read",
	"prelude-flow-picture", "prelude-flow-traversed", "prelude-read-log", "mode-resume",
]


func _record_keys() -> PackedStringArray:
	var keys := PackedStringArray(RECORD_KEYS)
	for slot in range(1, 121):
		keys.append("slot-%02d" % slot)
	for slot in range(2, 13):
		keys.append("quick-%02d" % slot)
	for slot in range(1, 7):
		keys.append("auto-%02d" % slot)
	return keys


func _ready() -> void:
	# The candidate has an independent user directory. No old directory is
	# opened (and no import lease is acquired) on an ordinary launch.
	var args := OS.get_cmdline_user_args()
	if (IMPORT_OPTION in args) == (RC01_OPTION in args):
		return
	if not OS.has_feature("windows") or not OS.has_feature("template") \
			or ProjectSettings.get_setting("application/config/custom_user_dir_name") != PLAYER_DIRECTORY:
		return
	var roaming := OS.get_environment("APPDATA").replace("\\", "/").simplify_path()
	var user := OS.get_user_data_dir().replace("\\", "/").simplify_path()
	if not roaming.is_absolute_path() or user.nocasecmp_to(roaming.path_join(PLAYER_DIRECTORY)) != 0:
		return
	var wingless := _plain_dir(DirAccess.open(roaming), "Wingless")
	if wingless == null or _plain_dir(wingless, PLAYER_DIRECTORY.get_file()) == null:
		return
	if not _personal_is_empty() and not FileAccess.file_exists(Domain.PERSONAL_ROOT.path_join(PENDING_RECEIPT)) \
			and not FileAccess.file_exists(Domain.PERSONAL_ROOT.path_join(PENDING_SETTINGS)):
		return
	_storage = load("res://formal/player_storage.gd")
	if _storage != null and _storage.can_instantiate():
		_import_personal_progress(wingless)
	_storage = null


func _import_personal_progress(wingless: DirAccess) -> void:
	var lease := Domain.acquire_write_lease(IMPORT_ROOT)
	var deadline := Time.get_ticks_msec() + 30000
	while lease.is_empty() and Time.get_ticks_msec() < deadline:
		OS.delay_msec(250)
		lease = Domain.acquire_write_lease(IMPORT_ROOT)
	if lease.is_empty():
		push_warning("个人进度承接暂不可用。请关闭其它游戏窗口后重新启动。")
		var lock := DirAccess.open(IMPORT_ROOT)
		if lock != null and lock.dir_exists(".write-lock") and not lock.is_link(".write-lock"):
			# An active importer may still publish preferences. Keep this instance
			# out of gameplay so it cannot race the import with a local write.
			_stop_for_retry()
		return
	var marker := IMPORT_ROOT.path_join("done")
	var locked := DirAccess.open(IMPORT_ROOT)
	var published := false
	if locked == null:
		_failure = "无法打开导入状态目录。"
	elif not _entry_exists(locked, "done"):
		if _personal_is_empty():
			published = _stage_and_publish(wingless)
		else:
			# A populated candidate must never be replaced. Only finish the
			# receipt that travelled inside an already published transaction.
			published = FileAccess.file_exists(Domain.PERSONAL_ROOT.path_join(PENDING_RECEIPT))
		if published and not _seal_import(marker):
			_failure = "个人进度已整批迁入，设置或回执尚未完成。请再次使用导入选项重试。"
		elif published:
			print("已承接旧版个人进度。")
	elif _plain_file(locked, "done"):
		# Older versions could write done before completing preferences.
		# Only their matched receipt may authorize consuming the staged copy.
		var saves := _plain_dir(DirAccess.open("user://"), SAVE_DIRECTORY)
		if saves != null and _entry_exists(saves, PENDING_SETTINGS):
			var source := Domain.PERSONAL_ROOT.path_join(SOURCE_NOTE)
			if not _plain_file(saves, SOURCE_NOTE) or FileAccess.get_size(source) > 96 \
					or FileAccess.get_size(marker) > 96 or FileAccess.get_file_as_string(marker).strip_edges() \
					!= FileAccess.get_file_as_string(source).strip_edges() or not _finish_settings():
				_failure = "旧版导入的设置尚未完成，请检查设置与回执后再次导入。"
	else:
		_failure = "导入回执路径异常。"
	Domain.release_write_lease(lease)
	if not _failure.is_empty():
		_stop_for_retry()


func _stop_for_retry() -> void:
	var message := _failure if not _failure.is_empty() else "暂时无法承接旧版个人进度。旧档仍在，请关闭其它游戏窗口，检查磁盘空间后重新启动。"
	push_warning(message)
	if DisplayServer.get_name() != "headless":
		OS.alert(message, "个人进度承接")
	get_tree().quit(1)


func _seal_import(marker: String) -> bool:
	var current := _plain_dir(DirAccess.open("user://"), SAVE_DIRECTORY)
	if current == null or not _plain_file(current, SOURCE_NOTE) or not _plain_file(current, PENDING_RECEIPT):
		return false
	var note := Domain.PERSONAL_ROOT.path_join(SOURCE_NOTE)
	var pending := Domain.PERSONAL_ROOT.path_join(PENDING_RECEIPT)
	if FileAccess.get_size(note) > 96 or FileAccess.get_size(pending) > 96:
		return false
	var origin := FileAccess.get_file_as_string(note).strip_edges()
	if origin not in (LEGACY_DIRECTORIES + [RC01_DIRECTORY]) or FileAccess.get_file_as_string(pending).strip_edges() != origin:
		return false
	if not _finish_settings():
		return false
	return DirAccess.rename_absolute(pending, marker) == OK


func _reject(reason: String) -> bool:
	_failure = "未导入旧版个人进度。%s 旧档未作更改，请核对后再次导入。" % reason
	return false


# Capture all recognized entries, including archived revisions and deleted
# slots. A missing damaged peer or an omitted marker could silently change
# the storage layer's permission to overwrite the remaining revision.
func _inventory(legacy: DirAccess) -> Dictionary:
	var source := _plain_dir(legacy, SAVE_DIRECTORY)
	if source == null or _entry_exists(source, ".write-lock"):
		return {}
	var members := _members(source)
	if members.is_empty():
		return {}
	var originals := _plain_dir(source, ARCHIVE)
	if originals == null and _entry_exists(source, ARCHIVE):
		return {}
	var names := PackedStringArray()
	var latest := 0
	for key in _record_keys():
		var choices := PackedStringArray([key + ".a.save", key + ".b.save"])
		var archive := _plain_dir(originals, key)
		if originals != null and archive == null and _entry_exists(originals, key):
			return {}
		var families := [source]
		if archive != null:
			families.append(archive)
		for dir: DirAccess in families:
			var files := choices.duplicate()
			if dir == archive:
				files.append("complete")
				if not _plain_file(dir, "complete"):
					return {}
			elif _storage.is_player_slot(key):
				files.append(key + ".marks.cfg")
			for name in files:
				if not _entry_exists(dir, name):
					continue
				if not _plain_file(dir, name):
					return {}
				var relative: String = ARCHIVE.path_join(key).path_join(name) if dir == archive else name
				var stamp := FileAccess.get_modified_time(source.get_current_dir().path_join(relative))
				if stamp <= 0:
					return {}
				names.append(relative)
				if key not in ["prelude-flow-picture","mode-resume"]:
					latest = maxi(latest,stamp)
	if _members(source) != members:
		return {}
	return {"names":names,"latest":latest,"members":members}


func _members(folder: DirAccess) -> Dictionary:
	folder.include_hidden = true
	folder.include_navigational = false
	if folder.list_dir_begin() != OK:
		return {}
	var result := PackedStringArray()
	var name := folder.get_next()
	while not name.is_empty():
		if name == ".write-lock":
			folder.list_dir_end()
			return {}
		result.append(("d/" if folder.current_is_dir() else "f/") + name)
		name = folder.get_next()
	folder.list_dir_end()
	result.sort()
	return {"entries":result}


func _last_check(item: Dictionary) -> bool:
	# The ordinary inventory can take many filesystem requests. A final
	# shallow listing detects new sidecars even when the affected slot was
	# visited at the start of that scan. Re-read the small marks last.
	var source := _plain_dir(item.legacy,SAVE_DIRECTORY)
	if source == null:
		return false
	for name: String in item.inventory.names:
		if name.ends_with(".marks.cfg") and (not _plain_file(source,name) \
				or FileAccess.get_sha256(source.get_current_dir().path_join(name)) != item.proofs[name]):
			return false
	return _members(source) == item.inventory.members and not _entry_exists(source,".write-lock")


func _stage_and_publish(wingless: DirAccess) -> bool:
	var domains: Array[Dictionary] = []
	var origins := [RC01_DIRECTORY] if RC01_OPTION in OS.get_cmdline_user_args() else LEGACY_DIRECTORIES
	for name: String in origins:
		var legacy := _plain_dir(wingless,name)
		if legacy == null:
			if _entry_exists(wingless,name):
				return _reject("来源目录不安全或无法打开。")
			continue
		if not _entry_exists(legacy,SAVE_DIRECTORY):
			continue
		var inventory := _inventory(legacy)
		if inventory.is_empty():
			return _reject("%s 的存档正在写入，或目录、归档、时间信息不完整。" % name)
		if inventory.latest > 0:
			domains.append({"legacy":legacy,"inventory":inventory,"name":name})
	domains.sort_custom(func(x: Dictionary,y: Dictionary) -> bool:
		return x.inventory.latest > y.inventory.latest)
	var chosen := {}
	for item in domains:
		if not chosen.is_empty() and item.inventory.latest < chosen.inventory.latest:
			break
		var proofs := _verify_domain(item)
		if not _failure.is_empty():
			return false
		if proofs.is_empty():
			continue
		if not chosen.is_empty():
			return _reject("两个旧版目录活动时间相同，无法确定先后。")
		chosen = item
		chosen.proofs = proofs
	if chosen.is_empty():
		return false
	if not _publish(chosen):
		return _reject("源文件发生变化、目标已有进度或复制校验失败。")
	return true


func _verify_domain(item: Dictionary) -> Dictionary:
	var root: String = item.legacy.get_current_dir().path_join(SAVE_DIRECTORY)
	var proven := {}
	var played := false
	var retired := false
	for name: String in item.inventory.names:
		var path := root.path_join(name)
		if name.ends_with(".marks.cfg") and (FileAccess.get_size(path)<1 or FileAccess.get_size(path)>1024*1024):
			_reject("%s 的标记长度无效。" % name)
			return {}
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty():
			_reject("%s 无法完整读取。" % name)
			return {}
		proven[name] = digest
	for key in _record_keys():
		# Use exactly the live storage parser. Its absence, invalid marker
		# and deleted-revision cases have distinct meanings.
		var marks: Dictionary = _storage.slot_marks(key,root)
		if marks.has("invalid"):
			_reject("%s 的删除、保护或版本标记损坏。" % key)
			return {}
		# Verify each archive's signed names and hashes before considering
		# it as fallback. Never accept an unlisted second copy.
		var prefix := ARCHIVE.path_join(key)+"/"
		if proven.has(prefix+"complete"):
			var known := _archive_family(DirAccess.open(root.path_join(prefix)),key)
			for name: String in ["complete",key+".a.save",key+".b.save"]:
				var relative := prefix+name
				if proven.get(relative) != known.get(root.path_join(relative)):
					_reject("%s 的历史归档清单或摘要不符。" % key)
					return {}
		var state := _family_state(root,key,marks,proven,prefix)
		if not _failure.is_empty():
			return {}
		if state == "played":
			played = true
		if state == "removed":
			retired = true
	if not played:
		if retired:
			_reject("%s 仅余已删除记录，未恢复更早目录中的存档。" % item.name)
		return {}
	return proven


func _family_state(root: String,key: String,marks: Dictionary,proofs: Dictionary,archive: String) -> String:
	var selected := ""
	var damaged := false
	var live := false
	var removed := int(marks.get("removed",0))
	for prefix: String in ["",archive]:
		if not prefix.is_empty() and removed > 0:
			continue
		var candidates: Array[Dictionary] = []
		for name: String in [key+".a.save",key+".b.save"]:
			if not proofs.has(prefix+name):
				continue
			var record: Dictionary = _storage._read_metadata(root.path_join(prefix+name))
			if record.is_empty():
				damaged = true
			elif record.sequence > removed:
				live = true
				candidates.append(record)
		if candidates.size()==2 and candidates[0].sequence==candidates[1].sequence and candidates[0].hash!=candidates[1].hash:
			_reject("%s 同一版本对应不同载荷，无法判断先后。" % key)
			return ""
		candidates.sort_custom(func(x: Dictionary,y: Dictionary) -> bool:return x.sequence>y.sequence)
		if selected.is_empty():
			for candidate in candidates:
				if _storage._can_read_revision(candidate):
					selected = candidate.path
					break
	if selected.is_empty():
		if live or damaged or marks.has("revision"):
			_reject("%s 没有可验证的未删除版本。" % key)
			return ""
		return "removed" if removed else ""
	if _has_played(selected,key):
		return "played"
	if _storage.is_player_slot(key):
		_reject("%s 当前版本的进度结构无效。" % key)
	return ""


func _has_played(path: String, key: String) -> bool:
	var header: Dictionary = _storage._read_metadata(path)
	if header.is_empty():
		return false
	var decoded: PackedByteArray = _storage._decoded_payload(header, _storage._verified_payload(header))
	if decoded.is_empty():
		return false
	var payload: Dictionary = _storage._parse_payload(decoded)
	if payload.is_empty() or not _storage._valid_history_container(payload, true):
		return false
	if _storage.is_player_slot(key) != (payload.get("schema") == "wingless-formal-slot/1"):
		return false
	match payload.get("schema"):
		"wingless-formal-slot/1":
			var bookmark: Variant = payload.get("bookmark")
			var runtime: Variant = bookmark.get("runtime") if bookmark is Dictionary else null
			return runtime is Dictionary and runtime.get("schema") == "wingless-session/1" \
				and _has_scene(runtime.get("reference")) and bookmark.get("presentation") is Dictionary \
				and payload.get("history") is Dictionary and payload.get("progress") is Dictionary
		"wingless-formal-profile/1":
			var history: Variant = payload.get("history")
			if key != _storage.PROFILE_KEY or not history is Dictionary:
				return false
			var visits: Variant = history.get("visits")
			var rows: Variant = history.get("rows")
			return (visits is Dictionary and not visits.is_empty()) or (rows is Array and not rows.is_empty()) \
				or (rows is Dictionary and rows.get("count") is int and rows.count > 0)
		"prelude-chapter-checkpoint/1", "prelude-chapter-checkpoint/2":
			var reference: Variant = payload.get("reference")
			return _has_scene(reference) and reference.get("source") == "Prelude" \
				and reference.get("step") is String and not reference.step.is_empty()
		"prelude-chapter-lines/1", "wingless-prelude-flow-read/1", \
		"prelude-flow-traversed/1", "prelude-read-log/1":
			for field: String in ["reads", "frames", "rows"]:
				var progress: Variant = payload.get(field)
				if (progress is Dictionary or progress is Array) and not progress.is_empty():
					return true
	return false


func _has_scene(reference: Variant) -> bool:
	return reference is Dictionary and reference.get("source") is String and reference.get("scene") is String \
		and not reference.source.is_empty() and not reference.scene.is_empty()


func _publish(item: Dictionary) -> bool:
	var legacy: DirAccess = item.legacy
	var source := _plain_dir(legacy,SAVE_DIRECTORY)
	var nonce := Crypto.new().generate_random_bytes(16)
	if source == null or nonce.size()!=16:
		return false
	var staging := IMPORT_ROOT.path_join("stage-" + nonce.hex_encode())
	if DirAccess.make_dir_absolute(staging) != OK:
		return false
	var created: Array[String] = [staging]
	var verified := {}
	var success := true
	for name: String in item.inventory.names:
		var input := source.get_current_dir().path_join(name)
		var output := staging.path_join(name)
		if name.begins_with(ARCHIVE+"/"):
			for folder: String in [staging.path_join(ARCHIVE),output.get_base_dir()]:
				if not created.has(folder):
					if DirAccess.make_dir_absolute(folder) != OK:
						success = false
						break
					created.append(folder)
		verified[input] = item.proofs[name]
		if not success or not _copy(input,output,verified[input],created):
			success = false
			break
	success = success and _copy_settings(legacy, staging, verified, created)
	for leaf: String in [SOURCE_NOTE,PENDING_RECEIPT]:
		if not success:
			break
		var note := staging.path_join(leaf)
		var file := FileAccess.open(note, FileAccess.WRITE)
		success = file != null
		if file != null:
			created.append(note)
			success = file.store_line(item.name)
			file.flush()
			success = success and file.get_error()==OK
			file.close()
			success = success and FileAccess.get_file_as_string(note).strip_edges() == item.name
	if success:
		for path: String in verified:
			if FileAccess.get_sha256(path) != verified[path]:
				success = false
				break
	if success and item.inventory == _inventory(legacy) and _personal_is_empty():
		var blank := Domain.directory_status(Domain.PERSONAL_ROOT) == "directory"
		if blank:
			success = DirAccess.remove_absolute(Domain.PERSONAL_ROOT) == OK
		if success and Domain.directory_status(Domain.PERSONAL_ROOT) == "absent":
			if _last_check(item) and DirAccess.rename_absolute(staging,Domain.PERSONAL_ROOT) == OK:
				return true
			if blank and Domain.directory_status(Domain.PERSONAL_ROOT) == "absent":
				DirAccess.make_dir_absolute(Domain.PERSONAL_ROOT)
	created.reverse()
	for path: String in created:
		DirAccess.remove_absolute(path)
	return false


func _archive_family(archive: DirAccess, key: String) -> Dictionary:
	if archive == null or not _plain_file(archive, "complete"):
		return {}
	var marker := archive.get_current_dir().path_join("complete")
	var marker_digest := FileAccess.get_sha256(marker)
	var file := FileAccess.open(marker, FileAccess.READ)
	if marker_digest.is_empty() or file == null or file.get_length() >= 1024:
		return {}
	var hashes: Variant = file.get_var()
	file.close()
	if not hashes is Dictionary or hashes.is_empty() or hashes.size() > 2:
		return {}
	var paths := {marker: marker_digest}
	for name: Variant in hashes:
		if name not in [key + ".a.save", key + ".b.save"] or not _plain_file(archive, name):
			return {}
		var path := archive.get_current_dir().path_join(name as String)
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty() or digest != hashes[name]:
			return {}
		paths[path] = digest
	return paths


func _usable_settings(folder: DirAccess, leaf: String) -> bool:
	if folder == null or not _plain_file(folder, leaf):
		return false
	var path := folder.get_current_dir().path_join(leaf)
	var size := FileAccess.get_size(path)
	var config := ConfigFile.new()
	return size > 0 and size <= 1024 * 1024 and config.load(path) == OK and not config.get_sections().is_empty()


func _copy_settings(legacy: DirAccess, staging: String, verified: Dictionary, created: Array[String]) -> bool:
	var user := DirAccess.open("user://")
	if user == null:
		return false
	if _entry_exists(user, SETTINGS):
		return _usable_settings(user, SETTINGS)
	if not _usable_settings(legacy, SETTINGS):
		return true
	var path := legacy.get_current_dir().path_join(SETTINGS)
	var digest := FileAccess.get_sha256(path)
	verified[path] = digest
	return _copy(path, staging.path_join(PENDING_SETTINGS), digest, created)


func _finish_settings() -> bool:
	var user := DirAccess.open("user://")
	var saves := _plain_dir(user, SAVE_DIRECTORY)
	if saves == null or not _plain_file(saves, SOURCE_NOTE):
		return false
	if not _entry_exists(saves, PENDING_SETTINGS):
		return not _entry_exists(user, SETTINGS) or _usable_settings(user, SETTINGS)
	var note := Domain.PERSONAL_ROOT.path_join(SOURCE_NOTE)
	if FileAccess.get_size(note) > 96 or FileAccess.get_file_as_string(note).strip_edges() not in (LEGACY_DIRECTORIES + [RC01_DIRECTORY]):
		return false
	if not _usable_settings(saves, PENDING_SETTINGS):
		return false
	var pending := Domain.PERSONAL_ROOT.path_join(PENDING_SETTINGS)
	# A normal launch may have saved settings since the import began, or
	# while a published import awaited retry. Never replace those bytes.
	if not _entry_exists(user, SETTINGS) and DirAccess.rename_absolute(pending, Domain.PERSONAL_SETTINGS) == OK:
		return true
	if not _usable_settings(user, SETTINGS) or not _plain_file(saves, PENDING_SETTINGS):
		return false
	# Only retire the importer's own verified staging file. If interrupted
	# after this point, the remaining receipt can be sealed independently.
	return DirAccess.remove_absolute(pending) == OK


func _personal_is_empty() -> bool:
	var status := Domain.directory_status(Domain.PERSONAL_ROOT)
	if status == "absent":
		return true
	if status != "directory":
		return false
	var folder := DirAccess.open(Domain.PERSONAL_ROOT)
	if folder == null:
		return false
	folder.include_hidden = true
	folder.include_navigational = false
	if folder.list_dir_begin() != OK:
		return false
	var blank := folder.get_next().is_empty()
	folder.list_dir_end()
	return blank


func _copy(source: String, target: String, sha: String, created: Array[String]) -> bool:
	if sha.is_empty():
		return false
	created.append(target)
	return DirAccess.copy_absolute(source, target) == OK and FileAccess.get_sha256(target) == sha


func _plain_dir(parent: DirAccess, name: String) -> DirAccess:
	return DirAccess.open(parent.get_current_dir().path_join(name)) \
		if parent != null and not parent.is_link(name) and parent.dir_exists(name) else null


func _plain_file(parent: DirAccess, name: String) -> bool:
	return not parent.is_link(name) and parent.file_exists(name)


func _entry_exists(parent: DirAccess, name: String) -> bool:
	return parent.is_link(name) or parent.file_exists(name) or parent.dir_exists(name)
