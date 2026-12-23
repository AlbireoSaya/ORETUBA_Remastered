extends RefCounted
const STATES:={"art":[0.0,0.0,true,true],"end":[0.0,0.0,true,false],"mute":[1.0,1.0,false,false],
	"rest":[0.0,1.0,true,false],"weak":[0.25,1.0,true,false],"half":[0.5,1.0,true,false],"peak":[1.0,1.0,true,false]}
var host:SceneTree
var stage:Control
func project(p:Vector2)->Vector2:
	return host.root.get_final_transform()*(stage.get_global_transform_with_canvas()*stage.stage_at(p))
func exercise(tree:SceneTree)->Dictionary:
	host=tree
	stage=host.stage
	var trace:=FileAccess.open(host.out+"/mouth.jsonl",FileAccess.WRITE)
	var raw:=FileAccess.open(host.out+"/mouth.rgb",FileAccess.WRITE)
	var input:Dictionary=host.data("faces/speech.json")
	var voices:Dictionary=host.data("voices/index.json")
	var ids:Array=host.rows.keys() if host.cases.has("all") else input.keys()
	var span:=[]
	for op:String in host.cases:
		if op.begins_with("range:"):
			var v:=op.split(":")
			ids=host.rows.keys().slice(int(v[1]),int(v[1])+int(v[2]))
		if op=="target":ids=JSON.parse_string(FileAccess.get_file_as_string(host.out+"/target.json"))
	var total:=0
	var changed:=[]
	var equal:=[]
	var rest_equal:=[]
	for id:String in ids:
		var row:Dictionary=host.rows[id]
		var profile:Dictionary=host.profiles[id]
		stage.select(row,true)
		var params:Dictionary=input.get(id,{})
		var source:Dictionary=profile.facial.get("mouth",{})
		var rect:Array=source.get("rect",[])
		if rect.size()!=4:
			var native_size:Array=row.size
			rect=[native_size[0]*0.5-40,native_size[1]*0.305-20,80,40]
		var mid:=Vector2(rect[0]+rect[2]*0.5,rect[1]+rect[3]*0.5)
		var actual:=mid
		if params.has("x") and params.has("upper") and params.has("lower"):
			var j:=floori(params.upper.size()*0.5)
			actual=Vector2((params.x[0]+params.x[1])/2.0,(params.upper[j]+params.lower[j])/2.0)
		stage.tick(0.0,{"t":0.81,"speech":0.0,"mouth":0.0,"voice":true})
		var s:Dictionary=stage.snapshot()
		var sx:float=host.root.get_final_transform().x.length()*stage.get_global_transform_with_canvas().x.length()*s.scale
		var origin:=project(mid)
		var corrected:=project(actual)
		var center:=origin.lerp(corrected,0.5)
		var w:=maxi(104,ceili(absf(corrected.x-origin.x)+maxf(1.85*float(rect[2]),2.0*float(params.get("gap",0)))*sx+36))
		var h:=maxi(72,ceili(absf(corrected.y-origin.y)+maxf(1.75*float(rect[3]),2.0*float(params.get("gap",0)))*sx+32))
		var roi:=Rect2i(roundi(center.x-w/2.0),roundi(center.y-h/2.0),w,h).intersection(Rect2i(285,87,774,580))
		host.check(roi.has_area() and s.id==id and s.ready and s.expression_mix==1.0,"Visible "+id)
		if not roi.has_area():continue
		var parts:=[]
		for q:Dictionary in row.get("parts",[]):parts.append(q.get("sha256",str(q.file).get_file().get_basename()))
		var book:={"id":id,"source_size":row.size,"rect":rect,"center":[origin.x,origin.y],"actual_center":[corrected.x,corrected.y],
			"roi":[roi.position.x,roi.position.y,roi.size.x,roi.size.y],"t":0.81,"scale":[sx,sx],"speech_kind":params.get("kind",""),
			"ready":s.ready,"expression_mix":s.expression_mix,"mode":"panel","voice":voices.has(row.actor_id),"actor":row.actor_id,
			"available":not source.is_empty(),"sha256":row.get("sha256",""),"recipe_id":row.get("recipe_id",""),"parts":parts,"states":{}}
		var end:PackedByteArray
		var rest:PackedByteArray
		for mode:String in STATES:
			var a:Array=STATES[mode]
			var enabled:bool=a[2] and voices.has(row.actor_id)
			stage.tick(0.0,{"t":0.81,"mouth":a[0],"speech":a[1],"voice":enabled,"original":a[3]})
			await host.frames()
			var drawn:Dictionary=stage.snapshot()
			var pt:=project(mid)
			var img:=host.root.get_texture().get_image().get_region(roi)
			img.convert(Image.FORMAT_RGB8)
			var data:=img.get_data()
			book.states[mode]={"q":a[0],"speech":a[1],"mouth":drawn.mouth,"orig":a[3],"voice":enabled,"offset":raw.get_position(),
				"bytes":data.size(),"face":drawn.face,"center":[pt.x,pt.y]}
			raw.store_buffer(data)
			if mode=="end":end=data
			elif mode=="rest":rest=data
			elif mode=="mute" and end!=data:changed.append(id)
			elif mode=="peak" and end==data:equal.append(id)
			if mode=="peak" and rest==data:rest_equal.append(id)
		trace.store_line(JSON.stringify(book))
		total+=1
		if total%20==0:
			trace.flush()
			raw.flush()
	var count:=raw.get_position()
	raw.close()
	trace.close()
	host.check(changed.is_empty(),"Mute vs end "+str(changed.slice(0,8)))
	return {"count":total,"requested":ids.size(),"speech":FileAccess.get_sha256("res://motion/faces/speech.json"),
		"index":FileAccess.get_sha256(host.out+"/mouth.jsonl"),"rgb":FileAccess.get_sha256(host.out+"/mouth.rgb"),"bytes":count,
		"mute_different":changed,"peak_equal":equal,"rest_equal":rest_equal}
