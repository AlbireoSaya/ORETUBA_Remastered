extends RefCounted
## The deterministic byte windows are into the original UTF-8 text. Parse only
## the exact rows used by this actor in this scene. The old full-page reader
## is available to inspectors without creating a second catalog.
const Data:=preload("res://fast/data.gd")
const MAPS:={"speech":["motion/faces/speech.json",56540,"525e582af72712c2c80db5cd9b9e22f9c2cc7fe594a808ed3861cb295d6c95cb",1153227,"8b4c52392c06159e787c05443cee7e1b0fdb2f7d1fc6e18ebcc9f881036bdbdd"],"profile-ai":["motion/identity/profile-ai.json",2986,"bc2c763a79394db04d9eb058a8c89e66eb9505cb43cce5bc8d835ba0b5ee2677",189523,"0bd392e647125fcede71336898368bff2156a874ad54ef4f2d9bcc9f408859e9"],"profile-aki":["motion/identity/profile-aki.json",1917,"f484a7078f549d7ae668b2298e07e279094837b5ba8bfbcd93f08914812325e3",122148,"0714c3e3bbc2e3454f949d7deb9390891cec2220e1e27efb6821a13ffa4cc1b0"],"profile-ari":["motion/identity/profile-ari.json",702,"fb77c70628172028be2a864fcbed7f88ed58dec9a83585512a2fc269b00272cf",42404,"8e80898351c343fc3f048ebedc990f8b33d38d9d4004d07e5bfb4f88b23143c4"],"profile-asu":["motion/identity/profile-asu.json",6049,"a97cb5bbe9df8baaaafdf5a2dd265a96929d3d75cef2a55d532219c10b850477",384763,"72e0926c0432426740ff159a14970c6da27762fac0d767a3cc500065a81f2186"],"profile-ban":["motion/identity/profile-ban.json",421,"91903e3c14e8777168503d9344474365cb9ea60a5ccba3ae5662e58cf99482c7",19118,"31052839f3651d6257b61be3be8df76e6983ec1be80c00cf00e68b32e76f312f"],"profile-bok":["motion/identity/profile-bok.json",206,"4acfb2c751b78affd54786a238ae85501596ec56a2a13bff14dc48c5c39883b7",5918,"fe37096e43c8cd19915952b670d0a2d7cfa768b8e34d017e93fbc65d9c97dbbe"],"profile-chi":["motion/identity/profile-chi.json",422,"7742577b03c2b97447f601ca9b90f35b2a3526c6214ff1b4550ffcd76431f0cf",19920,"79950e80943b2580eaa747ef04b1889e91f92c1c0fa4d634b9da04f5fc9bee24"],"profile-cit":["motion/identity/profile-cit.json",578,"9a76af30132ed5b74880b8ce55c252d159a2c0b37503f0bd110e5ca48a355f84",32454,"f1bafb9667b8d5aff265bb07c24a5f9ef8e7003650c7a4ac819a9017218968b5"],"profile-dai":["motion/identity/profile-dai.json",265,"0526d7b5da2e7e8b7581d3bf238e6a435352bbb1e935f1f9954f84b1f6f2c0a8",6980,"d254310390dae452a4cf69147fb7e2e220ea51f964019d28f00553169a33fc8e"],"profile-eri":["motion/identity/profile-eri.json",2703,"37de476a405ffb0faca8f920ffe0a6791b48ebb9f32ad79bdcd4cb6f8e7293db",148461,"d9f4d39e1b3e447c269b0cd60a8541b49b98a4496f95076e212297c02c07c3ec"],"profile-har":["motion/identity/profile-har.json",1096,"5ef0d444ca0a554ad65d7cc7c6455cf2b48c41d0ef49ca04da7dbec8cfe829b1",68169,"9fcc8b0167c0538680b64c0b1eee6c801838535d64e0141aa50eeb807b6f8268"],"profile-hiy":["motion/identity/profile-hiy.json",5166,"fddd962d189f771b8f003769b0d21cc313a2573e1def02ab1ea38dec7071bc2e",333556,"dc0544802bbd93e9b21f432a0f02b685e71f7f994e404d914d68651840e0fbd8"],"profile-kakeru":["motion/identity/profile-kakeru.json",1435,"4bc3c0d1eb31b5df075fb4be707a39238458265b5f0ca4c9cf5d26d9f35f58ab",83228,"cc13dee95dc854e2770a5dd16a31a9fc366d72cf5669c839f154678306410482"],"profile-kan":["motion/identity/profile-kan.json",423,"ced7b4f24635180ddd50cefbbdca384a7af9f34d8549d6c02a8d0abdf290420f",24777,"a3298b4c3543c2b3711413cc9e1b68ae7715be0e206bb1ecce750e5350d54e3f"],"profile-kaz":["motion/identity/profile-kaz.json",1683,"77cf63d4d0aa1cbcc6a49fbe25789d85629cf77889497e6372f1f3c5cd5adad2",99715,"68e6d6f347d163249fd86451778b1f4b9cddf0da634a3d868e2e5c1b505a1a3d"],"profile-kin":["motion/identity/profile-kin.json",1561,"aeaf38cfc3db343dc8ce01fa227a54dd163f4aedeb39df0ccb032b312ff8d74d",93052,"4aede1b1d4fdd6dd14b9fa363d54b3bb5fbc96c760c8bcb2906522f947c3d3fa"],"profile-kob":["motion/identity/profile-kob.json",3581,"79db80c22d65285e472462783c2f03470ab06ca01a9bd9bcaf09883709d5a33f",221912,"5c2944c96ee4b94bbac4cd07aced9b07752a85eb9b9876c57f228dccfde11181"],"profile-kur":["motion/identity/profile-kur.json",1768,"495bbd8eb5ee6909af36d7fc7a0cd21d70398c1f6c85dee343807a9c7eaccfac",80096,"35800be92be5f6246715561d5a522104338bc7a48ca215ae61b78a8275d39486"],"profile-kyo":["motion/identity/profile-kyo.json",206,"c4a793a69ee5c7b4f5087456d60055e64c50d32cda043cd4e5a37da85d25af37",5408,"41f538d8e70e01b76bf80c9006ef46855314ad4ea1beb555babbed6711efd408"],"profile-lr":["motion/identity/profile-lr.json",421,"071b0ec3408e42092aa748b149667fa0a5cf1dd36bd7c0ce93e31deef49a7917",17324,"cec3e2c2da936c50c880c516f812b26d479c24f04d2560f477dee70c5e334ac2"],"profile-mar":["motion/identity/profile-mar.json",266,"ef23e91ff05ba4684c54e8de1a2d25edc58d43ac33c5b7a81b0090dc831a52ef",9622,"dbae1d22250bca875eebb9e033b7e2be876f438b9f942a0965184e0e8f7707d3"],"profile-mas":["motion/identity/profile-mas.json",870,"d229a1a75c7f05155c168019b9c1b103a2c508604bbab33c9f2517a4e00b1c62",50996,"d919c5b0b7c40f4aadaa918c8f493dbb151feb99f4e36a76a5a666ad61550486"],"profile-men":["motion/identity/profile-men.json",296,"22f37d078620f309cfd5318dc542c90eb034dc9daafe16a03b46feec53683095",11662,"dfde5550fb7b8089312937b80a1a185d08501d7a4f0be2669045d2c23886c3dc"],"profile-min":["motion/identity/profile-min.json",577,"fdd6b1b3a6926a2b86de9e2ca516bea1360c0eee5b8af293060b1b7ced35ea71",30745,"4283188788935ef2f97aa5eb0c37dc5d58a1896b0bf3ef043ad0c38c13171182"],"profile-mis":["motion/identity/profile-mis.json",2944,"3c4817fd8bae4cd0ecb3f4f8b0a239a72229a026f1340e50cbc10d8cc4a8ffab",173844,"c085013bbc39ff399837151b4fea9ef9d96f573869ada48ecaa55506d96b3dbe"],"profile-mit":["motion/identity/profile-mit.json",206,"bfba3e582e6a4ec8559712a32d61d5fc9ae69ec277d238c327a6611e29458272",5981,"41cae1a29157fbeb0e10a558e7145f19a6a96262f70a03958601dd342e881f99"],"profile-miy":["motion/identity/profile-miy.json",3081,"185ce9ea80ed72cc868dba80ad8a2e07091924d666fce04f4d29b1e041bda0ee",153379,"2d85d4181902a651d536b19a4ee37b9d78df0834af4107a6bc72d8a95c490ba1"],"profile-nar":["motion/identity/profile-nar.json",3507,"3701eaa2285cbff67b6902de87f7cdff89c7e3517fa3f16d7e86bb21b62c01f4",202840,"d69bc28e3d609d9b96b86c023ce9a83f90d9567f1ebb8628239a87d15f8bb017"],"profile-pon":["motion/identity/profile-pon.json",514,"b4fe3166303c8af862cc7e969f3805cdf962b5884b3bad70be77215bdbfbfcd4",27374,"3b9aa3d83f78b140e670f3e444cfb33583b67434742a85098aea70d480d791b0"],"profile-pur":["motion/identity/profile-pur.json",266,"2538e1713314bba1f531832ba8ef2e994944913074831126f7b92e80abc1b855",8963,"cdc272e1bf519799aee57da0a413ceae9b5f5d50180f65522267151ec07146c7"],"profile-sak":["motion/identity/profile-sak.json",729,"645cba2cf8a1104d42f399d9590f8617d0d6b288621a0e32169287dbfa739845",33833,"67753906ff3b2cc9a55ab1a3156fa52774831687e249bfa2e960458c3c0450e6"],"profile-saw":["motion/identity/profile-saw.json",236,"4967d7f4c329a2a6190ae189746c62ba848e09cd311fcd7d2cf4b9994f0a5ea0",6169,"489cc54e9f2b75a3a7307f8af9983a4b07e490680615363a6afe2b2e79a03448"],"profile-ten":["motion/identity/profile-ten.json",729,"66d227d8c9eaff2f8823fe78f853271de24dce5a0b715ba8ebf8b67a2abd286a",33987,"a0e136466df2d88cb8d7ce352c8cc34fcc711ce88ce8c0383fd414ce13b86232"],"profile-y0301":["motion/identity/profile-y0301.json",420,"d20d61bb27ee291ace173d1fda9dbe54953355b67a74586ce53b8c9155d71e15",14492,"f9d672c2565327ee119f476f76372a864f0173839edae8f8a6a1a3817c6189c9"],"profile-yuu":["motion/identity/profile-yuu.json",1561,"a09d422fdb59ab57b0420ed8f242495aaae8a719d264b3695510be8384d01b95",91495,"0ffef28fd8dbe63416cd0986d7659ff19b4eb550d2160276a7345481fff98fed"],"source-NP":["motion/identity/source-NP.json",4353,"3747a64af7eaf2a727885483f80e30676069db0791601b218e6d01f292cb1293",101382,"958185934097c42146ec89278883f67691ef0b47771f586bc539eb4b0b3bb70c"],"source-OT":["motion/identity/source-OT.json",30501,"9a1399ecfe41bf9d8863a9e62c291db1644993e8e326b1118000267de69180c1",734186,"1fbef07316b44f306ed72e556aca62cc3088436e1e3f9bdf7b6795bad5dab6bb"],"source-OTA":["motion/identity/source-OTA.json",19964,"3d5efa517fb9beac2f8c758c348265bc9e31204e5fc2d44e51dcb1c80de8f1a1",418834,"00d3ac8790d1d48633665157e140a74fe92e91c95f35497f9e6681b2c50e5e23"],"source-OTR":["motion/identity/source-OTR.json",6256,"bc70fe161095f752890a8ada15c90a588beb94abacfe99b7a7f8ea37053aa6c6",141656,"5b3a438da686d6fdfce8ff6f420ffbb92a87d6b723af157469c6e5ab45c30c2f"],"source-OTV":["motion/identity/source-OTV.json",3933,"747d31e414c5f6fe06908ac2926c469b9f08ea09b792127f28ac632de599afac",108179,"4ddb5e5d5191e307b3ce5592be50dc25acf71374c92edc1e204e14b5c0cbb4d0"],"source-Prelude":["motion/identity/source-Prelude.json",7859,"d8e5028e0e83e090abd9ed0329ce3a527f3ea56bb69432a32280b4751e54e65c",262172,"765534b8e5416ece2581cb844e211abd675ca13dc29088995981d7008aeb871c"]}
const STRIDE:=65536
const MAX_BLOCKS:=12
const MAX_TABLES:=10
const MAX_ACTORS:=64
static var _blocks:Dictionary={}
static var _tables:Dictionary={}
static var _actors:Dictionary={}

static func _table(name:String)->Dictionary:
	if _tables.has(name):return _tables[name]
	var stamp:Array=MAPS.get(name,[])
	if stamp.size()!=5 or stamp[1]<1 or stamp[1]>262144:return {}
	var file:=Data.bounded("res://"+stamp[0],stamp[1],stamp[2])
	if file.is_empty():return {}
	var dir:Variant=JSON.parse_string(file.get_string_from_utf8())
	if not dir is Dictionary or dir.get("schema")!=1:return {}
	if not dir.get("items") is Dictionary or not dir.get("blocks") is Array:return {}
	if dir.blocks.size()!=ceili(float(stamp[3])/STRIDE):return {}
	dir.length=stamp[3]
	dir.make_read_only()
	if _tables.size()>=MAX_TABLES:_tables.erase(_tables.keys()[0])
	_tables[name]=dir
	return dir

static func _span(dir:Dictionary,where:Array)->PackedByteArray:
	if dir.is_empty() or where.size()!=2:return PackedByteArray()
	var pos:=int(where[0])
	var end:=pos+int(where[1])
	if pos<0 or pos>=end or end>dir.length:return PackedByteArray()
	var buf:=PackedByteArray()
	while pos<end:
		var i:=pos>>16
		var page:Array=dir.blocks[i]
		if page.size()!=4 or page[1]<1 or page[1]>STRIDE+4096 or page[2]!=mini(STRIDE,int(dir.length)-i*STRIDE):return PackedByteArray()
		var id:=int(page[0])
		var raw:PackedByteArray
		if _blocks.has(id):
			raw=_blocks[id]
		else:
			var wire:=Data._stream_path("res://fast/portraits.bin",id,int(page[1]),page[3])
			if wire.is_empty():return PackedByteArray()
			raw=wire.decompress(int(page[2]),FileAccess.COMPRESSION_ZSTD)
			if raw.size()!=page[2]:return PackedByteArray()
			if _blocks.size()>=MAX_BLOCKS:_blocks.erase(_blocks.keys()[0])
			_blocks[id]=raw
		var head:=pos%STRIDE
		var count:=mini(end-pos,raw.size()-head)
		if count<=0:return PackedByteArray()
		var part:=raw.slice(head,head+count)
		if buf.is_empty() and pos+count==end:return part
		buf.append_array(part)
		pos+=count
	return buf

static func _select(dir:Dictionary,where:Array)->Variant:
	if where.is_empty():return null
	var bytes:=_span(dir,where)
	if bytes.is_empty():return null
	return JSON.parse_string(bytes.get_string_from_utf8())

static func record(name:String,id:String)->Dictionary:
	var ids:Dictionary=_actors.get(name,{})
	if ids.has(id):return ids[id]
	var dir:=_table(name)
	if dir.is_empty():return {}
	var row:Variant=_select(dir,dir.items.get(id,[]))
	if not row is Dictionary:return {}
	if not _actors.has(name):
		if _actors.size()>=8:_actors.erase(_actors.keys()[0])
		_actors[name]=ids
	if ids.size()>=MAX_ACTORS:ids.erase(ids.keys()[0])
	ids[id]=row
	return row

static func select_scene(name:String,scene:String)->Dictionary:
	if not name.begins_with("source-"):return {}
	var dir:=_table(name)
	if dir.is_empty():return {}
	var group:Variant=_select(dir,dir.items.scenes.get(scene,[]))
	if not group is Array:return {}
	var cells:Array=dir.items.views
	var views:Array=[]
	views.resize(cells.size())
	for entry:Variant in group:
		if not entry is Array or entry.size()!=4:return {}
		var i:=int(entry[3])
		if i<0 or i>=cells.size():return {}
		if views[i]!=null:continue
		var v:Variant=_select(dir,cells[i])
		if not v is Array or v.size()!=14:return {}
		views[i]=v
	return {"scenes":{scene:group},"views":views}

static func legacy(name:String,product:bool,key:String)->Array:
	if not name.begins_with("source-"):return []
	var dir:=_table(name)
	if dir.is_empty():return []
	var records:Dictionary=dir.items.products if product else dir.items.media
	var row:Variant=_select(dir,records.get(key,[]))
	return row if row is Array else []

static func full(name:String)->Dictionary:
	var dir:=_table(name)
	if dir.is_empty():return {}
	var stamp:Array=MAPS[name]
	var raw:=_span(dir,[0,stamp[3]])
	if raw.is_empty() or Data.sha(raw)!=stamp[4]:return {}
	var doc:Variant=JSON.parse_string(raw.get_string_from_utf8())
	return doc if doc is Dictionary else {}
