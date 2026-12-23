extends RefCounted
## Frozen frames for title-only eyes. No application changes or persistent state.
func run(host) -> Dictionary:
	var was_processing: bool = host.main.is_processing()
	host.main.set_process(false)
	var captures: Dictionary = {}
	var errors: Array = []
	for index in [12, 13]:
		var scene_id: String = host.main.SCENE_IDS[index]
		var box := Rect2i(485,185,455,280) if index == 12 else Rect2i(240,158,340,310)
		var expected: String = "mis76" if index == 12 else "mis74a"
		if expected != scene_id:
			errors.append("wrong index %d" % index)
			continue
		for level in [0,5,10,14,20,30,45,60,75,90,100,110,120,130,140,850,869,885,902,1030,1052,1077,1100]:
			var p := {"t": 4.0, "scene_index": index, "title": false, "original": false, "panel": false,
				"blink": minf(1.0, float(level) * 0.01), "manual_blink": 0.0, "wind": 0.9, "breath": -0.85,
				"neck_breath": -0.85, "hand_breath": -0.85, "joy": 0.0, "smile": 0.0}
			if level == 110:
				p.joy = 1.0
				p.smile = 1.0
			if level == 120:
				p.original = true
			if level == 130:
				p.t = 0.90
				p.erase("blink")
				p.erase("manual_blink")
			if level == 140:
				p.t = 5.49
				p.erase("blink")
				p.erase("manual_blink")
			if level >= 850:
				p = {"t":float(level) / 1000.0, "scene_index":index, "title":false, "panel":false, "original":false}
			host.main.probe_pose(p)
			await host._frames(4 if level == 0 else 2)
			var state: Dictionary = host.main.probe_state()
			if state.scene_id != scene_id or state.transition:
				errors.append("transition %s %d" % [scene_id,level])
			var name: String = "%s-%03d" % [scene_id,level]
			var img: Image = host.root.get_texture().get_image()
			var path: String = host.out + "/" + name + ".png"
			if img.get_size() != Vector2i(1440,1080) or img.get_region(box).save_png(path) != OK:
				errors.append("image " + name)
			captures[name] = {"pose":p, "frame":host.stamp(), "png":FileAccess.get_sha256(path), "box":str(box)}
			if level in [45, 100]:
				host.shot("whole-" + name, p.duplicate())
	host.main.set_process(was_processing)
	return {"ok": errors.is_empty() and captures.size() == 46, "failures":errors, "captures":captures}
