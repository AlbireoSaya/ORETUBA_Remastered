extends RefCounted
## One cursor shared by pointer, keyboard, controller, locator, and choice navigation.
var canvas

func attach(graph: Control) -> void:
	canvas = graph
	graph.focus_mode = Control.FOCUS_ALL
	graph.gui_input.connect(_input)
	graph.focus_entered.connect(graph.queue_redraw)
	graph.focus_exited.connect(graph.clear_pointer)

func _input(event: InputEvent) -> void:
	if not canvas.has_focus() or canvas._slot_order.is_empty():
		return
	if event.is_action_pressed("ui_accept"):
		canvas.accept_event()
		canvas.activate("card")
		return
	var keyboard: bool = event is InputEventKey and event.pressed and not event.is_echo()
	var pad: bool = event is InputEventJoypadButton and event.pressed
	if (keyboard and event.keycode in [KEY_C,KEY_Q]) or (pad and event.button_index==JOY_BUTTON_X):
		canvas.accept_event()
		canvas.activate("choices")
		return
	if (keyboard and event.keycode==KEY_R) or (pad and event.button_index==JOY_BUTTON_Y):
		canvas.accept_event()
		canvas.activate("targets")
		return
	var index: int = canvas._slot_order.find(canvas.cursor)
	var next := index
	if event.is_action_pressed("ui_down",true) or event.is_action_pressed("ui_right",true):
		next += 1
	elif event.is_action_pressed("ui_up",true) or event.is_action_pressed("ui_left",true):
		next -= 1
	elif keyboard and event.keycode in [KEY_HOME,KEY_END,KEY_PAGEUP,KEY_PAGEDOWN]:
		match event.keycode:
			KEY_HOME: next = 0
			KEY_END: next = canvas._slot_order.size()-1
			KEY_PAGEUP: next = maxi(0,index-4)
			KEY_PAGEDOWN: next = mini(canvas._slot_order.size()-1,index+4)
	else:
		return
	if next < 0 or next >= canvas._slot_order.size():
		return
	canvas.accept_event()
	canvas.focus_slot(canvas._slot_order[next])
	if canvas._slots.has(canvas.cursor) and not canvas._slots[canvas.cursor].data.locked:
		canvas._update_hover(canvas.slot_rect(canvas.cursor).get_center(),false)

