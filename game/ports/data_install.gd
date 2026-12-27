extends RefCounted
## First installation only. The trusted plan lives in the application, never in a WLD.
## The caller supplies an absolute content path and runs install() on one worker.

const PLAN := "res://ports/portable_data.json"
const MAGIC := "WINGLESS-DATA/1\n"
const BLOCK := 1024 * 1024
const TEMP := ".writing"
const READY := ".wingless-ready"
# An existing desktop beta1 directory can also be checked without an embedded plan.
const BETA_CHECKS := {
	"Navel.mp4": 8434454, "WinglessMotion.assets": 80541297, "WinglessMotion.wdb": 18149943,
	"WinglessSound0.wdb": 306137263, "WinglessSound1.wdb": 299800374,
	"WinglessSound2.wdb": 324525057, "WinglessSound3.wdb": 324512505,
	"WinglessSound4.wdb": 300099649, "WinglessSound5.wdb": 295723769,
	"WinglessSound6.wdb": 309472793, "WinglessSound7.wdb": 348531247,
	"WinglessStory.wdb": 50410489, "formal_data/prelude-opening.json": 22817,
	"formal_data/执行稿/r07/manifest.json": 115287, "np-media/index.json": 4119818,
	"prelude-source/resource-review/full-flow-shell-next/registry.json": 1594759,
}

static var _plan_lock := Mutex.new()
static var _writer := Mutex.new()
static var _cached: Dictionary = {}


static func _load_plan() -> Dictionary:
	if not FileAccess.file_exists(PLAN):
		return {}
	var source := FileAccess.open(PLAN, FileAccess.READ)
	if not source or source.get_length() > 4 * BLOCK:
		return {}
	var raw := source.get_buffer(source.get_length())
	var parsed: Variant = JSON.parse_string(raw.get_string_from_utf8())
	if not parsed is Dictionary or parsed.get("format") != "wingless-data/1" \
			or parsed.get("release") != "beta1" or not parsed.get("checks") is Dictionary \
			or not parsed.get("volumes") is Array or parsed.volumes.is_empty() or parsed.volumes.size() > 999:
		return {}
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(raw)
	parsed["sha"] = hash.finish().hex_encode()
	return parsed


static func _plan() -> Dictionary:
	_plan_lock.lock()
	if _cached.is_empty():
		_cached = _load_plan()
	var plan := _cached
	_plan_lock.unlock()
	return plan


static func has_files(content_root: String) -> bool:
	return _check_core(content_root, _plan().get("checks", BETA_CHECKS))


static func existing_beta(content_root: String) -> bool:
	# The ordinary launch path needs only the fixed core files. Avoid
	# parsing thousands of per-volume records until a user starts setup.
	return _check_core(content_root, BETA_CHECKS)


static func installed(content_root: String) -> bool:
	# App-managed content additionally needs the receipt for this build.
	# Hashing the bundled plan avoids constructing its thousands of rows.
	var parent := DirAccess.open(content_root.get_base_dir())
	if not parent or parent.is_link("content") or not parent.dir_exists("content"):
		return false
	return _marked(content_root, READY, FileAccess.get_sha256(PLAN)) and existing_beta(content_root)


static func release_plan() -> void:
	_plan_lock.lock()
	_cached = {}
	_plan_lock.unlock()


static func _check_core(content_root: String, checks: Dictionary) -> bool:
	if content_root.is_empty():
		return false
	for name: String in BETA_CHECKS:
		var file := FileAccess.open(content_root.path_join(name), FileAccess.READ)
		if not file or file.get_length() != int(checks.get(name, -1)):
			return false
	return true


static func _stage(content_root: String, plan: Dictionary) -> String:
	# On Android the absolute filesystem backend crosses JNI on every read,
	# write and metadata query. Keep the app's own staging tree on Godot's
	# native user-data backend. Only the selected document needs a Java URI.
	var parent := content_root.get_base_dir()
	if parent == OS.get_user_data_dir():
		parent = "user://"
	return parent.path_join(".content-install-" + plan.sha.left(16))


static func _marked(folder: String, marker: String, sha: String) -> bool:
	var dir := DirAccess.open(folder)
	if not dir or dir.is_link(marker) or not dir.file_exists(marker):
		return false
	var file := FileAccess.open(folder.path_join(marker), FileAccess.READ)
	return file != null and file.get_length() == 64 and file.get_buffer(64).get_string_from_ascii() == sha


static func _result(total: int, completed: int, message := "") -> Dictionary:
	var ready := total > 0 and completed == total and message.is_empty()
	return {"ok": message.is_empty(), "ready": ready, "error": message, "completed": completed,
		"total": total, "next_file": "Wingless-%03d.wld" % (completed + 1) if completed < total else ""}


static func _interrupted_start(stage: String, sha: String) -> bool:
	# A crash between mkdir and the first marker must not strand a mobile
	# install. No other data is ours until that marker has been published.
	var dir := DirAccess.open(stage)
	if not dir:
		return false
	dir.include_hidden = true
	if dir.list_dir_begin() != OK:
		return false
	var first := dir.get_next()
	if first.is_empty():
		return true
	if first != TEMP or dir.current_is_dir() or dir.is_link(first) or not dir.get_next().is_empty():
		return false
	var pending := FileAccess.open(stage.path_join(TEMP), FileAccess.READ)
	if not pending or pending.get_length() > 64:
		return false
	var length := pending.get_length()
	return length == 0 or pending.get_buffer(length) == sha.to_ascii_buffer().slice(0, length)


static func status(content_root: String) -> Dictionary:
	var plan := _plan()
	if plan.is_empty():
		return _result(0, 0, "此客户端缺少内置数据清单，请安装支持分卷导入的版本。")
	var total: int = plan.volumes.size()
	if not content_root.is_absolute_path() or content_root.get_file() != "content" \
			or content_root.simplify_path() != content_root:
		return _result(total, 0, "无效的内容目录。")
	var parent := DirAccess.open(content_root.get_base_dir())
	var stage := _stage(content_root, plan)
	if not parent or parent.is_link("content") or parent.is_link(stage.get_file()):
		return _result(total, 0, "无法安全访问应用数据目录。")
	if parent.dir_exists("content") or parent.file_exists("content"):
		if _marked(content_root, READY, plan.sha) and has_files(content_root):
			return _result(total, total)
		return _result(total, 0, "已有其他内容或内容损坏。为保护原文件，导入已停止。")
	if not parent.dir_exists(stage.get_file()):
		return _result(total, 0)
	if not _marked(stage, ".volume-000", plan.sha):
		if _interrupted_start(stage, plan.sha):
			return _result(total, 0)
		return _result(total, 0, "暂存目录标记异常，无法继续导入。")
	var done := 0
	while done + 1 < total and _marked(stage, ".volume-%03d" % (done + 1), plan.sha):
		done += 1
	return _result(total, done)


static func is_ready(content_root: String) -> bool:
	return status(content_root).ready


static func _read_header(source: FileAccess, size: int) -> PackedByteArray:
	# Android document providers are permitted to return positive short reads.
	var data := PackedByteArray()
	while data.size() < size:
		var fragment := source.get_buffer(size - data.size())
		if fragment.is_empty():
			break
		data.append_array(fragment)
	return data


static func ordered(paths: PackedStringArray, content_root: String) -> PackedStringArray:
	# SAF content URIs contain opaque document IDs. The volume number is in
	# the trusted-plan header. No user-supplied filename becomes an output path.
	var info := status(content_root)
	var result := PackedStringArray()
	if not info.ok or info.ready or paths.is_empty() or paths.size() > info.total:
		return result
	var prefix: PackedByteArray = (MAGIC + _plan().sha + "\n").to_ascii_buffer()
	var slots := {}
	for path in paths:
		var source := FileAccess.open(path, FileAccess.READ)
		if not source:
			return PackedStringArray()
		var header := _read_header(source, prefix.size() + 4)
		source.close()
		if header.size() != prefix.size() + 4 or header.slice(0, prefix.size()) != prefix:
			return PackedStringArray()
		var suffix := header.slice(prefix.size()).get_string_from_ascii()
		var index := suffix.to_int()
		if index < 1 or index > info.total or suffix != "%03d\n" % index or slots.has(index):
			return PackedStringArray()
		slots[index] = path
	for i in range(info.completed + 1, info.total + 1):
		if slots.has(i):
			if i != info.completed + result.size() + 1:
				return PackedStringArray()
			result.append(slots[i])
	return result


static func _prepare_path(stage: String, relative: String, create := true) -> bool:
	if relative.is_absolute_path() or "\\" in relative or ":" in relative:
		return false
	var parts := relative.split("/")
	var folder := stage
	for i in parts.size():
		var part := parts[i]
		var dir := DirAccess.open(folder)
		if part.is_empty() or part.begins_with(".") or not dir or dir.is_link(part):
			return false
		if i == parts.size() - 1:
			return not dir.dir_exists(part)
		if not dir.dir_exists(part) and (not create or dir.make_dir(part) != OK):
			return false
		folder = folder.path_join(part)
	return false


static func _discard_temp(stage: String) -> bool:
	var dir := DirAccess.open(stage)
	return dir != null and not dir.is_link(TEMP) and not dir.dir_exists(TEMP) \
			and (not dir.file_exists(TEMP) or dir.remove(TEMP) == OK)


static func _mark(stage: String, marker: String, sha: String) -> bool:
	var dir := DirAccess.open(stage)
	if not dir or dir.is_link(marker) or not _discard_temp(stage):
		return false
	var file := FileAccess.open(stage.path_join(TEMP), FileAccess.WRITE)
	if not file or not file.store_buffer(sha.to_ascii_buffer()):
		return false
	file.flush()
	var ok := file.get_error() == OK and file.get_position() == 64
	file.close()
	return ok and dir.rename(TEMP, marker) == OK


static func _continued(progress: Callable, done: int, total: int) -> bool:
	if progress.is_valid():
		var result: Variant = progress.call(done, total)
		return not (result is bool and not result)
	return true


static func _verify_entry(stage: String, row: Array, done: int, total: int, progress: Callable,
		retry := false) -> Error:
	if not _prepare_path(stage, row[0], false):
		return ERR_FILE_BAD_PATH
	var source := FileAccess.open(stage.path_join(row[0]), FileAccess.READ)
	var left := int(row[1])
	if not source or source.get_length() != left:
		return ERR_FILE_CORRUPT
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	while left > 0:
		var bytes := source.get_buffer(mini(BLOCK, left))
		if bytes.is_empty() or hash.update(bytes) != OK:
			return ERR_FILE_CORRUPT
		left -= bytes.size()
		# Allow cancellation during a retry, without advancing the WLD input counter.
		if not retry:
			done += bytes.size()
		if not _continued(progress, done, total):
			return ERR_SKIP
	return OK if hash.finish().hex_encode() == row[2] else ERR_FILE_CORRUPT


static func _verify_install(stage: String, plan: Dictionary, progress: Callable) -> Dictionary:
	# Volume markers are progress hints. Check every staged byte once before
	# publication, including old volumes that survived a restart or power loss.
	var count: int = plan.volumes.size()
	var total := 0
	for entries: Array in plan.volumes:
		for row: Array in entries:
			total += int(row[1])
	var done := 0
	if not _continued(progress, 0, total):
		return _result(count, count - 1, "已暂停校验。请重新选择最后一卷。")
	for index in count:
		for row: Array in plan.volumes[index]:
			var error := _verify_entry(stage, row, done, total, progress)
			if error == ERR_SKIP:
				return _result(count, count - 1, "已暂停校验。请重新选择最后一卷。")
			if error != OK:
				# Remove only our own progress markers, newest first. The
				# earlier verified prefix and all user files stay untouched.
				var dir := DirAccess.open(stage)
				for number in range(count - 1, index, -1):
					var marker := ".volume-%03d" % number
					if not dir or not _marked(stage, marker, plan.sha) or dir.remove(marker) != OK:
						return _result(count, number, "暂存进度异常，无法回退到受损分卷。")
				return _result(count, index, "暂存数据受损，请从 Wingless-%03d.wld 重新导入。" % (index + 1))
			done += int(row[1])
	return {}


static func _complete_tree(stage: String, plan: Dictionary) -> bool:
	# A previous interrupted attempt may have left extra files, links or truncated entries.
	var expected := {READY: 64}
	var folders := {"": true}
	for i in plan.volumes.size():
		expected[".volume-%03d" % i] = 64
		for row: Array in plan.volumes[i]:
			var relative: String = row[0]
			expected[relative] = int(row[1])
			var prefix := relative.get_base_dir()
			while not folders.has(prefix):
				folders[prefix] = true
				prefix = prefix.get_base_dir()
	var pending := [""]
	while not pending.is_empty():
		var prefix: String = pending.pop_back()
		var dir := DirAccess.open(stage.path_join(prefix))
		if not dir:
			return false
		dir.include_hidden = true
		for name: String in dir.get_directories():
			var sub := prefix.path_join(name)
			if dir.is_link(name) or not folders.has(sub):
				return false
			pending.append(sub)
		for name: String in dir.get_files():
			var file := prefix.path_join(name)
			if dir.is_link(name) or not expected.has(file) \
					or FileAccess.get_size(stage.path_join(file)) != expected[file]:
				return false
			expected.erase(file)
	return expected.is_empty()


static func _check_space(stage: String, entries: Array, total: int, space: int, progress: Callable,
		checked: Dictionary) -> String:
	# Usually the whole volume fits. Only hash staged files ahead of the
	# stream when necessary, keeping the results for the copy loop.
	var needed := total + entries.size() * 8192
	if space <= 0 or space >= needed + 16 * BLOCK:
		return ""
	for entry: Array in entries:
		var error := _verify_entry(stage, entry, 0, total, progress, true)
		if error == ERR_SKIP:
			return "已取消导入。"
		checked[entry[0]] = error == OK
		if error == OK:
			needed -= int(entry[1]) + 8192
			if needed == 0 or space >= needed + 16 * BLOCK:
				return ""
	return "可用空间不足，请腾出空间后重试当前分卷。"


static func _copy_volume(source: FileAccess, stage: String, entries: Array, progress: Callable) -> String:
	var total := 0
	for entry: Array in entries:
		total += int(entry[1])
	if source.get_length() > 0 and source.get_length() != source.get_position() + total:
		return "分卷长度不匹配，请重新复制文件。"
	var directory := DirAccess.open(stage)
	if not directory or not _discard_temp(stage):
		return "暂存路径不可用。"
	var done := 0
	if not _continued(progress, done, total):
		return "已取消导入。"
	var checked := {}
	var issue := _check_space(stage, entries, total, directory.get_space_left(), progress, checked)
	if not issue.is_empty():
		return issue
	for entry: Array in entries:
		var relative: String = entry[0]
		if not _prepare_path(stage, relative):
			return "暂存路径不可用。"
		var reuse: bool = checked.get(relative, false)
		if not checked.has(relative) and directory.file_exists(relative):
			var error := _verify_entry(stage, entry, done, total, progress, true)
			if error == ERR_SKIP:
				return "已取消导入。"
			reuse = error == OK
		var out: FileAccess
		if not reuse:
			if not _discard_temp(stage):
				return "暂存路径不可用。"
			out = FileAccess.open(stage.path_join(TEMP), FileAccess.WRITE)
			if not out:
				return "无法写入暂存文件。"
		# Even when reusing a file, consume and authenticate the entire input.
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		var left := int(entry[1])
		while left > 0:
			var amount := mini(BLOCK, left)
			var bytes := source.get_buffer(amount)
			if bytes.is_empty() or bytes.size() > amount:
				return "无法读取完整分卷。"
			if (out and not out.store_buffer(bytes)) or hash.update(bytes) != OK:
				return "写入失败，请检查剩余空间。"
			left -= bytes.size()
			done += bytes.size()
			if not _continued(progress, done, total):
				return "已取消导入。"
		if out:
			out.flush()
		if (out and (out.get_error() != OK or out.get_position() != int(entry[1]))) \
				or hash.finish().hex_encode() != entry[2]:
			return "数据校验失败，请检查分卷和可用空间。"
		if out:
			out.close()
			if directory.rename(TEMP, relative) != OK:
				return "无法保存已验证的数据。"
	if not source.get_buffer(1).is_empty():
		return "分卷包含额外数据。"
	return ""


func _install(path: String, content_root: String, progress: Callable, verify: Callable) -> Dictionary:
	var info := status(content_root)
	if not info.ok or info.ready:
		return info
	var plan := _plan()
	var number: int = info.completed + 1
	var header: PackedByteArray = (MAGIC + plan.sha + "\n%03d\n" % number).to_ascii_buffer()
	# The path may be a content URI or have no extension. Only the bytes select a volume.
	var source := FileAccess.open(path, FileAccess.READ)
	if not source:
		return _result(info.total, info.completed, "无法读取所选文件，请检查文件访问权限。")
	if _read_header(source, header.size()) != header:
		return _result(info.total, info.completed, "分卷或版本不匹配，请选择 " + info.next_file)
	var stage := _stage(content_root, plan)
	if not DirAccess.dir_exists_absolute(stage) and DirAccess.make_dir_absolute(stage) != OK:
		return _result(info.total, info.completed, "无法创建暂存目录。")
	if number == 1 and not _marked(stage, ".volume-000", plan.sha):
		if not _interrupted_start(stage, plan.sha) or not _mark(stage, ".volume-000", plan.sha):
			return _result(info.total, info.completed, "无法创建暂存目录。")
	var error := _copy_volume(source, stage, plan.volumes[info.completed], progress)
	source.close()
	if not error.is_empty():
		_discard_temp(stage)
		return _result(info.total, info.completed, error)
	if number < info.total:
		if not _mark(stage, ".volume-%03d" % number, plan.sha):
			return _result(info.total, info.completed, "无法保存分卷进度。")
	else:
		var failure := _verify_install(stage, plan, verify)
		if not failure.is_empty():
			return failure
		if not has_files(stage) or not _mark(stage, READY, plan.sha) or not _complete_tree(stage, plan):
			return _result(info.total, info.completed, "文件不完整或暂存区含未知项目，无法启用新数据。")
		var parent := DirAccess.open(content_root.get_base_dir())
		if not parent or parent.is_link("content") or parent.dir_exists("content") or parent.file_exists("content") \
				or DirAccess.rename_absolute(stage, content_root) != OK:
			return _result(info.total, info.completed, "无法启用新数据，原目录保持不变。")
	return _result(info.total, number)


func install(path: String, content_root: String, progress := Callable(), verify := Callable()) -> Dictionary:
	if not _writer.try_lock():
		return _result(0, 0, "正在进行其他导入。")
	var result := _install(path, content_root, progress, verify)
	_writer.unlock()
	return result
