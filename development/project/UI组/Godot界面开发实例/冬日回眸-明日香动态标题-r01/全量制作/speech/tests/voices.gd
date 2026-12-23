extends RefCounted
const ROLES:=[["hiy07c","HIY1045",420],["ban01","BAN1002",480],["bok01","BOK0001",180]]
func capture(host:SceneTree)->Dictionary:
	var n:=0
	var out:=[]
	var receiver:RefCounted=load(host.base_dir+"/../../tests/preview.gd").new()
	var dt:=1.0/60.0
	for role:Array in ROLES:
		var id:String="portrait:"+role[0]
		host.check(host.main.gallery_choose(id),"Missing "+id)
		for i in 19:host.main._process(dt)
		await host.frames(2)
		if not host.state().full:host.main.gallery_command("full")
		host.main.gallery_command("replay")
		for local in int(role[2]):
			host.main._process(dt)
			await host.frames()
			var x:Dictionary=host.state()
			var s:Dictionary=x.stage
			var info:Dictionary=x.audio
			host.check(s.ready and s.id==id and x.full and s.expression_mix==1.0 and not x.original and not x.paused and
				abs(local*dt-x.t)<0.0001 and info.voice_id==role[1] and abs(s.mouth-info.mouth)<0.0001,"Movie at %d"%n)
			out.append([n,id,local,x.t,info.voice_id,info.active,info.elapsed,s.mouth,s.face.get("speech",0),s.blink])
			if (role[0]=="hiy07c" and local in [95,198,369]) or (role[0]=="ban01" and local in [247,351,414]) or (role[0]=="bok01" and local in [14,54,107,171]):
				host.shot("show-%s-%03d"%[role[0],local])
			if not receiver.put_frame(host.out+"/frames/",n,host.root.get_texture().get_image()):
				host.errors.append("File stream stalled")
				return {}
			n+=1
	host.check(n==1080,"Duration")
	return {"frames":n,"trace":out}
