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
const PARTNERS := {"185":"cg:nar25a"}
const PHASES := ["art", "low", "high", "half", "shut", "first", "second", "repeat"]
const REFERENCE := {
	"5":["cg:ai_33",["a73aa549e5062388f17de546e876c0e03179f3109b44d9dc13ec22711e1fc691","511b58a63bfc0082e41d54ce723ea182a20efb448a8ed0578d2c62618b030aa1","fe13bd78bf92d6eabfa84fc6b9c355f19fa30f06b1f434250cf573351072f3ea","d3fcb01a752f5e6a783a2b14d659ddfae38f389a565e511ffbfb8b93bbfe0354","8ff90d1934aae7c0996cc56f7c490503b588009abbf1146eaa803c271324dd56","32420d8fc81e899c5f0a1cdc95c11daa593e632bbde9710846253fe6b2895a80","ad9e324f1b2b6e853ae198c6f57e1ffd7b3d06ede4f289a1dc25ee066fec5c0f","32420d8fc81e899c5f0a1cdc95c11daa593e632bbde9710846253fe6b2895a80"],[[0,827,210,392,310]],[[0,0,1440,210],[0,210,827,310],[1219,210,221,310],[0,520,1440,560]]],
	"6":["cg:ai_33a",["6984dfe09d4010c441d69870c7e29cfa9a44d7ed41b1a4f49d43f1c2f15f9545","6cab01a1c7a74ecd8e723e48f7aa41fa08c284299eb10cfcf5104e9bf52ee306","ccbae4c1459ed9927d523aaeff46befa744cd4915a5b7659720fa8344865b48d","58dc9a76e8bb1796791da8b11dc826d0ca94f422a00560ee99c8f2da2fb7d3a2","78d2933d2637ba72b08a9744368522a2caf0fbfe143b5a2e7b235f93672106cd","71e1b526aa036f29da4e8868a932ce1b298034cdb4f4238c44fc31ea8a33a8b5","c99fe62ccf326048e71b6c79598b1028caa3c1373bab8d8897e558ef644667e0","71e1b526aa036f29da4e8868a932ce1b298034cdb4f4238c44fc31ea8a33a8b5"],[[0,823,198,402,325]],[[0,0,1440,198],[0,198,823,325],[1225,198,215,325],[0,523,1440,557]]],
	"20":["cg:asu06",["acea65d497134266662b1c6ce21af416c66d1e2b93ba8493594b772e7c670983","5c71f1cb37ba1dda57d4b7587fdd6b530053ae5a952d882cde8872093cb5aeb3","049872d16ea9fd94d8cc000043918bcf5a0cd7534a4649c4eeaab32d7ecf27ed","fcb8aaf3bd87c0dc7fd0faf11c62a4cd9a5c3af62c6d2b696e793bd730828c1d","a9ce65cb40fcd8af8606bc1baebd2fb669ba41f801c4516e980c33b2429e7d7e","72762d844167a72926c0c69d04ed2c764d57a5d660349c866a4354a80059385c","8d35b90978bb02ca05bee59fa1acbc3645d204c4fb5e858bf6c867c16484e994","72762d844167a72926c0c69d04ed2c764d57a5d660349c866a4354a80059385c"],[[0,263,359,276,268]],[[0,0,1440,359],[0,359,263,268],[539,359,901,268],[0,627,1440,453]]],
	"39":["cg:cg_ai_01",["66a0f6e07004d83633fc150991ee4a732062ec82a5ccd19e2212c5be887536ce","548e64a1d01a015329075419fa0599129d02b0db974acfb792a7e4a8aeeff2cd","10b83a7e843c8a7fead13d6e6b696507c88dfa09473031b026bec8448c007b49","079068bd8767e6e3a3cfd8f41ede73b3c98057cb1cde39e412b45de74d2ee744","94bc897db6a5270debd708d3692420938c181a4841e51e4d77a503da870cae59","0663c016a1da4be3aeb29361cdba7b7d7ec13f281f6d59b90085768e1f4cfe79","f88ea711f5487c124f5267003e61d0bb8fd6cd17451dd7b7b4f4bb8f0db67c43","0663c016a1da4be3aeb29361cdba7b7d7ec13f281f6d59b90085768e1f4cfe79"],[[0,837,252,267,209]],[[0,0,1440,252],[0,252,837,209],[1104,252,336,209],[0,461,1440,619]]],
	"44":["cg:cg_asu01",["036c34b7e80a1dbafcf6e626d9a26cb8164d5a610a88b0c7962c21cb38e631f6","e2462f3b58d19653bb1c99750a026ff15d340a51321fd847baa5811dd7758e1b","bd595c2383c55ba1f17ad88d5f6346dbf7c523e9204c8097fecffc6ced52df2d","8bd22728d1b3e3483e57c5c815ae1579e32f4d20b1218dc6e0ac4798cdd30d4c","c69b5cdc8f6247ee846d0a0efeb6e96b4c9a396a83f4a6cd707d6473b07d6de3","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4","37b580200879fabb98aaf70d815a41c6d258b05b792fa66a2ae7a3b47dcf0b19","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4"],[[0,258,195,414,318],[1,1126,34,259,224]],[[0,0,1440,34],[0,34,1126,161],[1385,34,55,161],[0,195,258,63],[672,195,454,63],[1385,195,55,63],[0,258,258,255],[672,258,768,255],[0,513,1440,567]]],
	"45":["cg:cg_asu02",["2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f"],[],[[0,0,1440,1080]]],
	"47":["cg:cg_asu05",["43002a4e13afc65c5371ca955831af0e8e5d4141103ba7650a05d80bc758c71d","d181543da2a7a6be029cfe0915e59ced6cb3b6a5e16314e16c26c26278e71480","42708d5873887aff87106a3989cc21a690b1d156c25ce76a9eb91f99b6e0f291","28f67bf0f74cb77e09082dbd9323478c71bda30042a7623efd5fbba1afe7dfa0","7b1672301468ceeb22b46942301b2bcee433e9366e314a16c7834a035c2a5804","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2","62805a986f5375d8170070531b562e5c12cc93fff4c76659815890494c2fbe1d","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2"],[[0,374,180,296,248],[2,1092,0,248,206],[3,151,531,242,196],[4,0,652,209,199]],[[0,0,1092,180],[1340,0,100,180],[0,180,374,26],[670,180,422,26],[1340,180,100,26],[0,206,374,222],[670,206,770,222],[0,428,1440,103],[0,531,151,121],[393,531,1047,121],[393,652,1047,75],[209,727,1231,124],[0,851,1440,229]]],
	"58":["cg:cg_har01",["e1199714f4edee82a3638f0e10829694d4a625e838669ac25976142d40893541","e3db861dbfb9b1719e2d4b03fd0215b5095b7381ecd26eb8332a3676784200b7","87095729da7c2b522f4325467d4399364cba4fce29dabb5145ae0af06149d67f","7f973ac8061b7a1396726da858c4e215e3450576a5660a2e86c6f8586e0a0323","09df7b3c8bbdba158aae95cd7b5403d12ff2409793c6c32d7fd4a8a13b0edb4e","d9ca693d7a24c37ca880d5d888d97533447ea60e5a39b9aad4e6adc4a45ce458","aa10d1af7a0b725fce79d1bbb4b740e42490b83561de3610540212868d595e50","d9ca693d7a24c37ca880d5d888d97533447ea60e5a39b9aad4e6adc4a45ce458"],[[0,317,237,254,218]],[[0,0,1440,237],[0,237,317,218],[571,237,869,218],[0,455,1440,625]]],
	"185":["cg:nar25",["10e8f1bc3272c9d6bff12d9f93344051a658989de9fd89cb8f2e17f0cd28bb0a","ce1fbdd9b2dd2b70451594a79fe0585fb84204aebbd2b4a7f80e07f3eda66667","cebea8772dc9130c2b01d30590bbfd1ffc9aa8ede9f82d74c748ed1d34b1c296","ccbf02b53b94159a1caac1229e7f065328269e917d9b942da2a9e4e21894c887","e7ddc2fead367c0e1b5cd3d1661b7adff0c34d6f81c71ed0e13cd9227e959bd6","64fa8b9f955c8c2eb441ff0a73f9832f4e4081f57f33dff31a7773aa3710f7f1","31f22d7066bdd1c3647068aaf623f103144f741e5ac46bdf364bc2701c31ebae","64fa8b9f955c8c2eb441ff0a73f9832f4e4081f57f33dff31a7773aa3710f7f1"],[[0,734,262,502,356]],[[0,0,1440,262],[0,262,734,356],[1236,262,204,356],[0,618,1440,462]]],
	"186":["cg:nar25a",["7c4cde1e463e9f47ffa50cfd1abb86e79e4ad625984ab87ba36df8aef876bd44","c9b32726bfdcd58256860d8d8ca455e987c49045fbe8e838713bde5546a6af63","1f5f025b712bca4657cf634ce2b39c4e2fc166ddb51e79d0036aec1fd9e06ccf","1f5f025b712bca4657cf634ce2b39c4e2fc166ddb51e79d0036aec1fd9e06ccf","1f5f025b712bca4657cf634ce2b39c4e2fc166ddb51e79d0036aec1fd9e06ccf","466346cb56805f3203b33debc2a13438aa0a2768e44a3ec1d863be8cf8ec7e0a","2306569ca1c4920771b8300b98428d4344a3c341345e65c1f1fd53c11f1a2ab7","466346cb56805f3203b33debc2a13438aa0a2768e44a3ec1d863be8cf8ec7e0a"],[],[[0,0,1440,1080]]]
}

func expect(pass_test:bool, key:String) -> void:
	if not pass_test:
		failures.append(key)

func rgb_stamp(img:Image) -> String:
	img.convert(Image.FORMAT_RGB8)
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(img.get_data())
	return digest.finish().hex_encode()

func frame(host:SceneTree,stage:Control,line:Dictionary,tag:String,state:Dictionary,_keep:bool) -> void:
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
	rec.rgb=rgb_stamp(image)
	var chart:Array=REFERENCE[str(line.n)]
	var expected:String=chart[1][PHASES.find(tag)]
	var label:String="ev-%03d-"%int(line.n)+tag
	rec.reuse=rec.rgb==expected
	if tag in ["high","half","shut"] and line.eyes>0:
		rec.outside=outside_stamp(image,chart[3])
	if not rec.reuse:
		if tag in ["half","shut"] and line.eyes>0 and rec.outside==line.frames.high.outside and line.frames.high.reuse:
			rec.windows=[]
			for clip:Array in chart[2]:
				var person:int=clip[0]
				var key:=label+"-p%d"%person
				var file:String=host.out+"/"+key+".png"
				var region:=image.get_region(Rect2i(clip[1],clip[2],clip[3],clip[4]))
				var saved:=region.save_png(file)
				expect(saved==OK,why+" eye capture")
				var evidence:Dictionary={"n":line.n,"id":line.id,"tag":tag,"person":person,
					"rect":clip.slice(1),"png":FileAccess.get_sha256(file),"rgb":rgb_stamp(region),"file":key+".png"}
				rec.windows.append(evidence)
				host.records[key]=evidence
				shots+=1
		else:
			host.snap(label,{"id":line.id,"n":line.n,"tag":tag,"whole":true},image)
			rec.png=host.records[label].png
			rec.file=label+".png"
			shots+=1
	line.frames[tag]=rec

func outside_stamp(image:Image,parts:Array) -> String:
	var digest:=HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	for p:Array in parts:
		var patch:=image.get_region(Rect2i(p[0],p[1],p[2],p[3]))
		digest.update(patch.get_data())
	return digest.finish().hex_encode()

func eye_stamp(host:SceneTree,clip:Array) -> String:
	var view:Image=host.root.get_texture().get_image()
	return rgb_stamp(view.get_region(Rect2i(clip[1],clip[2],clip[3],clip[4])))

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
		line.lid_reference=current.get("closed_brush","")
		line.lid_us=current.get("lid_us",0)
		expect(line.lid_reference==PARTNERS.get(str(n),""),mid+" registered lid source")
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
				var clip:Array=[]
				for area:Array in REFERENCE[str(n)][2]:
					if int(area[0])==i: clip=area
				if clip.is_empty():
					failures.append(mid+" missing eye area")
					continue
				await host._frames(2)
				var closed:String=eye_stamp(host,clip)
				stage.tick(0.0,{"t":sec,"closure":0.0})
				await host._frames(2)
				var control:String=eye_stamp(host,clip)
				expect(closed!=control,mid+" natural blink is visible "+str(i))
				observation.peaks.append({"t":sec,"closure":v,"window":clip.slice(1),"peak_rgb":closed,"control_rgb":control})
			line.natural.append(observation)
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

func switch_samples(host:SceneTree,stage:Control,listing:Array,empty:String) -> Dictionary:
	var observations:Dictionary={}
	if not REFERENCE.has("44") or not REFERENCE.has("45") or not REFERENCE.has("47"):
		return observations
	# A two-person shot, static photo and a multi-person drawing. After two
	# requests in the same tick, only the last is allowed to replace 44.
	stage.select(listing[43],true)
	stage.tick(0.,{"t":.81})
	await host._frames(2)
	var initial:String=host.stamp()
	expect(initial==REFERENCE["44"][1][5],"initial signed frame")
	stage.select(listing[44],false)
	stage.select(listing[46],false)
	var seen:Array=[]
	var limit:=Time.get_ticks_msec()+12000
	while Time.get_ticks_msec()<limit:
		stage.tick(0.,{"t":.81})
		var active:Dictionary=stage.snapshot()
		if not seen.has(active.id): seen.append(active.id)
		if active.ready and active.id==listing[46].id: break
		await host._frames(1)
	await host._frames(2)
	var view:Dictionary=stage.snapshot()
	var final_rgb:String=host.stamp()
	expect(view.ready and view.id==listing[46].id and not seen.has(listing[44].id),"stale request")
	expect(final_rgb==REFERENCE["47"][1][5],"new signed frame")
	stage.select(listing[44],false)
	stage.clear()
	await host._frames(2)
	var cleared:Dictionary=stage.snapshot()
	expect(not cleared.ready and not cleared.loading and host.stamp()==empty,"clear during pending read")
	observations={"seen":seen,"discarded":view.discarded,"initial":initial,"final":final_rgb,"exit":host.stamp()}
	return observations

func run(host:SceneTree) -> Dictionary:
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
		if not REFERENCE.has(str(idx+1)): continue
		var row:Dictionary=listing[idx]
		expect(row.id==REFERENCE[str(idx+1)][0],"current evidence row")
		var item:Dictionary=await examine(host,stage,row,cards[row.id],idx+1,empty)
		stream.store_line(JSON.stringify(item))
		stream.flush()
		total+=1
	stream.close()
	var switches:Dictionary=await switch_samples(host,stage,listing,empty)
	stage.queue_free()
	await host._frames(2)
	expect(host.stamp()==empty,"exit after last picture")
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[5, 6, 20, 39, 44, 45, 47, 58, 185, 186],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

