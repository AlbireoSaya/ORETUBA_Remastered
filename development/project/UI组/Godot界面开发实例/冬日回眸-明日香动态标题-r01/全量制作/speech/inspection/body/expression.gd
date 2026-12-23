extends RefCounted
## A/B only. Preserve the full and actual gallery display scales. All images are
## unmodified pixel rectangles read from the live framebuffer after drawing.
const Stage := preload("res://motion/actors/stage.gd")
const VIEW := Rect2(380,116,1032,774)
const FRAME := Vector2(1440,1080)
const PAIRS := [
	["glass","hiy05a","hiy_e08s"],
	["native","hiy05a","hiy_e08s"],
	["close","hiy_c03x","hiy_c12x"],
	["talk","hiy07c","hiy07h"],
	["pipe","chi01d","chi01h"],
	["beard","ban01","ban01a"],
	["asuka","asu02j","asu02c"],
	["live","hiy05a","hiy_e08s"]
]
var _stage: Control
var _host: SceneTree
var _errors := []
var _saved := {}
var _status := []


func _require(ok: bool, label: String) -> void:
	if not ok:
		_errors.append(label)


func _tick(dt: float, t: float, original := false) -> Dictionary:
	_stage.tick(dt,{"t":t,"voice":true,"mouth":0.46,"speech":0.87,"original":original})
	return _stage.snapshot()


func _frame(label: String, n: int, dt: float, t: float, area: Rect2i) -> String:
	var s := _tick(dt,t)
	await _host._frames()
	var raw: Image=_host.root.get_texture().get_image()
	var image := raw.get_region(area)
	var name := "expr-%s-%02d.png" % [label,n]
	var file: String=_host.out+"/"+name
	_require(s.ready and not s.pose_pending and image.save_png(file)==OK,name)
	_saved[name]=FileAccess.get_sha256(file)
	_status.append([label,n,t,s.id,s.expression_mix,s.blink,s.mouth,_host.stamp()])
	return _status.back()[7]


func _bounds() -> Rect2i:
	var actor: Variant=_stage._slots[0]
	var merged:=Rect2()
	for drawing: Variant in [actor._shown,actor._prior]:
		var p: Vector2=actor.anchor+(drawing.region.position-drawing.pivot)*drawing.zoom
		var extent: Vector2=drawing.region.size*drawing.zoom
		var rect:=Rect2(p,extent)
		merged=merged.merge(rect) if merged.has_area() else rect
	var view: Rect2=merged.grow_individual(118.0,65.0,84.0,96.0)
	var result:=Rect2(_stage.position+view.position*_stage.scale, view.size*_stage.scale)
	return Rect2i(result.grow(1.0)).intersection(Rect2i(0,0,1440,1080))


func run(host: SceneTree) -> Dictionary:
	_host=host
	_stage=Stage.new()
	host.root.add_child(_stage)
	var region := {}
	var full := {}
	var reverse := []
	const START := 3.7
	for p: Array in PAIRS:
		var label: String=p[0]
		var source: String="portrait:"+str(p[1])
		var target: String="portrait:"+str(p[2])
		_stage.position=Vector2.ZERO if label=="native" else VIEW.position
		_stage.scale=Vector2.ONE if label=="native" else VIEW.size/FRAME
		_stage.select(host.rows[source],true)
		_tick(0.0,START)
		await host._frames()
		var from_rgb: String=host.stamp()
		_stage.select(host.rows[target])
		var first := _tick(0.0,START)
		_require(first.id==target and not first.pose_pending and first.expression_mix==0.0,label+" pair")
		if first.pose_pending or not _stage._slots[0]._prior:
			continue
		var region_px := _bounds()
		region[label]=[region_px.position.x,region_px.position.y,region_px.size.x,region_px.size.y]
		var elapsed := 0.0
		var initial := ""
		var last := ""
		var mid := ""
		for n in 16:
			var next: float=n/60.0 if n<7 else (0.115 if n==7 else minf((n-1)/60.0,0.230))
			var clock_t: float=START+next if label=="live" else START
			var stamp := await _frame(label,n,next-elapsed,clock_t,region_px)
			elapsed=next
			if n==0:
				initial=stamp
			if n==7:
				mid=stamp
				_require(absf(_stage.snapshot().expression_mix-0.5)<0.000001,label+" half")
				_tick(0.0,clock_t,true)
				await host._frames()
				var original: String=host.stamp()
				_tick(0.0,clock_t)
				await host._frames()
				_require(host.stamp()==stamp and original!=stamp,label+" pause F2")
			last=stamp
		_require(_stage.snapshot().expression_mix==1.0 and _stage._slots[0]._prior==null,label+" end")
		_stage.select(host.rows[target],true)
		_tick(0.0,START+elapsed if label=="live" else START)
		await host._frames()
		_require(last==host.stamp(),label+" pure endpoint")
		full[label]=[from_rgb,initial,mid,last]
		# Reverse at 1/3 of the transition, then again while paused. A rapid
		# third request must discard both previous textures at the deadline.
		_stage.select(host.rows[source])
		var at := _tick(0.077,START)
		await host._frames()
		var before: String=host.stamp()
		_stage.select(host.rows[target])
		var back := _tick(0.0,START)
		_require(at.id==source and back.id==target and absf(at.expression_mix+back.expression_mix-1.0)<0.00001,label+" reverse")
		await host._frames()
		var after: String=host.stamp()
		_stage.select(host.rows[source])
		_tick(0.230,START)
		await host._frames()
		_require(host.stamp()==from_rgb and _stage.snapshot().expression_mix==1.0,label+" reverse end")
		reverse.append([label,at.expression_mix,back.expression_mix,before,after])
	var weak: WeakRef=weakref(_stage)
	_stage.queue_free()
	_stage=null
	await host._frames(3)
	_require(not weak.get_ref(),"release")
	_require(_saved.size()==128 and reverse.size()==8,"coverage")
	return {"ok":_errors.is_empty(),"errors":_errors,"failures":_errors,"saved":_saved,
		"region":region,"status":_status,"full":full,"reverse":reverse}
