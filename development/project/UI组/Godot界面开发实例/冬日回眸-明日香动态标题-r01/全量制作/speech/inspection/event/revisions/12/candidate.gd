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
const PARTNERS := {"130":"cg:kob27a","180":"cg:nar13c"}
const PHASES := ["art", "low", "high", "half", "shut", "first", "second", "repeat"]
const REFERENCE := {
	"8":["cg:ai_36",["f3823fcde3986c5b7736f5a828278a82dfd7b6cfed4962f252802cc65fb882cf","dee6e5fcc1e2c66640671dbc206ba40b0be39fb2630a5836692332753ab75e29","b5c9106a777ec3a96b6dbc8e491144b1337d76563233e79cae7721ae9656729c","c6d019e87c99908ab8517eefb79aa75a7bbd7e485e76d8b685d63b56186bf94a","a72473639f0ce3a54842cec4940bbaadad73c6fefc498fe0268f738ab73b3220","589a2338d71469f7c9615011c5679f4520acf682052e0de51a3d582b28a6d23e","189eb29ec005e6835a6ceb03cf954a29a9fbe46ca5d1f46c55a7205bdc3a460c","589a2338d71469f7c9615011c5679f4520acf682052e0de51a3d582b28a6d23e"],[[0,557,84,380,334]],[[0,0,1440,84],[0,84,557,334],[937,84,503,334],[0,418,1440,662]]],
	"11":["cg:ai_38",["ca1dd5bc0909398cd1ef7d23ae5cc2abe492e8c9e69e4ad1ceca2f4b2e2e0a53","81719022e1a1eea127ab5c643d5d88333901f8c399f93920b9c81bc1b4ed0007","74372c13af367651e911232c601fec2721ba4f9bffdfe1874854cc51e7358fde","e813f7e91d05d054c950ef969542a2fc67460f78e8700c419e7de223531e7d91","60b19cdcd663faba7be6136bb0f29fb4de1e69f5ba786cce841d83401f323201","8fe2ebdbb548c1a6e2b8fff20bf8c2ded6d0e07dfe043ac028f4f822267b6ae4","f14546c03fdde1c747bfe6cb9dc81e32808f27584ea4c3879cc63dc164b6599b","8fe2ebdbb548c1a6e2b8fff20bf8c2ded6d0e07dfe043ac028f4f822267b6ae4"],[[0,254,285,734,427]],[[0,0,1440,285],[0,285,254,427],[988,285,452,427],[0,712,1440,368]]],
	"47":["cg:cg_asu05",["43002a4e13afc65c5371ca955831af0e8e5d4141103ba7650a05d80bc758c71d","d181543da2a7a6be029cfe0915e59ced6cb3b6a5e16314e16c26c26278e71480","42708d5873887aff87106a3989cc21a690b1d156c25ce76a9eb91f99b6e0f291","28f67bf0f74cb77e09082dbd9323478c71bda30042a7623efd5fbba1afe7dfa0","7b1672301468ceeb22b46942301b2bcee433e9366e314a16c7834a035c2a5804","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2","62805a986f5375d8170070531b562e5c12cc93fff4c76659815890494c2fbe1d","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2"],[[0,374,180,296,248],[2,1092,0,248,206],[3,151,531,242,196],[4,0,652,209,199]],[[0,0,1092,180],[1340,0,100,180],[0,180,374,26],[670,180,422,26],[1340,180,100,26],[0,206,374,222],[670,206,770,222],[0,428,1440,103],[0,531,151,121],[393,531,1047,121],[393,652,1047,75],[209,727,1231,124],[0,851,1440,229]]],
	"70":["cg:cg_kob04b",["3421901eb354027a5378def0e23f144bba11f0b89f90711783ce8101d3142890","804bbe60ae9660dc6343a9fe3f3da35234f995590c6c9c9ddd191a44f50a67a0","047c56de91efaefc6518e6bce1cf8e828efbf6ac6cd6648c922c4062bad81da4","88e74251b5f44e6dd0fb6c4dde25378816d5944eb74df04cd58e5642b41b87d2","063ecb3788fcaa9b0154a09c70dd15dd4c3e245b8239fe9b87293a5e909a0af6","37d03b0c91c572d7216347c4de358bfa407f0d6d02682a56e82ced6129666a14","eb8879f676eca495aa6eb32faca872c4d6ed2d27f0952979e1b20c9a9c213e84","37d03b0c91c572d7216347c4de358bfa407f0d6d02682a56e82ced6129666a14"],[[0,805,290,328,300]],[[0,0,1440,290],[0,290,805,300],[1133,290,307,300],[0,590,1440,490]]],
	"90":["cg:hiy10",["5041e7355ea75928e39bd7b8e0b1cbf0c6552ed3b90466666022e0527f1753c4","32bff50956b39a8abd179ac3c581bd5a2457f61e6708ea8cf5f3c3a8e09f35a1","1868a950b8874b403fa26e1b5c6c0c7f270ca727059a018cab31e020dcc06ee3","d3b7f1b0c7996860d04082e4b75da17a5ca3e03425bb71c2e720bf09afe95d5d","83583cd0cb3796b842a0f42420ae92e1dfadea41ae4c39fd80b4e92917542066","3889c3894a3658787312bc4c39656ab78c4228b4fe64297e8e83d6fea4e10efe","afcde633408f4fbeb4b492dd65f3742c0270f44261e1260d3d5d562c44cb9858","3889c3894a3658787312bc4c39656ab78c4228b4fe64297e8e83d6fea4e10efe"],[[0,147,139,297,288]],[[0,0,1440,139],[0,139,147,288],[444,139,996,288],[0,427,1440,653]]],
	"130":["cg:kob27",["50516b894869b945dd98924cb4a6d7360e40b4dd49c265e96cbecfd6d5804fee","2c3974781c538c51ec16895eb5a8e5c0c592aa4f260c0992dd70bde1047eb035","700b4c76c93cc7a2c26ab262351813609bce1215ed9081536eba10fa91ef4378","19f91ce6e1b7708cfe44003043f49a257cc31523d8e8245029d252fd047a4859","a45268b88bab7b0d51e2f786365b7dd7554d1b58e10c454cca0105ef0718703e","9c797bed1dbd5b45fb0613395ccd300804d205b4a6e53ccb202bf8a208638553","fb4b6f8759f3cd9f77beb0a46c7ad68b2b24102f0fba76205bda0a4a7f8fab79","9c797bed1dbd5b45fb0613395ccd300804d205b4a6e53ccb202bf8a208638553"],[[0,468,417,500,241]],[[0,0,1440,417],[0,417,468,241],[968,417,472,241],[0,658,1440,422]]],
	"131":["cg:kob27a",["a317a3ec688c33feab46da3da60559e04a043512c4f654aae2ce50e87297667a","4e7867c2ddc4dfec5cd92f58d7a32840bc73b4cf7b3b32caacd75eea3ae2954e","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","85f71957644002edcece230989df53408fef40491ca240fab2bb9f75489fa7ae","51c60103378c6cfac650b1c251b0e4bfc6c81a66e1da8325bd90e364a489e3ad","85f71957644002edcece230989df53408fef40491ca240fab2bb9f75489fa7ae"],[],[[0,0,1440,1080]]],
	"157":["cg:mis72",["c7ef100446bb8249fc5cbf2780cf085a21dfc6119e5b79c19ed44a02cdc2713e","b28260699f889a714431bb52b0bf4a25acbbf1daf1b84a5a8bec77e48ef05c56","a6dab603fd129f28956fc14f007db2588c8294216aca41259a355947c60a8b7e","976476f61a7d1e0d1df7157b6efef870030b5e5481d62a2d6a52ced6f32d5511","e0aad6dbd8c2e111c54058ef499801cc898f71682cbd06853a5930834f1fd70f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74","1d5dbf17111dbb88e4cc1462f4e5ac6e5f037cc9a4e497d28e6fd038df03844f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74"],[[0,386,172,271,286],[1,830,21,245,218]],[[0,0,1440,21],[0,21,830,151],[1075,21,365,151],[0,172,386,67],[657,172,173,67],[1075,172,365,67],[0,239,386,219],[657,239,783,219],[0,458,1440,622]]],
	"160":["cg:mis74a",["f3640322d01e9babab56ef8782ed8dcfd4cd322edbb4021a4db5a35e57f2e71f","fcbc18d398e664e533f6a3f34aa64160c5fe94a60324f70d17724c8a96eb4fb6","47c0315ce1cbd57800a7eee99f7e1fbcae2daf247b0e2856a43220b2c76b2825","7cbaa484be89c1ccb6cb7e167343d02b64a6b4087b5525bd1ed972184d21df56","cdf8764fdab69c99460664046881b9e965695a933ebf6950efe34f7cf8cec877","050660f9569a4a0dde1c1975c89b2ce68e94aea0791a72fe594c783cfe7de91f","a3db0b5a55cc43f81260cef81facb98094d4dfd2f8901e8b0425c29c59321960","050660f9569a4a0dde1c1975c89b2ce68e94aea0791a72fe594c783cfe7de91f"],[[0,245,176,361,307]],[[0,0,1440,176],[0,176,245,307],[606,176,834,307],[0,483,1440,597]]],
	"180":["cg:nar13",["1d938fb119b131e12e2fcad0bb3227b5687353a6a70d53ebfb74c8072c5864aa","0a4b08695deb2a0b47589e13a25bb523539c5fb9be82cb8089b106175eb22fe5","e95c377299446845b0e2660a481d94db367638f4585b2c365ae53f3db49474b0","06cfc14d4d3db1aacec98b17663ca60767fe91047d6ac1d92f2f45257b908dd3","5699faa72e368379ae954db460584bd89a1ed6a63930fdb01e46c6337644328d","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e","57deb61ddd9ffbb35a89c66f72ad1d55232151bbee247c82b656c0067ffdc1d6","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e"],[[0,603,347,520,323]],[[0,0,1440,347],[0,347,603,323],[1123,347,317,323],[0,670,1440,410]]],
	"183":["cg:nar13c",["ab704aafe646694dcf446d1194a3174eb03319a9517426bf8cc7d7311db9f8e1","359b103b495d286320ee8d0a85ff4043c134d7a7d4bd1715215bd717ec0f1bfa","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9","e929d5c5c21c20aaaa3b739a9a2c13a91784be40d1fa6de6688c820ea5b8b696","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9"],[],[[0,0,1440,1080]]],
	"211":["cg:xx_67",["fb585172319fa52a2c0de742a85c39a4407d1b06b03968fab133fb4cc7acf93c","d59cf96f62f181a652cc8f6dbcd09524dee6b6595f47a95ed4df8be359acb66b","89e14e7036d88ee779f818029efd750dc6fa61b491101e13695862e61a5af614","3109ee392e2d82d7d9d7dbb33bc30a147e0303266fc9b3abc4deab6e13a141d9","5e4caf1863aeccf1f31d125bf131456458b8b6d20b95a6d6c5b7a2a2d02ff9fb","9bd8e789c239d9c4696dcf564a499be4ffcea3140a163bf1ff8c47609145a872","6938080f6b297963ef4296464e00c4a7f808d849572c34242eeb64f7d722dca7","9bd8e789c239d9c4696dcf564a499be4ffcea3140a163bf1ff8c47609145a872"],[[0,241,415,380,308],[1,736,88,409,351]],[[0,0,1440,88],[0,88,736,327],[1145,88,295,327],[0,415,241,24],[621,415,115,24],[1145,415,295,24],[0,439,241,284],[621,439,819,284],[0,723,1440,357]]],
	"214":["cg:yy_02",["f3d3fd77abd042f743b7e22a9e544c5678e982a4f0814d0c8fd809360a286fe5","448f2a444a64cd654a9a0c60fa0b0361a90f29d15f4635bb9d775a99f640ae23","f3d9f4d1d25ba29f3982c294f2745cb88fadc598faf9ee0512e47d31ede510ed","7f423ebea6a434313c08d29f287402bc1a656b8fb5305b08221ffa06cc5530cb","45353ebea3c7b66c281358f3a364a74b8bdbadb9dfef3821c6d7aaf9d5c88b33","123372080aac6c702adef24bab3d86b36004f51e418c0d5aa5e9284afbb4f7be","b1d8e39a8da8a9d5830c42db04011e3e11a5baa9ae9c38e4044e94f750405ea8","123372080aac6c702adef24bab3d86b36004f51e418c0d5aa5e9284afbb4f7be"],[[0,649,90,284,146]],[[0,0,1440,90],[0,90,649,146],[933,90,507,146],[0,236,1440,844]]]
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


const SUBJECTS := {"8": [0], "11": [0], "47": [2], "70": [0], "90": [0], "130": [0], "157": [0], "160": [0], "180": [0], "211": [0, 1], "214": [0]}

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
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[8, 11, 47, 70, 90, 130, 131, 157, 160, 180, 183, 211, 214],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

