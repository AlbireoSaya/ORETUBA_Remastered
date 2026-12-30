extends RefCounted
## Prelude's own FUNC_LIB+41460 writes these offsets to local X/Y before
## +0xD404 calls +54624. Both wrappers (+96720, +100248) use that loader.
## A later explicit +54624 replaces the position, even at (0,0).
static func initial(row: Dictionary, bg: Dictionary, previous: Vector2) -> Vector2:
	if row.get("source") != "Prelude" or bg.get("origin") != Vector2.ZERO:
		return previous
	var method: String = row.get("method", "")
	if not ((method == "bg_prepare" and row.get("callee") == 41460) \
			or (method == "shot_numbered" and int(row.get("callee", -1)) in [96720, 100248])):
		return previous
	var a: Dictionary = row.get("args", {})
	if a.get("asset_key") != bg.get("asset_key") or a.get("group") != 1:
		return previous
	match bg.get("asset_key"):
		"Prelude:PIC.LPK/bg02b.elg": # +0xA9C4
			if a.get("number") == 2 and a.get("variant") == 2 and bg.get("size") == Vector2(800,1200):
				return Vector2(0,600)
		"Prelude:PIC.LPK/bg03.elg", "Prelude:PIC.LPK/bg03b.elg", "Prelude:PIC.LPK/bg03c.elg", \
		"Prelude:PIC.LPK/bg04a.elg", "Prelude:PIC.LPK/bg04b.elg": # +0xAA98 / +0xAB30
			var n := int(a.get("number", -1))
			var variant := int(a.get("variant", -1))
			if n in [3, 4] and variant >= 0 and variant < 4 and bg.get("size") == Vector2(1200,600) \
					and bg.asset_key == "Prelude:PIC.LPK/bg%02d%s.elg" % [n, ["", "a", "b", "c"][variant]]:
				return Vector2(400,0)
		"Prelude:PIC.LPK/bg50.elg": # +0xCB04
			if a.get("number") == 50 and a.get("variant") == 0 and bg.get("size") == Vector2(800,900):
				return Vector2(0,32)
	return previous


static func absolute(args: Dictionary) -> Vector2:
	# +54624 stores X/Y afresh before +0xD760. Existing pin-specific
	# crop_origin checks remain in their respective stage adapters.
	return Vector2(args.x, args.y)
