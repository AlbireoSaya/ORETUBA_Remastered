extends RefCounted
## Capture only the existing runtime's 242 accepted main pictures, in browser order.
## All PNGs are unmodified Godot viewport captures. No source directory is needed.
const STAGE := "res://motion/cg/stage.gd"
const CARDS := "93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d"
const ORDER := "ec55609d2ae803207245d485d4b501d267513400b01373fef1e2a8ff7a5346ab"
const WINDOW := Vector2i(1440,1080)
var failures := []
var shots := 0
var total := 0

func expect(pass_test:bool, key:String) -> void:
	if not pass_test:
		failures.append(key)

func rgb_stamp(img:Image) -> String:
	img.convert(Image.FORMAT_RGB8)
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(img.get_data())
	return digest.finish().hex_encode()

func frame(host:SceneTree,stage:Control,line:Dictionary,tag:String,state:Dictionary,keep:bool) -> void:
	stage.tick(0.0,state)
	await host._frames(2)
	var now:Dictionary=stage.snapshot()
	var why:String=line.id+" "+tag
	var valid:bool=now.ready and now.error=="" and now.id==line.id and now.requested==line.id and not now.loading
	expect(valid,why+" load")
	if not valid:
		return
	expect(now.mode==line.mode and now.eyes==line.eyes and now.people==line.people,why+" current layout")
	expect(now.size==line.size and now.channels.size()==line.people,why+" size / channels")
	expect(now.original==(line.mode=="static" or state.get("original",false)),why+" surface visibility")
	if not now.original:
		for ch:Dictionary in now.channels:
			if state.has("closure"):
				expect(is_equal_approx(ch.closure,state.closure),why+" eyelids")
			if state.has("breath"):
				expect(ch.arm==state.breath and ch.neck==state.breath and ch.shoulder==state.breath,why+" breath")
	var image:Image=host.root.get_texture().get_image()
	expect(image.get_size()==WINDOW,why+" viewport")
	var rec:Dictionary={"state":state,"original":now.original,"channels":now.channels}
	if keep and tag not in ["art","half","shut"]:
		var label:String="ev-%03d-"%int(line.n)+tag
		host.snap(label,{"id":line.id,"n":line.n,"tag":tag},image)
		rec.png=host.records[label].png
		rec.file=label+".png"
		shots+=1
	rec.rgb=rgb_stamp(image)
	line.frames[tag]=rec

func stamp(line:Dictionary,tag:String) -> String:
	return line.frames.get(tag,{}).get("rgb","")

func examine(host:SceneTree,stage:Control,row:Dictionary,card:Dictionary,n:int,blank:String) -> Dictionary:
	var began:=Time.get_ticks_usec()
	var published:int=failures.size()
	var mid:String=row.id
	var actors:Array=card.people
	var eyes:=0
	for actor:Dictionary in actors:
		eyes+=actor.get("eyes",[]).size()
	var active:bool=card.mode=="motion"
	var line:Dictionary={"n":n,"id":mid,"sha256":row.sha256,"size":card.size,"mode":"dynamic" if active else "static",
		"people":actors.size(),"eyes":eyes,"frames":{},"natural":[],"failures":[]}
	stage.select(row,true)
	var current:Dictionary=stage.snapshot()
	if not current.ready or current.id!=mid or not current.error.is_empty():
		failures.append(mid+" selection "+str(current.error))
	else:
		line.decode_ms=current.decode_ms
		await frame(host,stage,line,"art",{"t":0.9,"original":true},true)
		await frame(host,stage,line,"low",{"t":0.9,"closure":0.0,"breath":-1.0},active)
		await frame(host,stage,line,"high",{"t":0.9,"closure":0.0,"breath":1.0},active)
		await frame(host,stage,line,"half",{"t":0.9,"closure":0.5,"breath":1.0},eyes>0)
		await frame(host,stage,line,"shut",{"t":0.9,"closure":1.0,"breath":1.0},eyes>0)
		await frame(host,stage,line,"first",{"t":0.81},false)
		await frame(host,stage,line,"second",{"t":3.24},false)
		expect((stamp(line,"first")!=stamp(line,"second"))==active,mid+" natural motion")
		expect((stamp(line,"low")!=stamp(line,"high"))==active,mid+" shoulder movement")
		for tag:String in ["half","shut"]:
			expect((stamp(line,"high")!=stamp(line,tag))==(eyes>0),mid+" "+tag+" isolation")
		expect((stamp(line,"half")!=stamp(line,"shut"))==(eyes>0),mid+" eyelid travel")
		for i in actors.size():
			var person:Dictionary=actors[i]
			if person.get("eyes",[]).is_empty():
				continue
			var peak:float=1.02+1.16*i+float(person.phase)*.37+.154
			var interval:float=4.83+float(person.phase)*.91+.33*(i%3)
			var observation:Dictionary={"person":i,"peaks":[]}
			for sec:float in [peak,peak+interval-.42]:
				stage.tick(0.0,{"t":sec})
				var snapshot:Dictionary=stage.snapshot()
				var v:Array=[]
				for ch:Dictionary in snapshot.channels:
					v.append(ch.closure)
				expect(snapshot.ready and v.size()>i and v[i]>.999,mid+" natural eyelid "+str(i))
				observation.peaks.append({"t":sec,"closure":v})
			line.natural.append(observation)
		var moments:Dictionary={"early":.6,"before":6.6-.2,"peak":6.6,"after":6.6+.2,"later":6.6+1.75,"return":6.6}
		for label:String in moments:
			await frame(host,stage,line,label,{"t":moments[label]},label!="return")
		expect(stamp(line,"return")==stamp(line,"peak"),mid+" return to paper pose")
		await frame(host,stage,line,"repeat",{"t":0.81},false)
		expect(stamp(line,"repeat")==stamp(line,"first"),mid+" clock restart")
		if not active:
			for tag:String in line.frames:
				expect(stamp(line,tag)==stamp(line,"art"),mid+" static "+tag)
		expect(stamp(line,"art")!=blank,mid+" blank original")
	stage.clear()
	await host._frames(2)
	line.exit_rgb=host.stamp()
	var gone:Dictionary=stage.snapshot()
	expect(not gone.ready and not gone.loading and gone.id=="" and gone.requested=="" and line.exit_rgb==blank,mid+" exit")
	line.failures=failures.slice(published)
	line.elapsed_us=Time.get_ticks_usec()-began
	return line

func run(host:SceneTree) -> Dictionary:
	var accepted:Array=[214]
	var start:=1
	var count:=242
	for option:String in host.cases:
		if option.begins_with("range:"):
			start=option.get_slice(":",1).to_int()
			count=option.get_slice(":",2).to_int()
	var cards_sha:=FileAccess.get_sha256("res://motion/cg/index.json")
	var listing:Array=host.data("catalog/index.json").cg
	var encoded:=""
	for row:Dictionary in listing:
		encoded+=str(row.id)+" "+str(row.sha256)+"\n"
	expect(encoded.sha256_text()==ORDER and listing.size()==242,"CG main list")
	expect(cards_sha==CARDS,"CG package index")
	expect(start>0 and count>0 and start+count<=243,"range")
	expect(host.root.size==WINDOW and host.current_scene==null,"empty 1440x1080 stage required")
	if not failures.is_empty():
		return {"ok":false,"failures":failures}
	var cards:Dictionary=host.data("cg/index.json").items
	for row:Dictionary in listing:
		var item:Dictionary=cards.get(row.id,{})
		expect(row.eligible and row.file=="res://motion/assets/"+row.sha256+".blob" and item.get("sha256")==row.sha256 and item.get("mode")==row.mode and item.get("size")==row.size,"asset "+str(row.id))
	if not failures.is_empty():
		return {"ok":false,"failures":failures}
	var target:String=host.out+"/event.jsonl"
	if FileAccess.file_exists(target):
		return {"ok":false,"failures":["use an empty evidence directory"]}
	var stream:=FileAccess.open(target,FileAccess.WRITE)
	if not stream:
		return {"ok":false,"failures":["cannot create event manifest"]}
	var stage:Control=load(STAGE).new()
	host.root.add_child(stage)
	await host._frames(3)
	var empty:String=host.stamp()
	var t:=Time.get_ticks_usec()
	for idx in range(start-1,start+count-1):
		if not accepted.has(idx+1): continue
		var row:Dictionary=listing[idx]
		var item:Dictionary=await examine(host,stage,row,cards[row.id],idx+1,empty)
		stream.store_line(JSON.stringify(item))
		stream.flush()
		total+=1
	stream.close()
	stage.queue_free()
	await host._frames(2)
	expect(host.stamp()==empty,"exit after last picture")
	return {"ok":failures.is_empty() and total==accepted.size(),"failures":failures,"begin":start,"count":total,"range":count,"accepted":accepted,
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

