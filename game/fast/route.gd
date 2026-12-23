extends RefCounted
## Replay only the immutable, admitted ordering of OT and OTR cues. Story
## state, menu selection, branch tests, owner activation and continuation
## records are deliberately absent. The live scene is still authenticated
## by ExecutionStore before every use. A miss takes the regular cue compiler.
const Data:=preload("res://fast/data.gd")
const INDEX:=[38821,"af6c69ddfa142899d8bd3f0d486170a95553f579f81f63427d87f05f323453b8",113186,453]
const ABI:="ed1daf0bf001b61586d9930840f2f1394092c079"
const CUES:="a9d44b362487f3ae3152de4bcff57e824d2b7924ac93945c8246c8ba510ac482"
const PREDECESSORS:={"s01_04a.sob":"s01_03d.sob","s04_26b.sob":"s04_26a.sob","s04_26c.sob":"s04_26b.sob"}
const PLANS:=[["bce295d23d6daa9a2347d8f9d30a9caf9408d63457a40fe9f56536e17a2bce13","46446dcb3add4eac0a5a00cdb7ad846af6a513ba6b79bb58e494cb373cd341d3"],["da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01","60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6"],["dec29fa33aea4434c6e9e10c1e31027b804d3d9375f8e60e7cf0227f0b1b1434","4cac06dbfaf62e763ee201dd9e979911be7f29b8fa371cb273e1ca4cbf57ed50"]]
const SUPPLEMENT:="5934f62cdd1e7c52a0189db8eccf203081256ede673eefc73ed7837f7b20e2e2"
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
