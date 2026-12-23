extends Control

signal closed
signal saved(path: String)
signal hover_requested
signal down_requested

const Sheet = preload("res://system/sheet.gd")
const FX = preload("res://formal/ui/interface_audio.gd")
const Postmark = preload("res://system/postmark.gd")
const UI = preload("res://system/system_ui.gd")
const H = preload("res://formal/ui/h12.gd")
const INK := Color("#213f60")
const RED := Color("#ad3746")
const MUTED := Color("#536d82")
var hub
var _mode := 0
var _style := 0
var _modes: Array[Button] = []
var _styles: Array[Button] = []
var _frames: Array[Image] = []
var _pictures_directory: Callable = func() -> String: return OS.get_system_dir(OS.SYSTEM_DIR_PICTURES)
var _frame: Image
var _sheet: Control
var _enlarged: ColorRect
var _preview_button: Button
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


func present_story(frame: Image, host: Control) -> void:
	# Capture the paused live stage in three real renders. Modulation avoids
	# changing the visibility signals used by the original presentation.
	_attempt += 1
	var ticket := _attempt
	_frames = [frame]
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
	_frames = [frame]
	_present_frames()


func _present_frames() -> void:
	if _sheet == null:
		_build_sheet()
		_build_enlarged()
	for i in _modes.size():
		_modes[i].disabled = i >= _frames.size() or _frames[i] == null
	if _modes[_mode].disabled:
		_mode = 0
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
	var help := func() -> void:
		if hub != null:
			hub.help_page("capture")
	H.heading(_sheet,"截图","Snapshot",help,cancel).get_node("Back").hide()
	_button(_sheet,"Close","返回",Rect2(1125,46,101,48),cancel,"flat").icon = H.icon("back")
	var mat := Panel.new()
	_sheet.add_child(mat)
	mat.add_theme_stylebox_override("panel",H.box(Color.WHITE,H.RULE,1,1,13))
	H.rect(mat,49,158,892,669)
	_sample = _picture(_sheet,"Sample",Rect2(56,165,878,655))
	_dimensions = H.label(_sheet,"",Rect2(755,878,192,46),16,MUTED,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	UI.rule(_sheet,Vector2(968,161),Vector2(968,825))
	for i in 2:
		var y := 151+242*i
		H.label(_sheet,["画面内容","截图风格"][i],Rect2(990,y,241,50),22,RED,"hui",HORIZONTAL_ALIGNMENT_CENTER,2)
		UI.rule(_sheet,Vector2(990,y+26),Vector2(1049,y+26))
		UI.rule(_sheet,Vector2(1172,y+26),Vector2(1231,y+26))
	for i in 3:
		var mode_button := _button(_sheet,"Mode%d" % i,["完整画面","保留对白","纯净画面"][i],Rect2(990,206+i*63,241,56),_select_mode.bind(i),"tab")
		mode_button.toggle_mode = true
		UI.nav(mode_button)
		_modes.append(mode_button)
		var style_button := _button(_sheet,"Style%d" % i,["无效果","航空明信片","梗图"][i],Rect2(990,448+i*63,241,56),_select_style.bind(i),"tab")
		style_button.toggle_mode = true
		style_button.disabled = i == 2
		if i == 2:
			style_button.tooltip_text = "暂未开放"
		UI.nav(style_button)
		_styles.append(style_button)
	H.pic(_sheet,H.icon("camera",21),Rect2(49,890,21,21),MUTED)
	H.pic(_sheet,Postmark.stamp(),Rect2(1033,669,153,153),Color(1,1,1,0.64))
	_status = H.label(_sheet,"",Rect2(81,866,670,65),19,MUTED,"sans")
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_preview_button = _button(_sheet,"Preview","预览",Rect2(981,878,119,46),_open_enlarged)
	_preview_button.icon = H.icon("full")
	_export_button = _button(_sheet,"Export","截图",Rect2(1111,878,120,46),_export,"red")
	_export_button.icon = H.icon("camera")


func _select_mode(index: int) -> void:
	if not _modes[index].disabled:
		_mode = index
		_refresh()


func _select_style(index: int) -> void:
	if index < 2:
		_style = index
		_refresh()


func _refresh() -> void:
	for i in 3:
		_modes[i].set_pressed_no_signal(_mode == i)
		_modes[i].icon = H.icon("check" if i == _mode else "gallery")
		_styles[i].set_pressed_no_signal(_style == i)
		_styles[i].icon = H.icon("check" if i == _style else "camera")
	_frame = _frames[_mode] if _style == 0 else postcard(_frames[_mode])
	var texture := ImageTexture.create_from_image(_frame)
	_sample.texture = texture
	_large_sample.texture = texture
	_sample.pivot_offset = _sample.size*0.5
	_large_sample.pivot_offset = _large_sample.size*0.5
	_sample.rotation_degrees = 1.0 if _style == 1 else 0.0
	_large_sample.rotation_degrees = _sample.rotation_degrees
	_dimensions.text = "%d × %d" % [_frame.get_width(),_frame.get_height()]
	_status.text = "保存至 %s　·　PNG" % _pictures_folder_label()
	_status.add_theme_color_override("font_color",MUTED)
	_export_button.text = "截图"


static func postcard(source: Image) -> Image:
	# Compose once from the captured frame, with no cumulative losses on switching.
	var inner := source.duplicate() as Image
	inner.convert(Image.FORMAT_RGBA8)
	var pad := maxi(10,roundi(source.get_width()*0.018))
	var extent := Vector2i(source.get_width()+2*pad,source.get_height()+5*pad)
	var page := Image.create_empty(extent.x,extent.y,false,Image.FORMAT_RGBA8)
	page.fill(Color.WHITE)
	page.blit_rect(inner,Rect2i(Vector2i.ZERO,source.get_size()),Vector2i(pad,pad))
	var seal := Postmark.stamp().get_image()
	seal.resize(9*pad,9*pad,Image.INTERPOLATE_LANCZOS)
	page.blend_rect(seal,Rect2i(Vector2i.ZERO,seal.get_size()),Vector2i(extent.x-10*pad,pad))
	var imprint := Postmark.caption().get_image()
	var h := 3*pad
	imprint.resize(roundi(float(h)*imprint.get_width()/imprint.get_height()),h,Image.INTERPOLATE_LANCZOS)
	page.blend_rect(imprint,Rect2i(Vector2i.ZERO,imprint.get_size()),Vector2i((extent.x-imprint.get_width())/2,extent.y-4*pad))
	return page


func _build_enlarged() -> void:
	_enlarged = ColorRect.new()
	_enlarged.color = Color("#132a41fa")
	_enlarged.name = "Enlarged"
	add_child(_enlarged)
	_enlarged.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_large_sample = _picture(_enlarged,"Image",Rect2(47,31,1186,898))
	var back := _button(_enlarged,"Back","",Rect2(1170,44,52,52),_close_enlarged,"dark")
	back.icon = H.icon("close")
	back.tooltip_text = "返回截图"
	back.accessibility_name = back.tooltip_text
	_enlarged.hide()


func _open_enlarged() -> void:
	_sheet.hide()
	_enlarged.show()
	_enlarged.get_node("Back").grab_focus()


func _close_enlarged() -> void:
	_enlarged.hide()
	_sheet.show()
	_preview_button.grab_focus()


func _pictures_folder_label() -> String:
	return "Windows 默认图片文件夹" if OS.get_name() == "Windows" else "系统默认图片文件夹"


func _export() -> void:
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

	var date := Time.get_datetime_string_from_system().replace(":", "")
	var crypto := Crypto.new()
	var path := directory.path_join("我们没有翅膀-%s-%s.png" % [date, crypto.generate_random_bytes(8).hex_encode()])
	while FileAccess.file_exists(path) or DirAccess.dir_exists_absolute(path):
		path = directory.path_join("我们没有翅膀-%s-%s.png" % [date, crypto.generate_random_bytes(8).hex_encode()])
	if not _write_png(path, bytes):
		_export_failed()
		return
	_status.text = "已保存至 %s" % _pictures_folder_label()
	_status.tooltip_text = path
	_export_button.text = "再存"
	_status.add_theme_color_override("font_color", INK)
	if hub != null:
		FX.cue("save")
		hub.ui._show_feedback("截图完成",false,["截图完成","已保存至图片文件夹","camera"])
	saved.emit(path)


func _write_png(path: String, bytes: PackedByteArray) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	var written := file.store_buffer(bytes)
	file.flush()
	written = written and file.get_error() == OK
	file.close()
	if not written:
		# Remove only the incomplete file opened by this export.
		DirAccess.remove_absolute(path)
	return written


func _export_failed() -> void:
	_status.text = "截图保存失败，请检查图片文件夹能否写入"
	_export_button.text = "重试"
	_status.add_theme_color_override("font_color", RED)
	if hub != null and hub.host._overlay == self:
		hub.ui.feedback.hide()
		FX.cue("issue")
		var ticket := _attempt
		Sheet.issue(self,"截图未能保存","未能将图片写入系统图片文件夹。","预览已保留。请检查可用空间和文件夹权限。","camera","重试保存",func() -> void:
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
	H.button(button,kind,23)
	UI.wire_feedback(button,hover_requested.emit,down_requested.emit)
	_place(parent,button,bounds,MOUSE_FILTER_STOP)
	button.pressed.connect(action)
	return button


func _place(parent: Control, child: Control, bounds: Rect2, filter := MOUSE_FILTER_IGNORE) -> void:
	child.mouse_filter = filter
	child.position = bounds.position
	child.size = bounds.size
	parent.add_child(child)
