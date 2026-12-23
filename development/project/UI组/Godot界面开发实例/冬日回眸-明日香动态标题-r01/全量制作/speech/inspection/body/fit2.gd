extends RefCounted
const Stage := preload("res://motion/actors/stage.gd")
const IDS := "men01 men01a men01b men02 men02a men02b lr201 lr201a lr201b lr201c lr201d lr201e lr201f lr201g lr201h lr201i chi01 chi01d chi01e chi01f chi01g chi01h asu02j"
const KEEP := "men01 men02 men02a lr201 lr201d lr201f lr201h chi01 chi01d chi01h"
const TIMES := [0.52,0.85,0.925,1.8,3.7,5.5]
const WALK := ["lr201","lr201d","lr201f","lr201g","lr201h","lr201i","lr201e","lr201","men01","men02","men02a","men02b","men01","chi01","chi01d","chi01f","chi01g","chi01h","lr201d","chi01e","asu02j"]


func _state(t: float, original := false) -> Dictionary:
	return {"t":t,"mouth":0.46,"voice":true,"speech":0.87,"original":original}


func _view(host: SceneTree, stage: Control, code: String, save: bool) -> Dictionary:
	await host._frames()
	var im: Image = host.root.get_texture().get_image()
	var slot: Variant = stage._slots[0]
	var p: Vector2 = slot.stage_at(Vector2(slot._shown.pivot.x,0.0))
	var z: Dictionary = stage.snapshot()
	var capture: Dictionary = {"id":z.id,"scale":z.scale,"pivot":slot._shown.pivot,"native":z.size,
		"face":z.face,"mesh_top":p,"rgb":host.stamp(),"stage":slot.position}
	if save:
		var name: String = host.out+"/body-"+code+".png"
		if im.save_png(name)==OK:
			capture.png=FileAccess.get_sha256(name)
	var bg := im.get_pixel(0,0)
	var tops := []
	for u in range(-42,43):
		var x := roundi(p.x)+u
		var first := -1
		for y in 96:
			var color := im.get_pixel(x,y)
			if maxi(absi(color.r8-bg.r8),maxi(absi(color.g8-bg.g8),absi(color.b8-bg.b8)))>12:
				first=y
				break
		tops.append(first)
	capture.tops=tops
	if p.y>16:
		var samples := []
		for y in range(-10,7):
			var stripe := []
			for x in range(-34,35):
				stripe.append(im.get_pixel(roundi(p.x)+x,roundi(p.y)+y).to_rgba32())
			samples.append(stripe)
		capture.cross_section=samples
	return capture


func run(host: SceneTree) -> Dictionary:
	var stage: Control = Stage.new()
	host.root.add_child(stage)
	var errors := []
	var results := {}
	var shots := 0
	for code: String in IDS.split(" "):
		var id := "portrait:"+code
		stage.select(host.rows[id],true)
		for phase: float in TIMES:
			var label: String = "%s-%d" % [code,roundi(phase*1000)]
			stage.tick(0.0,_state(phase))
			var keep: bool = code in KEEP.split(" ") and (phase==3.7 or (phase==0.85 and code in ["men02a","lr201h","lr201f","chi01d"]))
			var rec := await _view(host,stage,label,keep)
			if rec.id!=id or (keep and not rec.has("png")):
				errors.append(label)
			shots += int(keep)
			results[label]=rec
		var slot: Variant=stage._slots[0]
		var tex: Image=slot._shown._sprite.texture.get_image()
		stage.tick(0.0,_state(3.7,true))
		var original := await _view(host,stage,code+"-orig",false)
		var ctx := HashingContext.new()
		ctx.start(HashingContext.HASH_SHA256)
		ctx.update(tex.get_data())
		original.raw=ctx.finish().hex_encode()
		results[code+"-orig"]=original
		stage.tick(0.0,_state(3.7))
		await host._frames()
		if host.stamp()!=results[code+"-3700"].rgb:
			errors.append("toggle "+code)
	stage.select(host.rows["portrait:"+WALK[0]],true)
	for n in range(1,WALK.size()):
		var a: String=WALK[n-1]
		var b: String=WALK[n]
		var x: Dictionary=host.rows["portrait:"+a]
		var y: Dictionary=host.rows["portrait:"+b]
		var face: bool=x.pose_id==y.pose_id and x.outfit==y.outfit and x.camera==y.camera
		stage.tick(0.0,_state(0.85))
		stage.select(y)
		for i in 9:
			var ref: String=b if i==8 or face else a
			stage.tick((0.230 if face else 0.150)/9.0,_state(0.85))
			if stage.snapshot().id!="portrait:"+ref:
				errors.append(a+">"+b+" step "+str(i))
			if i==8 or (not face and i in [0,7]):
				await host._frames()
				if host.stamp()!=results[ref+"-850"].rgb:
					errors.append(a+">"+b+" pixels step "+str(i))
	var file: String=host.out+"/body-fit.json"
	var f := FileAccess.open(file,FileAccess.WRITE)
	f.store_string(JSON.stringify(results))
	f.close()
	var weak := weakref(stage) as WeakRef
	stage.queue_free()
	await host._frames(3)
	if weak.get_ref():
		errors.append("release")
	return {"ok":errors.is_empty(),"errors":errors,"failures":errors,"frames":results.size(),
		"directed":WALK.size()-1,"shots":shots,"sha256":FileAccess.get_sha256(file)}
