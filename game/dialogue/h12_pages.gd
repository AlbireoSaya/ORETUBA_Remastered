extends RefCounted
## Page turns are local to the text control. The session still receives a single original line.
const H := preload("res://formal/ui/h12.gd")
const AREA := Vector2(1088,145)
const BOKU := "僕(boku)"
const NO_LINE_START := "，。！？、；：）】》〉」』〕］｝”’…,.!?;:)]}"
const NO_LINE_END := "（【《〈「『〔［｛“‘([{"
static var _boku_faces := {}
var body := ""
var ranges:Array[Vector2i] = []
var page := 0
# A hard separator can fill a whole measured span at maximum font/leading.
# Keep raw offsets reversible for bookmarks, but never wait for input on it.
var _readable: Array[int] = []
var message:RichTextLabel
var indicator:Label
var base_px := 32
var _face_id := ""
var _measure_height := AREA.y


static func _boku_face(face:Font) -> FontVariation:
	# A variation only emboldens its primary face. Use the bundled glyph when
	# a replacement system font would otherwise fall back to an unstyled face.
	var rids := face.get_rids()
	if rids.is_empty() or not TextServerManager.get_primary_interface().font_has_char(rids[0],BOKU.unicode_at(0)):
		face = H.hui()
	if not _boku_faces.has(face):
		var bold := FontVariation.new()
		bold.base_font = face
		bold.variation_embolden = 1.0
		_boku_faces[face] = bold
	return _boku_faces[face]

# Match against the original line even when a page ends between 僕 and (boku).
# Keep .text as the plain page for the player, snapshots and log. In Godot 4.7
# clear() resets the item stack but preserves .text. No script text is BBCode.
static func set_story_text(label:RichTextLabel, text:String, first:int=0, end:int=-1) -> void:
	if end < 0:
		end = text.length()
	var plain := text if first == 0 and end == text.length() else text.substr(first,end-first)
	label.bbcode_enabled = false
	# Identical page strings may have different following text in the full line.
	if "僕" in plain and label.text == plain:
		label.text = ""
	label.text = plain
	if "僕" not in plain:
		return
	var at := text.find(BOKU,first)
	if at < 0 or at >= end:
		return
	var bold := _boku_face(label.get_theme_font("normal_font"))
	label.clear()
	while at >= 0 and at < end:
		if at > first:
			label.add_text(text.substr(first,at-first))
		label.push_font(bold)
		label.add_text("僕")
		label.pop()
		first = at + 1
		at = text.find(BOKU,first)
	if first < end:
		label.add_text(text.substr(first,end-first))

func attach(widget: RichTextLabel, counter:Label) -> void:
	message = widget
	indicator = counter
	message.scroll_active = false
	message.scroll_following = false
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	message.visible_characters_behavior = TextServer.VC_CHARS_AFTER_SHAPING
	message.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	message.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
	message.size = AREA

func style(prefs:Dictionary,already:bool) -> bool:
	var night:bool = prefs.get("dialogue_color","夜蓝") in ["夜蓝","雾蓝"]
	var color := Color.WHITE if night else Color("#2e435d")
	if prefs.get("high_contrast",false):
		color = Color.WHITE if night else Color("#08182b")
	elif already and prefs.get("read_tint",false):
		color = Color("#ffdcac") if night else Color("#86494c")
	var edge := int(prefs.get("text_outline",2))
	var family := str(prefs.get("font_family","黑体"))
	var px := int(prefs.get("text_size",34))
	var leading := int(prefs.get("line_spacing",12))
	var id := "%s/%d/%d/%d" % [family,px,leading,edge]
	message.add_theme_color_override("default_color",color)
	message.add_theme_color_override("font_outline_color",Color.BLACK if night else Color("#fffef9"))
	if id == _face_id:
		return false
	_face_id = id
	base_px = px
	# Logical pixels are 8/9 of the 1440 canvas. The measured RichTextLabel is
	# also the final text renderer, including source-specific size overrides.
	var scaled:=maxi(1,roundi(px*8./9.))
	base_px=scaled
	_measure_height=AREA.y
	H.font(message,scaled,color,family)
	message.add_theme_font_override("normal_font",H.tracked(H.face_for(family),roundi(scaled*.028)))
	var face:=message.get_theme_font("normal_font")
	var line_height:=maxf((px+leading+4.)*8./9.,ceilf(px*1.26)*8./9.)
	message.add_theme_constant_override("line_separation",maxi(0,roundi(line_height-face.get_height(scaled))))
	message.add_theme_constant_override("outline_size",roundi(scaled*clampf(edge/2.,0.,1.)*.083))
	return true

func _bad_wraps() -> int:
	var bad := 0
	for i in range(1,message.get_line_count()):
		var at := message.get_line_range(i).x
		if at <= 0 or at >= body.length() or body[at-1] == "\n":
			continue
		if body[at] in NO_LINE_START or body[at-1] in NO_LINE_END:
			bad += 1
	return bad

# Windows export templates can wrap CJK punctuation differently from the editor.
# Try a slightly shorter measure only if needed. Keep the row count and all source
# offsets intact, including hard breaks. Use the chosen width for every page.
func _fit_punctuation() -> void:
	var best := _bad_wraps()
	if not best:
		return
	var rows := message.get_line_count()
	var width := AREA.x
	var px := message.get_theme_font_size("normal_font_size")
	for step in range(1,9):
		message.size.x = AREA.x - ceilf(px*step/4.0)
		if message.get_line_count() > rows:
			break
		var bad := _bad_wraps()
		if bad < best:
			width = message.size.x
			best = bad
			if not best:
				break
	message.size.x = width

func begin(text:String, start:int=0) -> void:
	body = text
	ranges.clear()
	page = 0
	message.visible_characters = -1
	message.size = Vector2(AREA.x,_measure_height)
	set_story_text(message,body)
	_fit_punctuation()
	# Read shaped line ranges, including mandatory breaks. Width and height are the actual
	# widget metrics after changing font, per-source size, line spacing and fallback face.
	var pos := 0
	var count := message.get_line_count()
	var top := 0.0
	for i in count:
		var span := message.get_line_range(i)
		var y := message.get_line_offset(i)
		var end := y + message.get_line_height(i)
		if span.x > pos and span.x < body.length() and end-top > _measure_height:
			ranges.append(Vector2i(pos,span.x))
			top = y
			pos = span.x
	ranges.append(Vector2i(pos,body.length()))
	# A page boundary can change shaping (e.g. Latin kerning or a fallback face).
	# Re-measure the page, moving its last complete line forward if necessary.
	var i := 0
	while i < ranges.size():
		var span := ranges[i]
		set_story_text(message,body,span.x,span.y)
		var rows := message.get_line_count()
		if message.get_content_height() > _measure_height and rows > 1:
			var cut := message.get_line_range(rows-1).x+span.x
			if cut==span.y and rows>2:
				cut=message.get_line_range(rows-2).x+span.x
			if cut > span.x and cut < span.y:
				ranges[i] = Vector2i(span.x,cut)
				if i+1 < ranges.size():
					ranges[i+1] = Vector2i(cut,ranges[i+1].y)
				else:
					ranges.append(Vector2i(cut,span.y))
				continue
		i += 1
	# A trailing newline renders shorter than a line of glyphs. Compact a separator-only
	# range into a measured neighbour without removing or substituting a single character.
	if ranges.size()>1 and ("\n" in body or " " in body or "　" in body):
		i = 0
		while i < ranges.size():
			var span := ranges[i]
			if body.substr(span.x,span.y-span.x).replace("　"," ").strip_edges().is_empty():
				if _join(i-1):
					i = maxi(i-1,0)
					continue
				if _join(i):
					continue
			i += 1
	_readable.clear()
	for n in ranges.size():
		var span := ranges[n]
		if ranges.size() == 1 or not body.substr(span.x,span.y-span.x).replace("　"," ").strip_edges().is_empty():
			_readable.append(n)
	if _readable.is_empty():
		_readable.append(0)
	page = _readable.front()
	for n in _readable:
		if ranges[n].x<=start:page=n
	_display()

func _join(at:int) -> bool:
	if at<0 or at+1>=ranges.size():return false
	var left := ranges[at].x
	var right := ranges[at+1].y
	set_story_text(message,body,left,right)
	if message.get_content_height()>_measure_height or message.get_content_width()>AREA.x:
		return false
	ranges[at]=Vector2i(left,right)
	ranges.remove_at(at+1)
	return true

func _display() -> void:
	var span := ranges[page]
	set_story_text(message,body,span.x,span.y)
	if is_instance_valid(indicator):
		var at := _readable.find(page)
		indicator.visible = _readable.size() > 1 and at>=0
		indicator.text = "%d / %d" % [at+1,_readable.size()]

func cursor() -> int:
	return 0 if ranges.is_empty() else ranges[page].x

func page_count() -> int:
	return _readable.size()

func more() -> bool:
	return not _readable.is_empty() and page < _readable.back()

func turn_readable() -> bool:
	if not more():
		return false
	page = _readable[_readable.bsearch(page+1)]
	_display()
	return true

# Low-level span traversal preserves all mandatory breaks for text inspection.
func turn() -> bool:
	if page+1 >= ranges.size():
		return false
	page += 1
	_display()
	return true

func full() -> String:
	# A source-side interlude may have installed its own independent short caption.
	if ranges.is_empty():
		return message.text
	var span := ranges[page]
	var current := body.substr(span.x,span.y-span.x)
	return body if current==message.text else message.text


