extends Container
## Existing player callbacks retain one flat list of Button children in their original order.
var standalone := false
var _height := 0.0
var _rects:Array[Rect2] = []
const Style := preload("res://formal/ui/story_choice_style.gd")

func set_mode(single:bool) -> void:
	standalone = single
	refresh()

func refresh() -> void:
	_rects.clear()
	var n := get_child_count()
	var split := standalone and n>=4
	if split:
		var boundary := ceili(n/2.0)
		for i in n:
			var notes: Dictionary = get_child(i).get_meta("badge_hints",{})
			if notes.size()>1 or (i>=boundary and not notes.is_empty()):
				split=false
				break
	var first := ceili(n/2.0) if split else n
	var width := 492.*8./9. if split else (701.*8./9. if standalone else 606.)
	var gap := (15. if split else 14.)*8./9. if standalone else 8.
	var max_height := 0.
	var height := 0.
	for i in n:
		var b := get_child(i) as Button
		if split and i == first:
			height = 0.
		var h := Style.measure(b,width,split) if standalone else maxf(48.,b.get_combined_minimum_size().y)
		var x := (32. if i<first else 1248.-width) if split else ((1280.-width)*.5 if standalone else 0.)
		_rects.append(Rect2(x,height,width,h))
		height += h+gap
		max_height = maxf(height-gap,max_height)
	_height = max_height
	mouse_filter = Control.MOUSE_FILTER_IGNORE if standalone else Control.MOUSE_FILTER_PASS
	if standalone and n>0:
		_height=maxf(960.,max_height)
		for i in n:
			var last := n-1 if i>=first else first-1
			var column_height := _rects[last].end.y
			var r := _rects[i]
			r.position.y += (_height-column_height)*.5
			_rects[i] = r
	update_minimum_size()
	queue_sort()

func _get_minimum_size() -> Vector2:
	return Vector2(0.,_height)

func _notification(what:int) -> void:
	if what == NOTIFICATION_SORT_CHILDREN:
		if _rects.size()!=get_child_count():
			refresh()
		for i in mini(_rects.size(),get_child_count()):
			var b := get_child(i) as Button
			fit_child_in_rect(b,_rects[i])
			b.rotation = 0.
