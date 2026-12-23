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
const PARTNERS := {"180":"cg:nar13c"}
const PHASES := ["art", "low", "high", "half", "shut", "first", "second", "repeat"]
const REFERENCE := {
	"44":["cg:cg_asu01",["036c34b7e80a1dbafcf6e626d9a26cb8164d5a610a88b0c7962c21cb38e631f6","e2462f3b58d19653bb1c99750a026ff15d340a51321fd847baa5811dd7758e1b","bd595c2383c55ba1f17ad88d5f6346dbf7c523e9204c8097fecffc6ced52df2d","8bd22728d1b3e3483e57c5c815ae1579e32f4d20b1218dc6e0ac4798cdd30d4c","c69b5cdc8f6247ee846d0a0efeb6e96b4c9a396a83f4a6cd707d6473b07d6de3","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4","37b580200879fabb98aaf70d815a41c6d258b05b792fa66a2ae7a3b47dcf0b19","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4"],[[0,258,195,414,318],[1,1126,34,259,224]],[[0,0,1440,34],[0,34,1126,161],[1385,34,55,161],[0,195,258,63],[672,195,454,63],[1385,195,55,63],[0,258,258,255],[672,258,768,255],[0,513,1440,567]]],
	"45":["cg:cg_asu02",["2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f"],[],[[0,0,1440,1080]]],
	"47":["cg:cg_asu05",["43002a4e13afc65c5371ca955831af0e8e5d4141103ba7650a05d80bc758c71d","d181543da2a7a6be029cfe0915e59ced6cb3b6a5e16314e16c26c26278e71480","42708d5873887aff87106a3989cc21a690b1d156c25ce76a9eb91f99b6e0f291","28f67bf0f74cb77e09082dbd9323478c71bda30042a7623efd5fbba1afe7dfa0","7b1672301468ceeb22b46942301b2bcee433e9366e314a16c7834a035c2a5804","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2","62805a986f5375d8170070531b562e5c12cc93fff4c76659815890494c2fbe1d","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2"],[[0,374,180,296,248],[2,1092,0,248,206],[3,151,531,242,196],[4,0,652,209,199]],[[0,0,1092,180],[1340,0,100,180],[0,180,374,26],[670,180,422,26],[1340,180,100,26],[0,206,374,222],[670,206,770,222],[0,428,1440,103],[0,531,151,121],[393,531,1047,121],[393,652,1047,75],[209,727,1231,124],[0,851,1440,229]]],
	"80":["cg:cg_nar01",["d144235c70bd40ad538dda77ce9a8b6edddacce39acef80d368a7859e52eb001","b4080af169d79ef7b0981f7df3e0e52567ed681e13eccc12063191f47e2215ac","7ede9b29bbc8d790734d3869151a57648721930cf48361d376035579f3437cee","230f8cb4a80226f170fbb7239ee0b75f8ae2af54515d56dd243be7b9176b278c","1452b15d78587e1b5a79a32c084ec03a88041065a46b65362ff37d8c079c6c25","cb979183bb3b7d21874ad9ee42ff809237cf06354804a7167bac6f5448effd54","5fe01dc258e13ae06a6f16281920bc858a34bd7b471983b24a0c8d07b1189c5f","cb979183bb3b7d21874ad9ee42ff809237cf06354804a7167bac6f5448effd54"],[[0,351,223,531,432],[1,1190,135,152,153]],[[0,0,1440,135],[0,135,1190,88],[1342,135,98,88],[0,223,351,65],[882,223,308,65],[1342,223,98,65],[0,288,351,367],[882,288,558,367],[0,655,1440,425]]],
	"81":["cg:cg_nar01a",["0ef18b34db47944358438108ae91178a529bcb747b449de6e8b85c38d27e5056","aace778d851cadb42834b3f469e838cffa19f0901b95d2678a09c39c1c2d2656","0bbb586d2d5f25067298d88af16ae3d9eb4b9a6ccfec9f2ce5f199de58f9c9d4","232a860ecfddaa9823c46bb5a995f636f8245eeb494b584d7e99e117c064f1eb","be4a8676c2132000c3e49fc8b906db0789f7782350fce214766a2afa393943b6","c5794290665432cbd5943306644ff510205aa0773598b7363326fbf451de12d5","ff698da1d1054c83bf5828d33c147b95eb71c87f44a0fc0d8c450d0077fb1ad2","c5794290665432cbd5943306644ff510205aa0773598b7363326fbf451de12d5"],[[0,351,223,531,432]],[[0,0,1440,223],[0,223,351,432],[882,223,558,432],[0,655,1440,425]]],
	"87":["cg:har03",["e889ef16be40f9e907fa24a542a9b0e235b0797697ae47257ffa6378fec469ef","c2db777935f294ce89c09f868bfab7cd57d091418e5c88dc688572bf0b77593d","5efe6047711412e0f5a42aff4f67eb9da2f85c7b09827d43c50bc4ac1c49bc06","786920cad959e5df9e5d6925036c69b05e6c9c0aea198d1f57dca2b663a86918","30df873ec1f1479de244dcf1cc9bfdef7a5282bbed31ad9d9b29dd1fa08e1485","4be55564e6912a4d5bfa6cda590e8e193161191487b71ec26778476723d9e203","0401568a84865692079de8e48cba74be321513dbc1641ad5477bedb72eeb8614","4be55564e6912a4d5bfa6cda590e8e193161191487b71ec26778476723d9e203"],[[0,440,150,388,278]],[[0,0,1440,150],[0,150,440,278],[828,150,612,278],[0,428,1440,652]]],
	"96":["cg:hiy13",["b61ce663f09488c93c5862f1a55086ebce0e0f0f4449b9728878833693bd6ea6","432e1572b80286e2993b765c9426044a9a86c3b7b0198f25c1864c43f3bc95a1","27218010837e55009a7979d90cb595b576d545590e14b33d1cf988ab9a3f55ef","834d8e1939c95bb1043ec968b0173cb47f0c5d7fe1eba143dcdfa66f09b34b85","36064d24bbaf6e891fb2b9b56b76de73f24979a8bf9361fb236e2bc2094dd77d","c11832172c6d9b55a6311f90baf928faae1782e3aff72ba785a2798789274212","8adb9b504ad051a1c693ba928d6eef5e57f7576bd2afe3a323402b8cf32f85ea","c11832172c6d9b55a6311f90baf928faae1782e3aff72ba785a2798789274212"],[[0,404,330,529,292]],[[0,0,1440,330],[0,330,404,292],[933,330,507,292],[0,622,1440,458]]],
	"126":["cg:kob15",["d0d2f2892b35529861e67f8d82f778d43dff29c3c6ba3c4d2af1823e86805ae2","8037f37704f9f656e07b811b5dc99f366ad7eceb85e53cc9d3c5032662f6c8df","57af951a1367d26905c43ccf1b8d6c6f10347887d1e458be2682bec2c136e058","18dbbe84882dce83bda5f67a0d8cd3880df8d29ec7c98cbb3cf2133ac36f0668","6574f77a2b07350fd9d95047b7a0a1c0343bb0741bc3a42f06239906c3bba991","694e368fd2cd6326064900d99baf1b69ecfabda77191e14de64821e2487b4e33","4723732a216af819ca5207625209fb4b7420c2f8058e2de31d66af5c740a215c","694e368fd2cd6326064900d99baf1b69ecfabda77191e14de64821e2487b4e33"],[[0,711,272,331,269]],[[0,0,1440,272],[0,272,711,269],[1042,272,398,269],[0,541,1440,539]]],
	"157":["cg:mis72",["c7ef100446bb8249fc5cbf2780cf085a21dfc6119e5b79c19ed44a02cdc2713e","b28260699f889a714431bb52b0bf4a25acbbf1daf1b84a5a8bec77e48ef05c56","a6dab603fd129f28956fc14f007db2588c8294216aca41259a355947c60a8b7e","976476f61a7d1e0d1df7157b6efef870030b5e5481d62a2d6a52ced6f32d5511","e0aad6dbd8c2e111c54058ef499801cc898f71682cbd06853a5930834f1fd70f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74","1d5dbf17111dbb88e4cc1462f4e5ac6e5f037cc9a4e497d28e6fd038df03844f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74"],[[0,386,172,271,286],[1,830,21,245,218]],[[0,0,1440,21],[0,21,830,151],[1075,21,365,151],[0,172,386,67],[657,172,173,67],[1075,172,365,67],[0,239,386,219],[657,239,783,219],[0,458,1440,622]]],
	"177":["cg:nar10b",["e9e641438e7e1a834540f8dee9c01a29f2fdbca8153b8f8fc08f9bcd18e3a730","449f34e1979f7971d225b4b9065879a2a781c940d699d26b1f87e57cca408e4a","5d420a78ad8756d28bf2c08b4c3ab901a92c633d7ae2383cf9435ef6f80317e6","e30bbebd3fbc236ca29eb1c9954393d82f517b7f8f924f6122bf8142d537d18d","f05d56edd5fe91a60b3507368d189eeba6880ef2f83c0baa31daee75fbae472d","9c2cdb8b1f3867f54b70ce47d28bd7cbd42c3c52e7135e6b1027ff773e5130a1","abcc1bb3d8a2fa6ab020d65233b8694d500dedf17b7d6f09f252f51299cc4789","9c2cdb8b1f3867f54b70ce47d28bd7cbd42c3c52e7135e6b1027ff773e5130a1"],[[0,779,265,427,272]],[[0,0,1440,265],[0,265,779,272],[1206,265,234,272],[0,537,1440,543]]],
	"180":["cg:nar13",["1d938fb119b131e12e2fcad0bb3227b5687353a6a70d53ebfb74c8072c5864aa","0a4b08695deb2a0b47589e13a25bb523539c5fb9be82cb8089b106175eb22fe5","e95c377299446845b0e2660a481d94db367638f4585b2c365ae53f3db49474b0","06cfc14d4d3db1aacec98b17663ca60767fe91047d6ac1d92f2f45257b908dd3","5699faa72e368379ae954db460584bd89a1ed6a63930fdb01e46c6337644328d","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e","57deb61ddd9ffbb35a89c66f72ad1d55232151bbee247c82b656c0067ffdc1d6","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e"],[[0,603,347,520,323]],[[0,0,1440,347],[0,347,603,323],[1123,347,317,323],[0,670,1440,410]]],
	"183":["cg:nar13c",["ab704aafe646694dcf446d1194a3174eb03319a9517426bf8cc7d7311db9f8e1","359b103b495d286320ee8d0a85ff4043c134d7a7d4bd1715215bd717ec0f1bfa","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9","e929d5c5c21c20aaaa3b739a9a2c13a91784be40d1fa6de6688c820ea5b8b696","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9"],[],[[0,0,1440,1080]]],
	"190":["cg:nar62b",["32bb70e24f7ed3cdd1616bc4f5fd83bcbd4a1db9b9245447640f30c79718bd60","2cc379b4dac036514819589f6cc42922259295cd963ce892f1db027fac69e89f","e5272e655d6feb05f40f9efb3ece7a7e3f031b475614877a48c26f2ca9bade01","039589888848e4b2fb92d52db4da374d3fa33dbdd8700acb1b9aff7c4c57f075","9cc2809b6254ff890d082be1807e4477cf7443ddb9a7a78fcaa1b86c9e924370","d6b75b670bd9e3a33af9c3ad755edd17007406b9178f270b78f934de27d0d5c1","5328a101b551f586f5f370dbb7ff892bf31bf4de24f0b8a32bcec67490e75fca","d6b75b670bd9e3a33af9c3ad755edd17007406b9178f270b78f934de27d0d5c1"],[[0,349,141,283,233],[1,1081,188,282,195]],[[0,0,1440,141],[0,141,349,47],[632,141,808,47],[0,188,349,186],[632,188,449,186],[1363,188,77,186],[0,374,1081,9],[1363,374,77,9],[0,383,1440,697]]],
	"202":["cg:ota_yy_01",["47dea54221728c9b85e1fdd2b921ee0749af23b7ddef750745f08c2ebf1329fd","bfe0af9f9504fc66ab9a24816a2839e4effd7588853ef907358b4b6bce8674cb","c7b92d1e1d1bb4774f52112beaeac3af9510bb9a76da68b43bd1809d5d98784a","9f179bb4554c26e6989ef22905934f59bd58933352eeb542b5af67faad321ea5","c23fe6014a8f879a683ab37b61a0c6311eaee79749cf1eb7c1c45afa114d8cb5","8e07ecd752dd9c2eadc8c4f9f3ff54bd49de0b71a8bc1a6e0d688671d385ce00","7fc0e7abb168c63fc5138a57f52d6185db43ebea9b072c5145d91aef78cba26c","8e07ecd752dd9c2eadc8c4f9f3ff54bd49de0b71a8bc1a6e0d688671d385ce00"],[[0,467,249,193,149]],[[0,0,1440,249],[0,249,467,149],[660,249,780,149],[0,398,1440,682]]],
	"237":["cg:e_mis51",["6c153810c34704befbc28e4d84bf588954e4727fae56a291901ccfb559e9f903","e2c4169a8f11f1db68abf31553dd7905e960c023af7bad967431ce670b9e2d17","340a433c3b61a7315e72f7cf6361c073dec20cca4f95c616d8e50a54b5dc8ad7","3c65a89163e1481d2fc4032ed7e1c51333c1bb3a5ba001dd90d3c81231c36407","bfbd9d3c5fa7d3dbca33b70fa7269c2d2e4afd01a7feb4365b04b84fa94b2c20","03128bcc2167f8e5fce15180634e1c56687ec1e3fbf754889259de052bb0bb15","3f46758eb7c751e47de34c74cec5799d5f408bc932705547b2e5adbfc89b36d9","03128bcc2167f8e5fce15180634e1c56687ec1e3fbf754889259de052bb0bb15"],[[0,261,99,567,389]],[[0,0,1440,99],[0,99,261,389],[828,99,612,389],[0,488,1440,592]]]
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
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[44, 45, 47, 80, 81, 87, 96, 126, 157, 177, 180, 183, 190, 202, 237],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

