extends Node2D
## On each 946×1082 transparent stage, keep the selected pose below a single
## opaque face patch. All motion comes from the director, including manual steps.

const Contours := preload("res://motion/actors/asuka/contours.gd")
const Portrait := preload("res://motion/actors/asuka/portrait.gdshader")
const SOURCES := [
	"res://art/actor/face/asu02.png",
	"res://art/actor/face/asu02j.png",
	"res://art/actor/face/asu02c_face.png",
	"res://art/actor/face/asu02n_face.png",
	"res://art/actor/face/asu02a_fringe.png"
]
const ORIGIN := Vector2(300, 144)
const FRAME := Rect2(30, 14, 242, 187)
var _paint: ShaderMaterial


const IO := preload("res://motion/asset_io.gd")


func setup(pose_index: int) -> bool:
	var pictures: Array[Texture2D] = []
	for path: String in SOURCES:
		var piece := IO.small(path)
		if not piece:
			return false
		pictures.append(piece)
	var actor := Sprite2D.new()
	actor.name = "Portrait"
	actor.centered = false
	actor.texture = pictures[clampi(pose_index, 0, 1)]
	actor.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(actor)

	var patch := Polygon2D.new()
	patch.name = "Expression"
	patch.position = ORIGIN
	var a := FRAME.position
	var b := FRAME.end
	patch.polygon = PackedVector2Array([a, Vector2(b.x, a.y), b, Vector2(a.x, b.y)])
	_paint = ShaderMaterial.new()
	_paint.shader = Portrait
	_paint.set_shader_parameter(&"smiling_face", pictures[0])
	_paint.set_shader_parameter(&"thoughtful_face", pictures[1])
	_paint.set_shader_parameter(&"surprised_face", pictures[2])
	_paint.set_shader_parameter(&"shut_face", pictures[3])
	_paint.set_shader_parameter(&"fringe", pictures[4])
	_paint.set_shader_parameter(&"contours", Contours.bake())
	patch.material = _paint
	add_child(patch)
	apply_frame({})
	return true


func apply_frame(p: Dictionary) -> void:
	var current := clampi(int(p.get("expression", 0)), 0, 2)
	var previous := clampi(int(p.get("prev_expression", current)), 0, 2)
	var blend := clampf(float(p.get("expression_mix", 1.0)), 0.0, 1.0)
	var gaze: Vector2 = p.get("gaze", Vector2.ZERO)
	_paint.set_shader_parameter(&"expression", current)
	_paint.set_shader_parameter(&"previous", previous if blend < 1.0 else current)
	_paint.set_shader_parameter(&"progress", blend)
	_paint.set_shader_parameter(&"blink", clampf(float(p.get("blink", 0.0)), 0.0, 1.0))
	_paint.set_shader_parameter(&"gaze", gaze.clamp(-Vector2.ONE, Vector2.ONE))
	_paint.set_shader_parameter(&"smile", clampf(float(p.get("smile", 0.0)), 0.0, 1.0))
	_paint.set_shader_parameter(&"mouth", clampf(float(p.get("mouth", 0.0)), 0.0, 1.0))
