extends RefCounted
## Eager validation and lazy rendering for original-dispatch OT scenes.
## A receipt binds the exact logical PNG, approved RGBA raster, WebP bytes,
## patch layout and donor. The caller re-reads and hashes current disk bytes.
## No texture is returned from a receipt. First presentation still goes
## through the full renderer. Unrecognized rows stay on the original path.
const Art:=preload("res://fast/art.gd")
const Data:=preload("res://fast/data.gd")
const DECODER:="4.7.2-stable (official)"
const CODE:="cd51be10f4ff09646bd8f40b7f60b3e5ccdcb6f21c5293b2cd250b5175a64ded"
const TABLE:="d2b27c1da7829b5fd4d4721387208de0ddb1a9de81419af46fc275c52be89aed"
const ACCESS:="8bab28ee387757ae3e197e0bcc2bd7563e79c142248b0bd3943946c425789845"
static var _keys:Dictionary
static var _initialized:=false
static var uses:={"file":0,"replace_rgba":0}
static var enabled:=true


static func _match()->bool:
	if not enabled:return false
	if not _initialized:
		_initialized=true
		if Engine.get_version_info().string!=DECODER or Data.Pins.TABLES.art[1]!=TABLE:return false
		if FileAccess.get_sha256("res://fast/art.gd")!=CODE or FileAccess.get_sha256("res://fast/data.gd")!=ACCESS:return false
		_keys=Data.table("paint")
	return not _keys.is_empty()


static func covered(row:Dictionary)->bool:
	if row.get("request",{}).get("source")!="OT" or not _match():return false
	var parts:Variant=row.get("rendition",{}).get("parts")
	if not parts is Array or parts.size() not in [1,2]:return false
	for item:Variant in parts:
		if not item is Dictionary or not _keys.has(item.get("sha256")):return false
	return true


static func approved(root:String,row:Dictionary,verified:Dictionary)->bool:
	if not covered(row):return false
	var image:Dictionary=row.rendition
	var sizes:={}
	for part:Dictionary in image.parts:
		var role:Variant=part.get("role")
		if not role is String or sizes.has(role):return false
		var key:String=part.sha256
		var path:=root.path_join("objects/%s/%s.png"%[key.left(2),key])
		if verified.get(path)!=key or part.get("path")!="objects/%s/%s.png"%[key.left(2),key]:return false
		var pixels:=Art.info(path)
		if pixels.size() not in [9,10] or pixels[8]!=0:return false
		if pixels.size()==10 and (not pixels[9] is Array or pixels[9].size()!=3):return false
		var parent:Array=[] if pixels[6]=="" else Art.info(Art._parent(path,pixels[6]))
		var receipt:Array=_keys[key]
		if receipt.size()!=2 or String(receipt[1]).length()!=64 or Data.sha(var_to_bytes([pixels,parent]))!=receipt[0]:return false
		var size:=Vector2i(pixels[1],pixels[2])
		var dims:Variant=part.get("raster_size")
		if not dims is Array or dims.size()!=2 or dims[0]!=size.x or dims[1]!=size.y or part.get("bytes")!=pixels[0]:return false
		sizes[role]=size
	if image.get("operation")=="file" and sizes.size()==1 and sizes.has("main"):
		uses.file+=1
		return true
	if image.get("operation")!="replace_rgba" or sizes.size()!=2 or not sizes.has_all(["base","patch"]):return false
	var layout:Variant=image.get("composition",row.get("composition",{}))
	if not layout is Dictionary:return false
	var edges:Variant=layout.get("patch_rect")
	if not edges is Array or edges.size()!=4:return false
	for n:Variant in edges:
		if typeof(n) not in [TYPE_INT,TYPE_FLOAT] or not is_finite(n) or n!=int(n) or n<0 or n>2147483647:return false
	var origin:=Vector2i(edges[0],edges[1])
	var end:=Vector2i(edges[2],edges[3])
	if end.x>sizes.base.x or end.y>sizes.base.y or end-origin!=sizes.patch:return false
	uses.replace_rgba+=1
	return true
