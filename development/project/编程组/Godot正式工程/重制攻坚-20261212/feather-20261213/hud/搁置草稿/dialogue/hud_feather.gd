extends RefCounted
## One supersampled drawing for both corners. Only the quiet central section
## can widen; neither the torn vanes nor the fine quill stretch with a title.
const SCALE := 3
const WIDTH := 320
const HEIGHT := 86
const OUTLINE := """
M22 65 Q33 61 39 53 Q31 57 20 56 Q31 54 42 42
Q35 46 29 44 Q41 42 53 32 L48 39 Q64 26 92 23
Q82 26 77 32 Q90 24 108 22 C134 18 161 20 182 21
Q190 22 196 21 L185 25 Q201 21 211 21 L237 21
Q228 24 220 29 Q236 23 244 21 Q270 19 298 12
L281 21 Q294 17 315 6 Q302 24 276 39 L288 35
Q275 46 249 51 Q266 50 271 48 Q257 57 230 62
Q246 61 250 60 Q242 65 219 68 Q228 65 234 59
Q218 68 207 70 C175 76 126 79 99 77
Q84 76 73 70 L81 76 Q63 74 53 67 Q55 71 62 74
Q46 73 38 68 Q29 65 21 70 Z"""
const PAINT := """
<defs>
 <linearGradient id="silk" x1="0" y1="0" x2="0.1" y2="1">
  <stop stop-color="#d5e7f4"/><stop offset=".23" stop-color="#f3faff"/>
  <stop offset=".49" stop-color="#fffefd"/><stop offset=".76" stop-color="#fffdfa"/>
  <stop offset="1" stop-color="#deedf7"/>
 </linearGradient>
 <linearGradient id="blue" x1="0" y1="0" x2="0.9" y2="0.12">
  <stop stop-color="#96b5d1"/><stop offset=".26" stop-color="#c8ddeb"/>
  <stop offset=".56" stop-color="#d4e6f5"/><stop offset="1" stop-color="#78a3c9"/>
 </linearGradient>
</defs>"""
const SILK := """
<path fill="#ffffff" d="M44 60Q69 28 106 26Q88 32 84 37Q112 20 178 22L150 25L190 23Q174 25 165 28Q203 24 233 22Q213 27 208 33Q232 25 262 21C203 47 121 43 44 60Z"/>
<path fill="#deedf8" d="M47 57 Q66 42 85 36Q72 43 67 50Q72 40 101 32Q81 39 72 51Q61 51 47 57M211 48Q230 29 267 21Q248 27 246 32Q260 24 292 17Q257 31 243 43Z"/>
<path fill="#f8fcff" d="M199 51 Q233 33 273 22Q241 35 237 43Q253 31 290 21Q272 34 254 39Z"/>
<path fill="url(#blue)" opacity=".73" d="M32 64C111 49 189 81 307 14Q260 60 148 68Q92 71 60 63Q58 67 75 72Q60 70 48 65Q43 63 32 64Z"/>
<path fill="#ffffff" d="M56 63Q92 68 138 65Q92 71 78 67L96 74Q78 71 56 63M190 61Q240 51 274 36Q242 54 223 56L237 56Q218 62 190 61"/>
<g fill="none" stroke="url(#blue)" stroke-width=".78" stroke-linecap="round">
 <path d="M19 62Q30 60 39 52M22 52Q31 53 47 40M20 66Q45 63 63 46M47 56Q58 39 78 30M59 50Q67 40 95 29M65 47Q82 33 109 26M85 36Q109 24 145 22M113 27Q137 21 165 22"/>
 <path d="M188 30Q204 24 226 23M212 39Q229 27 250 23M220 41Q238 27 262 23M227 42Q251 28 273 23M239 41Q251 31 283 22M250 39Q263 31 301 17"/>
 <path d="M35 65Q55 67 59 73M54 64Q70 75 90 78M70 64Q89 76 116 76M83 68Q104 76 129 76M168 73Q204 69 224 60M184 68Q212 66 242 54M214 59Q241 57 258 50M238 50Q266 44 283 32"/>
</g>
<g fill="none" stroke="#ffffff" stroke-width="1.05" stroke-linecap="round">
 <path d="M15 63Q35 61 41 47M21 59Q35 54 41 47M28 49Q39 50 52 34M43 54Q54 45 80 34M61 52Q75 39 101 33M78 40Q106 22 142 22M199 38Q234 22 251 21M229 42Q246 29 280 22M244 41Q267 27 294 21M271 30Q292 22 308 12"/>
 <path d="M28 67Q43 64 57 73M43 65Q54 72 69 75M66 65Q77 73 98 75M93 69Q107 74 148 75M152 75Q201 70 219 64M186 65Q232 59 245 54M238 51Q263 46 276 39"/>
</g>
<path fill="#6f94b5" opacity=".75" d="M5 78C67 46 167 95 309 11C173 98 67 50 7 81Q3 82 5 78Z"/>
<path fill="#fffdf4" d="M5 77C63 45 170 94 310 10C171 96 65 49 7 80Q4 81 5 77Z"/>
<path fill="none" stroke="#ffffff" stroke-width=".9" stroke-linecap="round" d="M9 76Q33 62 79 62M169 59Q244 48 308 11"/>
"""
static var _plume: Texture2D
static var _icons := {}

# Generate mipmaps before upload to keep hairlines smooth at fractional
# window scales. No viewport capture or texture readback during play.
static func _texture(body:String,w:int,h:int,view:String) -> ImageTexture:
	var image := Image.new()
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="%s">%s</svg>' % [w*SCALE,h*SCALE,view,body]
	if image.load_svg_from_string(svg)!=OK:
		push_error("无法解析羽毛图形")
		return null
	image.fix_alpha_edges()
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)

static func make(parent:Control, key:String, mirrored:bool=false) -> NinePatchRect:
	if _plume == null:
		# Several translucent edges give a soft contact shadow on pale skies.
		var layers := PAINT
		for width in [8,5,2]:
			layers += '<path transform="translate(0 1.75)" fill="none" stroke="#27496e" stroke-opacity=".075" stroke-linejoin="round" stroke-width="%d" d="%s"/>' % [width,OUTLINE]
		layers += '<path fill="url(#silk)" stroke="#aac4d9" stroke-width=".65" d="%s"/>' % OUTLINE
		_plume = _texture(layers+SILK,WIDTH,HEIGHT,"0 0 320 86")
	var node := NinePatchRect.new()
	node.name = key
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	node.texture = _plume
	node.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	node.patch_margin_left = 88*SCALE
	node.patch_margin_right = 144*SCALE
	node.size = Vector2(WIDTH,HEIGHT)*SCALE
	node.scale = Vector2(-1.0 if mirrored else 1.0,1.0)/SCALE
	node.position = Vector2(1274 if mirrored else 6,3)
	parent.add_child(node)
	return node

static func icon(key:String) -> Texture2D:
	if not _icons.has(key):
		var path:String = {
			"left":"M10 5L3 12L10 19M3 12H21",
			"right":"M14 5L21 12L14 19M21 12H3",
			"menu":"M3 5.5H21M3 12H21M3 18.5H21",
			"back":"M9 4L3 10L9 16M3 10H14Q21 10 21 17V20",
		}[key]
		var px := 22 if key=="back" else 26
		var data := '<path d="%s" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>' % path
		var tex := _texture(data,px,px,"0 0 24 24")
		tex.set_size_override(Vector2i(px,px))
		_icons[key] = tex
	return _icons[key]
