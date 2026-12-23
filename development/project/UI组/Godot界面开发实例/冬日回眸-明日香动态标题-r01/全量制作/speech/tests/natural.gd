extends RefCounted
## Use the real gallery and real voice curves. Render the selected times and the same pose with mouth value zero.
const FRAMES:={"hiy07c":[95,198,237,344,369],"ban01":[32,41,198,247,351,414],"bok01":[12,54,93,100,107]}

func exercise(host:SceneTree)->void:
	var dt:=1.0/60.0
	for key:String in FRAMES:
		var buffer:=[]
		var id:="portrait:"+key
		host.check(host.main.gallery_choose(id),"Selection "+id)
		for i in 19:host.main._process(dt)
		await host.frames(2)
		host.main.gallery_command("replay")
		var source:Dictionary=host.data("voices/index.json")[host.rows[id].actor_id]
		var values:Array=JSON.parse_string(FileAccess.get_file_as_string(source.curve))
		for frame in int(FRAMES[key].back())+1:
			host.main._process(dt)
			if frame not in FRAMES[key]:continue
			var st:Dictionary=host.gallery.state()
			var actual:float=st.audio.mouth
			var t:float=frame/60.0
			var at:=t*100
			var value:=lerpf(values[floori(at)],values[floori(at)+1],fposmod(at,1.0))
			host.check(st.stage.id==id and st.voice and st.audio.playing and st.audio.voice_id==source.voice_id and
				abs(st.t-t)<0.00001 and abs(st.audio.elapsed-t)<0.00001 and abs(value-actual)<0.00001 and
				abs(st.stage.mouth-actual)<0.00001,"Voice alignment "+key+str(frame))
			for mode:String in ["panel","full"]:
				if host.gallery.full!=(mode=="full"):host.main.gallery_command("full")
				var label:="%s-%s-%04d"%[key,mode,frame]
				await host.frames(2)
				buffer.append([label,{"id":id,"frame":frame,"time":t,"voice":st.audio,"pose":st.stage,"value":value},host.root.get_texture().get_image()])
				host.stage.tick(0.0,{"t":st.t,"voice":true,"mouth":0.0,"speech":st.stage.face.get("speech",0.0)})
				await host.frames(2)
				buffer.append([label+"-zero",{"id":id,"frame":frame,"time":t,"pose":host.stage.snapshot(),"value":0.0},host.root.get_texture().get_image()])
				host.stage.tick(0.0,{"t":st.t,"voice":true,"mouth":actual,"speech":st.stage.face.get("speech",0.0)})
			host.main.gallery_command("full")
		for q:Array in buffer:host.snap(q[0],q[1],q[2])

