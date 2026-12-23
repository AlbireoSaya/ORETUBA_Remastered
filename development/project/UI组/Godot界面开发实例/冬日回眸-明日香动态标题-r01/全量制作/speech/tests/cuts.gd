extends RefCounted
# Compare each RGB frame against the correct static pose at the same breathing,
# expression and speech phase, with the front panel out of the way.
func run(host:SceneTree)->Dictionary:
	var stage:Control=load("res://motion/actors/stage.gd").new()
	host.root.add_child(stage)
	var names:=["asu02","asu02a","asu02b","asu02f","asu02j"]
	var pure:={}
	var pairs:=[]
	var errors:=[]
	const DT:=1.0/60.0
	for key:String in names:
		stage.select(host.rows["portrait:"+key],true)
		pure[key]=[]
		for n in range(11):
			stage.tick(DT if n else 0.0,{"t":1.90+n*DT,"mouth":0.58,"voice":true,"speech":1.0})
			await host._frames()
			var s:Dictionary=stage.snapshot()
			if not s.ready or abs(s.face.mouth-0.58)>1e-5 or s.face.speech<0.999:errors.append([key,n,"No voice"])
			pure[key].append(host.stamp())
			if n==8 or n==9:host.shot("%s-%02d"%[key,n],s)
	for a:String in names:
		for b:String in names:
			if a==b:continue
			stage.select(host.rows["portrait:"+a],true)
			stage.tick(0.0,{"t":1.90,"mouth":0.58,"voice":true,"speech":1.0})
			await host._frames()
			stage.select(host.rows["portrait:"+b],false)
			var seq:=[]
			for n in range(1,11):
				stage.tick(DT,{"t":1.90+n*DT,"mouth":0.58,"voice":true,"speech":1.0})
				await host._frames()
				var s:Dictionary=stage.snapshot()
				var name:String=a if n<9 else b
				var rgb:String=host.stamp()
				var ok:bool=s.id=="portrait:"+name and s.pose_pending==(n<9) and rgb==pure[name][n]
				ok=ok and s.expression_mix==1.0 and abs(s.face.mouth-0.58)<1e-5 and s.face.speech>0.999
				if not ok: errors.append([a,b,n])
				seq.append([n,s.id,s.pose_wait,rgb,ok])
			pairs.append({"a":a,"b":b,"steps":seq})
	stage.queue_free()
	await host._frames(3)
	return {"ok":errors.is_empty(),"failures":errors,"pure":pure,"pairs":pairs}

