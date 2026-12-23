extends RefCounted
## Seek individual sounds in the single packed Prelude catalog. Only the
## offsets are new. Never select a different row on a bucket collision.
const Data:=preload("res://fast/data.gd")
const Ledger:=preload("res://fast/ledger.gd")
const PLACES:={"bindings":10418848,"proof":24,"roles":10417664,"rows":1288,"scene_shas":10411840,"tables":1268}
const SLOTS:=16384
const SIZE:=41638
const SHA:="f177bc92c6d0bdc2203c9939d51d033bf7f353a89f153c7e57790deebfd21c54"
const RAW_SHA:="bdc667b3d5fee7ffc0e470aa7f1a115bbb5500631801ca05649629748ab3c367"
const BUCKET_SHA:="15abf5a469a066b098ce93754dffb5ee6857cb89255cd84b0083a90f2fa30e76"
var _bytes:PackedByteArray
var _offsets:PackedByteArray
var _full:Dictionary={}


static func open(raw:PackedByteArray,producer:Dictionary)->Dictionary:
	if raw.size()!=16491708 or Data.sha(raw)!=RAW_SHA:return {}
	if raw.decode_var(PLACES.proof,false)!=producer:return {}
	if raw.decode_u32(PLACES.tables)!=TYPE_DICTIONARY or raw.decode_u32(PLACES.tables+4)!=4:return {}
	if raw.decode_u32(PLACES.rows)!=TYPE_DICTIONARY or raw.decode_u32(PLACES.rows+4)!=6024:return {}
	if raw.decode_u32(PLACES.bindings)!=TYPE_DICTIONARY or raw.decode_u32(PLACES.bindings+4)!=4607:return {}
	var scenes:Variant=raw.decode_var(PLACES.scene_shas,false)
	var roles:Variant=raw.decode_var(PLACES.roles,false)
	if not scenes is Dictionary or scenes.size()!=63 or not roles is Dictionary or roles.size()!=58:return {}
	var packed:=Data.bounded("res://fast/prelude-score.bin",SIZE,SHA)
	if packed.is_empty():return {}
	var offsets:=packed.decompress(SLOTS*8,FileAccess.COMPRESSION_ZSTD)
	if offsets.size()!=SLOTS*8 or Data.sha(offsets)!=BUCKET_SHA:return {}
	var reader:=new()
	reader._bytes=raw
	reader._offsets=offsets
	var current:={"scene_shas":scenes,"roles":roles,"reader":reader}
	Ledger.seal(current)
	return current


func lookup(binding:bool,key:Variant)->Dictionary:
	if not key is String or key.is_empty() or key.length()>256:return {}
	var shift:=SLOTS*4 if binding else 0
	var slot:int=key.hash()&(SLOTS-1)
	for j in SLOTS:
		var start:=_offsets.decode_u32(shift+slot*4)
		if start==0:return {}
		if _bytes.decode_var(start,false)==key:
			# All keys are ASCII strings. Use the stored byte length and
			# the exact four-byte alignment of the original variant stream.
			var offset:int=start+8+((_bytes.decode_u32(start+4)+3)&~3)
			var row:Variant=_bytes.decode_var(offset,false)
			return row if row is Dictionary else {}
		slot=(slot+1)&(SLOTS-1)
	return {}


func materialize(binding:bool)->Dictionary:
	# Preserve the complete read-only dictionaries for inspectors and
	# non-streaming consumers, including their original enumeration order.
	var field:="bindings" if binding else "rows"
	if Thread.is_main_thread() and _full.has(field):return _full[field]
	var whole:Dictionary=_bytes.decode_var(PLACES[field],false)
	Ledger.seal(whole)
	if Thread.is_main_thread():_full[field]=whole
	return whole
