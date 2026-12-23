extends RefCounted
# Take frames from the actual gallery in full view. The runtime handles all selections and timing.
const PROGRAM:=[
	["portrait:asu02",750,{121:"asu02a",256:"asu02b",391:"asu02f",526:"asu02j",661:"asu02"}],
	["portrait:ai_01",450,{140:"ai_01a",292:"ai_01b"}],
	["portrait:hiy05l",420,{}],
	["cg:cg_miy01",240,{}],["cg:hiy09",240,{}],["cg:asu62",240,{}]
]
var ack:=0

func put_frame(dir:String,index:int,image:Image)->bool:
	var began:=Time.get_ticks_msec()
	while index-ack>=3:
		if Time.get_ticks_msec()-began>18000: return false
		OS.delay_msec(2)
		if FileAccess.file_exists(dir+"ack"):
			var f:=FileAccess.open(dir+"ack",FileAccess.READ)
			if f:
				ack=maxi(ack,int(f.get_as_text()))
				f.close()
	image.convert(Image.FORMAT_RGB8)
	var out:=FileAccess.open(dir+str(index%3)+".bin",FileAccess.WRITE)
	if not out: return false
	out.store_buffer(image.get_data())
	out.store_32(index+1)
	out.close()
	return true

func run(host:SceneTree,record:bool) -> Dictionary:
	var main:Node=host.main
	main.set_process(false)
	main.action("gallery")
	var frames:=0
	var trace:=[]
	var dt:=1.0/60.0
	for part in PROGRAM:
		var id:String=part[0]
		if not host.rows.has(id) or not main.gallery_choose(id):
			host.errors.append("Unavailable "+id)
			return {}
		var until:=Time.get_ticks_msec()+5000
		while Time.get_ticks_msec()<until:
			main._process(dt)
			await host._frames()
			var now:Dictionary=host.state().stage
			if now.get("ready",false) and now.get("id")==id: break
		if host.state().stage.get("id")!=id:
			host.errors.append("Loading "+id)
			return {}
		if not host.state().full: main.gallery_command("full")
		main.gallery_command("replay")
		var count:int=part[1] if record or id=="portrait:hiy05l" else (28 if id.begins_with("portrait:") else 5)
		var glasses_half:=false
		var glasses_closed:=false
		var events:Dictionary=part[2]
		if not record and not events.is_empty(): events={10:events.values()[0]}
		var displayed:=id
		var pending:=""
		var cut:=-1
		for n in count:
			if events.has(n):
				pending="portrait:"+str(events[n])
				host.check(main.gallery_choose(pending),"Pick "+pending)
				cut=n+8
			main._process(dt)
			await host._frames()
			if n==cut:
				displayed=pending
				pending=""
			var s:Dictionary=host.state()
			var st:Dictionary=s.stage
			var a:Dictionary=s.audio
			if not (s.full and not s.original and not s.paused and not s.auto and st.get("ready",false) and
				st.get("id")==displayed and st.get("mode")=="dynamic" and absf(s.t-n*dt)<0.0001 and
				(st.get("pose_pending",false)==(pending!=""))):
				host.errors.append("Presentation at %s frame %d: "%[id,n]+str(s))
				return {}
			if id.begins_with("portrait:"):
				host.check(a.voice_id=={"portrait:asu02":"ASU1159","portrait:ai_01":"AI_1350","portrait:hiy05l":"HIY1045"}[id] and
					absf(float(a.mouth)-float(st.mouth))<0.0001,"Audio at %d"%frames)
			else: host.check(a.is_empty(),"CG audio at %d"%frames)
			trace.append([frames,st.id,s.t,st.get("pose_pending",false),st.get("breath",0),st.get("blink",0),
				a.get("mouth",0),a.get("voice_id",""),a.get("elapsed",0),st.get("channels",[])])
			if n in [0,57,131,count-1] or (cut>0 and n in [cut-1,cut]):
				host.shot("film-%04d"%frames)
			if id=="portrait:hiy05l":
				if not glasses_half and st.blink>0.2 and st.blink<0.8:
					host.shot("glasses-half",{"frame":frames})
					glasses_half=true
				if not glasses_closed and st.blink>0.95:
					host.shot("glasses-closed",{"frame":frames})
					glasses_closed=true
			if record and not put_frame(host.out+"/frames/",frames,host.root.get_texture().get_image()):
				host.errors.append("Encoder timeout")
				return {}
			frames+=1
		if id=="portrait:hiy05l":
			host.check(glasses_closed and glasses_half,"Natural blink with glasses")
	main.gallery_command("back")
	main.gallery_command("back")
	await host._frames(3)
	host.check(host.state().is_empty(),"Gallery release")
	return {"frames":frames,"columns":["frame","id","t","pending","breath","blink","mouth","voice_id","elapsed","channels"],"data":trace}

