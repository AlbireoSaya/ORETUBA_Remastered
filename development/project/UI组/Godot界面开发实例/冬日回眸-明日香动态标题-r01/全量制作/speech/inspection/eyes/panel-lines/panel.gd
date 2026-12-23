extends RefCounted
# WINGS-SPEECH-03 在正常鉴赏页取原生窗口。只发送菜单键及推进真实时钟。
# 120 表示程序时间采样分母，与显示器刷新、实机耗时和听觉验收无关。
const NAMES := ["hiy07c", "ban01", "bok01", "kob04j", "har02g", "hiy05g", "asu07d", "miy03d"]
const DT := 1.0 / 120.0
var host: SceneTree
var reader: RefCounted
var log_file: FileAccess
var failures := []
var screens := 0
var targets := []
var stills := []
var row: Dictionary
var track: Dictionary
var levels: Array
var names := {}
var held := ""

func require(value: bool, why: String) -> void:
	if not value and failures.size() < 24:
		failures.append(why)

func expected_lid(age: float) -> float:
	if age <= 0.0 or age >= 0.42:
		return 0.0
	if age <= 0.182:
		return smoothstep(0.0, 0.126, age)
	var u := (age - 0.182) / 0.238
	return (1.0 - smoothstep(0.0, 1.0, u)) * (1.0 - 0.40 * u * u)

func sample(branch: String, step: int, tick: int, age: float, paused := false, source := false, full_stamp := false) -> void:
	await host._frames(1)
	var now: Dictionary = host.state()
	var stage: Dictionary = now.stage
	var eye_face: Dictionary = stage.get("face", {})
	var sound: Dictionary = now.audio
	var t := float(tick) * DT
	var actual := float(eye_face.get("blink", 0.0))
	var wanted := expected_lid(age)
	var p := t * float(track.hz)
	var amp := lerpf(float(levels[floori(p)]), float(levels[ceili(p)]), p - floorf(p))
	var tag := "%s %s %d" % [row.id, branch, step]
	var ok: bool = now.tab == "portraits" and not now.full and not now.auto and now.id == row.id and stage.id == row.id
	ok = ok and now.paused == paused and now.original == source and now.voice and not stage.wire and stage.ready
	ok = ok and not stage.pose_pending and stage.expression_mix >= 0.999 and stage.mode == ("static" if source else "dynamic")
	ok = ok and absf(float(now.t) - t) < 0.00001 and absf(float(stage.t) - t) < 0.00001
	ok = ok and sound.enabled and sound.available and sound.active and sound.character_id == row.actor_id and sound.voice_id == track.voice_id
	ok = ok and absf(float(sound.elapsed) - t) < 0.00001 and absf(float(sound.mouth) - amp) < 0.0001
	ok = ok and (not sound.playing if paused else sound.playing)
	if not source:
		ok = ok and int(eye_face.get("blink_eyes", 0)) > 0 and absf(float(stage.mouth) - amp) < 0.0001
	require(ok, "Panel or voice " + tag)
	require(absf(actual - wanted) < 0.00005, "Blink " + tag + " got " + str(actual))
	var im: Image = host.root.get_texture().get_image()
	require(im.get_size() == Vector2i(1080, 810), "Window " + tag)
	var eye: Dictionary = reader.inspect(host, host.stage, row, t, stage, im)
	require(eye.ok and eye.available and eye.ready and not eye.get("clipped", true), "RGB " + tag)
	if not eye.available:
		return
	var screen := Rect2i(eye.roi[0], eye.roi[1], eye.roi[2], eye.roi[3])
	require(Rect2i(285, 87, 774, 581).encloses(screen), "Outside portrait panel " + tag)
	var tile := im.get_region(screen)
	tile.convert(Image.FORMAT_RGB8)
	var hasher := HashingContext.new()
	hasher.start(HashingContext.HASH_SHA256)
	hasher.update(tile.get_data())
	var sha := hasher.finish().hex_encode()
	if branch == "paused_b":
		held = sha
	if branch == "held_b":
		require(sha == held, "B did not stay closed " + tag)
	var item := {"id":row.id, "t":t, "tick120":tick, "branch":branch, "step":step, "age":age,
		"blink":actual, "expected":wanted, "expected_amp":amp, "paused":paused, "original":source, "ok":ok,
		"eyes":eye, "eye_sha256":sha, "face":eye_face, "mode":stage.mode, "ready":stage.ready, "audio":sound,
		"sha256":eye.sha256, "recipe_id":eye.recipe_id, "parts":eye.parts, "size":eye.source_size, "line":screens+1}
	if full_stamp:
		var name := "panel-%s-%s" % [str(row.id).get_slice(":", 1), branch]
		host.snap(name, {"id":row.id, "line":screens+1, "time":t, "branch":branch, "roi":eye.roi, "eye_sha256":sha, "blink":actual}, im)
		item.window = name + ".png"
		stills.append(name)
	names[branch] = int(names.get(branch, 0)) + 1
	log_file.store_line(JSON.stringify(item))
	screens += 1

func replay_to(end_tick: int) -> void:
	await host.key(KEY_R)
	# The first frame after replay keeps the original zero time.
	for ignored in end_tick + 1:
		host.main._process(DT)
	await host._frames(2)

func test_entry(id: String, voices: Dictionary) -> void:
	row = host.rows[id]
	track = voices[row.actor_id]
	levels = JSON.parse_string(FileAccess.get_file_as_string(track.curve))
	require(track.duration > 1.56 and track.hz == 100.0 and levels.size() > 157, "Voice length " + id)
	require(row.eligible and host.main.gallery_choose(id), "Pick " + id)
	if not failures.is_empty():
		return
	for ignored in 20:
		host.main._process(1.0 / 60.0)
	await host._frames(2)
	reader.prepare(host, host.stage, row)
	targets.append(id)
	await replay_to(92)
	await host.key(KEY_F2)
	await sample("source", 0, 92, -1.0, false, true)
	await host.key(KEY_F2)
	for tick in range(92, 151):
		if tick != 92:
			host.main._process(DT)
		await sample("natural", tick, tick, tick * DT - 0.8, false, false, tick == 104)
		if not failures.is_empty():
			return
	await host.key(KEY_F4)
	await sample("paused_open", 0, 150, -1.0, true)
	await host.key(KEY_B)
	await sample("paused_b", 0, 150, 0.154, true, false, true)
	for ignored in 4:
		host.main._process(DT)
	await sample("held_b", 4, 150, 0.154, true)
	await host.key(KEY_F4)
	for elapsed in range(1, 37):
		host.main._process(DT)
		await sample("resume_b", elapsed, 150 + elapsed, 0.154 + elapsed * DT)
		if not failures.is_empty():
			return
	await replay_to(30)
	await sample("live_open", 0, 30, -1.0)
	await host.key(KEY_B)
	for elapsed in range(56):
		if elapsed > 0:
			host.main._process(DT)
		await sample("live_b", elapsed, 30 + elapsed, elapsed * DT)
		if not failures.is_empty():
			return
	log_file.flush()

func run(tree: SceneTree) -> Dictionary:
	host = tree
	var out_dir := str(host.get("out"))
	var log_path := out_dir + "/panel.jsonl"
	var rgb_path := out_dir + "/eyes.rgb"
	require(not FileAccess.file_exists(log_path) and not FileAccess.file_exists(rgb_path), "Output exists")
	require(host.root.size == Vector2i(1080, 810) and AudioServer.get_driver_name() == "Dummy", "Window or driver")
	if not failures.is_empty():
		return {"ok":false, "failures":failures}
	reader = host.external("../inspection/eyes/inspector.gd")
	if not reader:
		return {"ok":false, "failures":["RGB reader"]}
	log_file = FileAccess.open(log_path, FileAccess.WRITE)
	if not log_file:
		return {"ok":false, "failures":["Open log"]}
	var voices: Dictionary = host.data("voices/index.json")
	for name: String in NAMES:
		await test_entry("portrait:" + name, voices)
		if not failures.is_empty():
			break
	log_file.close()
	reader.finish()
	require(targets.size() == 8 and screens == 8 * 156 and stills.size() == 16, "Incomplete panel sequence")
	return {"ok":failures.is_empty(), "failures":failures, "items":targets, "panel":[285,87,774,581],
		"screens":screens, "denominator":120, "stills":stills, "branches":names, "marks":FileAccess.get_sha256(log_path),
		"rgb":FileAccess.get_sha256(rgb_path) if FileAccess.file_exists(rgb_path) else ""}
