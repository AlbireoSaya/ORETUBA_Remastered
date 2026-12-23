extends RefCounted
## Speech profiles live in source pixel coordinates. The stage never has to
## move a mouth sprite. Keep the source's corner strokes and its own palette.
const Companion := preload("res://motion/faces/companion.gd")
const IO := preload("res://motion/asset_io.gd")
const Parts := preload("res://motion/actors/components.gd")
const TABLE := "res://motion/faces/speech.json"
const N := 128
# These drawings have no open-mouth reference in the approved source.
# Their calibrated pigment profile is intentional. A lost registration
# or a missing image on any other row must keep the drawn mouth still.
const LOCAL_LIPS := [
	"portrait:mar01","portrait:mar01a","portrait:mar01b","portrait:mar01c","portrait:mar01d",
	"portrait:men01","portrait:men01a","portrait:men01b","portrait:men02","portrait:men02a","portrait:men02b",
	"portrait:saw01","portrait:saw01a","portrait:saw01b","portrait:saw01c"
]
static var _profiles := {}
static var _loaded := false


static func _lookup(id: String) -> Dictionary:
	if not _loaded:
		_loaded = true
		Companion._load_rows()
		if FileAccess.file_exists(TABLE):
			var rows: Variant = JSON.parse_string(FileAccess.get_file_as_string(TABLE))
			if rows is Dictionary:
				_profiles = rows
	var row: Dictionary = _profiles.get(id,{})
	if not row.get("kind","") in ["line","teeth","cavity"]:
		return {}
	if row.get("x",[]).size() != 2 or row.get("upper",[]).size() < 2 \
			or row.get("upper",[]).size() != row.get("lower",[]).size():
		return {}
	return row


static func _at(points: Array, u: float, fallback := 0.0) -> float:
	if points.size() < 2:
		return fallback
	var k := u*(points.size()-1)
	var i := mini(floori(k),points.size()-2)
	return lerpf(points[i],points[i+1],k-i)


static func _donor(mat: ShaderMaterial, row: Dictionary, actor: String, data: Image) -> String:
	var key := str(row.get("donor",""))
	if key.is_empty() or actor.is_empty() or row.kind == "cavity":
		return ""
	var other := _lookup(key)
	var item: Dictionary = Companion._rows.get(key,{})
	if other.get("kind","") != "cavity" or item.get("actor_id","") != actor or other.has("turn"):
		return ""
	var band: Array = row.get("donor_band",[0.115,0.885,0.15,0.85])
	if band.size() != 4 or band[0] < 0 or band[1] > 1 or band[0] >= band[1] \
			or band[2] < 0 or band[3] > 1 or band[2] >= band[3]:
		return ""
	var art := Parts.compose(item) if item.has("recipe_id") else IO.image(item)
	if not art:
		return ""
	var origin := Vector2i(floori(other.x[0])-2,floori(other.upper.min())-2)
	var end := Vector2i(ceili(other.x[1])+3,ceili(other.lower.max())+3)
	var box := Rect2i(origin,end-origin).intersection(Rect2i(Vector2i.ZERO,art.get_size()))
	if not box.has_area():
		return ""
	var depth: Array = row.get("depth",[])
	if depth.size() == 2:
		var point := Vector2(depth[0],depth[1])-Vector2(box.position)
		if Rect2(Vector2.ZERO,Vector2(box.size)).has_point(point):
			mat.set_shader_parameter(&"speech_shadow",point/Vector2(box.size))
	for i in N:
		var u := lerpf(band[0],band[1],float(i)/(N-1))
		var x := lerpf(other.x[0],other.x[1],u)-box.position.x
		var a := _at(other.upper,u)-box.position.y
		var b := _at(other.lower,u)-box.position.y
		data.set_pixel(i,2,Color(x/box.size.x,lerpf(a,b,band[2])/box.size.y,
			lerpf(a,b,band[3])/box.size.y,1.0))
	mat.set_shader_parameter(&"speech_interior",ImageTexture.create_from_image(art.get_region(box)))
	return key


static func bind(mat: ShaderMaterial, id: String, size: Vector2) -> Dictionary:
	var row := _lookup(id)
	var item: Dictionary = Companion._rows.get(id,{})
	if row.is_empty() or item.is_empty() or item.get("size",[]).size() != 2:
		return {}
	if Vector2(item.size[0],item.size[1]) != size:
		return {}
	var x0 := float(row.x[0])
	var x1 := float(row.x[1])
	var w := x1-x0
	var gap := float(row.get("gap",0.0))
	if x0 < 0.0 or x1 > size.x or w < 2.0 or gap <= 0.0:
		return {}
	var depth := 0.0
	for j in row.upper.size():
		depth = maxf(depth,float(row.lower[j])-float(row.upper[j]))
	var safe: Array = row.get("safe",[])
	var native: bool = row.kind == "cavity"
	var teeth: bool = row.kind == "teeth"
	var lift := clampf(float(row.get("lift",0.24)),0.0,1.0 if native else 0.7)
	if row.has("turn"):
		# A few comic shouts project below the face at an angle. Data for
		# these paintings is measured in the artist's local lip coordinates.
		var turn: Array = row.turn
		if not native or turn.size() != 3 or absf(turn[2]) > PI*0.5:
			return {}
		mat.set_shader_parameter(&"speech_turn",Vector4(turn[0],turn[1],cos(turn[2]),sin(turn[2])))
	var gate_width := clampf(float(row.get("gate_width",0.065)),0.012,0.25)
	var carry := clampf(float(row.get("carry",0.0)),0.0,w) if native else 0.0
	var data := Image.create(N,3,false,Image.FORMAT_RGBAF)
	var rim := clampf(w*0.018,0.72,2.4)
	for i in N:
		var u := float(i)/(N-1)
		var a := _at(row.upper,u)
		var b := maxf(a,_at(row.lower,u))
		var top := maxf(0.0,_at(row.get("top",[]),u,float(safe[0]) if safe.size()==2 else a-gap-3.0))
		var bottom := minf(size.y,_at(row.get("bottom",[]),u,float(safe[1]) if safe.size()==2 else b+gap*1.4+3.0))
		var gate := clampf(_at(row.get("gate",[]),u,1.0),0.0,1.0)
		gate *= smoothstep(0.0,gate_width,minf(u,1.0-u))
		var arc := pow(maxf(0.0,4.0*u*(1.0-u)),0.78)
		var extra := maxf(0.0,gap-depth)*arc*gate
		if native:
			# A large shout keeps its characteristic silhouette. A shallow
			# painted vowel can close considerably further between syllables.
			extra *= clampf((b-a)/maxf(1.0,depth),0.0,1.0)
		var up := minf(lift*extra,maxf(0.0,(a-top-rim)*0.73))
		var down := minf(extra-up,maxf(0.0,(bottom-b-rim)*0.73))
		data.set_pixel(i,0,Color(a,b,top,bottom))
		var split := _at(row.get("split",[]),u,lerpf(a,b,0.715 if teeth else 0.5))
		data.set_pixel(i,1,Color(up,down,gate,clampf(split,a,b)))
	var donor := _donor(mat,row,str(item.get("actor_id","")),data)
	if not native and donor.is_empty() and (not str(row.get("donor","")).is_empty() or not LOCAL_LIPS.has(id)):
		return {}
	var kind := 3.0 if native else (2.0 if teeth else 1.0)
	var rest := clampf(float(row.get("rest",lerpf(0.095,0.55,smoothstep(0.30,0.62,depth/w)))),0.04,0.82)
	var protect: Array = row.get("protect",[])
	if protect.size()==4:
		mat.set_shader_parameter(&"speech_guard",Vector4(protect[0],protect[1],protect[2],protect[3]))
	mat.set_shader_parameter(&"speech_axis",Vector4(x0,w,kind,rim))
	mat.set_shader_parameter(&"speech_native",Vector4(rest,lift,depth,carry))
	if teeth:
		mat.set_shader_parameter(&"speech_trim",1.0-clampf(float(row.get("enamel",1.0)),0.12,1.0))
	mat.set_shader_parameter(&"speech_path",ImageTexture.create_from_image(data))
	return {"kind":row.kind,"source":id if native else donor,"gap":gap}
