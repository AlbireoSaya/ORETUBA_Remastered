extends SceneTree
## Run only via test_android_first_run.py. This script doubles as the local Fetch fixture.
const Install := preload("res://ports/data_install.gd")
const Paths := preload("res://formal/data_paths.gd")
const SAVE := "user://keep-save.dat"
const OTHER := "user://.wingless-download-unrelated.part"
const PREFIX := ""

enum Mode { HOLD, FAIL, FAIL_SECOND, OKAY }
static var mode := Mode.HOLD
static var offsets: Array[int] = []
static var worker_only := true
static var space_limits: Array[int] = []
static var space_gate: Semaphore
var errors := 0


static func space_left(dir: DirAccess) -> int:
	worker_only = worker_only and OS.get_thread_caller_id() != OS.get_main_thread_id()
	if space_gate:
		space_gate.wait()
	return dir.get_space_left() if space_limits.is_empty() else space_limits.pop_front()


static func fetch(part: Dictionary, output: String, progress: Callable) -> String:
	worker_only = worker_only and OS.get_thread_caller_id() != OS.get_main_thread_id()
	var index := int(part.url)
	var data: String = PREFIX + Install._plan().volumes[index][0][0]
	var bytes := data.to_utf8_buffer()
	var n := FileAccess.get_size(output) if FileAccess.file_exists(output) else 0
	offsets.append(n)
	if mode == Mode.FAIL or (mode == Mode.FAIL_SECOND and index == 1):
		return "下载连接中断，请检查网络后重试。"
	var file := FileAccess.open(output, FileAccess.READ_WRITE if n else FileAccess.WRITE)
	if not file or file.get_buffer(n) != bytes.slice(0, n):
		return "缓存写入失败"
	if mode == Mode.HOLD:
		file.store_buffer(bytes.slice(n, 24))
		file.close()
		while progress.call(24, bytes.size()):
			OS.delay_msec(2)
		return "已暂停"
	file.store_buffer(bytes.slice(n))
	file.close()
	progress.call(bytes.size(), bytes.size())
	return ""


func _check(ok: bool, description: String) -> void:
	if not ok:
		printerr("FAIL ", description)
		errors += 1


func _initialize() -> void:
	if ProjectSettings.get_setting("application/config/name") != "FirstRunTest" \
			or FileAccess.file_exists(SAVE) or DirAccess.dir_exists_absolute("user://content"):
		quit(2)
		return
	_run.call_deferred()


func _cache(digest: String) -> String:
	return "user://.wingless-download-" + digest + ".part"


func _protected_files() -> Array:
	return [SAVE, OTHER, _cache("unknown".sha256_text()), _cache("+" + "a".repeat(63))]


func _write(path: String, text: String) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(text)
	file.close()


func _fixture() -> void:
	var plan := {"format": "wingless-data/1", "release": "beta1", "checks": {}, "volumes": [], "parts": [],
		"content_sha256": Install.CONTENT_SHA256, "layout_sha256": "test-layout".sha256_text()}
	for path: String in Install.BETA_CHECKS:
		var length := path.to_utf8_buffer().size()
		plan.checks[path] = length
		plan.volumes.append([[path, length, path.sha256_text(), PREFIX.length()]])
		plan.parts.append({"url": str(plan.parts.size()), "bytes": PREFIX.length() + length,
			"sha256": (PREFIX + path).sha256_text()})
	_write(Install.PLAN, JSON.stringify(plan))
	for path: String in _protected_files():
		_write(path, "preserve")


func _wait_until(test: Callable, what: String) -> void:
	var deadline := Time.get_ticks_msec() + 3000
	while not test.call() and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(test.call(), what)


func _exited(app: Node) -> void:
	if not errors and not app._worker.is_started() and not app._starting:
		print("PASS Back quit with no running worker")


func _run() -> void:
	_fixture()
	var startup := load("res://ports/android_bundle.gd") as Script
	if not startup or not startup.can_instantiate():
		quit(2)
		return
	var args := OS.get_cmdline_user_args()
	# The headless display starts at 64x64 regardless of --resolution.
	root.size = Vector2i(int(args[0]), int(args[1]))
	root.content_scale_size = Vector2i(1280, int(args[2]))
	var aspect := root.content_scale_aspect
	var power := OS.low_processor_usage_mode
	var app: Node = startup.new()
	if "conflict" in args:
		var content := "user://content"
		_check(DirAccess.make_dir_absolute(content) == OK, "conflict fixture")
		var existing := content.path_join("existing.txt")
		var file := FileAccess.open(existing, FileAccess.WRITE)
		file.store_string("original")
		file.close()
		root.add_child(app)
		await _wait_until(func(): return app._view != null, "conflict handling")
		_check(app._action.text == "重试" and not app._offered, "blocked install")
		app._action.pressed.emit()
		_check(offsets.is_empty() and not app._busy(), "no network on conflict")
		_check(FileAccess.get_file_as_string(existing) == "original", "keep conflicting data")
		app.free()
		if not errors:
			print("PASS conflicting content left untouched")
		quit(1 if errors else 0)
		return
	root.add_child(app)
	await _wait_until(func(): return app._offered, "offline offer")
	await process_frame
	_check(not app._busy() and offsets.is_empty(), "no network before confirmation")
	_check(app._guide.text.contains("Wi-Fi") and app._action.text.begins_with("下载并安装"), "consent")
	for control: Control in [app._action, app._leave, app._bar, app._heading, app._guide, app._note]:
		var bounds := root.get_final_transform() * control.get_global_rect()
		_check(Rect2(Vector2.ZERO, root.size).encloses(bounds), "on-screen " + control.name)
		if control is Button:
			_check(bounds.size.y >= 48, "tap target")
	_check(not app._action.get_global_rect().intersects(app._leave.get_global_rect()), "separate actions")
	_check(app._amount(3660000000) == "3.66 GB", "decimal download size")
	if "space" in args:
		await _storage(startup, app)
		return
	if "fresh" in args:
		await _finish(startup, app, [0, 0])
		return
	if "back-idle" in args:
		app.tree_exited.connect(_exited.bind(app))
		app.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
		return
	app._action.pressed.emit()
	await _wait_until(func(): return app._worker.is_started() and app._bar.value > 0, "tap to start")
	if "back-active" in args:
		app.tree_exited.connect(_exited.bind(app))
		app.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
		return
	app._action.pressed.emit()
	await _wait_until(func(): return not app._busy(), "manual pause")
	_check(app._action.text == "继续" and not app._action.disabled, "continue after pause")
	if "back-paused" in args:
		app.tree_exited.connect(_exited.bind(app))
		app.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
		return
	mode = Mode.FAIL
	app._action.pressed.emit()
	await _wait_until(func(): return not app._busy(), "failure returned")
	_check(app._action.text == "重试" and app._note.text.contains("网络"), "network retry")
	mode = Mode.HOLD
	app._action.pressed.emit()
	await _wait_until(func(): return app._bar.value > 0, "retry")
	app.notification(Node.NOTIFICATION_APPLICATION_PAUSED)
	await _wait_until(func(): return not app._busy(), "backgrounding pauses")
	_check(app._action.text == "继续", "no active transfer in background")
	app._display_progress(3500000000, 7000000000, app.Step.VERIFY)
	_check(app._percent.text == "50%" and "校验" in app._caption.text, "64-bit verification")
	app._action.pressed.emit()
	await _wait_until(func(): return app._bar.value > 0, "active at shutdown")
	root.remove_child(app)
	app.free()
	_check(root.content_scale_aspect == aspect and OS.low_processor_usage_mode == power, "restore on close")
	mode = Mode.FAIL_SECOND
	app = startup.new()
	root.add_child(app)
	await _wait_until(func(): return app._offered, "resume after shutdown")
	_check(app._action.text == "继续安装" and offsets.size() == 4 and app._bar.value > 0, "partial offer")
	app._action.pressed.emit()
	await _wait_until(func(): return not app._busy(), "second download failed")
	_check(Install.status(app._content).completed == 1, "committed prefix")
	app.free()
	# Simulate process loss just after the first marker was committed.
	var committed := _cache(Install._plan().parts[0].sha256)
	var pending := _cache(Install._plan().parts[1].sha256)
	_write(committed, "stale")
	_write(pending, PREFIX.left(24))
	app = startup.new()
	root.add_child(app)
	await _wait_until(func(): return app._offered, "resume committed prefix")
	_check(app._action.text == "继续安装" and offsets.size() == 6, "no network on resume")
	_check(not FileAccess.file_exists(committed), "stale committed cache removed")
	_check(FileAccess.get_file_as_string(pending) == PREFIX.left(24), "uncommitted cache intact")
	await _finish(startup, app, [0, 24, 24, 24, 24, 0, 24])


func _blocked(app: Node, free_bytes: int) -> void:
	var calls := offsets.size()
	space_limits.append(free_bytes)
	app._action.pressed.emit()
	await _wait_until(func(): return not app._busy(), "storage check")
	_check(space_limits.is_empty() and offsets.size() == calls, "no fetch with %d free" % free_bytes)
	_check(app._action.text == "重试" and "空间" in app._note.text and "请勿清除" in app._note.text,
		"safe storage retry")


func _storage(startup: Script, app: Node) -> void:
	var plan := Install._plan()
	var first := _cache(plan.parts[0].sha256)
	var second := _cache(plan.parts[1].sha256)
	var reserve := 16 * Install.BLOCK
	var need := int(plan.parts[0].bytes) + int(plan.volumes[0][0][1]) + 8192 + reserve
	mode = Mode.FAIL
	await _blocked(app, 0)
	await _blocked(app, -1)
	await _blocked(app, need - 1)
	_check(not FileAccess.file_exists(first), "no partial created")
	if OS.get_name() != "Windows":
		var dir := DirAccess.open("user://")
		_check(dir.create_link(ProjectSettings.globalize_path(SAVE), ProjectSettings.globalize_path(first)) == OK,
			"cache link fixture")
		app._action.pressed.emit()
		await _wait_until(func(): return not app._busy(), "link rejected")
		_check(offsets.is_empty() and dir.is_link(first.get_file()) and "缓存" in app._note.text, "link untouched")
		_check(dir.remove(first.get_file()) == OK, "remove fixture link")
	_write(first, "x".repeat(int(plan.parts[0].bytes) + 1))
	await _blocked(app, need - 1)
	_write(first, PREFIX.left(24))
	await _blocked(app, need - 24 - 1)
	_check(FileAccess.get_file_as_string(first) == PREFIX.left(24), "partial intact")
	# Cancel while the native free-space query is pending.
	space_gate = Semaphore.new()
	space_limits.append(need - 24)
	app._action.pressed.emit()
	app._action.pressed.emit()
	space_gate.post()
	await _wait_until(func(): return not app._busy(), "cancel preflight")
	space_gate = null
	_check(offsets.is_empty() and app._action.text == "继续", "cancel before fetch")
	# Allow precisely the remaining cache bytes plus the signed payload and overhead.
	mode = Mode.OKAY
	space_limits.append(need - 24)
	space_limits.append(1)
	app._action.pressed.emit()
	await _wait_until(func(): return not app._busy(), "next part checks storage again")
	_check(offsets == [24] and Install.status(app._content).completed == 1 and "空间" in app._note.text,
		"first committed before second blocked")
	var path: String = plan.volumes[1][0][0]
	var full := PREFIX + path
	_write(second, full)
	await _blocked(app, reserve + 8192 + int(plan.volumes[1][0][1]) - 1)
	_check(FileAccess.get_file_as_string(second) == full, "complete cache intact")
	var staged := Install._stage(app._content, plan).path_join(path)
	_write(staged, "x".repeat(path.length()))
	await _blocked(app, reserve)
	_write(staged, path)
	await _blocked(app, reserve - 1)
	space_limits.append(reserve)
	await _finish(startup, app, [24, int(plan.parts[1].bytes)])


func _finish(startup: Script, app: Node, expected: Array) -> void:
	var aspect := app._prior_aspect as Window.ContentScaleAspect
	var power := bool(app._prior_power)
	mode = Mode.OKAY
	app._action.pressed.emit()
	await _wait_until(func(): return current_scene != null, "first title")
	_check(app._starting and current_scene.name == "Title" and Install.status(app._content).ready, "publication")
	_check(offsets == expected and worker_only, "one worker, byte resume and ordered parts")
	_check(Install.installed(app._content), "receipt and core checks")
	for part: Dictionary in Install._plan().parts:
		_check(not FileAccess.file_exists(_cache(part.sha256)), "cache cleared")
	_check(root.content_scale_aspect == aspect and OS.low_processor_usage_mode == power, "restore before title")
	app.free()
	# A crash after the final rename must not leave a full download behind.
	var link := _cache(Install._plan().parts[0].sha256)
	var orphan := _cache(Install._plan().parts[1].sha256)
	var dir := DirAccess.open("user://")
	if OS.get_name() != "Windows":
		_check(dir.create_link(ProjectSettings.globalize_path(SAVE), ProjectSettings.globalize_path(link)) == OK,
			"symlink fixture")
	_write(orphan, "stale")
	Install.release_plan()
	var reads := Install.plan_reads
	Paths._selected = ""
	mode = Mode.FAIL
	app = startup.new()
	root.add_child(app)
	await _wait_until(func(): return app._starting, "offline relaunch")
	_check(app._view == null and offsets == expected and not app._worker.is_started(), "no download on relaunch")
	_check(Install.plan_reads == reads, "offline startup did not parse the plan")
	_check(not FileAccess.file_exists(orphan), "offline startup removed final orphan")
	if OS.get_name() != "Windows":
		_check(dir.is_link(link.get_file()), "matching symlink left untouched")
	for path: String in _protected_files():
		_check(FileAccess.get_file_as_string(path) == "preserve", "unrelated file untouched")
	app.free()
	if not errors:
		var scenario := "one tap" if expected == [0, 0] else "pause, retry, background, shutdown, resume"
		print("PASS ", root.size, " ", "storage" if expected[0] == 24 else scenario, ", publish, offline")
	quit(1 if errors else 0)
