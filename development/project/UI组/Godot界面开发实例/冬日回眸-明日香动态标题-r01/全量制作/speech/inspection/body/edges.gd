extends RefCounted
## Sample all remaining long alpha contact poses found on source edges. Capture
## the original frames only, with the same actor state as landmarks.gd.
const Stage := preload("res://motion/actors/stage.gd")
const EXAMPLES := "lr201g lr201h lr201i men02a men02b asu01 asu01d nar03g nar03h nar03k pur01"


func run(host: SceneTree) -> Dictionary:
	var stage := Stage.new()
	host.root.add_child(stage)
	var shots := {}
	var errors := []
	var targets := EXAMPLES.split(" ")
	for code: String in targets:
		var id := "portrait:"+code
		var row: Dictionary = host.rows[id]
		stage.select(row,true)
		var phases: Array = [3.7]
		for t: float in phases:
			stage.tick(0.0,{"t":t,"mouth":0.0,"voice":false,"speech":0.0})
			await host._frames(2)
			var state: Dictionary = stage.snapshot()
			var im: Image = host.root.get_texture().get_image()
			if state.id!=id or not state.ready or state.mode!="dynamic" or state.pose_pending or im.get_size()!=Vector2i(1440,1080):
				errors.append("render "+id)
				continue
			var name := "body-%s-%d.png" % [code,roundi(t*1000)]
			var file: String = host.out+"/"+name
			if im.save_png(file)!=OK:
				errors.append("write "+name)
				continue
			shots[name]=FileAccess.get_sha256(file)
	var ref := weakref(stage) as WeakRef
	stage.queue_free()
	await host._frames(3)
	if ref.get_ref() or shots.size()!=11:
		errors.append("release or count")
	return {"ok":errors.is_empty(),"errors":errors,"saved":shots}
