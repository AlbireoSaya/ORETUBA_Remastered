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
	var first := ceili(n/2.0) if split else n
	var width := 420. if split else (688. if standalone else 606.)
	var gap := 15. if split or (standalone and n==3) else (18. if standalone else 8.)
	var max_height := 0.
	var height := 0.
	for i in n:
		var b := get_child(i) as Button
		if split and i == first:
			height = 0.
		var h := Style.measure(b,width,split) if standalone else maxf(48.,b.get_combined_minimum_size().y)
		var x := (52. if i<first else 808.) if split else (296. if standalone else 0.)
		_rects.append(Rect2(x,height,width,h))
		height += h+gap
		max_height = maxf(height-gap,max_height)
	_height = max_height
	if standalone and n>0:
		var midpoint := 445. if split else (489. if n==3 else 462.)
		for i in n:
			var last := n-1 if i>=first else first-1
			var column_height := _rects[last].end.y
			var top := clampf(midpoint-column_height*.5,114.,maxf(114.,614.-column_height))
			var r := _rects[i]
			r.position.y += top-88.
			_rects[i] = r
			_height = maxf(_height,r.end.y+12.)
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
			if standalone and get_child_count()<=3:
				b.pivot_offset = b.size*.5
				b.rotation_degrees = -.42 if i%2==0 else .32
			else:
				b.rotation = 0.
