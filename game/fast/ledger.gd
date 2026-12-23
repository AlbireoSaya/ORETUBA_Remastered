extends RefCounted
## Small secondary tables have stable content IDs. Each procedural JSON load
## returns a new object. Only sealed Prelude tables are shared.
const Archive:=preload("res://fast/archive.gd")
const Data:=preload("res://fast/data.gd")
const ROWS:={"prelude-source/art-work/final-mapping.jsonl":["aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b",16,353388,5951812,"dbceea0fc6bf447b163b059d702c79a8635f1cd2b94c35e0480e0376ca89da85"],"formal_data/character-program.candidate.json":["58376714b5cc64b79456f21d4e8b3e0c8e2969874fb71e4bcafb3d1eb75d221f",353404,234596,4518868,"2e3c482197539cdacaed39d2d258e7e99aa6c23980e31b77f25f747b2c6b3d20"],"formal_data/route-controls.candidate.json":["7af96d0705261292fdabe4cc9cb9b69b519c226156e4311b0d1e3b97efed6c9c",588000,16899,171424,"8c14367c4320d9162bbb5fa7b7957e6e080d092f816fd671da8eb53631871bb2"],"formal_data/stage-program.candidate.json":["9ec28b423de4a6a6610edd1e496bac00aec521d40583573724f55b91d374c57b",604899,341558,6057808,"78f60333c7844975107ded79ca2ba5ee398ede46cee5f6b4dc0eb6b66aeaa5a5"],"formal_data/presentation-otv-bgm-program-v1.json":["ff09aa9b2cfb0eef6ac7b1be38980dcf4b875772258100de63217a4c6dad8d5d",946457,39036,863144,"637346125c285ab301e37a5a71c545e170f02835b36ae781b559792d669eb95e"],"formal_data/presentation-otv-se-program-v1.json":["116d06f2e362fc860153a145f7b794034f853cb39fdda820ba1d5fe912c0ca1e",985493,40441,548312,"65dae46124f07d345d5355b6fd2165a45b813790610b890309879b1604173244"],"formal_data/presentation-otv-cg-program-v1.json":["72a381fa58b54612744fd34ec4120853a5582825f5729fe8a6fe273e81bb78f8",1025934,8363,80036,"08fc061f79893e0679e64b71dbda69b47bca6ca3db350b2a315e5ef5650dd79d"],"formal_data/presentation-audio-chapter01.json":["acaef1eec1ac0254199a13dddb90ea20cc2b4078fe8e00f086bf33dc88653de1",1034297,111659,2693840,"6e217232f3d4f0797299c847eeebd829e303937dd73a4bbc5794312d6996b747"],"formal_data/presentation-visual-chapter01-media.json":["06dcb508ca5088e3d48e53353159638e4cfc4facd84af102eaba078ed9b81c5a",1145956,1725,13288,"4c83e5d608d9dc8f22ce6b44302ad76e70c847e208173396c6000161a4540a52"],"formal_data/presentation-visual-chapter01-media-v2.json":["131e18516f2d41a95ab06fe1daabed33150a53f4db55bf4cd61098a5d62d56be",1147681,2473,19584,"6cba9718c7115a0e42ceab25419093894134bc5c2039a959f78e552e46712cb0"],"formal_data/presentation-otr-aya-native-visual-r01.json":["1806943b8076c40dc4fde0e68394124218282e9ff93d76107262fca15e981879",1150154,1284,4580,"48abb5eba8aab66f2f208c62ca8b8026e3561ad1f691cbb64e00226a37a7e9e3"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_07a.tob.json":["c72e40689044fd6aad2bc25a2783061c69ae2c61163f7e2c93d676c4db0e2d9b",1151438,12171,334336,"35addd606a9d65663dab4537ed3dd3756763a617e9748c6e04312583c4354029"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_08a.tob.json":["781443327af8140488257633f2de2de6281a7b7255fc01d47b97f627341652dc",1163609,13838,431548,"b86d0565c797abb9ce74491ee3fcc335b2f672ff377281f58e5084bc449e224b"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_08b.tob.json":["90f14a5df4b2cb34b6e2ef08fdd4565029eb99519d856b5ee181b74dda61a382",1177447,18740,619612,"37e31ed1ce07a1db9d36377a646f60ded9622d19d6dad7504dc73c5754b69dfd"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_08c.tob.json":["14286f0e17a8ae04dafb152b94ba2b6303973602a96cb154dbec348453f29cbf",1196187,20115,745824,"7dd779dd9fce2526699c6861e7ed06b01852fc666eba3383c862f2c2dec8cee4"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_09a.tob.json":["6e4a6a172c865b3a2b9aaa949e89fc00cb7967941945b66568669e1256f354f8",1216302,14402,677004,"848fef83e76aadac61b95f77392e67e08c1aeef4c1383eeb02a4ed768f5cb58e"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_09b.tob.json":["fb882e6a722eb77e12f72a7fb1826312682c7f5425eb662c23696b2fa18e9f7a",1230704,23260,949120,"397ac37975e83fa37458084f115c2bf48520731f776ab2e094dc8c49d85fe170"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_10a.tob.json":["5dd3fb8d60fd3e4b539b90bf3a00ec840afd1c67efc3f101dabbf529cacd658d",1253964,17464,679240,"9188768b51919afd29b8059319b83494664e22523d93405afb2545fb9cbd47f5"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_10b.tob.json":["5089da6b20872c9229ecaf897a52e1bc01e8d07e2e73aab2a85395500017a5cb",1271428,22117,1000392,"c0a7fca64020291fb3a5fd2b827881c6eb2a014e0e276f354336791eaff39251"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_11a.tob.json":["599fbd8b1d6ab6648648cad1e2328a101d43b9af4114a93d7681434ed94c573b",1293545,21273,987432,"a482352d17c8a92c0329373406a59a3fe122ce91f07d5828208c2d6489983fa2"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_11b.tob.json":["fcdc269bd64c6294fd8056428270ea146a94121b63e480fbbc5df368b82648a8",1314818,12780,290356,"8873ab44230996277c6af56138e59297543c5cbb63971100efc40c6a04f37a32"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_11c.tob.json":["403cafa8b1349d3b8a818c19737c539cde46f44de138b6eb770521c8cdbc4f61",1327598,54646,3192904,"787430b7650a9a7b3f3c7dd8101a8e295d7a113a4281c53d422d5e8cb0fade97"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_11d.tob.json":["4391c8712efa44f3630b5ced28b48967c0a146a97e3ca591922bcb581446681c",1382244,3617,30480,"c7a70163c9017136244eda8221c43e46eadb363b09ca98447cceea344ffc0670"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_12a.tob.json":["d0f62ded1fdf2b4e5cf84cafbec23c2b329d9e976651fd8e95ae67ce903848ff",1385861,16514,569788,"5e7e80c486786ae5edd311d3a9cccc9565562a208bc55d0633c5c1cc67f0310c"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_12b.tob.json":["c667a8c50f37c8bae73bc8f568027d786425e68a0c5975f2d85012c43fed4eed",1402375,20381,824832,"2f212e9888cc5e760b3a41938eba64a044a441ee3962bd9049e133c12ac58dcc"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_12c.tob.json":["0fcddb3968c422d213c83330eef0f4e550530d04a40ec94ad6c9bb4909d8347e",1422756,43254,1658832,"6d86193bd6466a17f7415dd138b79ce0b25bc8c59bba1776c0a00a119220861a"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_13a.tob.json":["88682d9b983e0dd65f5f8bcbdcff49666e8f8e32c06fd880d6b8fc27c402b127",1466010,32476,1532700,"7998dc1d831ac3db133003902bfd2b2f22aa80d4c6afb410ad2609bc2aa4aef1"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_14a.tob.json":["08915d99851e5242b72b141dd1298ef8e09f78e676264d4160f706082dadb676",1498486,35561,1665256,"d0ef45a5775a531c3b48e3993aa51904890224b556a7041c49fef1b49093ce72"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_14b.tob.json":["27aeaff85f2defaf6a2a6d5b2fe0d73e6f6d3bba12a290b1531b2994eb36ae51",1534047,15285,651492,"0df48ea6e0bb2f9986daf9b52c5ab529fd981bcc190a270601cce383fd7fd56a"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_15a.tob.json":["557a857fb05cc59d6a0f2713228c3b77c668aaffb6b1159f70b67eaddd9cefe3",1549332,17287,499044,"4cabb4304e746cd329a97003aa1d51d5a1a73ce6670f976075901653170510f6"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_16a.tob.json":["3ec3cf070ea5a0648b694e651e1740821ee83539bcde09785a9f5d1f3656e54e",1566619,23961,1002464,"7318748b9024bf8681f1f8790c29f7a1bf15b9c502c9965067605c324dcb23ec"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_16b.tob.json":["8bcf59f13baa4aa4294634a5381f0b8f564b2acac43d5d567fc25c9f07395532",1590580,25010,1067200,"596883460d5c04eb7c9fe03bf8d5499c7b5b6fa61395c2494951b92023164d5d"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_16c.tob.json":["1e6eb9c2fbb706912c2dd488e8e2ff4714f01fb7d8bea93bf41c0783aed49ec3",1615590,30314,1701288,"a76500e02287151b978b598f685bbef9efada9ac3f11b00f10748370b94d5712"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_17a.tob.json":["03209d016eb5ce43792e6135b6af4370b4f45cea84bb38f43f66540d246d0c4f",1645904,16595,455812,"82b051b516abf3d2ab8728029235d484bae9e52cc1c9906310890b57f9e0c49f"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_17b.tob.json":["abb7e44f00cf0bfd73a94738e44eed0b7fadf2986655432618328ebdf11b1cfd",1662499,14966,413928,"8585e7624711c39c8190841285f8cff1050c7546488ac8f089be9ec51de39f3a"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_17c.tob.json":["8afee24eedc091f681b09d07be7c3ab687f92990aa2ed92ae2f3180ab580ac62",1677465,26884,1052208,"d1d0e049fc3a87f18925027fb0574bdb7344514d4ece007cf5f5643feb129e4b"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_18a.tob.json":["095b6141aa6131512ce096bfcee298333e527d0e18b7b574f4f4ffc15be7bc12",1704349,31278,1437468,"19a8ad449bbe73fbfb27a59422ed5022a859f223025762cbed185bdb9a040f9d"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_19a.tob.json":["7b6ff5f0024fc1fbad1d2b93ab67f4418dc12398a9f3fd3fb0409c21f86d0eff",1735627,28409,1048676,"d0c232ad03e9a67b5222bb02fcd0b12adc3669129cb1c66bbdf030322e81d58c"],"formal_data/presentation-otr-aya-native-visual-r01/s03c_20a.tob.json":["a2b99b764f01141ff620bc4a869e52e5c65e7788ae4a71c520cae7aff5eba4ea",1764036,12893,600844,"c459670f6be54854a0f8579e45850b870652133da638d5fb8d1d62269ad2c7e7"],"formal_data/流程图/视图.json":["db2cb4103854edeb2795dad224acd4852283b46353811da76a2b5a7085edd3ab",1776929,2761,61816,"ded46e9dd062352cbb8a8137536cfbda0fc2ab2b884d280744b255873a65ff68"],"formal_data/流程图/route-atlas-r01.json":["a1fb4ea9cd356dc4fcab5e84c1477cf20cd822bf33b9254e01602a0142f13ed9",1779690,40937,1032476,"3028231e3862809fcafb0067173319dfe143b471db1c34e93c3d0af06c7e10a5"],"formal_data/流程图/flow-guide-context-r01.json":["478de996aedbf156e5c763b1c919770c986408a4b89f7d9c4bbf384e8249f0fb",1820627,4070,1694712,"c085f312e3fdb3ca5ee30d27fad93f3f1651ee0b6dc06000e67ba9ceeb461ed7"],"formal_data/流程图/chapter-directory-r01.json":["e242a19207434d7c1301edac433d6e765d7dffb6824b372c6a4763aece8942f3",1824697,35590,435828,"f8a8c8e7c3d3451f18c33a1f1ebe71465269a8eff10012ca783f0318f3d3360f"],"formal_data/otr-cursor-receipts.json":["978bef76824309df900320cf14ddb47d0e5aa30acef0793100d75b50e627bb35",1860287,382284,3282812,"c4455731ef5def8c3d4270be860940187df7d31132766fb35d7f52d237fcfa06"],"formal_data/影片合同-r01.json":["59fed3658ab95adde761e19d091cf2e412b97919430380c14d94af3749c3c857",2242571,13296,118004,"81fb32d78ffa63d542ce21fb01efe7d7db4422cb53c52fb91f7e6cc908a7c7c6"],"prelude-source/resource-review/full-flow-shell-next/registry.json":["e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6",2255867,78771,2185192,"e28096c0d4bc11a246752aebfaf398103d8c497313220d4d3b47517ce969c891"],"formal_data/流程图/节点.jsonl":["6d5a9a00a2bf555eec19561695417b85c8e8f31237acb7ab956cd39620e86952",2334638,72108,642552,"b3cde9e666c2399683bfac341c1d4094ae7cd0728d692624c22f812807003542"],"formal_data/流程图/连接证据.jsonl":["b8a66cab8f0949ab696add2057a00ee3bb306561004dccdb275107bbcaf9a413",2406746,28083,591256,"e468934c582333001c88f8392107f1483890b7ededc444c93bde393481b8d5b5"],"formal_data/流程图/OT原收口控制.jsonl":["c7c69012d5ba6c5156b0e87a4321750544a583cc2dfd01d21b6557f13da9529e",2434829,2551,18196,"9e615dc76c4b9f51fa97ca9b662cafbaf3475fe760cb2f2fbf2a0fa7e5e1be14"],"formal_data/流程图/亚衣流程补充.jsonl":["02f403504346cbafbc7ca73a961fe9ab5d1d583f886345c97cf17affbebcd3e6",2437380,439,804,"9a70962454afd568cbb94081b2990dadab5926cc781bd9a894269b6d8c2bea15"]}
const MAPPING:="prelude-source/art-work/final-mapping.jsonl"
const FIELDS:={"formal_data/流程图/节点.jsonl": "node_id", "formal_data/流程图/连接证据.jsonl": "edge_id", "formal_data/流程图/OT原收口控制.jsonl": "scene", "formal_data/流程图/亚衣流程补充.jsonl": "edge_id"}
const REGISTRY:="prelude-source/resource-review/full-flow-shell-next/registry.json"
static var _artwork:Dictionary={}
static var _registry:Dictionary={}
static var _registry_sha:=""


static func registry(path:String,pin:String,readonly:=false)->Variant:
	# The stage shell never edits the exported registry. Supply its readers
	# with a sealed tree while callers requesting mutable rows get a deep copy.
	if not FileAccess.file_exists(path):return null
	var length:=FileAccess.get_size(path)
	if length<=0 or length>Data.LIMIT:return null
	var packet:=Data.bounded(path,length,pin)
	if packet.is_empty():return null
	if Thread.is_main_thread() and pin==_registry_sha and not _registry.is_empty():
		return _registry if readonly else _registry.duplicate(true)
	var parsed:Variant
	if pin==ROWS[REGISTRY][0]:parsed=_fetch(ROWS[REGISTRY])
	if not parsed is Dictionary:parsed=JSON.parse_string(packet.get_string_from_utf8())
	if Thread.is_main_thread() and parsed is Dictionary and not parsed.is_empty():
		_registry_sha=pin
		_registry=parsed if readonly else parsed.duplicate(true)
		seal(_registry)
	return parsed


static func stream(row:Array)->PackedByteArray:
	var f:=FileAccess.open("res://fast/ledger.bin",FileAccess.READ)
	if f==null or row[1]<16 or row[2]<=0 or row[2]>Data.LIMIT or row[3]<=0 or row[3]>Data.LIMIT or f.get_length()<row[1]+row[2]:
		return PackedByteArray()
	f.seek(row[1])
	var bytes:=f.get_buffer(row[2])
	f.close()
	if bytes.size()!=row[2] or Data.sha(bytes)!=row[4]:return PackedByteArray()
	var expanded:=bytes.decompress(row[3],FileAccess.COMPRESSION_ZSTD)
	if expanded.size()!=row[3]:return PackedByteArray()
	return expanded


static func _fetch(row:Array)->Variant:
	var buffer:=stream(row)
	return bytes_to_var(buffer) if not buffer.is_empty() else null


static func from_bytes(path:String,bytes:PackedByteArray)->Variant:
	var pos:=Data._location(path)
	var k:=path.substr(pos+1) if pos>0 else ""
	var row:Array=ROWS.get(k,[])
	if not row.is_empty() and k.ends_with(".json") and Data.sha(bytes)==row[0]:
		var table:Variant=_fetch(row)
		if table is Dictionary or table is Array:return table
	return JSON.parse_string(bytes.get_string_from_utf8())


static func by_field(path:String,field:String)->Variant:
	var pos:=Data._location(path)
	var k:=path.substr(pos+1) if pos>0 else ""
	if FIELDS.get(k)!=field:return null
	var row:Array=ROWS[k]
	return _fetch(row) if Archive.get_sha256(path)==row[0] else null


static func document(path:String)->Variant:
	var pos:=Data._location(path)
	var k:=path.substr(pos+1) if pos>0 else ""
	if Data._documents.has(k):
		return Data.document(path)
	var row:Array=ROWS.get(k,[])
	if not row.is_empty() and k!=MAPPING and not FIELDS.has(k) and Archive.get_sha256(path)==row[0]:
		var table:Variant=_fetch(row)
		if table is Dictionary or table is Array:return table
	return JSON.parse_string(Archive.get_file_as_string(path))


static func seal(value:Variant)->void:
	if not preload("res://fast/seal.gd").apply(value,true):_script_seal(value)


static func _script_seal(value:Variant)->void:
	if value is Dictionary or value is Array:
		if value.is_read_only():return
		if value is Dictionary:
			for item:Variant in value.values():
				if item is Dictionary or item is Array:_script_seal(item)
		else:
			for item:Variant in value:
				if item is Dictionary or item is Array:_script_seal(item)
		value.make_read_only()


static func mapping(path:String)->Variant:
	var row:Array=ROWS[MAPPING]
	if path.ends_with("/"+MAPPING) and Data.Integrity.file(path)==row[0]:
		if Thread.is_main_thread() and not _artwork.is_empty():return _artwork
		var map:Variant=_fetch(row)
		if map is Dictionary and not map.is_empty():
			if Thread.is_main_thread():
				seal(map)
				_artwork=map
			return map
	# Keep the source format usable for a different, approved mapping.
	var f:=FileAccess.open(path,FileAccess.READ)
	if f==null:return null
	var catalog:={}
	while not f.eof_reached():
		var line:=f.get_line()
		if line.strip_edges().is_empty():continue
		var parsed:Variant=JSON.parse_string(line)
		if parsed is Dictionary and parsed.get("source_asset_key") is String:
			catalog[parsed.source_asset_key]=parsed
	f.close()
	return catalog
