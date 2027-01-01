extends RefCounted

const Domain := preload("res://formal/progress_domain.gd")
const ProgressRequest := preload("res://formal/profile_progress_snapshot.gd")
const SlotLayout := preload("res://formal/legacy_slot_layout.gd")
const LegacyNavigation := preload("res://formal/navigation_legacy_payload.gd")
const Custody := preload("res://formal/save_history_custody.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")
const Parts := preload("res://formal/navigation_parts.gd")

# Alternate revisions so an interrupted write always leaves the previous readable save.
const QUICK_KEY := "quick"
const PROFILE_KEY := "profile"
const ROOT := Domain.PERSONAL_ROOT
const ORIGINALS := ROOT + "/before-row-history-v4"
const ROW_HISTORY_REVISION := 4
const CORRUPT_HISTORY := "corrupt_packed_history"
const FORMAT_V1 := 0x57534601
const FORMAT := 0x57534602
const MANIFEST := "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
const HEADER_BYTES := 12
const MAX_METADATA_BYTES := 128 * 1024 # bounded JPEG thumbnail + original header
const MAX_PAYLOAD_BYTES := 384 * 1024 * 1024
const MAX_DECODED_BYTES := 768 * 1024 * 1024

# A single previously converted legacy slot. Bound the retained wire and
# normalized data together, and avoid serializing very large inputs for it.
const SLOT_CACHE_BYTES := 48 * 1024 * 1024
const SLOT_CACHE_MAX_SOURCE := 192 * 1024 * 1024
static var _legacy_slot_cache: Dictionary = {}
static var _legacy_profile_cache: Dictionary = {}

# A scan can visit all 12 quick slots, 6 auto slots and a page of
# manual slots in succession. Keep their validation results together.
const VERIFIED_REVISION_LIMIT := 32
const VERIFIED_WIRE_LIMIT := 2 * 1024 * 1024
const VERIFIED_WIRE_BUDGET := 16 * 1024 * 1024
# A staged write proves the exact bytes, not that the serialized payload
# will be admitted by the reader (notably during legacy conversion).
class Revision:
	var wire := PackedByteArray()
	var parsed := false
	var preview_position := PackedStringArray()


static var _verified_revisions: Dictionary = {}
static var _verified_wire_bytes := 0
# Keep the last rejected payload per path until the path has a different
# rejection. Unrelated readable slots cannot evict this write protection.
static var _rejected_revisions: Dictionary = {}
static var _verified_revisions_mutex := Mutex.new()
static var _progress_states: Dictionary = {}




# No current_slot, FileAccess handle, marks, stat result or payload survives
# between rows. Only the directory objects are shared for this synchronous
# call. Check the domain and its link status again before using a directory.
class DirectoryView:
	var _user:DirAccess
	var _folder:DirAccess
	var _root:=""
	func find(root:String)->DirAccess:
		if root!=Domain.PERSONAL_ROOT and root!=Domain.CLEARED_ROOT:return null
		if _user==null:_user=DirAccess.open("user://")
		var leaf:=root.get_file()
		if _user==null or _user.is_link(leaf) or not _user.dir_exists(leaf):
			_folder=null
			return null
		if _folder==null or root!=_root:
			_root=root
			_folder=DirAccess.open(root)
		return _folder


static func active_mode() -> String:
	return Domain.active_mode()


static func save_root(mode := "") -> String:
	Domain.finish_autosave()
	return Domain.save_root(mode)


static func prepare_mode_switch(target: String) -> Dictionary:
	return Domain.prepare_mode_switch(target, _mode_frontier)


static func cancel_mode_switch(ticket: Dictionary) -> bool:
	return Domain.cancel_mode_switch(ticket)


static func commit_mode_switch(ticket: Dictionary) -> bool:
	return Domain.commit_mode_switch(ticket, _mode_frontier)


static func _profile_frontier(root: String) -> Dictionary:
	return ProgressRequest._files_on_disk(true, root)


# The profile and these archives are preloaded together. A different process
# changing any of them invalidates the switch, even when the profile agrees.
static func _mode_frontier(root: String) -> Dictionary:
	var keys: Array[String] = [PROFILE_KEY, "prelude-flow-read", "prelude-flow-picture",
		"prelude-flow-traversed", "prelude-read-log", "prelude-chapter-reads"]
	for row in range(6):
		keys.append("prelude-chapter-%d" % row)
	var paths := {}
	for key: String in keys:
		var family := ProgressRequest._files_on_disk(true, root, key)
		if not family.ok:
			return {"ok": false}
		paths.merge(family.files)
	return {"ok": true, "files": paths}


static func slot_key(index: int) -> String:
	return "slot-%02d" % index


static func has_revision(key: String, mode := "") -> bool:
	return view_exists(DirectoryView.new(),key,mode)


static func view_exists(view:DirectoryView,key:String,mode:="")->bool:
	var root := save_root(mode)
	if root.is_empty() or not _valid_key(key):
		return false
	var active:=view.find(root)
	if active==null:
		var status:=Domain.directory_status(root)
		if status!="directory":
			return status=="invalid"
		active=DirAccess.open(root)
	if active == null or active.is_link("before-row-history-v4"):
		return true
	var marks := _view_marks(key,root,active)
	if marks.has("invalid"):
		return true
	if marks.has("removed"):
		# A fresh malformed revision after a clear must not look like a free slot.
		for suffix: String in ["a","b"]:
			var path := _path(key,suffix,root)
			var leaf := path.get_file()
			if active.is_link(leaf) or active.dir_exists(leaf):
				return true
			if active.file_exists(leaf):
				var info := _read_metadata(path)
				if info.is_empty() or info.sequence > marks.removed:
					return true
		return false
	var originals := root.path_join("before-row-history-v4")
	var archives := DirAccess.open(originals) if _entry_exists(active,"before-row-history-v4") else null
	if archives == null and _entry_exists(active, "before-row-history-v4"):
		return true
	var archive: DirAccess
	if archives != null:
		if archives.is_link(key):
			return true
		archive = DirAccess.open(originals.path_join(key)) if _entry_exists(archives,key) else null
		if archive == null and _entry_exists(archives, key):
			return true
	for suffix: String in ["a", "b"]:
		var leaf := _path(key, suffix, root).get_file()
		if _entry_exists(active, leaf) or (archive != null and _entry_exists(archive, leaf)):
			return true
	return archive != null and _entry_exists(archive, "complete")


# Used solely for sorting. Do not display or authorize a load from a header.
# A slot with multiple revisions can rank at most as high as its newest timestamp.
static func ranking_headers(key: String) -> Array[Dictionary]:
	return view_headers(DirectoryView.new(),key)


static func view_headers(view:DirectoryView,key:String)->Array[Dictionary]:
	var headers: Array[Dictionary] = []
	if is_player_slot(key):
		var root := save_root()
		if not root.is_empty():
			var family := _slot_family(key,root,view)
			headers.append_array(family[false])
			headers.append_array(family[true])
	return headers


# Inspect both sides before exposing a player save. A broken header has
# no trustworthy sequence. Keep readable data available without letting
# automatic rotation, annotations or deletion destroy either file.
static func _slot_family(key:String,root:String,view:DirectoryView=null)->Dictionary:
	if view==null:view=DirectoryView.new()
	var health := {}
	var active := _candidates(key,false,null,root,health,view)
	var archive := _candidates(key,true,null,root,health,view)
	if is_player_slot(key):
		for pair: Array in [active,archive]:
			if pair.size()==2 and pair[0].sequence==pair[1].sequence and pair[0].hash!=pair[1].hash:
				# Distinct payloads claiming one generation cannot be ordered.
				active.clear()
				archive.clear()
				health["unknown"] = true
				break
	return {false:active,true:archive,"damaged_peer":health.has("unknown")}


static func metadata(key: String, mode := "", with_texture := true) -> Dictionary:
	return view_record(DirectoryView.new(),key,mode,with_texture)


static func view_record(view:DirectoryView,key:String,mode:="",with_texture:=true)->Dictionary:
	var root := save_root(mode)
	if root.is_empty() or not _valid_key(key):
		return {}
	var result := {}
	var rejected := false
	var family := _slot_family(key,root,view)
	for archived: bool in [false,true]:
		for candidate: Dictionary in family[archived]:
			if is_player_slot(key) and not _can_read_revision(candidate, true):
				rejected = true
				continue
			result = candidate
			if is_player_slot(key):
				result["damaged_peer"] = family.damaged_peer
				result["backup_recovered"] = (archived or rejected) and not family.damaged_peer
			break
		if not result.is_empty():
			break
	if result.is_empty():
		return {}
	if is_player_slot(key):
		for key_name: String in ["time","speaker","product","line","chapter_title"]:
			if result.has(key_name) and not result[key_name] is String:
				result.erase(key_name)
		# Derived UI state never comes from a serialized object.
		result.erase("texture")
		result.erase("preview_hidden")
		var marks := _view_marks(key, root,view.find(root))
		result["starred"] = result.get("starred") == true
		result["memo"] = str(result.get("memo","")).left(48)
		if marks.get("revision") == result.sequence:
			result["starred"] = marks.get("starred") == true
			result["memo"] = str(marks.get("memo", "")).left(48)
		result["protected"] = marks.get("protected") == true
		if with_texture:
			attach_thumbnail(result)
	return result


static func attach_thumbnail(record: Dictionary) -> void:
	var jpeg: Variant = record.get("thumbnail")
	if record.get("preview_hidden") != true and jpeg is PackedByteArray and not jpeg.is_empty():
		var image := Image.new()
		if image.load_jpg_from_buffer(jpeg) == OK:
			record["texture"] = ImageTexture.create_from_image(image)


static func read(key: String, mode := "") -> Dictionary:
	return _read(key, save_root(mode), {}, false).get("payload", {})


# Startup may supply the History.prepare_history call so both checks can share
# the verification cache for decoded packed row blocks.
static func read_profile(key: String, prepare_packed_profile: Callable = Callable(),
		expected_family := {}, mode := "") -> Dictionary:
	return _read(key, save_root(mode), {}, true, prepare_packed_profile, expected_family)


static func read_slot(key: String, custody: Dictionary, mode := "") -> Dictionary:
	var root := save_root(mode)
	var local_custody := {}
	if not custody.is_empty() and custody.get("storage_root", ROOT) == root:
		local_custody = custody.duplicate()
		local_custody.erase("storage_root")
	return _read(key, root, local_custody, false, Callable(), {}, true)


static func _read(key: String, root: String, custody: Dictionary, identify_profile: bool,
		prepare_packed_profile: Callable = Callable(), expected_family := {}, slot_read := false) -> Dictionary:
	if root.is_empty() or not _valid_key(key):
		return {}
	var capture := identify_profile and key == PROFILE_KEY and not expected_family.is_empty()
	var opened := {}
	var rejected := false
	var family := _slot_family(key,root) if is_player_slot(key) else {}
	for archived: bool in [false, true]:
		var branch: Array = family[archived] if not family.is_empty() else _candidates(key, archived, opened if capture else null, root)
		for candidate: Dictionary in branch:
			var read := _read_candidate(candidate, root, custody, identify_profile, prepare_packed_profile,
				opened.get(candidate.path, {}), slot_read)
			if read.is_empty():
				rejected = true
				continue
			if is_player_slot(key):
				read["damaged_peer"] = family.damaged_peer
				read["backup_recovered"] = (archived or rejected) and not family.damaged_peer
			read.generation = _generation(key, candidate, archived)
			var proved_custody: Dictionary = read.get("custody", {})
			if not proved_custody.is_empty() and root != ROOT:
				read.custody = proved_custody.merged({"storage_root": root})
			if capture:
				if not archived:
					_candidates(key, true, opened, root)
				if _fingerprint_family(opened) == expected_family:
					read.admission_family = expected_family.duplicate()
			return read
	return {}


# Header ordering, rejected predecessors, and the selected payload come from the
# same open files as these digests. An unprovable candidate disables the receipt.
static func _fingerprint_family(opened: Dictionary) -> Dictionary:
	var family := {}
	for path: String in opened:
		var input: Dictionary = opened[path]
		if not input.has("prefix"):
			return {}
		var digest: String = input.get("digest", "")
		if digest.is_empty():
			var file: FileAccess = input.file
			var context := HashingContext.new()
			if context.start(HashingContext.HASH_SHA256) != OK:
				return {}
			var prefix: PackedByteArray = input.prefix
			if not prefix.is_empty() and context.update(prefix) != OK:
				return {}
			file.seek(prefix.size())
			var remaining: int = input.length - prefix.size()
			while remaining > 0:
				var count := mini(remaining, 1024 * 1024)
				var block := file.get_buffer(count)
				if block.size() != count or context.update(block) != OK:
					return {}
				remaining -= count
			if file.get_length() != input.length:
				return {}
			digest = context.finish().hex_encode()
		family[path] = digest
	return family


static func _generation(key: String, candidate: Dictionary, archived: bool) -> Dictionary:
	return {"key": key, "path": candidate.path, "sequence": candidate.sequence,
		"format": candidate.format, "decoded_bytes": candidate.decoded_bytes,
		"payload_bytes": candidate.payload_bytes, "metadata_bytes": candidate.metadata_bytes,
		"hash": candidate.hash.duplicate(), "archived": archived}


# Called only alongside a matching content digest for the entire slot frontier.
# Header equality in isolation is insufficient to authorize a profile.
static func matches_progress_generation(generation: Dictionary, mode := "") -> bool:
	return _matches_progress_generation_in(generation, save_root(mode))


static func _matches_progress_generation_in(generation: Dictionary, root: String) -> bool:
	var key: Variant = generation.get("key")
	var archived: Variant = generation.get("archived")
	if root.is_empty() or not key is String or not _valid_key(key) or not archived is bool:
		return false
	for header: Dictionary in _candidates(key, archived, null, root):
		if _generation(key, header, archived) == generation:
			return true
	return false


# Call under _verified_revisions_mutex. A worker and writer carrying another
# domain can never acquire, clear, or publish this domain's migration advice.
static func _progress_state(root: String) -> Dictionary:
	return _progress_states.get_or_add(root, {"intent": 0, "live": false, "hint": {},
		"migration": {}, "accept_hint": false, "accept_migration": false})


static func current_progress_intent(mode := "") -> int:
	var root := save_root(mode)
	if root.is_empty():
		return 0
	_verified_revisions_mutex.lock()
	var intent: int = _progress_state(root).intent
	_verified_revisions_mutex.unlock()
	return intent


static func begin_progress_intent(intent: int, mode := "") -> void:
	var root := save_root(mode)
	if root.is_empty():
		return
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	if intent > state.intent:
		state.merge({"intent": intent, "live": true, "hint": {}, "migration": {},
			"accept_hint": true, "accept_migration": true}, true)
	_verified_revisions_mutex.unlock()


static func finish_progress_intent(intent: int, mode := "") -> void:
	var root := save_root(mode)
	if root.is_empty():
		return
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	if intent == state.intent:
		state.accept_hint = false
		state.hint = {}
	_verified_revisions_mutex.unlock()


static func cancel_progress_intent(intent: int, mode := "") -> void:
	var root := save_root(mode)
	if root.is_empty():
		return
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	if intent == state.intent:
		state.merge({"live": false, "hint": {}, "migration": {},
			"accept_hint": false, "accept_migration": false}, true)
	_verified_revisions_mutex.unlock()


static func remember_progress_source(generation: Dictionary, family: Dictionary, intent: int, mode := "") -> void:
	var root := save_root(mode)
	if root.is_empty():
		return
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	if state.accept_hint and intent == state.intent:
		state.hint = {"generation": generation.duplicate(true), "family": family.duplicate()}
	_verified_revisions_mutex.unlock()


static func remember_progress_migration(intent: int, rules: String, family: Dictionary, generation: Dictionary,
		migration_digest: String, flow_root: String, flow_path: String, schema: String, mode := "") -> void:
	var root := save_root(mode)
	if root.is_empty() or intent <= 0 or rules.is_empty() or migration_digest.is_empty() or generation.get("key") != PROFILE_KEY:
		return
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	if intent == state.intent and state.live and state.accept_migration and state.migration.is_empty():
		state.migration = {"intent": intent, "rules": rules, "family": family.duplicate(), "generation": generation.duplicate(true),
			"digest": migration_digest, "flow_root": flow_root, "flow_path": flow_path, "schema": schema}
	_verified_revisions_mutex.unlock()


# The receipt can help protect the previously admitted active revision while
# writing, provided the complete on-disk family still supports that advice.
static func _take_profile_write_advice(root: String) -> Dictionary:
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	var hint: Dictionary = state.hint
	var migration: Dictionary = state.migration
	state.merge({"hint": {}, "migration": {}, "accept_hint": false, "accept_migration": false}, true)
	_verified_revisions_mutex.unlock()
	if hint.is_empty() and migration.is_empty():
		return {}
	var current := _profile_frontier(root)
	if not current.ok:
		return {}
	return {
		"hint": hint if _matches_write_source(hint, current.files, root) else {},
		"migration": migration if _matches_write_source(migration, current.files, root) and _matches_migration_rules(migration) else {}
	}


static func _matches_write_source(advice: Dictionary, family: Dictionary, root: String) -> bool:
	return not advice.is_empty() and advice.family == family and _matches_progress_generation_in(advice.generation, root)


static func _matches_migration_rules(migration: Dictionary) -> bool:
	return ProgressRequest.rules_digest(migration.flow_root, migration.flow_path, migration.schema) == migration.rules


static func _read_candidate(candidate: Dictionary, root: String, custody: Dictionary, identify_profile: bool,
		prepare_packed_profile: Callable, opened: Dictionary, slot_read := false) -> Dictionary:
	var compressed := _read_payload_bytes(candidate, opened)
	if compressed.is_empty() or _is_rejected_revision(candidate):
		return {}
	var can_cache: bool = slot_read and candidate.decoded_bytes <= SLOT_CACHE_MAX_SOURCE and compressed.size() < SLOT_CACHE_BYTES
	var hints: Array = []
	var source_custody := {}
	var source_layout := PackedInt32Array()
	if slot_read:
		_verified_revisions_mutex.lock()
		var last: Dictionary = _legacy_slot_cache.get(root, {})
		var legacy: Dictionary = _legacy_profile_cache.get(root, {})
		hints = legacy.get("hints", [])
		source_custody = legacy.get("custody", {})
		source_layout = legacy.get("layout", PackedInt32Array())
		_verified_revisions_mutex.unlock()
		# The selected header and *all* bytes must match the input whose SHA
		# and converted containers were checked before storing this entry.
		if can_cache and custody.is_empty() and last.get("source") == SlotLayout.source_identity(candidate) and last.wire == compressed:
			var detached: Variant = bytes_to_var(last.normalized)
			if detached is Dictionary:
				return {"payload": detached}
	if _digest(compressed) != candidate.hash:
		return {}
	var binary := _decoded_payload(candidate, compressed)
	if not can_cache:
		compressed = PackedByteArray()
	if binary.is_empty():
		return {}
	if not custody.is_empty():
		var bookmark := Custody.inspect(binary, false, custody)
		if not bookmark.is_empty():
			# inspect matched the complete history/progress suffix against the
			# fully prepared profile, whose original /3 row spans we recorded.
			if not source_layout.is_empty() and source_custody == custody and SlotLayout.read_layout(candidate, root) != source_layout:
				SlotLayout.write_layout(candidate, source_layout, root)
			return {"payload": bookmark, "reuses_loaded_history": true}
	var migration := {}
	var layout := SlotLayout.read_layout(candidate, root) if not hints.is_empty() else PackedInt32Array()
	var payload := _parse_payload(binary, hints, migration, layout)
	if not identify_profile:
		binary = PackedByteArray()
	if payload.is_empty():
		return {}
	var history: Variant = payload.get("history")
	var prepare: bool = prepare_packed_profile.is_valid() \
		and history is Dictionary and history.get("schema") == LegacyNavigation.ROW_SCHEMA \
		and history.get("rows") is Dictionary and history.rows.get("schema") == Rows.SCHEMA
	var plan: Dictionary = {}
	var profile_custody: Dictionary = {}
	var parsed_layout := PackedInt32Array()
	if prepare:
		profile_custody = Custody.inspect(binary, true)
		if migration.get("source_schema") == LegacyNavigation.SEALED_SCHEMA and not profile_custody.is_empty():
			parsed_layout = Rows.layout_for_blocks(history.rows.blocks)
		binary = PackedByteArray()
		plan = prepare_packed_profile.call(payload)
	# The navigation plan can reject a readable save based on its catalog.
	if plan.get(CORRUPT_HISTORY) == true or not _valid_history_container(payload, true, plan):
		_remember_rejected(candidate)
		return {}
	_cache_revision(candidate, compressed, true, _slot_position(payload))
	if prepare:
		if plan.has("admitted_prefix") and plan.get("rows") is Rows:
			var blocks: Array = plan.rows.legacy_block_hints()
			_verified_revisions_mutex.lock()
			_legacy_profile_cache[root] = {"hints": blocks, "layout": parsed_layout,
				"custody": profile_custody.duplicate(true)}
			_verified_revisions_mutex.unlock()
		return {"payload": payload, "custody": profile_custody, "history_plan": plan}
	if (slot_read and layout.is_empty() and not hints.is_empty() and payload.get("schema") == Custody.SLOT
			and migration.get("source_schema") == LegacyNavigation.SEALED_SCHEMA):
		# An installation upgraded before this receipt existed can learn the
		# same boundaries from the first completed full parse of the old slot.
		var blocks: Array = payload.history.rows.blocks
		if blocks.size() <= hints.size():
			SlotLayout.write_layout(candidate, Rows.layout_for_blocks(blocks), root)
	if can_cache and migration.has("source_schema") and payload.get("schema") == Custody.SLOT:
		# Cache a detached serialization, never a live Dictionary or a claim
		# about Player progress. Each restore still prepares its own plan.
		var normalized := var_to_bytes(payload)
		if not normalized.is_empty() and normalized.size() <= SLOT_CACHE_BYTES - compressed.size():
			var last := {"source": SlotLayout.source_identity(candidate).duplicate(true),
				"wire": compressed, "normalized": normalized}
			last.make_read_only()
			_verified_revisions_mutex.lock()
			_legacy_slot_cache[root] = last
			_verified_revisions_mutex.unlock()
	return _admitted_payload(payload, binary, identify_profile)


static func _decoded_payload(candidate: Dictionary, compressed: PackedByteArray) -> PackedByteArray:
	if compressed.is_empty():
		return PackedByteArray()
	var binary := compressed.decompress(candidate.decoded_bytes, FileAccess.COMPRESSION_ZSTD) \
		if candidate.format == FORMAT else compressed
	return binary if binary.size() == candidate.decoded_bytes else PackedByteArray()


static func _parse_payload(binary: PackedByteArray, hints: Array = [], info := {},
		layout := PackedInt32Array()) -> Dictionary:
	var migration := LegacyNavigation.read(binary, hints, layout)
	if migration.has("payload"):
		info["source_schema"] = migration.get("source_schema", "")
		return migration.payload
	var value: Variant = bytes_to_var(binary)
	return value if value is Dictionary else {}


static func _readability_key(candidate: Dictionary) -> String:
	return "%s:%d:%d:%s" % [candidate.path, candidate.format, candidate.decoded_bytes, candidate.hash.hex_encode()]


# The header can be replaced without changing the verified payload. Retain
# only the three strings used by the age check, independent of the reader's
# mutable bookmark. A position that cannot fit in a header cannot match.
static func _preview_position(reference: Variant) -> PackedStringArray:
	if not reference is Dictionary:
		return PackedStringArray()
	var result := PackedStringArray()
	var remaining := MAX_METADATA_BYTES
	for field: String in ["source", "scene", "step"]:
		var value: Variant = reference.get(field)
		if not value is String or value.is_empty() or value.length() > remaining:
			return PackedStringArray()
		result.append(value)
		remaining -= value.length()
	return result


static func _slot_position(payload: Dictionary) -> PackedStringArray:
	var bookmark: Variant = payload.get("bookmark")
	if payload.get("schema") != Custody.SLOT or not bookmark is Dictionary or not bookmark.get("runtime") is Dictionary:
		return PackedStringArray()
	return _preview_position(bookmark.runtime.get("reference"))


# Call under _verified_revisions_mutex.
static func _forget_readable(key: String) -> void:
	if _verified_revisions.has(key):
		_verified_wire_bytes -= _verified_revisions[key].wire.size()
		_verified_revisions.erase(key)


# Retain small, private buffers authenticated in full. Losing the
# bytes forces a fresh hash, even if the parser result is still known.
static func _cache_revision(candidate: Dictionary, wire: PackedByteArray, parsed: bool,
		position := PackedStringArray()) -> void:
	var key := _readability_key(candidate)
	if wire.size() > VERIFIED_WIRE_LIMIT:
		if not parsed:
			return
		wire = PackedByteArray()
	_verified_revisions_mutex.lock()
	if _verified_revisions.has(key):
		if parsed:
			_verified_revisions[key].parsed = true
			_verified_revisions[key].preview_position = position
	else:
		if _verified_revisions.size() == VERIFIED_REVISION_LIMIT:
			_forget_readable(_verified_revisions.keys()[0])
		# Drop the oldest buffers first. A bank larger than the byte
		# budget must not force every subsequent scan to parse it again.
		if wire.size() > VERIFIED_WIRE_BUDGET - _verified_wire_bytes:
			for old: Revision in _verified_revisions.values():
				_verified_wire_bytes -= old.wire.size()
				old.wire = PackedByteArray()
				if wire.size() <= VERIFIED_WIRE_BUDGET - _verified_wire_bytes:
					break
		var entry := Revision.new()
		entry.wire = wire
		entry.parsed = parsed
		entry.preview_position = position
		_verified_revisions[key] = entry
		_verified_wire_bytes += wire.size()
	_verified_revisions_mutex.unlock()


static func _remember_rejected(candidate: Dictionary) -> void:
	var key := _readability_key(candidate)
	_verified_revisions_mutex.lock()
	_rejected_revisions[candidate.path] = key
	_forget_readable(key)
	_verified_revisions_mutex.unlock()


static func _is_rejected_revision(candidate: Dictionary) -> bool:
	var key := _readability_key(candidate)
	_verified_revisions_mutex.lock()
	var rejected: bool = _rejected_revisions.get(candidate.path) == key
	_verified_revisions_mutex.unlock()
	return rejected


static func _can_read_revision(candidate: Dictionary, check_preview := false) -> bool:
	# Reopen and compare the current header, length and every byte even
	# for hot rotation targets. Timestamps never prove readability.
	var compressed := _read_payload_bytes(candidate, {})
	if compressed.is_empty():
		return false
	var key := _readability_key(candidate)
	_verified_revisions_mutex.lock()
	var rejected: bool = _rejected_revisions.get(candidate.path) == key
	var entry: Revision = _verified_revisions.get(key)
	var verified := entry.wire if entry != null else PackedByteArray()
	var parsed := entry != null and entry.parsed
	var position := entry.preview_position if parsed else PackedStringArray()
	_verified_revisions_mutex.unlock()
	if rejected:
		return false
	if not verified.is_empty():
		if compressed != verified:
			return false
	elif _digest(compressed) != candidate.hash:
		return false
	if not parsed:
		var binary := _decoded_payload(candidate, compressed)
		if compressed.size() > VERIFIED_WIRE_LIMIT:
			compressed = PackedByteArray()
		if binary.is_empty():
			return false
		var payload := _parse_payload(binary)
		if payload.is_empty() or not _valid_history_container(payload, true):
			_remember_rejected(candidate)
			return false
		position = _slot_position(payload)
		_cache_revision(candidate, compressed, true, position)
	if check_preview and candidate.get("age_preview_safe") == true:
		candidate["age_preview_safe"] = not position.is_empty() \
			and position == _preview_position(candidate.get("source_reference"))
	return true


static func _admitted_payload(value: Dictionary, binary: PackedByteArray, identify_profile: bool) -> Dictionary:
	var result := {"payload": value}
	if identify_profile:
		result["custody"] = Custody.inspect(binary, true)
	return result


static func _valid_history_container(payload: Dictionary, check_parts := false, plan := {}) -> bool:
	var history: Variant = payload.get("history")
	if not history is Dictionary or history.get("schema") != LegacyNavigation.ROW_SCHEMA:
		return true
	if not Rows.fully_decodable(history.get("rows")):
		return false
	if not check_parts:
		return true
	var packed: Variant = history.get("parts", [])
	if not packed is Dictionary:
		return packed is Array and Parts.validate(packed)
	var parts: Variant = plan.get("parts")
	return (parts is Parts.PackedBlockSet and parts.verifies_input(packed)) or Parts.fully_decodable(packed)


# A visible empty cell is an explicit precondition, distinct from an
# unguarded internal write. Never serialize this ticket into save metadata.
static func slot_expectation(key: String, record: Dictionary, mode: String) -> Dictionary:
	var expected := {"key":key,"mode":mode,"vacant":record.is_empty()}
	if not record.is_empty():
		expected["sequence"] = record.get("sequence",-1)
		expected["hash"] = record.get("hash")
	return expected


static func matches_slot(key: String, expected: Dictionary, mode: String) -> bool:
	if not is_player_slot(key) or expected.get("key")!=key or expected.get("mode")!=mode or save_root(mode).is_empty():
		return false
	if expected.get("vacant")==true:
		return not has_revision(key,mode)
	var current := metadata(key,mode,false)
	return not current.is_empty() and current.sequence==expected.get("sequence") and current.hash==expected.get("hash")


static func post_auto(key:String, payload:Dictionary, summary:Dictionary, mode:String, profile_schema:String, receiver:Callable)->bool:
	if not Thread.is_main_thread() or not key.begins_with("auto-") or not is_player_slot(key) or \
			mode.is_empty() or mode!=active_mode() or not payload.has("history") or not payload.has("progress"):
		return false
	# Cross the thread boundary as one value with no aliases into mutable
	# row buffers. No objects are allowed to be deserialized. The slot
	# and its companion profile describe the very same point in time.
	var wire:=var_to_bytes([payload,summary])
	if wire.is_empty() or wire.size()>32*1024*1024:return false
	return Domain.launch_autosave(_write_auto.bind(key,wire,mode,profile_schema),receiver)


static func _write_auto(key:String,wire:PackedByteArray,mode:String,profile_schema:String)->Dictionary:
	var tick:=Time.get_ticks_usec()
	var frozen:Variant=bytes_to_var(wire)
	if not frozen is Array or frozen.size()!=2 or not frozen[0] is Dictionary or not frozen[1] is Dictionary:
		return {"slot":false,"profile":false}
	var payload:Dictionary=frozen[0]
	var saved:=write(key,payload,frozen[1],mode)
	var profile:=false
	if saved:
		var progress:={"schema":profile_schema,"history":payload.history,"progress":payload.progress}
		profile=write(PROFILE_KEY,progress,{},mode)
	return {"slot":saved,"profile":profile,"us":Time.get_ticks_usec()-tick}


static func write(key: String, payload: Dictionary, summary: Dictionary = {}, expected_mode := "", expected: Dictionary = {}) -> bool:
	if not _valid_key(key):
		return false
	var mode := Domain.begin_write(expected_mode)
	if mode.is_empty():
		return false
	var root := save_root(mode)
	var lease := Domain.acquire_write_lease(root)
	var saved := false
	if not lease.is_empty():
		# Checking under the existing inter-process write lease prevents a
		# second reader from replacing a generation it has never displayed.
		if expected.is_empty() or matches_slot(key,expected,mode):
			var write_serial := ProgressRequest.note_write(key, true, root)
			saved = _write_revision(key, payload, summary, write_serial, root)
			ProgressRequest.note_write(key, false, root)
		Domain.release_write_lease(lease)
	Domain.finish_write()
	return saved


static func _write_revision(key: String, payload: Dictionary, summary: Dictionary, write_serial: int, root: String) -> bool:
	var marks := slot_marks(key, root)
	if marks.get("protected") == true:
		return false
	if is_player_slot(key) and _slot_family(key,root).damaged_peer:
		return false
	var advice := _take_profile_write_advice(root) if key == PROFILE_KEY else {}
	if payload.is_empty() or not _valid_history_container(payload, true):
		return false
	var history: Variant = payload.get("history")
	var packed_rows: bool = history is Dictionary and history.get("schema") == LegacyNavigation.ROW_SCHEMA
	var hint: Dictionary = advice.get("hint", {})
	var migration: Dictionary = advice.get("migration", {})
	if packed_rows and key != QUICK_KEY and not _preserve_original_revisions(key, root):
		return false
	var candidates := _candidates(key, false, null, root)
	var sequence := int(marks.get("removed", 0)) + 1 if candidates.is_empty() else int(candidates[0].sequence) + 1
	var prior_path := ""
	var prior_header := {}
	for candidate: Dictionary in candidates:
		if not hint.is_empty():
			if candidate.path == hint.generation.path:
				hint = {}
			elif hint.family.has(candidate.path) and FileAccess.get_sha256(candidate.path) == hint.family[candidate.path]:
				continue
		if _can_read_revision(candidate):
			prior_path = candidate.path
			prior_header = candidate
			break
	if is_player_slot(key) and prior_path.is_empty() and has_revision(key):
		# A completely unreadable slot is never an empty rotation target.
		var archived_ok := false
		for candidate in _candidates(key,true,null,root):
			if _can_read_revision(candidate):
				archived_ok = true
				break
		if not archived_ok:
			return false
	var to_store := payload
	var can_renew := not migration.is_empty() and payload.get("progress") is Dictionary
	if can_renew:
		# Keep the progress forwarded to the new receipt identical to the
		# progress serialized here, even if the caller later updates its copy.
		to_store = payload.duplicate()
		to_store.progress = payload.progress.duplicate(true)
	var decoded := var_to_bytes(to_store)
	if decoded.is_empty() or decoded.size() > MAX_DECODED_BYTES:
		return false
	var renew: bool = can_renew and _digest(decoded).hex_encode() == migration.digest
	var binary := decoded.compress(FileAccess.COMPRESSION_ZSTD)
	if binary.is_empty() or binary.size() > MAX_PAYLOAD_BYTES:
		return false
	var suffix := "b" if prior_path.ends_with(".a.save") else "a"
	var destination := _path(key, suffix, root)
	var temporary := "%s.%d.%d.tmp" % [destination, OS.get_process_id(), Time.get_ticks_usec()]
	var directory := DirAccess.open(root)
	if directory == null or directory.is_link(destination.get_file()) or directory.dir_exists(destination.get_file()):
		return false
	var header := summary.duplicate()
	# Carry the user's marks inside the new manual header. The previous
	# revision and marks file remain untouched until the new revision commits.
	if key.begins_with("slot-") and not prior_header.is_empty():
		var source: Dictionary = marks if marks.get("revision") == prior_header.sequence else prior_header
		header["starred"] = source.get("starred") == true
		header["memo"] = str(source.get("memo","")).left(48)
	header.merge({"sequence": sequence, "manifest": MANIFEST, "hash": _digest(binary),
		"decoded_bytes": decoded.size()}, true)
	if packed_rows:
		header["row_history_revision"] = ROW_HISTORY_REVISION
	var encoded := var_to_bytes(header)
	if encoded.is_empty() or encoded.size() > MAX_METADATA_BYTES:
		return false
	var file := FileAccess.open(temporary, FileAccess.WRITE)
	if file == null:
		return false
	file.store_32(FORMAT)
	file.store_32(encoded.size())
	file.store_32(binary.size())
	file.store_buffer(encoded)
	file.store_buffer(binary)
	file.flush()
	var succeeded := file.get_error() == OK
	file.close()
	var staged := _verify_staged_file(temporary, encoded, binary, renew and destination != migration.generation.path) if succeeded else {}
	if staged.is_empty():
		DirAccess.remove_absolute(temporary)
		return false
	if FileAccess.file_exists(destination) and DirAccess.remove_absolute(destination) != OK:
		DirAccess.remove_absolute(temporary)
		return false
	if DirAccess.rename_absolute(temporary, destination) != OK:
		DirAccess.remove_absolute(temporary)
		return false
	if is_player_slot(key):
		staged.header.path = destination
		_cache_revision(staged.header, binary, false)
	if not staged.digest.is_empty():
		var committed := _generation(PROFILE_KEY, staged.header, false)
		committed.path = destination
		_renew_migrated_receipt(migration, committed, staged.digest, to_store.progress, write_serial, root)
	return true


static func _verify_staged_file(path: String, encoded: PackedByteArray, binary: PackedByteArray,
		capture_digest: bool) -> Dictionary:
	# A self-consistent file could still contain the wrong sequence,
	# marks or payload. Compare against exactly what this writer hashed
	# and sent to disk, using a single reader through to the last byte.
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var opened := {"file": file}
	var header := _read_metadata(path, file, opened)
	if header.is_empty() or header.format != FORMAT or header.payload_bytes != binary.size() \
			or opened.prefix.slice(HEADER_BYTES) != encoded:
		return {}
	var actual := _read_payload_bytes(header, opened) if capture_digest else file.get_buffer(binary.size())
	if actual != binary or file.get_length() != opened.length:
		return {}
	return {"header": header, "digest": opened.get("digest", "")}


static func _renew_migrated_receipt(migration: Dictionary, generation: Dictionary, staged_digest: String,
		progress: Dictionary, write_serial: int, root: String) -> void:
	var expected: Dictionary = migration.family.duplicate()
	expected[generation.path] = staged_digest
	var current := _profile_frontier(root)
	if not current.ok or current.files != expected or not _matches_migration_rules(migration):
		return
	var candidates := _candidates(PROFILE_KEY, false, null, root)
	if candidates.is_empty() or _generation(PROFILE_KEY, candidates[0], false) != generation:
		return
	var publish := func(temporary: String, destination: String) -> bool:
		return ProgressRequest.publish_migration_receipt(migration.intent, write_serial,
			_publish_migration_receipt.bind(migration.intent, temporary, destination, root), root)
	ProgressRequest.Receipt.write_receipt(migration.rules, expected, generation, progress, false, "", publish, root)


static func _publish_migration_receipt(intent: int, temporary: String, destination: String, root: String) -> bool:
	_verified_revisions_mutex.lock()
	var state := _progress_state(root)
	var published: bool = intent == state.intent and state.live and DirAccess.rename_absolute(temporary, destination) == OK
	_verified_revisions_mutex.unlock()
	return published


static func _valid_key(key: String) -> bool:
	if key.is_empty() or key.length() > 96:
		return false
	for letter: String in key:
		if not "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_".contains(letter):
			return false
	return true


static func _entry_exists(directory: DirAccess, name: String) -> bool:
	return directory.is_link(name) or directory.file_exists(name) or directory.dir_exists(name)


static func _path(key: String, suffix: String, root := "") -> String:
	return (save_root() if root.is_empty() else root).path_join("%s.%s.save" % [key, suffix])


static func _candidates(key: String, archived := false, opened: Variant = null, root := "", health := {}, view:DirectoryView=null) -> Array[Dictionary]:
	var candidates: Array[Dictionary] = []
	root = save_root() if root.is_empty() else root
	var current:DirAccess
	if view!=null:current=view.find(root)
	if current==null and Domain.directory_status(root)!="directory":
		return candidates
	var marks:=slot_marks(key,root) if current==null else _view_marks(key,root,current)
	if marks.has("invalid") or (archived and marks.has("removed")):
		return candidates
	var directory := root.path_join("before-row-history-v4").path_join(key) if archived else root
	if current==null:current=DirAccess.open(root)
	if current == null:
		health["unknown"] = true
		return candidates
	if archived:
		if not _entry_exists(current,"before-row-history-v4"):
			return candidates
		if current.is_link("before-row-history-v4"):
			health["unknown"] = true
			return candidates
		var originals := DirAccess.open(root.path_join("before-row-history-v4"))
		if originals == null or originals.is_link(key):
			health["unknown"] = true
			return candidates
		if not _entry_exists(originals,key):
			return candidates
		current = DirAccess.open(directory)
	if current == null:
		health["unknown"] = true
		return candidates
	if archived:
		var marker_path := directory.path_join("complete")
		if current.is_link("complete") or not current.file_exists("complete"):
			health["unknown"] = true
			return candidates
		if opened is Dictionary:
			var marker := FileAccess.open(marker_path, FileAccess.READ)
			opened[marker_path] = {} if marker == null else {
				"file": marker, "prefix": PackedByteArray(), "length": marker.get_length()}
	for suffix: String in ["a", "b"]:
		var name := "%s.%s.save" % [key, suffix]
		if current.is_link(name) or current.dir_exists(name):
			health["unknown"] = true
			continue
		var path := directory.path_join(name)
		var input := {}
		var file: FileAccess
		if opened is Dictionary:
			file = FileAccess.open(path, FileAccess.READ)
			if file == null:
				if FileAccess.file_exists(path):
					opened[path] = {}
				continue
			input.file = file
			opened[path] = input
		var header := _read_metadata(path, file, input)
		if header.is_empty():
			if is_player_slot(key) and current.file_exists(name):
				health["unknown"] = true
			continue
		if header.sequence > int(marks.get("removed", 0)):
			header.erase("backup_recovered")
			header.erase("damaged_peer")
			candidates.append(header)
	candidates.sort_custom(func(left: Dictionary, right: Dictionary) -> bool:
		return int(left.sequence) > int(right.sequence))
	return candidates


static func _preserve_original_revisions(key: String, root: String) -> bool:
	var directory := DirAccess.open(root)
	if directory == null or directory.is_link("before-row-history-v4"):
		return false
	var originals := root.path_join("before-row-history-v4")
	var parent := DirAccess.open(originals)
	if parent != null and parent.is_link(key):
		return false
	var destination := originals.path_join(key)
	var archive := DirAccess.open(destination)
	if archive != null:
		return not archive.is_link("complete") and archive.file_exists("complete")
	var paths: Array[String] = []
	var has_old := false
	for suffix: String in ["a", "b"]:
		var path := _path(key, suffix, root)
		if directory.is_link(path.get_file()):
			return false
		if FileAccess.file_exists(path):
			paths.append(path)
			if _read_metadata(path).get("row_history_revision") != ROW_HISTORY_REVISION:
				has_old = true
	if not has_old:
		return true
	var temporary := "%s.%d.%d.tmp" % [destination, OS.get_process_id(), Time.get_ticks_usec()]
	if DirAccess.make_dir_recursive_absolute(temporary) != OK:
		return false
	var hashes := {}
	for path: String in paths:
		var name := path.get_file()
		var copy := temporary.path_join(name)
		var digest := FileAccess.get_sha256(path)
		if digest.is_empty() or DirAccess.copy_absolute(path, copy) != OK \
				or FileAccess.get_sha256(copy) != digest or FileAccess.get_sha256(path) != digest:
			_discard_original_staging(temporary, paths)
			return false
		hashes[name] = digest
	var marker := FileAccess.open(temporary.path_join("complete"), FileAccess.WRITE)
	if marker == null:
		_discard_original_staging(temporary, paths)
		return false
	marker.store_var(hashes)
	marker.flush()
	var marked := marker.get_error() == OK
	marker.close()
	if marked and DirAccess.rename_absolute(temporary, destination) == OK:
		return true
	_discard_original_staging(temporary, paths)
	return FileAccess.file_exists(destination.path_join("complete"))


static func _discard_original_staging(temporary: String, paths: Array[String]) -> void:
	for path: String in paths:
		var copy := temporary.path_join(path.get_file())
		if FileAccess.file_exists(copy):
			DirAccess.remove_absolute(copy)
	var marker := temporary.path_join("complete")
	if FileAccess.file_exists(marker):
		DirAccess.remove_absolute(marker)
	DirAccess.remove_absolute(temporary)


static func _read_metadata(path: String, file: FileAccess = null, opened := {}) -> Dictionary:
	if file == null:
		file = FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var prefix := file.get_buffer(HEADER_BYTES)
	if prefix.size() != HEADER_BYTES:
		return {}
	var format := prefix.decode_u32(0)
	if format not in [FORMAT_V1, FORMAT]:
		return {}
	var metadata_bytes := prefix.decode_u32(4)
	var payload_bytes := prefix.decode_u32(8)
	if metadata_bytes < 1 or metadata_bytes > MAX_METADATA_BYTES:
		return {}
	if payload_bytes < 1 or payload_bytes > MAX_PAYLOAD_BYTES:
		return {}
	var length := file.get_length()
	if HEADER_BYTES + metadata_bytes + payload_bytes != length:
		return {}
	var encoded := file.get_buffer(metadata_bytes)
	if encoded.size() != metadata_bytes:
		return {}
	var stored: Variant = bytes_to_var(encoded)
	if not stored is Dictionary or stored.get("manifest") != MANIFEST:
		return {}
	if not stored.get("sequence") is int or not stored.get("hash") is PackedByteArray:
		return {}
	if stored.sequence < 1 or stored.hash.size() != 32:
		return {}
	var decoded_bytes: Variant = payload_bytes if format == FORMAT_V1 else stored.get("decoded_bytes")
	if not decoded_bytes is int or decoded_bytes < 1 or decoded_bytes > MAX_DECODED_BYTES:
		return {}
	stored.path = path
	stored.format = format
	stored.metadata_bytes = metadata_bytes
	stored.payload_bytes = payload_bytes
	stored.decoded_bytes = decoded_bytes
	if not opened.is_empty() and opened.file == file:
		opened.prefix = prefix + encoded
		opened.length = length
	return stored


static func _digest(binary: PackedByteArray) -> PackedByteArray:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(binary)
	return context.finish()


static func _verified_payload(candidate: Dictionary, opened := {}) -> PackedByteArray:
	var binary := _read_payload_bytes(candidate, opened)
	return binary if not binary.is_empty() and _digest(binary) == candidate.hash else PackedByteArray()


static func _read_payload_bytes(candidate: Dictionary, opened: Dictionary) -> PackedByteArray:
	# Ordinary callers reopen and compare the header. Receipt admission uses the
	# original descriptor and the header bytes that determined candidate order.
	var pinned: bool = opened.has("prefix")
	var file: FileAccess = opened.file if pinned else FileAccess.open(candidate.path, FileAccess.READ)
	if file == null:
		return PackedByteArray()
	if not pinned:
		var header := _read_metadata(candidate.path, file)
		for field: String in ["sequence", "format", "metadata_bytes", "payload_bytes", "decoded_bytes", "hash"]:
			if header.get(field) != candidate[field]:
				return PackedByteArray()
	var binary := file.get_buffer(candidate.payload_bytes)
	if pinned:
		if binary.size() == candidate.payload_bytes and file.get_length() == opened.length:
			var context := HashingContext.new()
			if context.start(HashingContext.HASH_SHA256) == OK and context.update(opened.prefix) == OK \
					and context.update(binary) == OK:
				opened.digest = context.finish().hex_encode()
		if not opened.has("digest"):
			# Never hash a second read to certify a payload read that failed.
			opened.erase("prefix")
	return binary if binary.size() == candidate.payload_bytes else PackedByteArray()


# Per-domain, per-slot annotations share the same writer lease as a revision.
# A logical clear excludes both A/B generations and the converted legacy archive.
# Reusing that slot starts above the clear watermark, even after a failed save.
static func is_player_slot(key: String) -> bool:
	if key == QUICK_KEY:
		return true
	var i := key.get_slice("-", 1).to_int()
	return (i >= 1 and i <= 120 and key == slot_key(i)) or (
		i >= 2 and i <= 12 and key == "quick-%02d" % i) or (
		i >= 1 and i <= 6 and key == "auto-%02d" % i)


static func slot_marks(key: String, root := "") -> Dictionary:
	if not is_player_slot(key):
		return {}
	if root.is_empty():
		root = save_root()
	return _view_marks(key,root,DirAccess.open(root))


static func _view_marks(key:String,root:String,directory:DirAccess)->Dictionary:
	if not is_player_slot(key):return {}
	if directory == null:
		return {}
	var file := key + ".marks.cfg"
	var invalid := {"protected":true, "invalid":true}
	if directory.is_link(file) or directory.dir_exists(file):
		return invalid
	if not directory.file_exists(file):
		return {}
	var config := ConfigFile.new()
	if config.load(root.path_join(file)) != OK:
		return invalid
	var marks: Variant = config.get_value("slot", "marks", invalid)
	# Missing file is a valid legacy slot. An existing but incomplete record
	# cannot prove either its clear watermark or its write-protection state.
	if not marks is Dictionary or marks.is_empty():
		return invalid
	for field in marks:
		if field not in ["removed","revision","protected","starred","memo"]:
			return invalid
	if marks.has("removed") and (not marks.removed is int or marks.removed<1):
		return invalid
	if not marks.has("revision"):
		return marks if marks.size()==1 and marks.has("removed") else invalid
	if not marks.revision is int or marks.revision<=marks.get("removed",0) or not (marks.has("protected") or marks.has("starred") or marks.has("memo")):
		return invalid
	if not marks.get("protected",false) is bool or not marks.get("starred",false) is bool or not marks.get("memo","") is String:
		return invalid
	return marks


static func annotate(key: String, field: String, value: Variant, revision: int, expected_mode: String) -> bool:
	if not is_player_slot(key) or key.begins_with("auto-") or expected_mode.is_empty() or field not in ["memo", "protected", "starred", "remove"]:
		return false
	var mode := Domain.begin_write(expected_mode)
	if mode.is_empty():
		return false
	var root := save_root(mode)
	var lease := Domain.acquire_write_lease(root)
	var ok := false
	if not lease.is_empty():
		var marks := slot_marks(key, root)
		var current := metadata(key, mode, false)
		if not marks.has("invalid") and not current.get("damaged_peer",false) and current.get("sequence", -1) == revision and revision > 0:
			if marks.get("revision") != revision:
				marks["starred"] = current.get("starred") == true
				marks["memo"] = str(current.get("memo","")).left(48)
				marks["revision"] = revision
			if field == "remove":
				if not marks.get("protected", false):
					# Clearing a recovered backup retires the rejected newer header too.
					var frontier := revision
					for candidate in _candidates(key,false,null,root):
						frontier = maxi(frontier,candidate.sequence)
					marks = {"removed": frontier}
			else:
				marks[field] = str(value).strip_edges().left(48) if field == "memo" else value == true
			if field != "remove" or int(marks.get("removed",0)) >= revision:
				ok = preload("res://system/persist.gd").set_option(root.path_join(key + ".marks.cfg"), "slot", "marks", marks)
		Domain.release_write_lease(lease)
	Domain.finish_write()
	return ok
