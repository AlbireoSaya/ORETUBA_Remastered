extends RefCounted
## Additional samples identified by the full body's measured extrema. Capture
## the original frames only, with the same actor state as landmarks.gd.
const Stage := preload("res://motion/actors/stage.gd")
const EXAMPLES := "lr201e asu05n asu_a06x asu_g13x hiy_e05l kaz01b kaz01h extra_kaz_001 nar04a sak01c sak02c kin01a"
const CREST := "asu02j asu02c"


func run(host: SceneTree) -> Dictionary:
	var stage := Stage.new()
	host.root.add_child(stage)
	var shots := {}
	var errors := []
	var targets := EXAMPLES.split(" ")
	targets.append_array(CREST.split(" "))
	for code: String in targets:
		var id := "portrait:"+code
		var row: Dictionary = host.rows[id]
		stage.select(row,true)
		var phases: Array = [0.925] if code in CREST.split(" ") else [0.85,3.7]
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
	if ref.get_ref() or shots.size()!=26:
		errors.append("release or count")
	return {"ok":errors.is_empty(),"errors":errors,"saved":shots}
