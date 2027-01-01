extends Control
const Paint := preload("res://fast/map_paint.gd")
var _lights:Array[ColorRect]=[]
var _marked:Array[String]=[]
var _steady:=false

signal slot_hovered(slot: Dictionary, anchor: Rect2)
signal slot_selected(slot: Dictionary)
signal chapter_action(slot_id: String, action: String)
signal browsing(slot_id: String)
signal zoom_changed(value: float)
signal zoom_requested
signal camera_changed
signal hover_requested
signal down_requested

const FX := preload("res://formal/ui/interface_audio.gd")
const Geometry := preload("res://flowchart/flow_geometry.gd")
const Cards := preload("res://flowchart/flow_cards.gd")
const H := preload("res://formal/ui/h12.gd")
const TITLE_SIZE := 24
const DEFAULT_ZOOM := .74
const MIN_ZOOM := .37
const MAX_ZOOM := 1.184
const ZOOM_STEP := .05
const LIMIT := 7.
const DRAG_THRESHOLD := 7.

var _paint := Cards.new()
var _slots := {}
var _slot_order: Array[String] = []
var _links: Array[Dictionary] = []
var _bounds := Rect2()
var _origin := Vector2.ZERO
var _zoom := DEFAULT_ZOOM
var located := ""
var _hover := ""
var cursor := ""
var _hover_kind := ""
var _pressed := false
var _dragging := false
var _press := Vector2.ZERO
var _press_origin := Vector2.ZERO
var _press_target := []
var _horizontal := HScrollBar.new()
var _vertical := VScrollBar.new()
var _motion: Tween
var _target := Vector2.ZERO
var _landed := ""
var _arrival := 0.
var _landing: Tween

func _ready() -> void:
	texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	clip_contents = true
	mouse_default_cursor_shape = CURSOR_DRAG
	mouse_force_pass_scroll_events = false
	_paint.configure(self)
	mouse_exited.connect(_clear_hover)
	visibility_changed.connect(_visibility)
	resized.connect(func() -> void: _move_to(_origin))
	for bar: ScrollBar in [_horizontal, _vertical]:
		add_child(bar)
		bar.focus_mode = FOCUS_NONE
		bar.add_theme_stylebox_override("scroll",H.box(Color("#b6cad545"),Color.TRANSPARENT,0,3))
		for key: String in ["grabber","grabber_highlight","grabber_pressed"]:
			bar.add_theme_stylebox_override(key,H.box(Color("#92aab8") if key=="grabber" else H.RED,Color.TRANSPARENT,0,4))
		bar.value_changed.connect(_scrolled)
		bar.hide()
	set_process(false)

func _exit_tree() -> void:
	_paint.stop()

func _visibility() -> void:
	if not is_visible_in_tree():
		clear_pointer()
		_stop()
		set_process(false)
	else:
		queue_redraw()

func _process(_dt: float) -> void:
	if _paint.frame():
		queue_redraw()
	set_process(_paint._job != null or not _paint._queue.is_empty())

func ratio() -> float:
	return _zoom / DEFAULT_ZOOM

func set_view(projection: Dictionary, saved: Dictionary, current_id := "", _name := "", _page := "") -> void:
	clear_pointer()
	_stop()
	land("")
	located = saved.get("located","")
	_slots.clear()
	_marked.clear()
	_steady=Paint.steady(get_parent()._book)
	for light:ColorRect in _lights:Paint.tune(light,_steady)
	_slot_order.clear()
	_links.clear()
	var plan := Geometry.arrange(projection.placements)
	_bounds = plan.bounds
	var boxes: Array[Rect2] = []
	var ids := {}
	for slot: Dictionary in projection.placements:
		var key: String = slot.slot_id
		var rect: Rect2 = plan.cards[key]
		boxes.append(rect)
		var guide := ""
		for option: Dictionary in slot.get("choice_options",[]):
			if option.get("guide_kind","") in ["required","story_score","story_required"] and guide != "cg":
				guide = option.guide_kind
			if option.get("guide_kind","") in ["cg","branch_cg"]:
				guide = "cg"
		_slots[key] = {"data":slot,"rect":rect,"guide":guide}
		if not guide.is_empty():_marked.append(key)
		_slot_order.append(key)
		if not slot.locked:
			ids[slot.node_id] = key
	for kind: String in ["links","frontier_links","catalog_links"]:
		for e: Dictionary in projection.get(kind,[]):
			var a: String = e.get("from_slot","")
			var b: String = e.get("to_slot",ids.get(e.get("to_node",""),""))
			if not _slots.has(a) or not _slots.has(b) or a == b:
				continue
			var start: Dictionary = _slots[a].data
			var dest: Dictionary = _slots[b].data
			var trial: bool = e.get("trial",false) or dest.get("trial_state","") == "test"
			var inactive: bool = start.locked or dest.locked or e.get("active",true) == false or e.get("condition_state") == "excluded"
			var dashed: bool = inactive or dest.get("choice_state","") == "not_chosen"
			var points := Geometry.route_between(_slots[a].rect,_slots[b].rect,boxes)
			var border := Rect2(points[0],Vector2.ZERO)
			for point: Vector2 in points:
				border = border.expand(point)
			var gate := ""
			if not start.locked and not dest.locked:
				gate = str(e.get("gate",{}).get("label",""))
			_links.append({"from_slot":a,"to_slot":b,"points":points,"bounds":border.grow(3),
				"gate":gate, "active":trial,"dashed":dashed and not trial,"width":4. if trial else 3.,
				"color":Color("#318473") if trial else Color("#86969d") if dashed else Color("#678ca2")})
	var initial := DEFAULT_ZOOM
	if H.Frame.is_wide(self) and saved.is_empty() and not boxes.is_empty():
		# Include the two outside branches on a four-column spread. Keep
		# readable type on wider maps and respect every saved zoom level.
		var cards := boxes[0]
		for card: Rect2 in boxes:
			cards = cards.merge(card)
		initial = clampf(floorf(100.*DEFAULT_ZOOM*(size.x-48.)/cards.size.x)/100., .58, DEFAULT_ZOOM)
	_zoom = clampf(float(saved.get("zoom",initial)),MIN_ZOOM,MAX_ZOOM)
	cursor = saved.get("cursor",current_id)
	if not _slots.has(cursor):
		cursor = current_id if _slots.has(current_id) else _slot_order[0] if not _slot_order.is_empty() else ""
	_move_to(saved.get("origin",Vector2((size.x-_bounds.size.x*ratio())*.5,0)))
	if not Rect2(Vector2.ZERO,size).intersects(slot_rect(cursor)):
		_follow_camera()
	zoom_changed.emit(_zoom)

func resize_port(port: Rect2) -> void:
	var shift := (port.size - size) * 0.5
	var origin := _origin
	_stop()
	clear_pointer()
	position = port.position
	size = port.size
	_move_to(origin + shift)


func camera() -> Dictionary:
	return {"origin":_origin,"zoom":_zoom,"cursor":cursor,"located":located}

func slot_rect(id: String) -> Rect2:
	if not _slots.has(id):
		return Rect2()
	var rect: Rect2 = _slots[id].rect
	return Rect2(_origin+rect.position*ratio(),rect.size*ratio())

func centered_slot_id() -> String:
	var nearest := ""
	var distance := INF
	for id: String in _slot_order:
		var delta := slot_rect(id).get_center().distance_squared_to(size*.5)
		if delta < distance:
			distance = delta
			nearest = id
	return nearest

func focus_slot(id: String, extra_y := 0., smooth := false) -> void:
	if not _slots.has(id):
		return
	var center: Vector2 = _slots[id].rect.get_center()
	cursor = id
	_pan(size*.5-center*ratio()+Vector2(0,extra_y),smooth)
	browsing.emit(id)
	queue_redraw()

func overview_geometry() -> Dictionary:
	var cards := {}
	for id: String in _slot_order:
		var data: Dictionary = _slots[id].data
		cards[id] = {"center":_slots[id].rect.get_center(),"locked":data.locked,
			"muted":data.get("choice_state","") == "not_chosen","current":data.get("current",false)}
	return {"bounds":_bounds,"cards":cards,"paths":_links,"row_pitch":Geometry.ROUTE_ROW_PITCH}

func overview_viewport() -> Rect2:
	return Rect2(-_origin/ratio(),size/ratio())

func zoom_by(delta: float) -> void:
	_zoom_at(size*.5,delta)

func _zoom_at(point: Vector2, delta: float) -> void:
	_stop()
	clear_pointer()
	var world := (point-_origin) / ratio()
	_zoom = DEFAULT_ZOOM if is_zero_approx(delta) else clampf(snappedf(_zoom+delta*ZOOM_STEP,.01),MIN_ZOOM,MAX_ZOOM)
	_move_to(point-world*ratio())
	# Preserve a deliberately chosen visible card at the new scale.
	if not Rect2(Vector2.ZERO,size).intersects(slot_rect(cursor)):
		_follow_camera()
	zoom_changed.emit(_zoom)
	zoom_requested.emit()

func _constraint(point: Vector2) -> Vector2:
	var extent := _bounds.size*ratio()
	var room := size-extent
	return Vector2(room.x*.5 if room.x >= 0 else clampf(point.x,room.x,0),
		room.y*.5 if room.y >= 0 else clampf(point.y,room.y,0))

func _move_to(point: Vector2, manual := false) -> void:
	var previous := _origin
	_origin = _constraint(point)
	if not is_node_ready():
		return
	var extent := _bounds.size*ratio()
	for bar: ScrollBar in [_horizontal,_vertical]:
		var i := 0 if bar == _horizontal else 1
		bar.visible = false
		if not bar.visible:
			continue
		bar.set_block_signals(true)
		bar.max_value = extent[i]
		bar.page = size[i]
		bar.value = -_origin[i]
		bar.set_block_signals(false)
		var width := maxf(LIMIT,bar.get_combined_minimum_size()[1-i])
		if i == 0:
			H.rect(bar,1,size.y-width-1,size.x-14,width)
		else:
			H.rect(bar,size.x-width-1,1,width,size.y-14)
	if manual and not previous.is_equal_approx(_origin):
		_follow_camera()
	_align_lights()
	camera_changed.emit()
	queue_redraw()

func _follow_camera() -> void:
	var anchor := centered_slot_id()
	if not anchor.is_empty() and anchor!=cursor:
		cursor = anchor
		browsing.emit(cursor)

func _scrolled(_value: float) -> void:
	clear_pointer()
	_stop()
	_move_to(Vector2(-_horizontal.value,-_vertical.value),true)

func _stop() -> void:
	if _motion != null and _motion.is_valid():
		_motion.kill()
	_motion = null
	_target = _origin

func _pan(point: Vector2, smooth: bool, manual := false) -> void:
	_clear_hover()
	_stop()
	_target = _constraint(point)
	if not smooth or H.reduced or not is_visible_in_tree():
		_move_to(_target,manual)
		return
	_motion = create_tween().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_motion.tween_method(_move_to.bind(manual),_origin,_target,.17)

func _hit_target(at: Vector2) -> Array:
	var point := (at-_origin)/ratio()
	for id: String in _slot_order:
		var rect: Rect2 = _slots[id].rect
		if _slots[id].data.get("bridge",0)>0 and Rect2(rect.get_center()+Vector2(-80,66),Vector2(160,36)).has_point(point):
			return [id,"bridge"]
		if not rect.grow(25.).has_point(point):
			continue
		var card: Dictionary = _slots[id].data
		if not card.get("choice_options",[]).is_empty() and point.distance_to(Vector2(rect.end.x+1,rect.get_center().y)) <= 23.:
			return [id,"choices"]
		if not card.get("route_targets",[]).is_empty() and point.distance_to(Vector2(rect.position.x-1,rect.get_center().y)) <= 23.:
			return [id,"targets"]
		if rect.has_point(point):
			return [id,"card"]
	return []

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if _pressed:
			var delta: Vector2 = event.position-_press
			if _dragging or delta.length() >= DRAG_THRESHOLD:
				_dragging = true
				_clear_hover()
				_move_to(_press_origin+delta,true)
		else:
			_update_hover(event.position,true)
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				_stop()
				_press = event.position
				_press_origin = _origin
				_press_target = _hit_target(_press)
				_pressed = true
				_dragging = false
				queue_redraw()
			else:
				var target := _hit_target(event.position)
				var fire: bool = _pressed and not _dragging and not event.is_canceled() and not target.is_empty() and target == _press_target
				_pressed = false
				_dragging = false
				if fire:
					cursor = target[0]
					browsing.emit(cursor)
					activate(target[1])
				queue_redraw()
			accept_event()
		elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN,MOUSE_BUTTON_WHEEL_LEFT,MOUSE_BUTTON_WHEEL_RIGHT]:
			var delta := 1. if event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_LEFT] else -1.
			if event.ctrl_pressed:
				_zoom_at(event.position,delta)
			else:
				var horizontal: bool = event.shift_pressed or event.button_index in [MOUSE_BUTTON_WHEEL_LEFT,MOUSE_BUTTON_WHEEL_RIGHT]
				var dir := Vector2.RIGHT if horizontal else Vector2.DOWN
				_pan((_target if _motion != null and _motion.is_running() else _origin)+dir*delta*87.*maxf(event.factor,.1),true,true)
			accept_event()
	elif event is InputEventPanGesture:
		_pan(_origin-event.delta*24.,false,true)
		accept_event()
	elif event is InputEventMagnifyGesture:
		_zoom_at(event.position,signf(event.factor-1.))
		accept_event()

func activate(action: String) -> void:
	if not _slots.has(cursor) or _dragging:
		return
	if not Rect2(Vector2.ZERO,size).intersects(slot_rect(cursor)):
		# Never open an off-screen chapter. A programmatic scroll keeps its
		# requested destination until it arrives, even if Enter is pressed early.
		if _motion!=null and _motion.is_running():
			return
		_follow_camera()
		if not Rect2(Vector2.ZERO,size).intersects(slot_rect(cursor)):
			return
	var slot: Dictionary = _slots[cursor].data
	_clear_hover()
	if not slot.locked:
		FX.cue("ok")
	if slot.get("bundle",false):
		chapter_action.emit(cursor,"bridge" if action in ["bridge","choices"] else "unfold")
	elif action == "card" and not slot.locked:
		slot_selected.emit(slot)
	else:
		chapter_action.emit(cursor,action)

func owns_preview(id: String) -> bool:
	return id == _hover and _hover_kind == "card" and not _dragging and is_visible_in_tree()

func _update_hover(point: Vector2, _native := true) -> void:
	var hit := _hit_target(point)
	if hit.is_empty():
		_clear_hover()
		return
	if hit[0] == _hover and hit[1] == _hover_kind:
		return
	_clear_hover()
	_hover = hit[0]
	_hover_kind = hit[1]
	var data: Dictionary = _slots[_hover].data
	mouse_default_cursor_shape = CURSOR_FORBIDDEN if data.locked else CURSOR_POINTING_HAND
	if not data.locked:
		hover_requested.emit()
		if _hover_kind == "card" and not data.get("bundle",false):
			slot_hovered.emit(data,slot_rect(_hover))
	queue_redraw()

func _clear_hover() -> void:
	if _hover.is_empty():
		return
	_hover = ""
	_hover_kind = ""
	mouse_default_cursor_shape = CURSOR_DRAG
	slot_hovered.emit({},Rect2())
	queue_redraw()

func clear_pointer() -> void:
	_pressed = false
	_dragging = false
	_clear_hover()
	queue_redraw()

func _get_tooltip(at_position: Vector2) -> String:
	var hit := _hit_target(at_position)
	if not hit.is_empty():
		if hit[1] == "choices":
			return "章节选项"
		if hit[1] == "targets":
			return "转至个人路线"
		return ""
	var point := (at_position-_origin)/ratio()
	for e: Dictionary in _links:
		if e.gate.is_empty() or not e.bounds.grow(5.).has_point(point):
			continue
		for i in range(1,e.points.size()):
			if Geometry2D.get_closest_point_to_segment(point,e.points[i-1],e.points[i]).distance_to(point) <= 7.:
				return e.gate
	return ""

func land(id: String) -> void:
	if _landing and _landing.is_valid():
		_landing.kill()
	_landed = id
	_arrival = 0.
	if id.is_empty() or H.reduced or not is_visible_in_tree():
		return
	_arrival = 1.
	_landing = create_tween()
	_landing.tween_interval(.608)
	_landing.tween_method(_land_amount,1.,0.,1.292).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)

func _land_amount(value: float) -> void:
	_arrival = value
	queue_redraw()

func _draw() -> void:
	_paint._queue.clear()
	draw_set_transform(_origin,0,Vector2.ONE*ratio())
	var area := overview_viewport().grow(28.)
	for e: Dictionary in _links:
		if not e.bounds.intersects(area):
			continue
		if e.dashed:
			for i in range(1,e.points.size()):
				draw_dashed_line(e.points[i-1],e.points[i],e.color,e.width,5.5,true,true)
		else:
			draw_polyline(e.points,e.color,e.width,true)
	for id: String in _slot_order:
		var item: Dictionary = _slots[id]
		if area.intersects(item.rect.grow(65.)):
			var hot := _hover_kind if _hover==id else ""
			_paint.card(self,item,item.rect,hot,_pressed and _hover==id,cursor==id and has_focus(),1. if located==id else _arrival if _landed==id else 0.)
	draw_set_transform(Vector2.ZERO,0,Vector2.ONE)
	set_process(_paint._job != null or not _paint._queue.is_empty())


# Position a pooled shader sprite only when the camera or data changes. The
# renderer handles the glints without invalidating cached glyphs or the atlas.
func _align_lights() -> void:
	var count:=0
	var visible_box:=Rect2(Vector2.ZERO,size)
	var scale_factor:=ratio()
	var extent:=Vector2.ONE*(80.*scale_factor)
	for id:String in _marked:
		var card:=slot_rect(id)
		var point:=Vector2(card.end.x+scale_factor,card.get_center().y)
		var rect:=Rect2(point-extent*.5,extent)
		if not visible_box.intersects(rect):continue
		if count==_lights.size():_lights.append(Paint.beacon(self,_steady))
		var light:ColorRect=_lights[count]
		light.position=rect.position
		light.size=extent
		light.show()
		count+=1
	for i:int in range(count,_lights.size()):_lights[i].hide()
