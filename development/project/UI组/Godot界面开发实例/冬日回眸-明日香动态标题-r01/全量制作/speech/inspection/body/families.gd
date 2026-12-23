extends RefCounted
const Stage := preload("res://motion/actors/stage.gd")
const Slot := preload("res://motion/actors/slot.gd")
const Art := preload("res://motion/actors/drawing.gd")
const ARMS := {"portrait:hiy_c14x":["hiy03b","前臂横放"],"portrait:hiy_c15x":["hiy03","手靠髋部"],
	"portrait:hiy_e14x":["hiy05b","前臂横放"]}
const STATE := {"t":0.85,"voice":true,"speech":0.87,"mouth":0.46}
var errors := []
var _stage: Control
var _events := []


func _check(valid: bool, what: String) -> void:
	if not valid and errors.size()<48:
		errors.append(what)


func _load_row(s: Slot, item: Art, row: Dictionary) -> void:
	if item.has_meta(&"arm_variant"):
		item.remove_meta(&"arm_variant")
	item.id=row.id
	item.actor=row.actor
	item.pose=row.pose_id
	item.outfit=row.outfit
	item.camera=row.camera
	s._frame(item,row)


func _step(label: String, display: String, dt: float, remaining: float) -> void:
	_stage.tick(dt,STATE)
	var info: Dictionary=_stage.snapshot()
	_check(info.ready and info.id=="portrait:"+display and absf(info.pose_wait-remaining)<0.000001,label)
	_check(info.pose_pending==(remaining>0.0),label+" pending")
	_events.append([label,info.id,info.target,info.pose_wait,info.expression_mix])


func run(host: SceneTree) -> Dictionary:
	var s := Slot.new()
	var a := Art.new()
	var b := Art.new()
	var groups := {}
	var names := {}
	for k: String in host.rows:
		if not k.begins_with("portrait:"):
			continue
		var row: Dictionary=host.rows[k]
		var key := JSON.stringify([row.actor_id,row.outfit,row.camera,row.pose_id])
		if not groups.has(key):
			groups[key]=[]
		groups[key].append(k)
		var fix := Slot.arm_pose(row)
		if not fix.is_empty():
			names[k]=fix
			for field in ["id","sha256","file","eligible"]:
				var spoof := row.duplicate()
				spoof.erase(field)
				_check(Slot.arm_pose(spoof).is_empty(),k+" "+field)
	_check(names==ARMS,"menu keys")
	var removed := []
	var count := 0
	for ids: Array in groups.values():
		for i in ids.size():
			var left: Dictionary=host.rows[ids[i]]
			_load_row(s,a,left)
			for j in range(i+1,ids.size()):
				var right: Dictionary=host.rows[ids[j]]
				_load_row(s,b,right)
				var cut: bool=(ARMS.has(left.id)!=ARMS.has(right.id)) or \
					((left.id.begins_with("portrait:kur") or right.id.begins_with("portrait:kur")) and (left.source=="Prelude")!=(right.source=="Prelude"))
				_check(a.is_pose(b) and s._same_body(a,b)==(not cut) and s._same_body(b,a)==(not cut),"pair "+a.id+">"+b.id)
				if not s._same_body(a,b):
					removed.append([a.id,b.id])
				count+=1
	_check(count==5424 and removed.size()==91 and groups.size()==341,"scope")
	a.free()
	b.free()
	s.free()
	_stage=Stage.new()
	host.root.add_child(_stage)
	var proofs := {}
	for k: String in ARMS:
		_stage.select(host.rows[k],true)
		for t: float in [0.85,3.7]:
			_stage.tick(0.0,{"t":t,"voice":true,"speech":0.87,"mouth":0.46})
			await host._frames()
			var im: Image=host.root.get_texture().get_image()
			var file: String="arm-"+k.trim_prefix("portrait:")+"-"+str(roundi(t*1000))+".png"
			var path: String=host.out+"/"+file
			_check(_stage.snapshot().id==k and im.save_png(path)==OK,file)
			proofs[file]=FileAccess.get_sha256(path)
	for group: Array in [["kur01a","extra_pre_kur01","kur01","kur01c"],
			["hiy_c02x","hiy_c14x","hiy_c01x","hiy_c05x"]]:
		var x: String=group[0]
		var y: String=group[1]
		var z: String=group[2]
		var z2: String=group[3]
		_stage.select(host.rows["portrait:"+x],true)
		_step("reset",x,0.0,0.0)
		_stage.select(host.rows["portrait:"+y])
		_step("candidate",x,0.100,0.050)
		_stage.select(host.rows["portrait:"+z])
		_step("replace body",x,0.060,0.090)
		_stage.select(host.rows["portrait:"+z2])
		_step("retain body",x,0.089,0.001)
		_step("commit",z2,0.001,0.0)
		_stage.select(host.rows["portrait:"+y])
		_step("switch",z2,0.149,0.001)
		_stage.select(host.rows["portrait:"+z2])
		_step("cancel",z2,0.100,0.0)
		_stage.select(host.rows["portrait:"+y])
		_step("new target",y,0.150,0.0)
		_stage.select(host.rows["portrait:"+z])
		_step("reverse",y,0.149,0.001)
		_step("back",z,0.001,0.0)
		_stage.select(host.rows["portrait:"+z2])
		_step("expression",z2,0.115,0.0)
		_check(absf(_stage.snapshot().expression_mix-0.5)<0.000001,"face "+z2)
		_step("settled",z2,0.115,0.0)
	var weak: WeakRef=weakref(_stage)
	_stage.queue_free()
	_stage=null
	await host._frames(3)
	_check(not weak.get_ref(),"release")
	return {"ok":errors.is_empty(),"errors":errors,"failures":errors,"names":names,
		"count":count,"removed":removed,"saved":proofs,"events":_events}
