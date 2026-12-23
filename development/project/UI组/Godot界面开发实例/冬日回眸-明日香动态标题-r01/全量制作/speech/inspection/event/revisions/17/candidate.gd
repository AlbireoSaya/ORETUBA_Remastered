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


const SUBJECTS := {"5": [0], "6": [0], "20": [0], "39": [0], "58": [0], "185": [0]}

func examine(host:SceneTree,stage:Control,row:Dictionary,card:Dictionary,n:int,blank:String) -> Dictionary:
	var mid:String=row.id
	var actors:Array=card.people
	var clips:Array=REFERENCE[str(n)][2]
	var line:Dictionary={"n":n,"id":mid,"sha256":row.sha256,"size":card.size,"film":[],"failures":[]}
	var previous:int=failures.size()
	stage.select(row,true)
	var status:Dictionary=stage.snapshot()
	if not status.ready or status.id!=mid or not status.error.is_empty():
		failures.append(mid+" selection "+str(status.error))
	else:
		line.lid_reference=status.get("closed_brush","")
		expect(line.lid_reference==PARTNERS.get(str(n),""),mid+" closed drawing")
		stage.tick(0.,{"t":.9,"original":true})
		await host._frames(2)
		line.art=host.stamp()
		expect(line.art==REFERENCE[str(n)][1][0],mid+" original")
		for who in SUBJECTS.get(str(n),[]):
			var actor:int=int(who)
			var pose:Dictionary=actors[actor]
			var onset:float=1.02+1.16*actor+.37*float(pose.phase)
			var clip:Array=[]
			for candidate:Array in clips:
				if int(candidate[0])==actor: clip=candidate
			if clip.is_empty():
				failures.append(mid+" invalid actor window")
				continue
			var cycle:Dictionary={"person":actor,"onset":onset,"samples":[]}
			for frame_index in 30:
				# No forced breath or lid value. Only advance the authored clock.
				var t:float=onset+(frame_index-2)/60.
				stage.tick(0.,{"t":t})
				await host._frames(2)
				var pose_now:Dictionary=stage.snapshot()
				expect(pose_now.ready and not pose_now.original and pose_now.requested==mid and pose_now.id==mid and not pose_now.loading,mid+" frame")
				var v:float=float(pose_now.channels[actor].closure)
				var age:float=t-onset
				var expected:float=smoothstep(0.,.126,age)*(1.-smoothstep(.182,.420,age))
				expect(absf(v-expected)<.0001,mid+" natural progression")
				var image:Image=host.root.get_texture().get_image()
				expect(image.get_size()==WINDOW,mid+" viewport")
				var sample:String="ev-%03d-cycle%02d-p%d"%[n,frame_index,actor]
				var file:String=host.out+"/"+sample+".png"
				var full:String=rgb_stamp(image)
				var patch:Image=image.get_region(Rect2i(clip[1],clip[2],clip[3],clip[4]))
				var saved:=patch.save_png(file)
				expect(saved==OK,mid+" save")
				var evidence:Dictionary={"id":mid,"n":n,"person":actor,"tick":frame_index,"t":t,"closure":v,
					"rect":clip.slice(1),"full":full,"rgb":rgb_stamp(patch),"png":FileAccess.get_sha256(file),"file":sample+".png"}
				host.records[sample]=evidence
				cycle.samples.append(evidence)
				shots+=1
			line.film.append(cycle)
	stage.clear()
	await host._frames(2)
	line.exit_rgb=host.stamp()
	expect(line.exit_rgb==blank and not stage.snapshot().ready,mid+" exit")
	line.failures=failures.slice(previous)
	return line

func switch_samples(_host:SceneTree,_stage:Control,_listing:Array,_empty:String) -> Dictionary:
	return {}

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
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[5, 6, 20, 39, 58, 185, 186],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

