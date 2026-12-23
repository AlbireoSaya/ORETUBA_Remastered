extends RefCounted
# Use the actual gallery at each elapsed frame. A second reading changes only
# the breathing clock, never an amplitude or the audio driver's playhead.
var host:SceneTree
var binary:FileAccess
const PREF:={"asu":"asu02","hiy":"hiy07c","ban":"ban01","bok":"bok01","ai":"ai_01","miy":"miy01","nar":"nar01","mis":"mis01","kob":"kob01","kaz":"extra_kaz_015_v28"}
func image(id:String)->Dictionary:
	var p:Dictionary=host.profiles[id].facial.mouth
	var r:Array=p.rect
	var m:=Vector2(r[0]+r[2]/2.0,r[1]+r[3]/2.0)
	var stage:Control=host.stage
	var u:Vector2=host.root.get_final_transform()*(stage.get_global_transform_with_canvas()*stage.stage_at(m))
	var area:=Rect2i(roundi(u.x)-80,roundi(u.y)-52,160,104).intersection(Rect2i(285,87,774,580))
	var part:=host.root.get_texture().get_image().get_region(area)
	part.convert(Image.FORMAT_RGB8)
	var pixels:=part.get_data()
	var item:={"offset":binary.get_position(),"bytes":pixels.size(),"roi":[area.position.x,area.position.y,area.size.x,area.size.y]}
	binary.store_buffer(pixels)
	return item

func choose(key:String,registered:Dictionary)->String:
	var ids:=[]
	for row:Dictionary in host.rows.values():
		if key!=row.actor_id:continue
		var id:String=row.id
		if key=="y0301":return id
		if not registered.has(id) or not host.profiles[id].facial.mouth.get("speak",false):continue
		if id=="portrait:"+PREF.get(key,key+"01"):return id
		if row.camera=="标准" and not id.contains("extra_") and id.ends_with("01"):ids.push_front(id)
		else:ids.append(id)
	return ids[0] if ids else ""
func exercise(tree:SceneTree)->Dictionary:
	host=tree
	var control:Control=host.gallery
	var plan:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(host.base_dir+"/../voice/times.json")).actors
	var tracks:Dictionary=host.data("voices/index.json")
	var registered:Dictionary=host.data("faces/speech.json")
	var checks:={}
	binary=FileAccess.open(host.out+"/tracks.rgb",FileAccess.WRITE)
	var all:=plan.keys()
	all.append("y0301")
	if host.cases.has("target"):
		all=JSON.parse_string(FileAccess.get_file_as_string(host.out+"/target.json"))
	const DT:=1.0/60.0
	for selected:String in all:
		var direct:=selected.begins_with("portrait:")
		var key:String=host.rows[selected].actor_id if direct else selected
		if host.cases.has("miniset") and key not in ["asu","hiy","ban","bok","y0301"]:continue
		var id:=selected if direct else choose(key,registered)
		host.check(not id.is_empty() and host.main.gallery_choose(id),"Voice selection "+key)
		if not id:continue
		for i in 19:host.main._process(DT)
		await host.frames(2)
		host.main.gallery_command("replay")
		if key=="y0301":
			for i in 91:host.main._process(DT)
			await host.frames()
			var silent:Dictionary=host.state()
			host.check(not silent.audio.available and not silent.audio.playing and silent.stage.mouth==0 and silent.stage.face.get("speech",0.0)==0,"Unvoiced")
			checks[key]={"id":id,"audio":silent.audio,"face":silent.stage.face,"stage_mouth":silent.stage.mouth}
			continue
		var track:Dictionary=tracks[key]
		var points:Dictionary=plan[key].points_60fps
		var cues:={}
		for point:String in ["rest","weak","peak","half"]:
			cues[int(points[point].frame60)]=point
		var tail:=ceili(float(track.duration)*60.0)+8
		cues[tail]="tail"
		var captures:={}
		for n in tail+1:
			host.main._process(DT)
			if not cues.has(n):continue
			var which:String=cues[n]
			var tick:float=n*DT
			await host.frames(2)
			var a:Dictionary=host.state()
			var m:float=a.audio.mouth
			var active:=which!="tail"
			var expected:float=points[which].level if active else 0.0
			var valid:bool=a.stage.id==id and a.stage.ready and not a.stage.pose_pending and a.stage.expression_mix==1.0 and a.voice and a.audio.available and a.audio.voice_id==track.voice_id
			valid=valid and a.audio.active==active and a.audio.playing==active and abs(a.audio.elapsed-tick)<0.0001 and abs(a.t-tick)<0.0001
			valid=valid and abs(m-expected)<0.0001 and abs(a.stage.mouth-m)<0.0001 and ((a.stage.face.speech>0.0) if active else a.stage.face.speech==0)
			host.check(valid,"Voice alignment %s %s"%[key,which])
			var item:={"n":n,"t":tick,"state":a.audio,"face":a.stage.face,"live":image(id),"valid":valid}
			if direct:
				host.shot(id.get_slice(":",1)+"-"+which,{"id":id,"t":tick,"mouth":m,"speech":a.stage.face.speech})
			control.set("_t",0.81)
			control.call("_sample",0.0)
			await host.frames(2)
			var b:Dictionary=host.state()
			host.check(abs(b.t-0.81)<0.0001 and abs(b.audio.elapsed-tick)<0.0001 and abs(b.stage.mouth-m)<0.0001 and abs(b.stage.face.speech-a.stage.face.speech)<0.0001,"Steady "+id)
			item.steady=image(id)
			item.steady_face=b.stage.face
			control.set("_t",tick)
			control.call("_sample",0.0)
			captures[which]=item
		checks[selected]={"id":id,"voice":track,"frames":captures}
	binary.close()
	var details:={"plan":FileAccess.get_sha256(host.base_dir+"/../voice/times.json"),"rgb":FileAccess.get_sha256(host.out+"/tracks.rgb"),"entries":checks}
	if host.cases.has("har"):
		details.har=await sequence(tracks,DT)
	if host.cases.has("reflect"):
		details.reflect=await reflection(tracks.hiy,DT)
	return details

func reflection(track:Dictionary,dt:float)->Dictionary:
	var id:="portrait:extra_hiy_003_v167"
	var captions:=FileAccess.open(host.out+"/reflect.jsonl",FileAccess.WRITE)
	binary=FileAccess.open(host.out+"/reflect.rgb",FileAccess.WRITE)
	var levels:Array=JSON.parse_string(FileAccess.get_file_as_string(track.curve))
	host.check(host.main.gallery_choose(id),"Reflection gallery selection")
	for _step in 19:host.main._process(dt)
	await host.frames(2)
	host.main.gallery_command("replay")
	var total:int=ceili(float(track.duration)*60.0)+12
	for n in total:
		host.main._process(dt)
		await host.frames()
		var a:Dictionary=host.state()
		var t:float=n*dt
		var point:=clampf(t*100,0,levels.size()-1)
		var expected:=lerpf(levels[floori(point)],levels[ceili(point)],point-floorf(point)) if t<float(track.duration) else 0.0
		var valid:bool=a.stage.ready and a.stage.id==id and a.audio.voice_id==track.voice_id and a.voice and abs(a.audio.elapsed-t)<0.0001 and abs(a.t-t)<0.0001
		valid=valid and abs(a.stage.mouth-expected)<0.0001 and abs(a.audio.mouth-expected)<0.0001
		host.check(valid,"Reflection clock "+str(n))
		captions.store_line(JSON.stringify({"id":id,"recording":track.voice_id,"frame":n,"t":t,"mouth":a.audio.mouth,"speech":a.stage.face.speech,"active":a.audio.active,"playing":a.audio.playing,"live":image(id),"expected":expected,"valid":valid}))
	var points:={}
	# Start at voiced weak #177. Leave the presentation clock untouched
	# across both toggles and let the production voice restart on its own.
	host.main.gallery_command("replay")
	for _f in 178:host.main._process(dt)
	for mode:String in ["weak","muted","restored","sound"]:
		if mode in ["muted","restored"]:
			host.main.gallery_command("voice")
		if mode=="sound":
			for _f in 6:host.main._process(dt)
		await host.frames(2)
		var s:Dictionary=host.state()
		var is_on:bool=mode!="muted"
		var elapsed:float=177*dt if mode=="weak" else (6*dt if mode=="sound" else 0.0)
		var mark_time:float=(183 if mode=="sound" else 177)*dt
		var valid:bool=s.stage.ready and s.stage.id==id and s.voice==is_on and s.audio.active==is_on and abs(s.t-mark_time)<0.0001
		valid=valid and abs(s.stage.mouth-s.audio.mouth)<0.0001 and abs(s.audio.elapsed-elapsed)<0.0001
		if mode=="muted":valid=valid and s.stage.face.speech==0.0 and s.stage.mouth==0.0
		if mode=="sound":valid=valid and s.stage.face.speech>0.65 and s.stage.mouth>0.65
		host.check(valid,"Reflection toggle "+mode)
		points[mode]={"live":image(id),"audio":s.audio,"t":s.t,"mouth":s.stage.mouth,"speech":s.stage.face.speech,"valid":valid}
		host.shot("reflect-"+mode,{"id":id,"t":s.t,"audio":s.audio,"mouth":s.stage.mouth})
	captions.close()
	binary.close()
	return {"id":id,"recording":track.voice_id,"frames":total,"points":points,"log":FileAccess.get_sha256(host.out+"/reflect.jsonl"),"pixels":FileAccess.get_sha256(host.out+"/reflect.rgb")}

func sequence(tracks:Dictionary,dt:float)->Dictionary:
	# Re-enter each image without overriding the stage or mouth. Capture
	# every displayed frame, from the start of the line to its quiet tail.
	var details:={}
	binary=FileAccess.open(host.out+"/har.rgb",FileAccess.WRITE)
	var log:=FileAccess.open(host.out+"/har.jsonl",FileAccess.WRITE)
	var focus:Array=["portrait:har01i","portrait:har02i","portrait:mit01b","portrait:dai01b"]
	if host.cases.has("alllines"):
		var roster:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(host.out+"/all-lines.json"))
		focus=roster.ids
		host.check(focus.size()==35 and roster.fps==60 and roster.tail==12,"Complete voiced roster")
	for id:String in focus:
		var track:Dictionary=tracks[host.rows[id].actor_id]
		var levels:Array=JSON.parse_string(FileAccess.get_file_as_string(track.curve))
		host.check(host.main.gallery_choose(id),"HAR selection "+id)
		for _f in 19:host.main._process(dt)
		await host.frames(2)
		host.main.gallery_command("replay")
		var high:=0.0
		var silent:=0
		var n_frames:=ceili(float(track.duration)*60.0)+12
		for n in n_frames:
			host.main._process(dt)
			await host.frames()
			var a:Dictionary=host.state()
			var m:float=a.audio.mouth
			var time:float=n*dt
			var p:=clampf(time*100,0,levels.size()-1)
			var expected:=lerpf(levels[floori(p)],levels[ceili(p)],p-floorf(p)) if time<float(track.duration) else 0.0
			var valid:bool=a.stage.id==id and a.stage.ready and not a.stage.pose_pending and a.stage.expression_mix==1.0 and a.voice and a.audio.available and a.audio.voice_id==track.voice_id
			valid=valid and abs(a.audio.elapsed-time)<0.0001 and abs(a.t-time)<0.0001 and abs(m-expected)<0.0001 and abs(a.stage.mouth-m)<0.0001
			host.check(valid,"HAR frame %s %d"%[id,n])
			if m<0.000001:silent+=1
			high=maxf(high,m)
			log.store_line(JSON.stringify({"id":id,"recording":track.voice_id,"frame":n,"t":time,"mouth":m,"speech":a.stage.face.speech,"active":a.audio.active,"playing":a.audio.playing,"live":image(id),"expected":expected,"valid":valid}))
		host.check(silent>=10 and high>0.65 and not host.state().audio.active,"HAR range "+id)
		details[id]={"peak":high,"quiet":silent,"frames":n_frames}
	log.close()
	binary.close()
	return {"items":details,"log":FileAccess.get_sha256(host.out+"/har.jsonl"),"pixels":FileAccess.get_sha256(host.out+"/har.rgb")}

