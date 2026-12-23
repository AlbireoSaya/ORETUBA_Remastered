extends RefCounted
## Deliberately collect native-frame evidence for same-name, different-source pairs.
const Stage := preload("res://motion/actors/stage.gd")
const PAIRS := [
	["extra_pre_kur01","kur01"],
	["extra_pre_kur01a","kur01a"],
	["extra_pre_kur02","kur02"],
	["extra_pre_kur02d","kur02a"],
	["hiy05a","hiy_e08s"],
	["hiy05b","hiy_e10s"],
	["extra_hiy_022_v123","extra_pre_hiy03a"],
	["extra_hiy_024_v1204","extra_hiy_024_v122"],
	["hiy_c01x","hiy_c14x"],
	["hiy_c03x","hiy_c15x"],
	["hiy_e05x","hiy_e14x"],
	["extra_mas_001","mas02a"]
]
const STATE := {"t":3.7,"voice":true,"mouth":0.46,"speech":0.87}


func _view(host: SceneTree, label: String, save: bool) -> Dictionary:
	await host._frames()
	var im: Image=host.root.get_texture().get_image()
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(im.get_region(Rect2i(0,900,1440,180)).get_data())
	var info := {"rgb":host.stamp(),"bottom":ctx.finish().hex_encode()}
	if save:
		var path: String=host.out+"/body-"+label+".png"
		if im.save_png(path)==OK:
			info.png=FileAccess.get_sha256(path)
	return info


func run(host: SceneTree) -> Dictionary:
	var stage: Control=Stage.new()
	host.root.add_child(stage)
	var errors := []
	var refs := {}
	var observed := []
	var pairs := {}
	for pair: Array in PAIRS:
		for key: String in pair:
			if refs.has(key):
				continue
			stage.select(host.rows["portrait:"+key],true)
			stage.tick(0.0,STATE)
			var info := await _view(host,key+"-3700",true)
			var state: Dictionary=stage.snapshot()
			if not state.ready or state.id!="portrait:"+key or not info.has("png"):
				errors.append("capture "+key)
			refs[key]=info
	for pair: Array in PAIRS:
		stage.select(host.rows["portrait:"+str(pair[0])],true)
		stage.tick(0.0,STATE)
		for j in 2:
			var a: String=pair[j]
			var b: String=pair[1-j]
			stage.select(host.rows["portrait:"+b])
			var pending: bool=stage.snapshot().pose_pending
			var label := a+">"+b
			pairs[label]=pending
			var save: bool=j==0 and a in ["extra_pre_kur01","extra_pre_kur01a","hiy05a","hiy_c01x"]
			for i in 3:
				var dt: float=[0.115,0.035,0.080][i]
				stage.tick(dt,STATE)
				var st: Dictionary=stage.snapshot()
				var keep := save and i==0
				var rec := await _view(host,a+"-mid-3700",keep)
				var ref := a if pending and i==0 else b
				var pure := pending or i==2
				if not st.ready or st.id!="portrait:"+ref or (keep and not rec.has("png")):
					errors.append(label+" drawing "+str(i))
				if refs[ref].bottom!=rec.bottom or (pure and refs[ref].rgb!=rec.rgb):
					errors.append(label+" pixels "+str(i))
				if not pending and i==0 and absf(st.expression_mix-0.5)>0.00001:
					errors.append(label+" fade")
				if pending and i==0 and not st.pose_pending:
					errors.append(label+" early")
				observed.append([label,i,st.id,st.pose_pending,st.expression_mix,rec])
	var weak: WeakRef=weakref(stage)
	stage.queue_free()
	await host._frames(3)
	if weak.get_ref():
		errors.append("release")
	return {"ok":errors.is_empty(),"errors":errors,"failures":errors,"pairs":pairs,"refs":refs,"observed":observed}
