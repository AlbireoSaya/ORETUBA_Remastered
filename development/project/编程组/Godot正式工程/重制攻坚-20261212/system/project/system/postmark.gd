extends RefCounted
## r12 core.js pmark and archive.js shotPreview. Rasterize the bundled font's
## outlines once so a headless export and a Windows preview use identical ink.
const H := preload("res://formal/ui/h12.gd")
static var _stamp: Texture2D
static var _caption: Texture2D


static func stamp() -> Texture2D:
	if _stamp == null:
		var ink := '<g transform="rotate(12 64 64)"><g stroke="#b64047" stroke-width="1.3"><circle cx="64" cy="64" r="62" fill="#fff9ef" fill-opacity=".81"/><circle cx="64" cy="64" r="59" fill="none"/><path d="M8 46h112M8 82h112"/></g>'
		ink += _print("YANAGIHARA",64,36,12,1,"#b64047")
		ink += _print("12 · 24",64,73,24,2,"#b64047")
		ink += _print("POST OFFICE",64,101,12,1,"#b64047")
		_stamp = H.svg(ink+"</g>",384,384,"0 0 128 128")
	return _stamp


static func caption() -> Texture2D:
	if _caption == null:
		_caption = H.svg(_print("十二月的柳木原。",290,57,64,4,"#213f60"),1160,152,"0 0 580 76")
	return _caption


static func _print(text: String, x: int, baseline: int, px: int, tracking: int, color: String) -> String:
	var server := TextServerManager.get_primary_interface()
	var font: RID = H.hui().get_rids()[0]
	var scale := px/64.0
	var width := 0.0
	var out := ""
	for character in text:
		var index := server.font_get_glyph_index(font,64,character.unicode_at(0),0)
		if character != " ":
			var shape := server.font_get_glyph_contours(font,64,index)
			var start := 0
			var path := ""
			for last: int in shape.contours:
				path += _outline(shape.points.slice(start,last+1))
				start = last+1
			out += '<path transform="translate(%.3f 0)" d="%s"/>' % [width,path]
		width += server.font_get_glyph_advance(font,64,index).x + tracking/scale
	return '<g fill="%s" transform="translate(%.3f %d) scale(%.5f)">%s</g>' % [color,x-(width*scale-tracking)/2,baseline,scale,out]


static func _outline(points: PackedVector3Array) -> String:
	# TrueType inserts an on-curve midpoint between adjacent quadratic controls.
	if points.is_empty():
		return ""
	var first := points[0]
	var begin := 1
	if first.z == 0:
		begin = 0
		first = points[-1] if points[-1].z == 1 else (first+points[-1])*0.5
	var path := "M%.2f %.2f" % [first.x,first.y]
	for i in range(begin,points.size()):
		var p := points[i]
		if p.z == 1:
			if i == 0 or points[i-1].z == 1:
				path += "L%.2f %.2f" % [p.x,p.y]
		else:
			var q := first if i+1 == points.size() else points[i+1]
			if i+1 < points.size() and q.z == 0:
				q = (p+q)*0.5
			path += "Q%.2f %.2f %.2f %.2f" % [p.x,p.y,q.x,q.y]
	return path + "Z"
