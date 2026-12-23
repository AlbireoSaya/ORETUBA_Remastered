extends RefCounted
var _reference:=PackedByteArray()
var _padded:=PackedByteArray()
var _zoom:=PackedFloat64Array()
## Reuse the measured motions of a reference sheet when the same pose is
## supplied on a larger, padded canvas. Keep the new image's UVs and edges.

const Sheet := preload("res://motion/actors/sheet.gd")
const Body := preload("res://motion/actors/body.gd")
const PIVOT := Vector2(456, 1082)
const ZOOM := 0.94

var indices: PackedInt32Array
var points := PackedVector2Array()
var uv := PackedVector2Array()
var cells := Sheet.CELLS
var _rest := PackedVector2Array()
var _sheet: Sheet
var _origin: Vector2
var _ratio: float


func _init(source: Sheet, body: Dictionary) -> void:
	_sheet = source
	indices = source.indices
	_ratio = ZOOM / float(body.scale)
	_origin = Body.xy(body.pivot) - PIVOT * _ratio
	if not preload("res://fast/forms.gd").padded(self,body):
		var size := Body.xy(body.size)
		var rect := Rect2(Vector2.ZERO, size)
		var bounds: Array = body.get("bounds", [])
		if bounds.size() == 4:
			rect = Rect2(bounds[0], bounds[1], bounds[2], bounds[3]).grow(1.0).intersection(rect)
		for pt: Vector2 in _sheet.rest:
			var src := _origin + pt * _ratio
			# There can be an extra strand beyond the reference drawing, or a
			# little more skirt below the pivot. Never clip to the older canvas.
			if pt.x == 0.0:
				src.x = minf(src.x, rect.position.x)
			elif pt.x == Sheet.SIZE.x:
				src.x = maxf(src.x, rect.end.x)
			if pt.y == 0.0:
				src.y = minf(src.y, rect.position.y)
			elif pt.y == Sheet.SIZE.y:
				src.y = maxf(src.y, rect.end.y)
			_rest.append(src)
			uv.append(src / size)
	points.resize(_rest.size())
	if ClassDB.class_exists(&"WinglessRaster") and ClassDB.class_has_method(&"WinglessRaster",&"map_portrait"):
		_reference=_sheet.rest.to_byte_array()
		_padded=_rest.to_byte_array()
		_zoom.append(_ratio)


func sample(p: Dictionary, raised: bool) -> void:
	_sheet.sample(p, raised)
	if not _zoom.is_empty():
		var bytes:Variant=ClassDB.class_call_static(&"WinglessRaster",&"map_portrait",_padded,_reference,_sheet.points.to_byte_array(),_zoom)
		if bytes is PackedByteArray and bytes.size()==_padded.size():
			points=bytes.to_vector2_array()
			return
	for i in _rest.size():
		points[i] = _rest[i] + (_sheet.points[i] - _sheet.rest[i]) * _ratio


func offset_at(src: Vector2) -> Vector2:
	return _sheet.offset_at((src - _origin) / _ratio) * _ratio
