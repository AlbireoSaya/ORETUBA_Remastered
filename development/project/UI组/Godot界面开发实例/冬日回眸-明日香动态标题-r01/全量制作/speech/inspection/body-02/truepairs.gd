extends RefCounted
## Compare two fixed scripts in the original gallery viewport.
const Stage := preload("res://motion/actors/stage.gd")
const Slot := preload("res://motion/actors/slot.gd")
const Art := preload("res://motion/actors/drawing.gd")
const VIEW := Rect2(380,116,1032,774)
const CROP := Rect2i(615,140,472,400)
const STATE := {"t":3.7,"voice":true,"mouth":0.46,"speech":0.87}
const ROOT := "portrait:hiy_"
const FIXED := {"c14x":["c03x","c12x"], "c15x":["c01x","c16x"], "e14x":["e10x"]}
const OTHER := {"c14x":["c10x","c25x"], "c15x":["c05x","c07x","c11x","c13x","c20x","c22x"], "e14x":["e24x"]}
var _host: SceneTree
var _stage: Stage
var _new := false
var _errors := []
var _saved := {}
var _states := []
var _case := ""
var _photo := false
var _checks := 0
var _pure := {}
var _rejected := 0


func _check(test: bool, name: String) -> void:
	_checks+=1
	if not test and _errors.size()<32:
		_errors.append(_case+" "+name)


func _setup(actor: Slot, item: Art, key: String, erase := "") -> void:
	for name in [&"arm_variant",&"arm_peer"]:
		if item.has_meta(name):
			item.remove_meta(name)
	var row: Dictionary=_host.rows[key].duplicate()
	var data: Dictionary=_stage._profiles[key]
	item.id=key
	item.actor=data.actor
	item.pose=data.pose_id
	item.camera=data.camera
	item.outfit=data.outfit
	item.body=data.body
	item.native=Vector2(data.body["size"][0],data.body["size"][1])
	item.pivot=Vector2(data.body.pivot[0],data.body.pivot[1])
	item.zoom=data.body.scale
	item.animated=false
	if erase!="":
		row.erase(erase)
	actor._frame(item,row)
	item.animated=true
	item.region=Rect2(20,30,70,50)


func _scope() -> Dictionary:
	var slot:=Slot.new()
	var script: Script=slot.get_script()
	_new=script.get_script_constant_map().has("ARM_EXPRESSIONS")
	var groups: Dictionary={}
	for key: String in _host.rows:
		if not key.begins_with("portrait:"):
			continue
		var row: Dictionary=_host.rows[key]
		var index:=JSON.stringify([row.actor_id,row.outfit,row.camera,row.pose_id])
		if not groups.has(index):
			groups[index]=[]
		groups[index].append(key)
	var a:=Art.new()
	var b:=Art.new()
	var count:=0
	var removed: Array=[]
	var cross: Array=[]
	for ids: Array in groups.values():
		for i in ids.size():
			_setup(slot,a,ids[i])
			for j in range(i+1,ids.size()):
				_setup(slot,b,ids[j])
				var good:=slot._same_body(a,b)
				_check(a.is_pose(b) and good==slot._same_body(b,a),a.id+b.id)
				if not good:
					removed.append([a.id,b.id])
				count+=1
	_check(count==5424 and groups.size()==341 and removed.size()==91,"original grouping")
	for key: String in FIXED:
		for other: String in FIXED[key]+OTHER[key]:
			var allowed: bool=_new and other in FIXED[key]
			_setup(slot,a,ROOT+key)
			_setup(slot,b,ROOT+other)
			var ok:=slot._registered(a,b)
			_check(not a.is_pose(b) and ok==allowed and slot._registered(b,a)==allowed,key+other)
			cross.append([key,other,ok])
			if other not in FIXED[key]:
				continue
			for field: String in ["eligible","sha256","file"]:
				_setup(slot,a,ROOT+key,field)
				_setup(slot,b,ROOT+other)
				_check(not slot._registered(a,b) and not slot._registered(b,a),"main "+field)
				_setup(slot,a,ROOT+key)
				_setup(slot,b,ROOT+other,field)
				_check(not slot._registered(a,b) and not slot._registered(b,a),"peer "+field)
				_rejected+=2
			for defect: String in ["actor","camera","body","outfit","region","native","zoom","pivot","animated"]:
				_setup(slot,b,ROOT+other)
				match defect:
					"actor": b.actor="bad"
					"camera": b.camera="bad"
					"outfit": b.outfit="bad"
					"region": b.region=Rect2()
					"native": b.native.x+=1.0
					"zoom": b.zoom+=0.00001
					"pivot": b.pivot.y+=1.0
					"animated": b.animated=false
					"body":
						b.body=b.body.duplicate(true)
						b.body.shoulders[0][1]+=0.25
				_check(not slot._registered(a,b) and not slot._registered(b,a),key+other+defect)
				_rejected+=1
	a.free()
	b.free()
	slot.free()
	return {"nominal":count,"removed":removed,"new_pairs":cross,"rejected":_rejected}


func _pick(id: String, instant:=false) -> void:
	_stage.select(_host.rows[ROOT+id],instant)
	_stage.tick(0.0,STATE)


func _shot(tag: String, dt: float, shown: String, target: String, wait: float, age: float) -> String:
	_stage.tick(dt,STATE)
	var info: Dictionary=_stage.snapshot()
	var expected:=smoothstep(0.0,0.230,age)
	_check(info.ready and info.id==ROOT+shown and info.target==ROOT+target and info.pose_pending==(wait>0.0),tag+" id")
	_check(absf(info.pose_wait-wait)<0.000001 and absf(info.expression_mix-expected)<0.000001,tag+" t")
	await _host._frames()
	var stamp: String=_host.stamp()
	if _photo:
		var file: String="pair-"+_case+"-"+tag+".png"
		var path: String=_host.out+"/"+file
		var image: Image=_host.root.get_texture().get_image()
		_check(image.get_region(CROP).save_png(path)==OK,file)
		_saved[file]=FileAccess.get_sha256(path)
	_states.append([_case,tag,info.id,info.target,info.pose_wait,info.expression_mix,stamp])
	if age>=0.230 and _pure.has(shown):
		_check(stamp==_pure[shown],tag+" steady")
	return stamp


func _direction(sign: String, a: String, b: String) -> void:
	var mix:=_new and _photo
	_pick(a,true)
	_pick(b)
	var first:=b if mix else a
	await _shot(sign+"000",0.0,first,b,0.0 if mix else 0.150,0.0 if mix else 0.230)
	await _shot(sign+"114",0.114,first,b,0.0 if mix else 0.036,0.114 if mix else 0.230)
	var half:=await _shot(sign+"115",0.001,first,b,0.0 if mix else 0.035,0.115 if mix else 0.230)
	var raw: Dictionary=STATE.duplicate()
	raw.original=true
	_stage.tick(0.0,raw)
	await _host._frames()
	_check(_stage.snapshot().original and _stage.snapshot().id==ROOT+first,sign+" original")
	_stage.tick(0.0,STATE)
	await _host._frames()
	_check(_host.stamp()==half,sign+" restore")
	_pick(a)
	var back:=await _shot(sign+"back",0.0,a,a,0.0,0.115 if mix else 0.230)
	_check(mix or half==back,sign+" cancel") # Paired reverse RGB is compared to the saved endpoint crops.
	_pick(b)
	var again:=await _shot(sign+"again",0.0 if mix else 0.115,first,b,0.0 if mix else 0.035,0.115 if mix else 0.230)
	_check(again==half,sign+" double")
	await _shot(sign+"116",0.001,first,b,0.0 if mix else 0.034,0.116 if mix else 0.230)
	await _shot(sign+"149",0.033,first,b,0.0 if mix else 0.001,0.149 if mix else 0.230)
	await _shot(sign+"150",0.001,b,b,0.0,0.150 if mix else 0.230)
	await _shot(sign+"230",0.080,b,b,0.0,0.230)


func run(host: SceneTree) -> Dictionary:
	_host=host
	_stage=Stage.new()
	host.root.add_child(_stage)
	_stage.scale=VIEW.size/Vector2(1440,1080)
	_stage.position=VIEW.position
	_stage._load_profiles()
	var scope:=_scope()
	for key: String in FIXED:
		for other: String in FIXED[key]+OTHER[key]:
			_case=key+"-"+other
			_photo=other in FIXED[key]
			_pick(key,true)
			_pure[key]=await _shot("a",0.0,key,key,0.0,0.230)
			_pick(other,true)
			_pure[other]=await _shot("b",0.0,other,other,0.0,0.230)
			await _direction("f",key,other)
			await _direction("r",other,key)
	var ref: WeakRef=weakref(_stage)
	_stage.queue_free()
	_stage=null
	await host._frames(3)
	_check(not ref.get_ref() and _states.size()==280 and _saved.size()==100,"scope or release")
	return {"ok":_errors.is_empty(),"errors":_errors,"failures":_errors,"saved":_saved,"states":_states,
		"checks":_checks,"new":_new,"scope":scope,"pure":_pure}
