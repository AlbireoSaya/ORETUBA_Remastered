extends Node
## H r12 audio.js. Native UI only. The mixer owns Master and FormalInterface.
signal audition_changed(key: String)
const BUS := &"FormalInterface"
# Derived from hover.wav, with its own player. It is not a new audition entry.
const SETTINGS_TAB := "settings_tab"
const TONES := {
	"hover":"指针掠过", "ok":"确认选择", "back":"返回", "choice":"剧情选择",
	"page":"翻页", "paper":"展开页面", "close":"关闭页面", "stamp":"确认解锁",
	"guide":"攻略轮盘", "save":"存档完成", "gain":"内容解锁", "issue":"操作提醒",
	"finish":"个人通关", "all":"全通纪念"
}
# Logical cue -> existing UI recording, pitch, gain in dB. Audition uses the
# same players. Missing sources stay silent instead of reviving the old swish.
const SOFT := {
	"hover": ["hover", 0.59, -10.0],
	"page": ["hover", 0.71, -5.0],
	"ok": ["stamp", 0.97, -17.5],
	"paper": ["back", 1.17, -10.0],
	"close": ["hover", 0.48, -6.0],
	SETTINGS_TAB: ["hover", 0.83, -3.0],
}
const NAVIGATION := ["hover", "page", "ok", "paper", "close", "back", "guide", "choice", SETTINGS_TAB]
static var _live
var _host: Node
var _bank := {}
var _last_hover := -1000
var _pointer := Vector2.INF
var _last_motion := -1000
var _action_frame := -1
var _mount_frame := Engine.get_process_frames()
var _last_click := Time.get_ticks_msec()
var _manual_frame := -1
var _played := {}
var _solo := ""
var _quiet := false

static func install(ui: Node, host: Node) -> void:
	if is_instance_valid(_live) and _live._host == host:
		return
	var index := AudioServer.get_bus_index(BUS)
	if index >= 0 and AudioServer.get_bus_send(index).is_empty():
		AudioServer.set_bus_send(index, &"Master")
	var fx = new()
	fx.name = "InterfaceAudio"
	fx.process_mode = Node.PROCESS_MODE_ALWAYS
	fx._host = host
	ui.add_child(fx)
	_live = fx
	host.get_tree().node_added.connect(fx._wire)
	for button in host.find_children("*", "BaseButton", true, false):
		fx._wire(button)

func _exit_tree() -> void:
	if self == _live:
		_live = null

func _wire(item: Node) -> void:
	if not item is BaseButton or not _host.is_ancestor_of(item):
		return
	var button := item as BaseButton
	var hover := _hover.bind(button)
	if not button.mouse_entered.is_connected(hover):
		button.mouse_entered.connect(hover)
		button.pressed.connect(_press.bind(button))

func _input(event: InputEvent) -> void:
	# Replacing a grid or restoring keyboard focus can put a fresh control
	# under a stationary cursor. Only an actual pointer move arms hover.
	if event is InputEventMouseMotion and event.position != _pointer:
		_pointer = event.position
		_last_motion = Time.get_ticks_msec()

func _hover(button: BaseButton) -> void:
	if button.disabled or not button.is_visible_in_tree() or not button.can_process():
		return
	var item: Node = button
	while item != null and item != _host:
		if item.get_meta("ui_no_hover", false):
			return
		item = item.get_parent()
	# Godot can emit mouse_entered before _input sees this motion event.
	_play.call_deferred("hover")

func _press(button: BaseButton) -> void:
	# Button handlers may already have replaced the page or removed the control.
	_last_click = Time.get_ticks_msec()
	var key := str(button.get_meta("ui_tone", ""))
	if key.is_empty():
		key = _default_tone(button)
	if key != "silent":
		_auto.call_deferred(key, Engine.get_process_frames())

func _default_tone(button: BaseButton) -> String:
	# Dialogue forwards replay to a hidden legacy button with no visible label.
	if button.name == &"Replay" and not button.visible:
		return "silent"
	var label: String = (button.text if button is Button else "").strip_edges()
	if label.is_empty():
		label = button.tooltip_text.strip_edges()
	if label.is_empty():
		label = str(button.name)
	if label in ["返回", "返回标题", "返回游戏", "返回上页", "Back"] or label.begins_with("返回"):
		return "back"
	if label in ["关闭", "收起菜单", "取消", "否", "知道了", "Close", "Cancel", "×"]:
		return "close"
	if label in ["上页", "下页", "较早", "较新", "上一个已达选项", "下一个已达选项", "上一页", "下一页", "上一张", "下一张", "上一组", "下一组", "目录", "Prev", "Next", "换一张"] or "换照片" in label:
		return "page"
	if label in ["攻略", "攻略轮盘", "剧情攻略", "攻略指引"]:
		return "guide"
	if label in ["重听", "重听此句", "静音", "已静音", "全体静音", "全部开启", "开启音效", "全屏", "隐藏", "隐藏对话框", "隐藏界面", "重播语音", "播放语音", "语音回放"] or label.begins_with("试听"):
		return "silent"
	if label in ["设置", "系统设置", "角色语音设置", "鉴赏模式", "选择篇目", "本页帮助", "历史", "台词日志", "存档", "读档", "读取存档", "流程图", "鉴赏", "历史记录", "帮助", "游戏说明", "快捷菜单", "继续游戏"]:
		return "paper"
	return "ok"

func _auto(key: String, frame: int) -> void:
	if _manual_frame < frame:
		_play(key)

static func cue(key: String) -> void:
	if not is_instance_valid(_live):
		return
	if key == "hover":
		_live._play.call_deferred(key)
		return
	_live._manual_frame = Engine.get_process_frames()
	_live._last_click = Time.get_ticks_msec()
	_live._play(key)

static func sync_mix() -> void:
	if is_instance_valid(_live) and not _live._audible():
		_live._stop()

static func audition(key: String) -> bool:
	if not is_instance_valid(_live) or not TONES.has(key):
		return false
	var same: bool = _live._solo == key
	_live._stop()
	if same:
		return true
	return _live._play(key, true)

static func stop_audition() -> void:
	if is_instance_valid(_live) and not _live._solo.is_empty():
		_live._stop()

func _audible() -> bool:
	if _quiet:
		return false
	for bus: StringName in [&"Master", BUS]:
		var idx := AudioServer.get_bus_index(bus)
		if idx < 0 or AudioServer.is_bus_mute(idx) or AudioServer.get_bus_volume_db(idx) <= -80.0:
			return false
	return true

func _cut(p: AudioStreamPlayer) -> void:
	# A long WAV can be started and cancelled before the next mixer block.
	# Retire its playback as well as its player so a rapid unmute cannot revive it.
	if p.playing:
		var current := p.get_stream_playback()
		p.stop()
		if current != null:
			AudioServer.lock()
			current.stop()
			AudioServer.unlock()

func _stop() -> void:
	for p: AudioStreamPlayer in _bank.values():
		_cut(p)
	_finished(_solo)

func _finished(key: String) -> void:
	if key == _solo and not key.is_empty():
		_solo = ""
		audition_changed.emit("")

func _play(key: String, solo := false) -> bool:
	if (key != SETTINGS_TAB and not TONES.has(key)) or not _audible():
		return false
	if key == "hover" and not solo:
		var now := Time.get_ticks_msec()
		if (Engine.get_process_frames() == _mount_frame or now - _last_motion > 80
				or now - _last_hover < 175 or now - _last_click < 210
				or not _solo.is_empty() or Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)):
			return false
		for player: AudioStreamPlayer in _bank.values():
			if player.playing:
				return false
		_last_hover = now
		_last_motion = -1000
	elif not _solo.is_empty():
		_stop()
	if not solo and _played.get(key, -1) == Engine.get_process_frames():
		return false
	if not solo and key in NAVIGATION and _action_frame == Engine.get_process_frames():
		return false
	if key not in ["hover", "paper", "stamp"]:
		for fanfare: String in ["finish", "all"]:
			if fanfare != key and _bank.has(fanfare):
				_cut(_bank[fanfare])
	if not _bank.has(key):
		var voice: Array = SOFT.get(key, [key, 1.0, 0.0])
		var path := "res://assets/h12_audio/%s.wav" % voice[0]
		var stream: AudioStreamWAV
		if ResourceLoader.exists(path, "AudioStream"):
			stream = load(path) as AudioStreamWAV
		elif OS.has_feature("editor") and FileAccess.file_exists(path):
			stream = AudioStreamWAV.load_from_file(path)
		if stream == null:
			return false
		var p := AudioStreamPlayer.new()
		p.name = key.capitalize()
		p.stream = stream
		p.bus = BUS
		p.pitch_scale = voice[1]
		p.volume_db = voice[2]
		add_child(p)
		p.finished.connect(_finished.bind(key))
		_bank[key] = p
	if key != "hover" and not solo:
		# Manual cues and automatic button presses share one navigation voice.
		# Keep the separate notification and completion channels intact.
		for previous: String in NAVIGATION:
			if _bank.has(previous):
				_cut(_bank[previous])
		_last_motion = -1000
		if key in NAVIGATION:
			_action_frame = Engine.get_process_frames()
	_played[key] = Engine.get_process_frames()
	_bank[key].play()
	if solo:
		_solo = key
		audition_changed.emit(key)
	return true
