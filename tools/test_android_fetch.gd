extends SceneTree
## Run via test_android_fetch.py in a temporary Godot project with a loopback TLS server.
const Fetch := preload("res://ports/android_fetch.gd")
const RELEASE := "https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/beta1-preview2/"
const SEGMENT := "Wingless-Android-offline.apk.002"
const PREFIX := 300011
var _data := FileAccess.get_file_as_bytes("res://fixture.bin")
var _output := OS.get_user_data_dir().path_join(".wingless-download-test.part")
var _manifest := {"bytes": _data.size(), "sha256": FileAccess.get_sha256("res://fixture.bin")}
var _first := -1
var _last := -1
var _calls := 0
var _failed := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var worker := Thread.new()
	if worker.start(_test) != OK:
		quit(1)
		return
	while worker.is_alive():
		await process_frame
	if worker.wait_to_finish() != true or _failed:
		quit(1)
		return
	print("PASS android_fetch ", OS.get_cmdline_user_args()[0])
	quit()


func _check(ok: bool, what: String) -> void:
	if not ok:
		_failed = true
		push_error(what)


func _progress(done: int, total: int, stop: int) -> bool:
	_check(done >= 0 and done <= total and total == _data.size(), "progress bounds")
	_calls += 1
	if _first == -1:
		_first = done
	_last = done
	return (stop <= 0 or done < stop) and (stop >= 0 or _calls < -stop)


func _fetch(name: String, stop := 0) -> String:
	_first = -1
	_last = -1
	_calls = 0
	_manifest.url = RELEASE + name
	return Fetch.fetch(_manifest, _output, _progress.bind(stop))


func _write(bytes: PackedByteArray) -> void:
	var file := FileAccess.open(_output, FileAccess.WRITE)
	_check(file != null and file.store_buffer(bytes), "write test data")


func _stored() -> PackedByteArray:
	return FileAccess.get_file_as_bytes(_output)


func _test() -> bool:
	if OS.get_cmdline_user_args()[0] == "pause":
		var result := _fetch(SEGMENT, 170003)
		_check(result == Fetch.PAUSED, "cancel transfer: " + result)
		_check(_first == 0 and _last >= 170003 and _last < _data.size(), "partial progress")
		_check(_stored() == _data.slice(0, _last), "persist partial transfer")
		return true

	var initial := _stored().size()
	_manifest = JSON.parse_string(JSON.stringify(_manifest))
	_check(_fetch(SEGMENT).is_empty(), "resume across process restart and redirect")
	_check(_first == initial and _last == _data.size() and _stored() == _data, "restored content")
	_check(_fetch("offline", -3) == Fetch.PAUSED, "cancel local verification")
	_check(_fetch("offline").is_empty() and _first == _data.size(), "full cache without network")

	var prefix := _data.slice(0, PREFIX)
	_write(prefix)
	_check(_fetch("offline", -1) == Fetch.PAUSED and _stored() == prefix, "pause before opening a connection")
	_check(_fetch("slow-headers", -20) == Fetch.PAUSED and _stored() == prefix, "pause during network wait")
	_check(_fetch("ignore-then-stall", -20) == Fetch.PAUSED and _stored() == prefix,
			"pause before a non-resumable response reaches the saved length")
	for name in ["wrong-start", "wrong-total", "wrong-length", "duplicate", "encoding", "chunked",
			"redirect-loop", "redirect-http", "redirect-host", "missing", "slow-headers", "tls"]:
		_write(prefix)
		var error := _fetch(name)
		_check(not error.is_empty() and _stored() == prefix, name + " must preserve the prefix")
		if name == "slow-headers":
			_check(error == Fetch.TIMEOUT, "header timeout: " + error)
		if name == "tls":
			_check("安全" in error, "wrong certificate: " + error)

	for name in ["interrupted", "slow-body"]:
		_write(prefix)
		var error := _fetch(name)
		_check(not error.is_empty() and _stored() == _data.slice(0, PREFIX + 65521), name)
		if name == "slow-body":
			_check(error == Fetch.TIMEOUT, "body timeout: " + error)
		_check(_fetch("resume").is_empty() and _stored() == _data, "resume " + name)

	_write(prefix)
	_check(_fetch("ignore").is_empty() and _stored() == _data, "server ignored Range")
	_write(_data.slice(1, PREFIX + 1))
	_check(_fetch("resume") == Fetch.CORRUPT, "corrupt saved prefix")
	_check(_fetch("fresh").is_empty() and _stored() == _data, "replace corrupt complete file")
	_write(_data + prefix)
	_check(_fetch("fresh").is_empty() and _stored() == _data, "replace oversized file")

	for url in ["https://release-assets.githubusercontent.com/file", RELEASE + "file?arg=1",
			RELEASE + "../file", RELEASE + "file\n", RELEASE.replace("github.com", "github.com.evil") + "file",
			RELEASE.replace("ORETUBA_Remastered", "Other") + "file"]:
		_manifest.url = url
		_check(not Fetch.fetch(_manifest, _output, Callable()).is_empty(), "accepted URL " + url)
	for authority in ["release-assets.githubusercontent.com:444", "release-assets.githubusercontent.com@evil",
			"example.com", "evil.githubusercontent.com", "github.com", "127.0.0.1"]:
		_check(not Fetch._redirect("https://" + authority + "/asset"), "allowed redirect " + authority)
	_manifest.url = RELEASE + "offline"
	for size in [null, false, "12", 0, -1, 1.5, NAN, INF, Fetch.MAX_BYTES + 1]:
		var invalid := _manifest.duplicate()
		invalid.bytes = size
		_check("清单" in Fetch.fetch(invalid, _output, Callable()), "invalid byte count " + str(size))
	for sha in ["", _manifest.sha256.to_upper(), "g".repeat(64)]:
		var invalid := _manifest.duplicate()
		invalid.sha256 = sha
		_check("清单" in Fetch.fetch(invalid, _output, Callable()), "invalid digest")
	var root_dir := ProjectSettings.globalize_path("res://")
	for path in ["relative", "user://test", root_dir + "../test", root_dir + "linked",
			root_dir + "linked-dir/fixture.bin", root_dir + "ports"]:
		_check("缓存" in Fetch.fetch(_manifest, path, Callable()), "unsafe path " + path)
	return true
