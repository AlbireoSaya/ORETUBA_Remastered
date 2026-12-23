extends RefCounted
## One immutable neutral shape for the full-height sheet, plus three padded
## variants. Every actor receives private arrays, including stream weights.
const Geometry:=preload("res://fast/geometry.gd")
const BOUND:="78458763dc80855b39d2df380f9d4478193ccc576c39be7b71666bfb4de8b1af"
const WIRE:=279185
const BYTES:=1147484
const COUNT:=7280
static var _basis:Array=[]
static var _fitted:Dictionary={}


static func _load()->bool:
	if not Thread.is_main_thread():return false
	if not _basis.is_empty():return true
	if BYTES<COUNT*16 or BYTES>2*1048576:return false
	var payload:=Geometry.Data.bounded("res://fast/sheet.bin",WIRE,BOUND)
	if payload.is_empty():return false
	var packet:=payload.decompress(BYTES,FileAccess.COMPRESSION_ZSTD)
	if packet.size()!=BYTES:return false
	var shape:Variant=bytes_to_var(packet)
	if not shape is Array or shape.size()!=2 or not shape[0] is Array or not shape[1] is Dictionary:return false
	var row:Array=shape[0]
	if row.size()!=12 or row[0].size()!=COUNT or row[1].size()!=COUNT or row[2].size()!=42660:return false
	for field in [3,4,5,6,7]:
		if row[field].size()!=COUNT:return false
	if row[8].size()!=row[9].size() or row[8].size()>COUNT:return false
	for field in [10,11]:
		if row[field].size()!=6:return false
		for lane in row[field]:
			if lane.size()!=row[field][0].size():return false
	_basis=row
	_fitted=shape[1]
	return true


static func bind_body(body:RefCounted)->bool:
	if not _load():return false
	body.rest=_basis[0].duplicate()
	body.uv=_basis[1].duplicate()
	body.indices=_basis[2].duplicate()
	body._head=_basis[3].duplicate()
	body._lift=_basis[4].duplicate()
	body._sleeve=_basis[5].duplicate()
	body._weight=_basis[6].duplicate()
	body._brace=_basis[7].duplicate()
	body._bent=_basis[8].duplicate()
	body._reach=_basis[9].duplicate()
	Geometry._fill(body._hair,_basis[10])
	Geometry._fill(body._silk,_basis[11])
	return true


static func padded(view:RefCounted,picture:Dictionary)->bool:
	if not _load() or view._sheet.rest!=_basis[0]:return false
	var key:=Geometry.Data.sha(var_to_bytes([picture.size,picture.scale,picture.pivot,picture.get("bounds",[])]))
	var row:Array=_fitted.get(key,[])
	if row.size()!=2 or row[0].size()!=COUNT or row[1].size()!=COUNT:return false
	view._rest=row[0].duplicate()
	view.uv=row[1].duplicate()
	return true
