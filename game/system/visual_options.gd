extends RefCounted
## Driven by the active profile. Presentation clocks and completion callbacks stay authoritative.
static var shake := true
static var fill_video := false
static func offset(delta: Vector2) -> Vector2:
	return delta if shake else Vector2.ZERO
