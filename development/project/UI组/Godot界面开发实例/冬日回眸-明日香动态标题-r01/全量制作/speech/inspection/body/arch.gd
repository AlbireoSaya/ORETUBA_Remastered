extends RefCounted
const Stage := preload("res://motion/actors/stage.gd")
const ACTORS := "yuu02 yuu02a yuu02b yuu02c yuu02d yuu02e yuu02f yuu02g yuu02h yuu02i yuu02j yuu02k yuu02l yuu02m yuu02n chi01 chi01d chi01h lr201 lr201d lr201f men02 asu02j"
const FOCUS := ["yuu02","yuu02m","yuu02a","yuu02c"]
const SIX := [0.52,0.85,0.925,1.8,3.7,5.5]
const SAME := [["yuu02","yuu02c"],["yuu02c","yuu02"],["yuu02a","yuu02m"],["yuu02m","yuu02a"]]
const WALK := ["yuu02","yuu02m","yuu02","chi01d","yuu02m","lr201f","yuu02","men02","yuu02m","asu02j","yuu02b","yuu02"]
const CROP := Rect2i(526,16,346,100)
var _h: SceneTree
var _s: Control
var _frames := {}
var _errors := []
var _files := {}


func _tick(dt: float, t: float=3.7, raw: bool=false) -> void:
	_s.tick(dt,{"t":t,"voice":true,"mouth":0.46,"speech":0.87,"original":raw})


func _pick(id: String, immediate := false) -> void:
	_s.select(_h.rows["portrait:"+id],immediate)


func _view(id: String, label: String, keep: bool=false) -> String:
	await _h._frames()
	var im: Image=_h.root.get_texture().get_image()
	var data: Dictionary=_s.snapshot()
	var slot: Variant=_s._slots[0]
	var tips := []
	for d: String in slot._crowns:
		if slot._crowns[d].is_visible_in_tree():
			tips.append(d)
	if data.id!="portrait:"+id or not data.ready or _frames.has(label) or tips.size()>1:
		_errors.append(["state",label,id,data.id])
	if keep:
		var name := "arch-"+label+".png"
		var file: String=_h.out+"/"+name
		if im.get_region(CROP).save_png(file)!=OK:
			_errors.append("write "+label)
		_files[name]=FileAccess.get_sha256(file)
	var ctx:=HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	for r in [Rect2i(0,0,1440,16),Rect2i(0,16,526,100),Rect2i(872,16,568,100),Rect2i(0,116,1440,964)]:
		ctx.update(im.get_region(r).get_data())
	var rgb: String=_h.stamp()
	_frames[label]={"id":id,"rgb":rgb,"rest":ctx.finish().hex_encode(),"top":tips,"face":data.face,
		"pending":data.pose_pending,"mix":data.expression_mix,"scale":data.scale,"size":data.size}
	return rgb


func run(host: SceneTree) -> Dictionary:
	_h=host
	_s=Stage.new()
	host.root.add_child(_s)
	for id: String in ACTORS.split(" "):
		_pick(id,true)
		for t: float in SIX:
			_tick(0,t)
			await _view(id,id+"-"+str(roundi(t*1000)),id in FOCUS)
		_tick(0,3.7,true)
		await _view(id,id+"-raw",id in FOCUS)
		var tex: Image=_s._slots[0]._shown._sprite.texture.get_image()
		var ctx:=HashingContext.new()
		ctx.start(HashingContext.HASH_SHA256)
		ctx.update(tex.get_data())
		_frames[id+"-raw"]["raw"]=ctx.finish().hex_encode()
		_tick(0)
		if await _view(id,id+"-return")!=_frames[id+"-3700"].rgb:
			_errors.append("F2 "+id)
	for pair: Array in SAME:
		var a: String=pair[0]
		var b: String=pair[1]
		var name:=a+"-"+b+"-"
		_pick(a,true)
		_tick(0)
		_pick(b)
		_tick(0)
		await _view(b,name+"000",true)
		_tick(0.114)
		await _view(b,name+"114",true)
		_tick(0.001)
		var pause:=await _view(b,name+"115",true)
		_tick(0,3.7,true)
		if await _view(b,name+"F2")!=_frames[b+"-raw"].rgb:
			_errors.append("F2 arm "+name)
		_tick(0)
		if await _view(b,name+"resume")!=pause:
			_errors.append("resume "+name)
		_pick(a)
		_tick(0)
		await _view(a,name+"back",true)
		_pick(b)
		_tick(0)
		if await _view(b,name+"again")!=pause:
			_errors.append("twice "+name)
		_tick(0.001)
		await _view(b,name+"116",true)
		_tick(0.114)
		if await _view(b,name+"230")!=_frames[b+"-3700"].rgb:
			_errors.append("end "+name)
	_pick(WALK[0],true)
	_tick(0)
	for i in range(1,WALK.size()):
		var prev_id: String=WALK[i-1]
		var next_id: String=WALK[i]
		_pick(next_id)
		for n in 9:
			_tick(1.0/60.0)
			var active: String=next_id if n==8 else prev_id
			var id: String="walk-%d-%d"%[i,n]
			if await _view(active,id)!=_frames[active+"-3700"].rgb:
				_errors.append("cut "+id)
	_pick("yuu02m")
	_tick(0.05)
	_pick("yuu02")
	_tick(0.15)
	if await _view("yuu02","cancel")!=_frames["yuu02-3700"].rgb:
		_errors.append("cancel")
	var ref: WeakRef=weakref(_s)
	_s.queue_free()
	_s=null
	await host._frames(3)
	if ref.get_ref() or _files.size()!=48:
		_errors.append("release or coverage")
	return {"ok":_errors.is_empty(),"errors":_errors,"failures":_errors,"frames":_frames,"saved":_files}
