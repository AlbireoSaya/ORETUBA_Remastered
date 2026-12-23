extends RefCounted

# One scene intent owns one instance. The receipt can only accelerate delivery
# of global progress. Slot restore and writable navigation still own their history.
const Domain := preload("res://formal/progress_domain.gd")
const Receipt := preload("res://formal/profile_progress_receipt.gd")
# Bump when admission, selected-generation ordering, or progress migration changes.
const ADMISSION_VERSION := "profile-progress-admission/1"
const CATALOG_FILES := ["视图.json", "节点.jsonl", "连接证据.jsonl", "OT原收口控制.jsonl", "亚衣流程补充.jsonl"]
const KEY := "profile"
static var _writers_mutex := Mutex.new()
static var _writer_domains := {}

var _mutex := Mutex.new()
var _state := "pending"
var _context: int
var _serial: int
var _files: Dictionary
var _progress: Dictionary
var _migrated := false
var _generation: Dictionary
var _flow_root: String
var _flow_path: String
var _schema: String
var _validated_rules: String
var _migration_digest: String
var _tried_receipt := false
var _root: String
var _intent := 0


# Call only while holding _writers_mutex.
static func _writer_state(root: String) -> Dictionary:
	if not _writer_domains.has(root):
		_writer_domains[root] = {"serial": 0, "writers": 0, "intent": 0}
	return _writer_domains[root]


static func note_write(key: String, starting: bool, root := "") -> int:
	if key != KEY:
		return -1
	if root.is_empty():
		root = Domain.save_root()
	_writers_mutex.lock()
	var state := _writer_state(root)
	state.serial += 1
	state.writers += 1 if starting else -1
	var value: int = state.serial
	_writers_mutex.unlock()
	return value


static func publish_migration_receipt(intent: int, serial: int, publish: Callable, root := "") -> bool:
	if root.is_empty():
		root = Domain.save_root()
	_writers_mutex.lock()
	var state := _writer_state(root)
	var valid: bool = state.intent == intent and state.writers == 1 and state.serial == serial
	var published: bool = valid and publish.call()
	_writers_mutex.unlock()
	return published


static func _idle_serial(root: String) -> int:
	_writers_mutex.lock()
	var state := _writer_state(root)
	var serial: int = state.serial if state.writers == 0 else -1
	_writers_mutex.unlock()
	return serial


# Enumerate parents to distinguish an absent slot from an inaccessible directory.
# Never treat a failed file open, a damaged header or an archived slot as empty.
static func _entries(path: String) -> Dictionary:
	var dir := DirAccess.open(path)
	if dir == null:
		return {"ok": false}
	dir.include_hidden = true
	if dir.list_dir_begin() != OK:
		return {"ok": false}
	var entries := {}
	var name := dir.get_next()
	while not name.is_empty():
		entries[name] = true
		name = dir.get_next()
	dir.list_dir_end()
	return {"ok": true, "entries": entries, "dir": dir}


# Ask the host to resolve Storage's canonical spelling in this particular
# parent. Enumeration can disprove absence even when attributes are denied.
static func _entry_kind(listing: Dictionary, name: String) -> String:
	var dir: DirAccess = listing.get("dir")
	if dir == null:
		return "" # An ancestor was proved absent.
	if dir.is_link(name):
		return "invalid"
	if dir.dir_exists(name):
		return "directory"
	var path := dir.get_current_dir().path_join(name)
	if FileAccess.file_exists(path):
		return "file"
	if listing.entries.has(name):
		return "invalid"
	for actual: String in listing.entries:
		if actual.nocasecmp_to(name) == 0 and not dir.is_case_sensitive(dir.get_current_dir()):
			return "invalid"
	# Existence predicates also return false on access errors. Only a missing
	# path in a successfully enumerated directory can contribute to empty.
	var file := FileAccess.open(path, FileAccess.READ)
	return "" if file == null and FileAccess.get_open_error() == ERR_FILE_NOT_FOUND else "invalid"


static func _child_entries(parent: Dictionary, name: String, path: String) -> Dictionary:
	if not parent.ok:
		return parent
	var kind := _entry_kind(parent, name)
	if kind.is_empty():
		return {"ok": true}
	if kind != "directory":
		return {"ok": false}
	return _entries(path)


static func _files_on_disk(digest: bool, save_root := "", key := KEY) -> Dictionary:
	if save_root.is_empty():
		save_root = Domain.save_root()
	var originals_path := save_root.path_join("before-row-history-v4")
	var archive_path := originals_path.path_join(key)
	var root := _child_entries(_entries("user://"), save_root.get_file(), save_root)
	var originals := _child_entries(root, "before-row-history-v4", originals_path)
	var archived := _child_entries(originals, key, archive_path)
	if not root.ok or not archived.ok:
		return {"ok": false}
	var files := {}
	for folder: String in [save_root, archive_path]:
		var listing := root if folder == save_root else archived
		var names := [key + ".a.save", key + ".b.save"]
		if folder == archive_path:
			names.append("complete")
		for name: String in names:
			var kind := _entry_kind(listing, name)
			if kind.is_empty():
				continue
			if kind != "file":
				return {"ok": false}
			var path := folder.path_join(name)
			files[path] = "present"
	if digest and not files.is_empty():
		var paths := files.keys()
		var hashes: Dictionary
		# A and B are independent. Each sweep still finishes before the next
		# one starts, including on machines that cannot start another thread.
		var worker := Thread.new()
		if paths.size() >= 2 and worker.start(_hash_paths.bind(paths, 1, 2)) == OK:
			hashes = _hash_paths(paths, 0, 2)
			hashes.merge(worker.wait_to_finish())
		else:
			hashes = _hash_paths(paths, 0, 1)
		if hashes.size() != paths.size():
			return {"ok": false}
		files = hashes
	return {"ok": true, "files": files}


static func _hash_paths(paths: Array, first: int, stride: int) -> Dictionary:
	var hashes := {}
	for index in range(first, paths.size(), stride):
		var path: String = paths[index]
		var digest := FileAccess.get_sha256(path)
		if not digest.is_empty():
			hashes[path] = digest
	return hashes


static func rules_digest(flow_root: String, flow_path: String, schema: String,
		image_root := "", image_path := "") -> String:
	if flow_root.is_empty() or schema.is_empty():
		return ""
	var files: Array[String] = []
	for name: String in CATALOG_FILES:
		files.append((flow_root if image_root.is_empty() else image_root).path_join(name))
	if not flow_path.is_empty():
		files.append(flow_path if image_path.is_empty() else image_path)
	var identity := [ADMISSION_VERSION, schema, flow_root, flow_path]
	for path in files:
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty():
			return ""
		identity.append(digest)
	return JSON.stringify(identity).sha256_text()


# History reads some catalog files more than once. Give the first admission a
# private, immutable copy of precisely the rules whose digest will be recorded.
static func _capture_rules(root: String, path: String, schema: String) -> Dictionary:
	var image := DirAccess.create_temp("wingless-profile-rules")
	if image == null:
		return {}
	var sources := {}
	for name: String in CATALOG_FILES:
		sources[name] = root.path_join(name)
	var chapter := ""
	if not path.is_empty():
		chapter = image.get_current_dir().path_join("chapter.json")
		sources["chapter.json"] = path
	for name: String in sources:
		var data := FileAccess.get_file_as_bytes(sources[name])
		if data.is_empty():
			return {}
		var file := FileAccess.open(image.get_current_dir().path_join(name), FileAccess.WRITE)
		if file == null or not file.store_buffer(data):
			return {}
		file.close()
	var digest := rules_digest(root, path, schema, image.get_current_dir(), chapter)
	if digest.is_empty():
		return {}
	return {"directory": image, "root": image.get_current_dir(), "chapter": chapter, "rules": digest}


func _owns_intent() -> bool:
	if _root != Domain.save_root():
		return false
	_writers_mutex.lock()
	var domain := _writer_state(_root)
	var current: bool = _serial >= 0 and _serial == domain.serial and domain.writers == 0 and (_intent == 0 or _intent == domain.intent)
	_writers_mutex.unlock()
	return current


static func begin(key: String, context_id: int, flow_root: String, flow_path: String, schema: String, root := "") -> RefCounted:
	var request := new()
	request._root = Domain.save_root() if root.is_empty() else root
	request._context = context_id
	request._flow_root = flow_root
	request._flow_path = flow_path
	request._schema = schema
	if key == KEY and not flow_root.is_empty() and not schema.is_empty():
		_writers_mutex.lock()
		var domain := _writer_state(request._root)
		domain.intent += 1
		request._intent = domain.intent
		_writers_mutex.unlock()
	request._serial = _idle_serial(request._root)
	if key != KEY or request._serial < 0:
		request._state = "stale"
		return request
	var disk := _files_on_disk(false, request._root)
	if not disk.ok:
		request._state = "invalid"
	elif disk.files.is_empty():
		request._state = "empty"
	return request


func start_validation(key: String, flow_root: String, flow_path: String, schema: String) -> Dictionary:
	if key != KEY or not _owns_intent():
		return {"ok": false}
	_mutex.lock()
	var pending := _state == "pending"
	_mutex.unlock()
	if not pending:
		return {"ok": false}
	var view := _files_on_disk(true, _root)
	if _intent != 0:
		if [flow_root, flow_path, schema] != [_flow_root, _flow_path, _schema]:
			return {"ok": false}
		if view.ok:
			view.merge(_capture_rules(flow_root, flow_path, schema))
	return view


func finish_validation(view: Dictionary, generation: Dictionary, progress: Dictionary, valid: bool, migrated: bool, migration_digest := "") -> void:
	_mutex.lock()
	if _state == "pending":
		if not _owns_intent():
			_state = "stale"
		elif not view.ok or not valid or generation.get("key") != KEY or not view.files.has(generation.get("path")):
			_state = "invalid"
		else:
			_validated_rules = view.get("rules", "")
			_migration_digest = migration_digest
			_migrated = migrated
			_files = view.files
			_generation = generation.duplicate(true)
			_progress = progress.duplicate(true)
			_state = "ready"
	_mutex.unlock()


func cancel() -> void:
	_mutex.lock()
	_state = "stale"
	_progress = {}
	_generation = {}
	_mutex.unlock()


func take(key: String, context_id: int, matches_generation: Callable, remember_source: Callable, remember_migration: Callable) -> Dictionary:
	_mutex.lock()
	var state := _state
	if key != KEY or context_id != _context or not _owns_intent():
		state = "stale"
	if state == "pending" and _intent != 0 and not _tried_receipt:
		_tried_receipt = true
		_mutex.unlock()
		var candidate := _cold_candidate(matches_generation)
		_mutex.lock()
		state = _state if _owns_intent() else "stale"
		if state == "pending" and not candidate.is_empty():
			_writers_mutex.lock()
			var domain := _writer_state(_root)
			if domain.intent != _intent or _serial != domain.serial or domain.writers > 0:
				_writers_mutex.unlock()
				_state = "stale"
				_mutex.unlock()
				return {"status": "stale"}
			remember_source.call(candidate.generation, candidate.family, _intent)
			if candidate.has("migration_digest"):
				remember_migration.call(_intent, candidate.rules, candidate.family, candidate.generation,
					candidate.migration_digest, _flow_root, _flow_path, _schema)
			_writers_mutex.unlock()
			candidate.erase("migration_digest")
			candidate.erase("rules")
			candidate.erase("family")
			candidate.status = "ready"
			candidate.source = "receipt"
			_state = "stale"
			_mutex.unlock()
			return candidate
	if state in ["ready", "empty"]:
		var expected_files := _files
		var generation := _generation
		var rules := _validated_rules
		_mutex.unlock()
		var disk := _files_on_disk(state == "ready", _root)
		var current: bool = state == "empty" or matches_generation.call(generation)
		if current and not rules.is_empty():
			var confirmed := _files_on_disk(true, _root)
			current = confirmed.ok and confirmed.files == expected_files and rules_digest(_flow_root, _flow_path, _schema) == rules
		_mutex.lock()
		if _state != state or not current or not disk.ok or disk.files != expected_files or not _owns_intent():
			state = "stale"
	var result := {"status": state}
	if state == "ready":
		result["generation"] = _generation
		result["progress"] = _progress
		result["needs_persist"] = _migrated
		if _intent != 0:
			result["source"] = "validation"
		if not _validated_rules.is_empty():
			Receipt.write_receipt(_validated_rules, _files, _generation, _progress, _migrated, _migration_digest, Callable(), _root)
			if not _migration_digest.is_empty():
				remember_migration.call(_intent, _validated_rules, _files, _generation, _migration_digest,
					_flow_root, _flow_path, _schema)
	if state != "pending":
		_state = "stale"
		_generation = {}
		_progress = {}
	_mutex.unlock()
	return result


func _cold_candidate(matches_generation: Callable) -> Dictionary:
	if not FileAccess.file_exists(_root.path_join(Receipt.FILE_NAME)):
		return {}
	var rules := rules_digest(_flow_root, _flow_path, _schema)
	var view := _files_on_disk(true, _root)
	if rules.is_empty() or not view.ok:
		return {}
	var record := Receipt.read_receipt(rules, view.files, _root)
	if record.is_empty() or not matches_generation.call(record.generation):
		return {}
	# A digest may finish on an inode that has already been unlinked. Reopen
	# the whole family, including unselected siblings, before handing it out.
	var confirmed := _files_on_disk(true, _root)
	if not confirmed.ok or confirmed.files != view.files or rules_digest(_flow_root, _flow_path, _schema) != rules:
		return {}
	record.rules = rules
	record.family = view.files
	return record
