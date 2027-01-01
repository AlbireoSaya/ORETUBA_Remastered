extends Control

signal closed
signal saved(path: String)
signal hover_requested
signal down_requested

const Sheet = preload("res://system/sheet.gd")
const FX = preload("res://formal/ui/interface_audio.gd")
const UI = preload("res://system/system_ui.gd")
const H = preload("res://formal/ui/h12.gd")
const INK := H.INK
const RED := Color("#a64532")
const MUTED := H.MUTED
var hub
var _mode := 0
var _previous:Image
var _previous_name:=""
var _previous_domain:=""
var _previous_canvas:=false
var _story_canvas:=false
var _last_button:Button
var _showing_last:=false
var _toggle:Button
var _frames: Array[Image] = []
var _pictures_directory: Callable = func() -> String:
	if OS.has_feature("ios"):
		return OS.get_user_data_dir().path_join("Screenshots")
	return OS.get_system_dir(OS.SYSTEM_DIR_PICTURES)
var _frame: Image
var _sheet: Control
var _enlarged: ColorRect
var _preview_button: Button
var _mat: Panel
var _sample: TextureRect
var _large_sample: TextureRect
var _dimensions: Label
var _status: Label
var _attempt := 0
var _original: Dictionary = {}
var _export_button: Button


func _ready() -> void:
	z_index = 30
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	focus_mode = FOCUS_CLICK
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	hide()


func _mask(node: Control) -> void:
	if not _original.has(node):
		_original[node] = node.modulate
	node.modulate.a = 0


func _restore() -> void:
	for node: Control in _original:
		if is_instance_valid(node):
			node.modulate = _original[node]
	_original.clear()


func _story_has_margins() -> bool:
	var canvas := get_window().get_node_or_null("H12Canvas") as CanvasLayer
	return canvas != null and canvas.visible and get_window().content_scale_aspect != Window.CONTENT_SCALE_ASPECT_IGNORE


func present_story(frame: Image, host: Control) -> void:
	# Capture the paused live stage in three real renders. Modulation avoids
	# changing the visibility signals used by the original presentation.
	_attempt += 1
	var ticket := _attempt
	_frames = [frame]
	_story_canvas = _story_has_margins()
	for child in host._story.get_children():
		if child is Control and child != host._dialogue:
			_mask(child)
	for child in host._dialogue.get_children():
		if child is BaseButton or child == host._ui.actions:
			_mask(child)
	for pass_index in 2:
		if pass_index == 1:
			_mask(host._story)
		await RenderingServer.frame_post_draw
		if ticket != _attempt or host._overlay != self:
			_restore()
			return
		var current := get_viewport().get_texture().get_image()
		_frames.append(current if current != null and not current.is_empty() else null)
	_restore()
	_present_frames()


func present(frame: Image) -> void:
	_story_canvas=false
	_frames = [frame]
	_present_frames()


func _present_frames() -> void:
	if _sheet == null:
		_build_sheet()
		_build_enlarged()
	_mode=0
	_showing_last=false
	_toggle.disabled=_frames.size()<3 or _frames[2]==null
	if _previous_domain!=_domain():_previous=null
	_last_button.visible=_previous!=null
	_refresh()
	_sheet.show()
	show()
	grab_focus()
	H.fade_in(_sheet)


func close() -> void:
	_attempt += 1
	_restore()
	_frames.clear()
	if _sheet != null:
		_export_button.disabled = false
		_enlarged.hide()
		_sample.texture = null
		_large_sample.texture = null
	_frame = null
	hide()


func cancel() -> void:
	if _enlarged != null and _enlarged.visible:
		_close_enlarged()
	else:
		closed.emit()


func _build_sheet() -> void:
	_sheet = Control.new()
	_sheet.name = "Sheet"
	add_child(_sheet)
	_sheet.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	H.paper(_sheet)
	if hub!=null:hub.ui.mount_progress_button(_sheet)
	var help := func() -> void:
		if hub != null:
			hub.help_page("capture")
	H.heading(_sheet,"截图预览","Screenshot",help,cancel).get_node("Back").hide()
	_button(_sheet,"Close","返回",Rect2(1132,28,99,44),cancel,"flat").icon=H.icon("back",20)
	_mat = Panel.new()
	_mat.mouse_filter = MOUSE_FILTER_IGNORE
	_sheet.add_child(_mat)
	_mat.add_theme_stylebox_override("panel",H.box(Color.WHITE,H.RULE,1,8,12))
	_sample = _picture(_sheet,"Sample",Rect2())
	_preview_button = _button(_sheet,"Preview","",Rect2(),_open_enlarged,"flat")
	_preview_button.tooltip_text="放大预览"
	_preview_button.accessibility_name="放大预览"
	for state in ["normal","hover","pressed","hover_pressed"]:
		_preview_button.add_theme_stylebox_override(state,StyleBoxEmpty.new())
	_dimensions=H.label(_sheet,"",Rect2(49,873,540,25),15,MUTED,"sans")
	_status=H.label(_sheet,"",Rect2(49,898,580,49),17,MUTED,"sans")
	_status.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	_last_button=_button(_sheet,"Previous","上次截图",Rect2(730,891,148,48),_toggle_last,"flat")
	_last_button.icon=H.icon("gallery",19)
	_toggle=_button(_sheet,"Dialogue","隐藏对白",Rect2(889,891,148,48),_toggle_dialogue,"flat")
	_toggle.icon=H.icon("hide",20)
	_export_button=_button(_sheet,"Export","保存截图",Rect2(1050,891,181,48),_export,"dark")
	_export_button.icon=H.icon("camera",21)

func _domain()->String:
	if hub==null:return ""
	return str([hub.host.settings_path(),hub.host.all_ages_enabled()])

func _toggle_last()->void:
	if _previous==null or _previous_domain!=_domain():return
	_showing_last=not _showing_last
	_refresh()

func _toggle_dialogue()->void:
	if _frames.size()<3 or _frames[2]==null:return
	_mode=0 if _mode==2 else 2
	_showing_last=false
	_refresh()

static func preview_region(extent:Vector2i) -> Rect2i:
	# The game canvas is always centered. Never infer its limits from dark scene pixels.
	var h:=minf(extent.y,extent.x*.75)
	var inner:=Vector2i(roundi(h*4./3.),roundi(h))
	return Rect2i((extent-inner)/2,inner)

func _refresh() -> void:
	_frame=_previous if _showing_last else _frames[_mode]
	if _frame==null:return
	_toggle.text="显示对白" if _mode==2 else "隐藏对白"
	_toggle.disabled=_showing_last or _frames.size()<3 or _frames[2]==null
	_last_button.text="当前截图" if _showing_last else "上次截图"
	var texture:Texture2D=ImageTexture.create_from_image(_frame)
	var crop:=_previous_canvas if _showing_last else _story_canvas
	if crop:
		var part:=AtlasTexture.new()
		part.atlas=texture
		part.region=Rect2(preview_region(_frame.get_size()))
		part.filter_clip=true
		texture=part
	_sample.texture=texture
	_large_sample.texture=texture
	# Fit the actual photo, including older captures made at another ratio.
	# Keep the paper border and the click target together at every size.
	var source := texture.get_size()
	var fitted := source * minf(1184.0 / source.x, 714.0 / source.y)
	var photo := Rect2(Vector2(640,482) - fitted * 0.5, fitted)
	_sample.position = photo.position
	_sample.size = photo.size
	for card: Control in [_mat, _preview_button]:
		card.position = photo.position - Vector2(6,6)
		card.size = photo.size + Vector2(12,12)
	_layout_preview()
	_dimensions.text="%d × %d　·　PNG"%[_frame.get_width(),_frame.get_height()]
	_status.text=_previous_name if _showing_last else "保存至 "+_pictures_folder_label()
	_status.tooltip_text=_previous_name if _showing_last else ""
	_status.add_theme_color_override("font_color",MUTED)
	_export_button.text="保存截图"

func _build_enlarged() -> void:
	_enlarged = ColorRect.new()
	_enlarged.color = Color("#132a41fa")
	_enlarged.name = "Enlarged"
	add_child(_enlarged)
	H.Frame.fill(_enlarged)
	_large_sample = _picture(_enlarged,"Image",Rect2(47,31,1186,898))
	var back := _button(_enlarged,"Back","",Rect2(1170,44,52,52),_close_enlarged,"dark")
	back.icon = H.icon("close")
	back.tooltip_text = "返回截图"
	back.accessibility_name = back.tooltip_text
	_enlarged.resized.connect(_layout_preview)
	_layout_preview()
	_enlarged.hide()


func _layout_preview() -> void:
	# Center with fractional design units. The standard 1920 x 1080
	# capture then returns pixel-for-pixel to a 1920 x 1080 window.
	var extent := _enlarged.size
	if _large_sample.texture != null:
		var source := _large_sample.texture.get_size()
		var scale_factor := minf(extent.x / source.x, extent.y / source.y)
		_large_sample.stretch_mode = TextureRect.STRETCH_SCALE
		_large_sample.size = source * scale_factor
		_large_sample.position = (extent - _large_sample.size) * 0.5
	_enlarged.get_node("Back").position = Vector2(extent.x - 80.0,28.0)


func _open_enlarged() -> void:
	_sheet.hide()
	_enlarged.show()
	_enlarged.get_node("Back").grab_focus()


func _close_enlarged() -> void:
	_enlarged.hide()
	_sheet.show()
	_preview_button.grab_focus()


func _pictures_folder_label() -> String:
	if OS.has_feature("android"):
		return "所选位置"
	if OS.has_feature("ios"):
		return "「文件」中的 Screenshots 文件夹"
	return "Windows 默认图片文件夹" if OS.get_name() == "Windows" else "系统默认图片文件夹"


func _export() -> void:
	if _frame == null or _export_button.disabled:
		return
	var date := Time.get_datetime_string_from_system().replace(":", "")
	if OS.has_feature("android"):
		# ACTION_CREATE_DOCUMENT grants a URI for a single image without
		# blanket access to the player's pictures or external storage.
		_export_button.disabled = true
		var callback := _document_chosen.bind(_attempt, _frame, _domain())
		if not DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE) or \
				DisplayServer.file_dialog_show("保存截图", "", "我们没有翅膀-%s.png" % date, false,
				DisplayServer.FILE_DIALOG_MODE_SAVE_FILE, PackedStringArray(["*.png;PNG;image/png"]), callback) != OK:
			_export_button.disabled = false
			_export_failed()
		return
	var directory: String = _pictures_directory.call()
	if directory.is_empty() or not directory.is_absolute_path():
		_export_failed()
		return
	if DirAccess.make_dir_recursive_absolute(directory) != OK or not DirAccess.dir_exists_absolute(directory):
		_export_failed()
		return
	var bytes := _frame.save_png_to_buffer()
	if bytes.is_empty():
		_export_failed()
		return

	var crypto := Crypto.new()
	var path := directory.path_join("我们没有翅膀-%s-%s.png" % [date, crypto.generate_random_bytes(8).hex_encode()])
	while FileAccess.file_exists(path) or DirAccess.dir_exists_absolute(path):
		path = directory.path_join("我们没有翅膀-%s-%s.png" % [date, crypto.generate_random_bytes(8).hex_encode()])
	if not _write_png(path, bytes):
		_export_failed()
		return
	_saved(path)


func _document_chosen(ok: bool, paths: PackedStringArray, _filter: int, ticket: int, frame: Image, domain: String) -> void:
	if ticket != _attempt:
		return
	_export_button.disabled = false
	if not ok or not is_visible_in_tree() or frame != _frame or domain != _domain():
		return
	if paths.size() != 1 or not paths[0].begins_with("content://"):
		_export_failed()
		return
	var bytes := frame.save_png_to_buffer()
	if bytes.is_empty() or not _write_png(paths[0], bytes):
		_export_failed()
		return
	_saved(paths[0])


func _saved(path: String) -> void:
	_previous=_frame
	if not _showing_last:_previous_canvas=_story_canvas
	_previous_domain=_domain()
	_previous_name="已保存至所选位置" if path.begins_with("content://") else path
	_last_button.show()
	_status.text = "已保存至 %s" % _pictures_folder_label()
	_status.tooltip_text = path
	_export_button.text = "再次保存"
	_status.add_theme_color_override("font_color", INK)
	if hub != null:
		FX.cue("save")
		hub.ui._show_feedback("截图完成",false,["截图完成","已保存至" + _pictures_folder_label(),"camera"])
	saved.emit(path)


func _write_png(path: String, bytes: PackedByteArray) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	var written := file.store_buffer(bytes)
	file.flush()
	# A document provider can accept a short write without setting an error.
	written = written and file.get_error() == OK and file.get_position() == bytes.size()
	file.close()
	if not written and not path.begins_with("content://"):
		# Remove only the incomplete file opened by this export.
		DirAccess.remove_absolute(path)
	return written


func _export_failed() -> void:
	_status.text = "截图保存失败，请检查目标位置能否写入"
	_export_button.text = "重试"
	_status.add_theme_color_override("font_color", RED)
	if hub != null and hub.host._overlay == self:
		hub.ui.feedback.hide()
		FX.cue("issue")
		var ticket := _attempt
		Sheet.issue(self,"截图未能保存","未能将图片写入目标位置。","预览已保留。请检查可用空间和文件夹权限。","camera","重试保存",func() -> void:
			if ticket == _attempt and hub.host._overlay == self and _frame != null:
				_export())


func _picture(parent: Control, node_name: String, bounds: Rect2) -> TextureRect:
	var image := TextureRect.new()
	image.name = node_name
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	image.texture_filter = TEXTURE_FILTER_LINEAR
	_place(parent, image, bounds)
	return image


func _button(parent: Control,node_name: String,caption: String,bounds: Rect2,action: Callable,kind := "normal") -> Button:
	var button := Button.new()
	button.name = node_name
	button.text = caption
	H.button(button,kind,19)
	UI.wire_feedback(button,hover_requested.emit,down_requested.emit)
	_place(parent,button,bounds,MOUSE_FILTER_STOP)
	button.pressed.connect(action)
	return button


func _place(parent: Control, child: Control, bounds: Rect2, filter := MOUSE_FILTER_IGNORE) -> void:
	child.mouse_filter = filter
	child.position = bounds.position
	child.size = bounds.size
	parent.add_child(child)
