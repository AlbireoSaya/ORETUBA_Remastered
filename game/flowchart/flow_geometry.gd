extends RefCounted
## 1440 × 1080 design, drawn in the 1280 × 960 viewport at 74%.
const CARD_WIDTH := 488.89
const PAIR_WIDTH := 369.78
const CARD_HEIGHT := 101.33
const PITCH := 416.89
const ROUTE_ROW_PITCH := 135.11
const TOP := 355.56
const BOTTOM := 355.56
const EDGE_SPACE := 14.0
const CLEARANCE := 7.0
const PERSONAL_PAGES := ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]


static func arrange(placements: Array) -> Dictionary:
	var groups := {}
	var cards := {}
	var columns := 1
	for item: Dictionary in placements:
		var entries: Array = groups.get_or_add(int(item.row), [])
		entries.append(item)
		columns = maxi(columns, entries.size())
	var ordered := groups.keys()
	ordered.sort()
	var origin := maxf(1133., columns * PITCH * .5 + 445.)
	var extra := 0.
	if not placements.is_empty() and placements[0].get("bundle",false):
		extra = 42.67 if placements[0].bridge > 0 else 1.78
	for rank in ordered.size():
		var row: Array = groups[ordered[rank]]
		row.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return int(a.column) < int(b.column))
		var span := Vector2(CARD_WIDTH if row.size() == 1 else PAIR_WIDTH, CARD_HEIGHT)
		for i in row.size():
			var x := origin + (i - (row.size() - 1) * .5) * PITCH
			var center := Vector2(x, TOP + rank * ROUTE_ROW_PITCH + (extra if rank>0 else 0.))
			cards[row[i].slot_id] = Rect2(center - span * .5, span)
	var height := maxf(200., (ordered.size() - 1) * ROUTE_ROW_PITCH + TOP + BOTTOM + extra)
	return {"cards": cards, "bounds": Rect2(0, 0, origin * 2., height)}


static func route_between(source: Rect2, destination: Rect2, cards: Array[Rect2]) -> PackedVector2Array:
	var start := source.get_center()
	var finish := destination.get_center()
	if is_equal_approx(start.y, finish.y):
		var horizontal := signf(finish.x - start.x)
		start.x += horizontal * (source.size.x * 0.5 + 4.0)
		finish.x -= horizontal * (destination.size.x * 0.5 + 5.0)
		if not _blocked(start, finish, cards, source, destination):
			return PackedVector2Array([start, finish])
		var y := source.end.y + EDGE_SPACE
		start = Vector2(source.get_center().x, source.end.y + 4.0)
		finish = Vector2(destination.get_center().x, destination.end.y + 5.0)
		return _compact([start, Vector2(start.x, y), Vector2(finish.x, y), finish])

	var direction := signf(finish.y - start.y)
	start.y += direction * (source.size.y * 0.5 + 4.0)
	finish.y -= direction * (destination.size.y * 0.5 + 6.0)
	var middle := (source.get_center().y + destination.get_center().y) * 0.5
	var first_bend := Vector2(start.x, middle)
	var second_bend := Vector2(finish.x, middle)
	if (not _blocked(start, first_bend, cards, source, destination)
			and not _blocked(first_bend, second_bend, cards, source, destination)
			and not _blocked(second_bend, finish, cards, source, destination)):
		return _compact([start, first_bend, second_bend, finish])

	var exit_y := start.y + direction * EDGE_SPACE
	var enter_y := finish.y - direction * EDGE_SPACE
	var lane := _free_lane(start.x, finish.x, minf(exit_y, enter_y), maxf(exit_y, enter_y), cards)
	return _compact([start, Vector2(start.x, exit_y), Vector2(lane, exit_y),
		Vector2(lane, enter_y), Vector2(finish.x, enter_y), finish])


static func _blocked(start: Vector2, finish: Vector2, cards: Array[Rect2], source: Rect2, destination: Rect2) -> bool:
	var segment := Rect2(start, Vector2.ZERO).expand(finish).grow(CLEARANCE)
	for card: Rect2 in cards:
		if card != source and card != destination and segment.intersects(card):
			return true
	return false


static func _free_lane(start: float, finish: float, top: float, bottom: float, cards: Array[Rect2]) -> float:
	var preferred := (start + finish) * 0.5
	var blockers: Array[Vector2] = []
	var candidates: Array[float] = [preferred, start, finish]
	for card: Rect2 in cards:
		var safe := card.grow(CLEARANCE)
		if safe.end.y <= top or safe.position.y >= bottom:
			continue
		blockers.append(Vector2(safe.position.x, safe.end.x))
		candidates.append(safe.position.x - 1.0)
		candidates.append(safe.end.x + 1.0)
	candidates.sort_custom(func(a: float, b: float) -> bool: return absf(a - preferred) < absf(b - preferred))
	for x: float in candidates:
		if not blockers.any(func(span: Vector2) -> bool: return x >= span.x and x <= span.y):
			return x
	return preferred


static func _compact(points: Array[Vector2]) -> PackedVector2Array:
	var result := PackedVector2Array()
	for point: Vector2 in points:
		if not result.is_empty() and result[-1] == point:
			continue
		if result.size() >= 2:
			var before := result[-1] - result[-2]
			var after := point - result[-1]
			if is_zero_approx(before.cross(after)) and before.dot(after) > 0.0:
				result[-1] = point
				continue
		result.append(point)
	return result
