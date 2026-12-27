extends SceneTree
## Run through test_portable_data.py. This script receives a fresh synthetic directory.
const Installer := preload("res://ports/data_install.gd")
var _ticks := 0


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var ok := _run(args[0], args[1])
	if ok:
		print("Verified WLD ", args[1])
	quit(0 if ok else 1)


func _cancel(done: int, total: int) -> bool:
	_ticks += 1
	return done <= 0 and total > 0


func _retry_space(root: String) -> bool:
	# Immediately after rollback, the first file is damaged and the second is intact.
	var plan := Installer._plan()
	var stage := Installer._stage(root, plan)
	var bad: Array = plan.volumes[0][0]
	var good: Array = plan.volumes[1][0]
	var total := int(bad[1]) + int(good[1])
	var need := int(bad[1]) + 8192 + 16 * Installer.BLOCK
	var checked := {}
	if Installer._check_space(stage, [bad, good], total, need - 1, Callable(), checked).is_empty():
		return false
	checked.clear()
	if not Installer._check_space(stage, [bad, good], total, need, Callable(), checked).is_empty() \
			or checked != {bad[0]: false, good[0]: true}:
		return false
	# No payload space is required if every entry is already verified.
	return Installer._check_space(stage, [good], int(good[1]), 1, Callable(), {}).is_empty()


func _run(base: String, phase: String) -> bool:
	var importer := Installer.new()
	var root := base.path_join("content")
	var volumes := base.path_join("volumes")
	if phase == "interrupted":
		for name: String in DirAccess.get_directories_at(base.path_join("interrupted")):
			var content := base.path_join("interrupted").path_join(name).path_join("content")
			var safe := name in ["empty", "zero", "partial", "written"]
			var before := Installer.status(content)
			var result := importer.install(volumes.path_join("picked"), content)
			if before.ok != (safe or name.begins_with("linked-")) \
					or result.ok != safe or result.completed != int(safe) \
					or Installer.status(content).completed != int(safe):
				printerr("Unexpected first marker recovery: ", name, " ", before, " ", result)
				return false
		return true
	if phase == "private":
		var user := OS.get_user_data_dir()
		if not user.begins_with(base + "/"):
			return false
		var managed := user.path_join("content")
		if not Installer._stage(managed, Installer._plan()).begins_with("user://"):
			return false
		for number in range(1, 4):
			var source := volumes.path_join("Wingless-%03d.wld" % number)
			var result := importer.install(source, managed)
			if not result.ok or result.ready != (number == 3):
				printerr(result)
				return false
		Installer.release_plan()
		# Tiny fixtures match their private plan but never the real beta1 sizes.
		return Installer.is_ready(managed) and not Installer.installed(managed) and not Installer.existing_beta(managed)
	var info := Installer.status(root)
	if not info.ok or info.ready or info.total != 3:
		printerr(info)
		return false
	if phase == "first":
		if info.completed != 0 or info.next_file != "Wingless-001.wld":
			return false
		var one := volumes.path_join("picked")
		var two := volumes.path_join("Wingless-002.wld")
		var three := volumes.path_join("Wingless-003.wld")
		if Installer.ordered(PackedStringArray([three, one, two]), root) != PackedStringArray([one, two, three]):
			return false
		for invalid in [[one, three], [one, one], [one, volumes.path_join("bad_header")]]:
			if not Installer.ordered(PackedStringArray(invalid), root).is_empty():
				return false
		for name: String in ["Wingless-002.wld", "short", "long", "bad"]:
			var bad := importer.install(volumes.path_join(name), root)
			if bad.ok or bad.error.is_empty() or bad.completed != 0 or DirAccess.dir_exists_absolute(root):
				printerr("Unexpected result for ", name, ": ", bad)
				return false
		info = importer.install(volumes.path_join("picked"), root, _cancel)
		if info.ok or info.completed != 0 or _ticks != 2:
			return false
		info = importer.install(volumes.path_join("picked"), root)
		if not info.ok or info.completed != 1 or info.ready or DirAccess.dir_exists_absolute(root):
			printerr(info)
			return false
		return not importer.install(volumes.path_join("picked"), root).ok
	if phase.begins_with("damage-"):
		if info.completed != 1:
			return false
		info = importer.install(volumes.path_join(info.next_file), root)
		if not info.ok or info.completed != 2:
			return false
		info = importer.install(volumes.path_join(info.next_file), root)
		if info.ok or info.ready or info.completed != 0 or info.next_file != "Wingless-001.wld" \
				or Installer.status(root).completed != 0 or DirAccess.dir_exists_absolute(root):
			printerr("Corruption did not rewind progress: ", info)
			return false
		if not _retry_space(root):
			printerr("Incorrect space requirement after rollback")
			return false
		return importer.install(volumes.path_join(info.next_file), root).ok
	if phase == "resume":
		if info.completed != 1 or info.next_file != "Wingless-002.wld":
			return false
		for name: String in ["retry-bad", "retry-short", "retry-long"]:
			var rejected := importer.install(volumes.path_join(name), root)
			if rejected.ok or Installer.status(root).completed != 1:
				printerr("Accepted invalid WLD with a valid staged copy: ", name)
				return false
		var blocked := base.path_join("blocked/content")
		DirAccess.make_dir_recursive_absolute(blocked)
		if importer.install(volumes.path_join("picked"), blocked).ok:
			return false
		# Stop while hashing the staged copy, before any WLD payload is consumed.
		var pause := func(done: int, _total: int) -> bool:
			_ticks += 1
			return done > 0 or _ticks < 2
		info = importer.install(volumes.path_join(info.next_file), root, pause)
		if info.ok or info.completed != 1 or _ticks != 2:
			return false
		info = importer.install(volumes.path_join(info.next_file), root, _cancel)
		if info.ok or info.completed != 1:
			return false
		info = importer.install(volumes.path_join(info.next_file), root)
		if not info.ok:
			printerr(info)
			return false
		_ticks = 0
		info = importer.install(volumes.path_join(info.next_file), root, Callable(), _cancel)
		if info.ok or info.completed != 2 or _ticks != 2 or Installer.is_ready(root):
			return false
		info = importer.install(volumes.path_join(info.next_file), root)
		return not info.ok and info.completed == 2 and not Installer.is_ready(root)
	if info.completed != 2:
		return false
	info = importer.install(volumes.path_join(info.next_file), root)
	if not info.ok:
		printerr(info)
		return false
	if not Installer.is_ready(root) or not Installer.has_files(root) or not Installer.has_files(base.path_join("runtime")):
		return false
	if not importer.install(volumes.path_join("bad"), root).ready:
		return false
	return Installer.status(root).completed == 3
