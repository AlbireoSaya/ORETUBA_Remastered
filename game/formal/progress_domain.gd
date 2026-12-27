extends RefCounted

const PERSONAL := "personal"
const CLEARED := "cleared"
const PERSONAL_ROOT := "user://formal-saves"
const CLEARED_ROOT := "user://formal-saves-cleared"
const SELECTOR_ROOT := "user://formal-save-mode"
const PERSONAL_SETTINGS := "user://settings.cfg"
const SELECTOR_SCHEMA := "formal-save-mode/1"
const MAX_SELECTOR_BYTES := 512
const MAX_SEQUENCE := 2147483647

static var _mutex := Mutex.new()
static var _active := ""
static var _tickets: Dictionary = {}
static var _writers := 0
# The iOS and Android templates run one application process per private
# container. Only the current process can continue a worker's pending save.
static var _mobile_session := Crypto.new().generate_random_bytes(16).hex_encode() if OS.has_feature("mobile") else ""


# One main-thread submission at a time. A worker is given only a detached
# value and the static storage methods. No scene, timer, audio or UI calls.
static var _pending_file:Thread
static var _report_file:Callable
static var saves:={"accepted":0,"reaped":0,"fenced":0,"wait_us":0,"failures":0,"partial":0,"peak_us":0}

static func launch_autosave(work:Callable,report:Callable)->bool:
	if not Thread.is_main_thread() or _pending_file!=null or not work.is_valid() or not report.is_valid():
		return false
	var writer:=Thread.new()
	if writer.start(work)!=OK:return false
	_pending_file=writer
	_report_file=report
	saves.accepted+=1
	return true


static func finish_autosave(block:=true,notify:=true)->void:
	# Main-thread fences precede all domain mutex acquisitions. A worker
	# must never try to join itself or signal anything on the scene tree.
	if not Thread.is_main_thread() or _pending_file==null:return
	if _pending_file.is_alive():
		if not block:return
		saves.fenced+=1
	var tick:=Time.get_ticks_usec()
	var receipt:Variant=_pending_file.wait_to_finish()
	var deliver:=_report_file
	_pending_file=null
	_report_file=Callable()
	saves.reaped+=1
	saves.wait_us+=Time.get_ticks_usec()-tick
	if not receipt is Dictionary or not receipt.has("slot") or not receipt.has("profile"):
		receipt={"slot":false,"profile":false}
	if not receipt.slot:saves.failures+=1
	elif not receipt.profile:saves.partial+=1
	saves.peak_us=maxi(saves.peak_us,receipt.get("us",0))
	if deliver.is_valid():deliver.call(receipt,notify)


static func active_mode() -> String:
	_mutex.lock()
	var mode := _active_locked()
	_mutex.unlock()
	return mode


static func _active_locked() -> String:
	if _active.is_empty():
		_active = _selector().get("mode", PERSONAL)
	return _active


static func save_root(mode := "") -> String:
	match active_mode() if mode.is_empty() else mode:
		PERSONAL:
			return PERSONAL_ROOT
		CLEARED:
			return CLEARED_ROOT
	return ""


static func settings_path(mode := "") -> String:
	match active_mode() if mode.is_empty() else mode:
		PERSONAL:
			return PERSONAL_SETTINGS
		CLEARED:
			if directory_status(CLEARED_ROOT) != "directory":
				return ""
			var directory := DirAccess.open(CLEARED_ROOT)
			if directory == null or directory.is_link("settings.cfg") or directory.dir_exists("settings.cfg"):
				return ""
			return CLEARED_ROOT.path_join("settings.cfg")
	return ""


# The initial selector is read once per process. A different process may make
# a new selection without redirecting any loaded Player or a running writer.
static func prepare_mode_switch(target: String, inspect: Callable) -> Dictionary:
	finish_autosave()
	var root := save_root(target) if not target.is_empty() else ""
	if root.is_empty() or directory_status(root) == "invalid":
		return {}
	_mutex.lock()
	var mode := _active_locked()
	var ticket := {}
	if _tickets.is_empty() and _writers == 0 and mode != target:
		var selector := _selector()
		var profile: Dictionary = inspect.call(root)
		var nonce := Crypto.new().generate_random_bytes(16)
		if not selector.is_empty() and profile.get("ok") == true and nonce.size() == 16:
			ticket = {"from": mode, "to": target, "selector": selector,
				"profile": profile.files, "nonce": nonce.hex_encode()}
			_tickets = ticket.duplicate(true)
	_mutex.unlock()
	return ticket


static func cancel_mode_switch(ticket: Dictionary) -> bool:
	_mutex.lock()
	var matches := not _tickets.is_empty() and ticket == _tickets
	if matches:
		_tickets = {}
	_mutex.unlock()
	return matches


static func commit_mode_switch(ticket: Dictionary, inspect: Callable) -> bool:
	finish_autosave()
	_mutex.lock()
	var accepted := not _tickets.is_empty() and ticket == _tickets
	var saved := false
	if accepted:
		_tickets = {}
		var target_root := save_root(ticket.to)
		var lease := acquire_write_lease(target_root)
		if not lease.is_empty():
			var profile: Dictionary = inspect.call(target_root)
			saved = profile.get("ok") == true and profile.files == ticket.profile and _commit_selector(ticket.to, ticket.selector)
			release_write_lease(lease)
		if saved:
			_active = ticket.to
	_mutex.unlock()
	return saved


# A default write captures a concrete domain at entry and a caller carrying an
# older payload can require its original domain. Commit waits for neither.
static func begin_write(expected_mode: String) -> String:
	finish_autosave()
	_mutex.lock()
	var mode := _active_locked()
	if not _tickets.is_empty() or (not expected_mode.is_empty() and mode != expected_mode):
		mode = ""
	else:
		_writers += 1
	_mutex.unlock()
	return mode


static func finish_write() -> void:
	_mutex.lock()
	_writers -= 1
	_mutex.unlock()


# Save and selector roots are direct children of user://. A linked root is
# invalid even when it currently resolves to a directory.
static func directory_status(path: String) -> String:
	var user := DirAccess.open("user://")
	if user == null or path.is_empty() or path != "user://".path_join(path.get_file()):
		return "invalid"
	var name := path.get_file()
	if user.is_link(name):
		return "invalid"
	if user.dir_exists(name):
		return "directory" if DirAccess.open(path) != null else "invalid"
	if user.file_exists(name) or name in user.get_files() or name in user.get_directories():
		return "invalid"
	var file := FileAccess.open(path, FileAccess.READ)
	return "absent" if file == null and FileAccess.get_open_error() == ERR_FILE_NOT_FOUND else "invalid"


static func _selector() -> Dictionary:
	var status := directory_status(SELECTOR_ROOT)
	if status == "invalid":
		return {}
	var current := {"mode": PERSONAL, "sequence": 0, "suffix": ""}
	if status == "absent":
		return current
	var directory := DirAccess.open(SELECTOR_ROOT)
	if directory == null:
		return {}
	for suffix: String in ["a", "b"]:
		var name := _selector_name(suffix)
		if directory.is_link(name) or not directory.file_exists(name):
			continue
		var record := _read_record(SELECTOR_ROOT.path_join(name))
		if not record.is_empty() and record.sequence > current.sequence:
			current = {"mode": record.mode, "sequence": record.sequence, "suffix": suffix}
	return current


static func _selector_name(suffix: String) -> String:
	return "active.%s.dat" % suffix


static func _read_record(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > MAX_SELECTOR_BYTES:
		return {}
	var data := file.get_buffer(file.get_length()).get_string_from_utf8().split("\n", false)
	if (data.size() != 4 or data[0] != SELECTOR_SCHEMA or data[1] not in [PERSONAL, CLEARED]
			or not data[2].is_valid_int() or data[2] != str(data[2].to_int())):
		return {}
	var sequence := data[2].to_int()
	if sequence < 1 or sequence > MAX_SEQUENCE:
		return {}
	var identity := "\n".join([data[0], data[1], data[2]])
	if identity.sha256_text() != data[3]:
		return {}
	return {"mode": data[1], "sequence": sequence}


static func _commit_selector(target: String, expected: Dictionary) -> bool:
	var lease := acquire_write_lease(SELECTOR_ROOT)
	if lease.is_empty():
		return false
	var result := _publish_selector(target, expected)
	release_write_lease(lease)
	return result


static func _publish_selector(target: String, expected: Dictionary) -> bool:
	var current := _selector()
	if current.is_empty() or current != expected or current.sequence >= MAX_SEQUENCE:
		return false
	if current.mode == target and current.sequence > 0:
		return true
	var suffix := "b" if current.suffix == "a" else "a"
	var directory := DirAccess.open(SELECTOR_ROOT)
	if directory == null:
		return false
	var name := _selector_name(suffix)
	if directory.is_link(name) or directory.dir_exists(name):
		return false
	var destination := SELECTOR_ROOT.path_join(name)
	var nonce := Crypto.new().generate_random_bytes(16)
	if nonce.size() != 16:
		return false
	var temporary := "%s.%d.%s.tmp" % [destination, OS.get_process_id(), nonce.hex_encode()]
	var sequence: int = current.sequence + 1
	var identity := "\n".join([SELECTOR_SCHEMA, target, str(sequence)])
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	var written := file.store_string(identity + "\n" + identity.sha256_text() + "\n")
	file.flush()
	written = written and file.get_error() == OK
	file.close()
	# The selected revision is always the other file. A platform that cannot
	# overwrite the inactive revision in one rename still preserves the prior.
	var saved := written and _read_record(temporary) == {"mode": target, "sequence": sequence}
	if saved and FileAccess.file_exists(destination):
		saved = DirAccess.remove_absolute(destination) == OK
	if saved:
		saved = DirAccess.rename_absolute(temporary, destination) == OK
	if FileAccess.file_exists(temporary):
		DirAccess.remove_absolute(temporary)
	return saved


# Every cooperative writer publishes a nonempty lease directory before it
# inspects either A/B revision. Removing a dead owner's uniquely named
# marker cannot remove a different owner's marker or its nonempty directory.
static func acquire_write_lease(root: String) -> Dictionary:
	finish_autosave()
	var status := directory_status(root)
	if status == "invalid" or (status == "absent" and DirAccess.make_dir_absolute(root) not in [OK, ERR_ALREADY_EXISTS]):
		return {}
	if directory_status(root) != "directory":
		return {}
	var directory := DirAccess.open(root)
	if directory == null or directory.is_link(".write-lock"):
		return {}
	var token := Crypto.new().generate_random_bytes(16)
	if token.size() != 16:
		return {}
	var marker := "owner-%d-%s" % [OS.get_process_id(), token.hex_encode()]
	var path := root.path_join(".write-lock")
	var temporary := root.path_join("." + marker + ".tmp")
	if DirAccess.make_dir_absolute(temporary) != OK:
		return {}
	var file := FileAccess.open(temporary.path_join(marker), FileAccess.WRITE)
	if file != null:
		var recorded := file.store_var(_process_scope())
		file.flush()
		recorded = recorded and file.get_error() == OK
		file.close()
		_reap_dead_lease(path)
		if (recorded and not directory.is_link(".write-lock") and not directory.file_exists(".write-lock")
				and DirAccess.rename_absolute(temporary, path) == OK):
			return {"path": path, "marker": marker}
		DirAccess.remove_absolute(temporary.path_join(marker))
	DirAccess.remove_absolute(temporary)
	return {}


static func release_write_lease(lease: Dictionary) -> void:
	var path: String = lease.path
	if DirAccess.remove_absolute(path.path_join(lease.marker)) == OK:
		DirAccess.remove_absolute(path)


static func _reap_dead_lease(path: String) -> void:
	var lock := DirAccess.open(path)
	if lock == null:
		return
	var files := lock.get_files()
	if files.is_empty() and lock.get_directories().is_empty():
		DirAccess.remove_absolute(path)
		return
	if files.size() != 1 or not lock.get_directories().is_empty() or lock.is_link(files[0]):
		return
	var marker := files[0].split("-")
	if marker.size() != 3 or marker[0] != "owner" or not marker[1].is_valid_int() or marker[2].length() != 32:
		return
	var owner_path := path.path_join(files[0])
	var file := FileAccess.open(owner_path, FileAccess.READ)
	if file == null or file.get_length() > MAX_SELECTOR_BYTES or file.get_length() == 0:
		return
	var owner: Variant = file.get_var()
	file.close()
	var pid := marker[1].to_int()
	if pid > 0 and owner is Dictionary and _confirmed_dead(pid, owner) and DirAccess.remove_absolute(owner_path) == OK:
		DirAccess.remove_absolute(path)


static func _process_scope() -> Dictionary:
	var machine := OS.get_unique_id()
	if machine.is_empty():
		return {}
	if OS.has_feature("mobile") and OS.get_name() in ["Android", "iOS"]:
		if _mobile_session.length() != 32:
			return {}
		return {"os": OS.get_name(), "machine": machine, "session": _mobile_session}
	if OS.has_feature("macos"):
		return {"os": "macos", "machine": machine}
	if OS.has_feature("linux"):
		var proc := DirAccess.open("/proc/self/ns")
		var pid_namespace := proc.read_link("pid") if proc != null else ""
		var boot_file := FileAccess.open("/proc/sys/kernel/random/boot_id", FileAccess.READ)
		var boot := boot_file.get_line().strip_edges() if boot_file != null else ""
		if pid_namespace.is_empty() or boot.is_empty():
			return {}
		return {"os": "linux", "machine": machine, "boot": boot, "namespace": pid_namespace}
	if OS.has_feature("windows"):
		return {"os": "windows", "machine": machine}
	return {}


static func _confirmed_dead(pid: int, owner: Dictionary) -> bool:
	var local := _process_scope()
	if local.is_empty() or owner.get("os") != local.os or owner.get("machine") != local.machine:
		return false
	if local.os in ["Android", "iOS"]:
		return _previous_mobile_session(local, owner)
	if local.os == "macos":
		# Query just these two PIDs. waitpid() cannot establish the liveness
		# of another copy of the game. A denied or ambiguous query keeps the lease.
		var current := OS.get_process_id()
		if pid == current or current <= 0 or not FileAccess.file_exists("/bin/ps"):
			return false
		var output: Array = []
		if OS.execute("/bin/ps", ["-p", "%d,%d" % [current, pid], "-o", "pid="], output) != 0:
			return false
		return output.size() == 1 and str(output[0]).strip_edges() == str(current)
	if local.os == "linux":
		if not owner.get("boot") is String or owner.boot.is_empty():
			return false
		if owner.boot != local.boot:
			return true
		if owner.get("namespace") != local.namespace:
			return false
		# Godot's Unix is_process_running uses waitpid and does not
		# establish the liveness of a sibling process.
		var process := FileAccess.open("/proc/%d/stat" % pid, FileAccess.READ)
		return process == null and FileAccess.get_open_error() == ERR_FILE_NOT_FOUND
	return local.os == "windows" and _absent_from_windows_processes(pid)


static func _previous_mobile_session(local: Dictionary, owner: Dictionary) -> bool:
	var session: Variant = owner.get("session")
	return session is String and session.length() == 32 and session.is_valid_hex_number() \
		and session != local.session


static func _absent_from_windows_processes(pid: int) -> bool:
	var executable := OS.get_environment("SystemRoot").path_join("System32/tasklist.exe")
	if not executable.is_absolute_path() or not FileAccess.file_exists(executable):
		return false
	var output: Array = []
	if OS.execute(executable, ["/FO", "CSV", "/NH"], output) != 0 or output.size() != 1:
		return false
	var listing := RegEx.new()
	if listing.compile('^"(?:[^"]|"")*","([0-9]+)",') != OK:
		return false
	var saw_self := false
	for line: String in str(output[0]).split("\n", false):
		var entry := listing.search(line.strip_edges())
		if entry == null:
			return false
		var listed := entry.get_string(1).to_int()
		if listed == pid:
			return false
		if listed == OS.get_process_id():
			saw_self = true
	return saw_self
