extends RefCounted
const Identity := preload("res://motion/identity.gd")
# Close-ups whose visible upper arm disagrees with the original catalog label.
# Keys remain the issued IDs. The gallery may use the action label independently.
const ARM_POSE := {
	"portrait:hiy_c14x": ["hiy03b", "前臂横放", "bcd2f2764fbcdd62290177088f1a3be20ceb22b04954f70a6b686078f3af0d83"],
	"portrait:hiy_c15x": ["hiy03", "手靠髋部", "db7e62245e90c0bcded040d7cf16022fef5b8e692cff48f2e0fa63a08873a694"],
	"portrait:hiy_e14x": ["hiy05b", "前臂横放", "df1c4a4651ab1df0835ea213a7873c8ab2c1580879a0d88802b357c5b40f8fed"],
}
# These source drawings have different shoulders, elbow positions and skin tones.
const KUR_PRELUDE := [
	"portrait:extra_pre_kur01", "portrait:extra_pre_kur01a", "portrait:extra_pre_kur01b",
	"portrait:extra_pre_kur01c", "portrait:extra_pre_kur01d", "portrait:extra_pre_kur01e",
	"portrait:extra_pre_kur01f", "portrait:extra_pre_kur01g", "portrait:extra_pre_kur01h",
	"portrait:extra_pre_kur01i", "portrait:extra_pre_kur02", "portrait:extra_pre_kur02c",
	"portrait:extra_pre_kur02d", "portrait:extra_pre_kur02h", "portrait:extra_pre_kur02i",
]
# Exact peers of the three relabelled close-ups. Other revisions keep the pose delay.
const ARM_EXPRESSIONS := {
	"portrait:hiy_c03x": ["portrait:hiy_c14x", "ad0e846bc94f7122baf9d67b4143c6432b04abcd6e74154ae7f30715b57a86f0"],
	"portrait:hiy_c12x": ["portrait:hiy_c14x", "b75a05dbc876786d05244fdbc18bf167bd0de740ffdb0e3b311f14d48c35c9e0"],
	"portrait:hiy_c01x": ["portrait:hiy_c15x", "908c7b019bd9f27638a7e53d96c4c9351945ab84e8cfca09ee32bfc434388354"],
	"portrait:hiy_c16x": ["portrait:hiy_c15x", "a7e620ba980772a11323dac8740faed0d6fded260d5c92135782becaa663ece6"],
	"portrait:hiy_e10x": ["portrait:hiy_e14x", "d6b9dafbc9d6a5ef62fc9f954a6a2e51d3b391764ee955896eb1fbb11a560c44"],
}


## Keep the verified hierarchy independent of rendering and any optional service.
## Only the two already-resolved descriptors and their actual texture sizes enter.
class Posture extends RefCounted:
	var id: String
	var actor: String
	var outfit: String
	var camera: String
	var pose: String
	var body: Dictionary
	var native: Vector2
	var pivot: Vector2
	var zoom: float

	func _init(row: Dictionary) -> void:
		id = row.id
		actor = row.actor
		outfit = row.outfit
		camera = row.camera
		pose = row.pose_id
		body = row.body
		native = Vector2(row.image_size[0], row.image_size[1])
		pivot = Vector2(body.pivot[0], body.pivot[1])
		zoom = float(body.scale)


static func resolve(context: Dictionary, asset: Dictionary, size: Vector2i) -> Dictionary:
	if size.x <= 0 or size.y <= 0 or asset.is_empty() or context.get("step") == null \
			or str(context.get("source", "")).is_empty() or str(context.get("scene", "")).is_empty():
		return {}
	var origin := Identity._unpack(asset)
	if not origin.is_empty() and (origin.get("source") != context.source or origin.get("scene") != context.scene):
		return {}
	var row := Identity.resolve(asset,size,context)
	if row.get("face_only",false) or row.get("eligible") != true or row.get("source") != context.source \
			or not row.has_all(["id","character_id","actor_id","actor","outfit","camera","pose_id","body","image_size"]):
		return {}
	if str(row.actor_id).is_empty() or str(row.character_id).is_empty() or str(row.id).is_empty() \
			or not row.body is Dictionary or not row.body.has_all(["pivot","scale"]) \
			or not row.body.pivot is Array or row.body.pivot.size() != 2 \
			or not row.image_size is Array or row.image_size.size() != 2:
		return {}
	return row


static func pair(context: Dictionary, old_asset: Dictionary, old_size: Vector2i,
		new_asset: Dictionary, new_size: Vector2i) -> String:
	var a := resolve(context,old_asset,old_size)
	if a.is_empty():
		return ""
	var b := resolve(context,new_asset,new_size)
	if b.is_empty():
		return ""
	if a.actor_id != b.actor_id or a.character_id != b.character_id:
		return "different"
	if a.id == b.id:
		return "same"
	var left := Posture.new(a)
	var right := Posture.new(b)
	annotate(left,a)
	annotate(right,b)
	return "expression" if same_body(left,right) else "pose"


static func arm_pose(row: Dictionary) -> Array:
	var match_row: Array = ARM_POSE.get(row.get("id", ""), [])
	if not match_row.is_empty() and row.get("eligible", false) and row.get("sha256", "") == match_row[2] \
			and row.get("file", "") == "res://motion/assets/%s.blob" % match_row[2]:
		return match_row.slice(0, 2)
	return []


static func same_body(a: Variant, b: Variant) -> bool:
	if ARM_POSE.has(a.id) != ARM_POSE.has(b.id):
		var fixed: Variant = a if ARM_POSE.has(a.id) else b
		var peer: Variant = b if fixed == a else a
		return fixed.has_meta(&"arm_variant") and peer.get_meta(&"arm_peer", "") == fixed.id \
			and fixed.actor == peer.actor and not fixed.actor.is_empty() and fixed.camera == "特写" \
			and fixed.camera == peer.camera and fixed.outfit == peer.outfit and not fixed.outfit.is_empty() \
			and fixed.native == peer.native and fixed.pivot == peer.pivot and fixed.zoom == peer.zoom \
			and fixed.body == peer.body
	return not a.actor.is_empty() and not a.pose.is_empty() and not a.outfit.is_empty() \
		and a.actor == b.actor and a.outfit == b.outfit and a.camera == b.camera and a.pose == b.pose and a.has_meta(&"arm_variant") == b.has_meta(&"arm_variant") \
			and (a.id in KUR_PRELUDE) == (b.id in KUR_PRELUDE)


static func annotate(item: Variant, row: Dictionary) -> void:
	if ARM_POSE.has(item.id) and not arm_pose(row).is_empty():
		item.set_meta(&"arm_variant", true)
	elif ARM_EXPRESSIONS.has(item.id):
		var link: Array = ARM_EXPRESSIONS[item.id]
		if row.get("eligible", false) and row.get("sha256", "") == link[1] \
				and row.get("file", "") == "res://motion/assets/%s.blob" % link[1] \
				and item.pose == ARM_POSE[link[0]][0]:
			item.set_meta(&"arm_peer", link[0])
