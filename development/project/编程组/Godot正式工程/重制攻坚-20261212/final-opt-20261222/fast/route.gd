extends RefCounted
## Replay only the immutable, admitted ordering of OT and OTR cues. Story
## state, menu selection, branch tests, owner activation and continuation
## records are deliberately absent. The live scene is still authenticated
## by ExecutionStore before every use. A miss takes the regular cue compiler.
const Data:=preload("res://fast/data.gd")
const INDEX:=@PIN@
const ABI:=@ABI@
const CUES:=@CUES@
const PREDECESSORS:=@PREVIOUS@
const PLANS:=@PLANS@
const SUPPLEMENT:=@SUPPLEMENT@
const ADDITIONS:=preload("res://formal/manuscript_pin.gd")
static var _rows:=_read_index()
static var _abi:bool=Engine.get_version_info().hash==ABI


static func _read_index()->Dictionary:
	var bytes:=Data.bounded("res://fast/scenes.idx",INDEX[0],INDEX[1])
	if bytes.is_empty():return {}
	var raw:=bytes.decompress(INDEX[2],FileAccess.COMPRESSION_ZSTD)
	if raw.size()!=INDEX[2]:return {}
	var rows:Variant=JSON.parse_string(raw.get_string_from_utf8())
	if not rows is Dictionary or rows.size()!=INDEX[3]:return {}
	rows.make_read_only()
	return rows


static func version(cues:RefCounted)->bool:
	if not _abi or cues._catalog==null or cues._catalog.SHA256!=CUES or ADDITIONS.SUPPLEMENT_SHA!=SUPPLEMENT:
		return false
	var plans:=[cues.whole_plan,cues.inherited_plan,cues.opening_plan]
	for i in 3:
		if not plans[i]._packed or plans[i].plan_sha!=PLANS[i][0] or plans[i].program_sha!=PLANS[i][1]:
			return false
	return true


static func lookup(cues:RefCounted,scene:Dictionary,pin:String,whole:Variant,supplement:Dictionary)->Dictionary:
	if not version(cues) or cues.ota.owns(scene) or not (whole is bool or (whole is String and whole in ["inherited","opening"])):
		return {}
	var key:String=scene.source+":"+scene.scene+":"+str(whole)
	var row:Array=_rows.get(key,[])
	if row.is_empty() or row[0]!=pin or row[2]!=scene.steps.size() or row[1]!=Data.sha(var_to_bytes(supplement)):
		return {}
	var bytes:=Data._stream_path("res://fast/projection.dat",int(row[3]),int(row[4]),row[6])
	if bytes.is_empty() or row[5]<1 or row[5]>Data.LIMIT:return {}
	var raw:=bytes.decompress(int(row[5]),FileAccess.COMPRESSION_ZSTD)
	if raw.size()!=row[5]:return {}
	var item:Variant=bytes_to_var(raw)
	if not item is Array or item.size()!=4 or not item[0] is PackedInt32Array or not item[1] is Array or not item[2] is Dictionary or not item[3] is String:return {}
	var from:Array=scene.steps
	var sequence:PackedInt32Array=item[0]
	var inserted:Array=item[1]
	var steps:=[]
	steps.resize(sequence.size())
	for i:int in sequence.size():
		var index:=sequence[i]
		if index>=from.size() or index< -inserted.size():return {}
		steps[i]=from[index] if index>=0 else inserted[-index-1]
	var result:=scene.duplicate(false)
	result["steps"]=steps
	result["cue_leading"]=item[2]
	result["cue_revision"]=item[3]
	return result
