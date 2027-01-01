extends Control
## The scroll bar covers the full set of measured rows. Keep two extra
## rows on each side for focus navigation across a viewport boundary.
const PAD := 2
const Row := preload("res://gallery/listen_row.gd")
var mounted: Dictionary[int, Row] = {}
var _edges: PackedInt32Array
var _scroll: ScrollContainer
var _build: Callable
var _view: Dictionary
var _initial := -1
var _first := -1
var _end := -1


func mount(scroll: ScrollContainer, width: int, edges: PackedInt32Array, build: Callable,
		view: Dictionary, selection: int) -> void:
	_scroll = scroll
	_edges = edges
	_build = build
	_view = view
	scroll.add_child(self)
	custom_minimum_size = Vector2(width, _edges[-1])
	_initial = clampi(int(view.get("scroll", 0)), 0, maxi(0, _edges[-1] - int(scroll.size.y)))
	if selection >= 0:
		_initial = _reveal(selection, _initial)
	_fill(_initial)
	scroll.get_v_scroll_bar().value_changed.connect(_scrolled)
	_apply_initial.call_deferred()


func _apply_initial() -> void:
	if not _build.is_valid():
		return
	var offset := _initial
	_initial = -1
	_scroll.scroll_vertical = offset
	_scrolled(_scroll.scroll_vertical)


func _reveal(index: int, offset: int) -> int:
	var top := _edges[index]
	var bottom := _edges[index + 1]
	return clampi(offset, mini(top, bottom - int(_scroll.size.y)), top)


func reveal(index: int) -> void:
	# ScrollContainer only knows its range after the first layout pass.
	if _initial >= 0:
		_initial = _reveal(index, _initial)
		_fill(_initial)
	else:
		_scroll.scroll_vertical = _reveal(index, _scroll.scroll_vertical)


func retire() -> void:
	_build = Callable()


func _scrolled(value: float) -> void:
	if _initial < 0 and is_visible_in_tree() and _build.is_valid():
		_view.scroll = int(value)
		_fill(_view.scroll)


func _fill(top: int) -> void:
	var first := 0
	var end := _edges.size() - 1
	# Godot reports -1 when the display driver lacks reader detection.
	if DisplayServer.accessibility_screen_reader_active() <= 0:
		first = maxi(0, _edges.bsearch(top, false) - 1 - PAD)
		end = mini(end, _edges.bsearch(top + int(_scroll.size.y)) + PAD)
	if _first == first and _end == end:
		return
	_first = first
	_end = end
	var spare: Array[Row] = []
	for index: int in mounted.keys():
		if index < first or index >= end:
			var prior: Row = mounted[index]
			mounted.erase(index)
			# A release must never activate a different item under the cursor.
			if prior.play.button_pressed or prior.star.button_pressed:
				remove_child(prior)
				prior.queue_free()
			else:
				prior.hide()
				spare.append(prior)
	for index in range(first, end):
		if mounted.has(index):
			continue
		var panel: Row = Row.new() if spare.is_empty() else spare.pop_back()
		panel.position.y = _edges[index]
		panel.size = Vector2(custom_minimum_size.x, _edges[index + 1] - _edges[index])
		if panel.get_parent() == null:
			add_child(panel)
		mounted[index] = panel
		_build.call(panel, index)
		panel.show()
	for panel in spare:
		remove_child(panel)
		panel.queue_free()
	# Match visual order for Tab and accessibility when scrolling up.
	for index in range(first, end):
		if mounted[index].get_index() != index - first:
			move_child(mounted[index], index - first)
