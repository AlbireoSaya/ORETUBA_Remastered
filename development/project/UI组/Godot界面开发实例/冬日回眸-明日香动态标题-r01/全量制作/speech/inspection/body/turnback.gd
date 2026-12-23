extends RefCounted
const Stage := preload("res://motion/actors/stage.gd")
const PAIRS := [
	["asuka","asu02j","asu02c"],["talk","hiy07c","hiy07h"],
	["pipe","chi01d","chi01h"],["pipeup","chi01f","chi01h"],
	["beard","chi01","chi01c"],["glass","hiy05a","hiy_e08s"]]
const GALLERY := Rect2(380,116,1032,774)
const CROP := Rect2i(590,157,550,355)
const STATE := {"t":3.7,"voice":true,"speech":0.87,"mouth":0.46}
var _h: SceneTree
var _s: Control
var _errors := []
var _saved := {}
var _checks := []


func _capture(label: String, tag: String, save: bool) -> String:
	await _h._frames()
	if save:
		var name := "turn-"+label+"-"+tag+".png"
		var path: String=_h.out+"/"+name
		var frame: Image=_h.root.get_texture().get_image()
		if frame.get_region(CROP).save_png(path)==OK:
			_saved[name]=FileAccess.get_sha256(path)
		else:
			_errors.append("save "+name)
	return _h.stamp()


func _input(id: String, delta: float, now: bool) -> Dictionary:
	_s.select(_h.rows["portrait:"+id],now)
	_s.tick(delta,STATE)
	return _s.snapshot()


func run(host: SceneTree) -> Dictionary:
	_h=host
	_s=Stage.new()
	host.root.add_child(_s)
	_s.scale=GALLERY.size/Vector2(1440,1080)
	_s.position=GALLERY.position
	for pair: Array in PAIRS:
		var label: String=pair[0]
		var a: String=pair[1]
		var b: String=pair[2]
		_input(a,0.0,true)
		var pure := await _capture(label,"source",true)
		for ms in [114,115,116]:
			var start := _input(b,0.0,false)
			if start.id!="portrait:"+b or start.pose_pending or start.expression_mix!=0.0:
				_errors.append("start "+label)
			if ms==115:
				await _capture(label,"first",true)
			_s.tick(float(ms)/1000.0,STATE)
			var mid: Dictionary=_s.snapshot()
			var p := await _capture(label,"middle",ms==115)
			var back := _input(a,0.0,false)
			var q := await _capture(label,"reverse",ms==115)
			if back.id!="portrait:"+a or back.pose_pending or absf(mid.expression_mix+back.expression_mix-1.0)>0.000001:
				_errors.append("reverse "+label)
			_s.tick(0.0,STATE)
			var frozen := await _capture(label,"pause",false)
			if frozen!=q:
				_errors.append("pause "+label)
			_input(b,0.0,false)
			var again := await _capture(label,"again",false)
			if p!=again:
				_errors.append("twice "+label)
			_input(a,0.0,false)
			_s.tick(float(ms)/1000.0,STATE)
			var end: Dictionary=_s.snapshot()
			var last := await _capture(label,"pure",false)
			if end.id!="portrait:"+a or end.expression_mix!=1.0 or pure!=last:
				_errors.append("end "+label)
			_checks.append([label,ms,mid.expression_mix,back.expression_mix,p,q])
	var weak: WeakRef=weakref(_s)
	_s.queue_free()
	_s=null
	await host._frames(3)
	if weak.get_ref() or _checks.size()!=18 or _saved.size()!=24:
		_errors.append("release or count")
	return {"ok":_errors.is_empty(),"errors":_errors,"failures":_errors,"checks":_checks,"saved":_saved,
		"crop":[CROP.position.x,CROP.position.y,CROP.size.x,CROP.size.y]}
