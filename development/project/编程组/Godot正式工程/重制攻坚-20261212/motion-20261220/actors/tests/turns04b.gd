extends RefCounted
const Hooks := preload("res://motion/actors/hooks.gd")
const Art := preload("res://motion/asset_io.gd")
const Paths := preload("res://formal/data_paths.gd")
const TEN := {"5400":{"request":{"asset_key":"Prelude:CHR.LPK/ten01a.elg","role":"character_image","scene":"02_02a.sob","site":{"coordinate":"CODE","pc":5400},"source":"Prelude","use_id":null},"geometry":{"native_origin":[187,-26],"native_size":[495,626]},"sha256":"6d9e621a49001e55ee0fe3d6cc78c84862e10dfed4846d7cd58f5d7e34dc09fe","size":[1980,2504]},"5744":{"request":{"asset_key":"Prelude:CHR.LPK/ten01b.elg","role":"character_image","scene":"02_02a.sob","site":{"coordinate":"CODE","pc":5744},"source":"Prelude","use_id":null},"geometry":{"native_origin":[187,-26],"native_size":[479,626]},"sha256":"f88ca54a0cccbcb43a2b1a7e5f04777deaf31b91cf8dde85d92186dcde46b240","size":[2395,3130]}}
const People := preload("res://motion/actors.gd")
const Pages := preload("res://motion/actors/pages.gd")
const Modes := preload("res://motion/actors/poses.gd")
const VitaActors := preload("res://formal/otv_character_stage.gd")
var _errors := []

func _check(ok: bool, label: String) -> void:
	if not ok and _errors.size() < 48:
		_errors.append(label)


class Clock extends "res://motion/bridge.gd":
	var actors: Node
	var active := false
	var _stage_canvas: Node
	var _playing := true
	var _progress_modes := {"busy":false}
	var _confirm := {"visible":false}
	var _navigation := {"visible":false}
	var _overlay: Node
	var _age_rating := {"ready":true}
	var _ui := {"mode":"","pending_quick_load":null}
	var _state := {"kind":"line"}
	var _progress_epoch := 2
	var _restoring := false
	var _applying_route := false
	var _prelude_restore_pending := false
	var _quick_load_owner := 0
	var _force_skip_keys := []
	var _chapter_modifier_keys := []
	var _np_fast_input := []

	func _init() -> void:
		_host = self
		_accepted = true
		_accepted_epoch = _progress_epoch
		_accepted_state = _state
		_row = {"source":"Prelude","scene":"02_02a.sob","step":"test","epoch":2,"visit_id":"after-home"}

	func _stock_context(cut := false, stage: Node = null) -> Dictionary:
		# This isolated host cannot claim a production OT stage.
		return _row.duplicate() if not cut and stage == null and _stock_clock() == 1 else {}

	func _story_live() -> bool:
		return active

	func _request(key: String) -> Variant:
		return actors if active and key == "actors" else null


const VITA_SCENES := {"8277":{"source_site":{"coordinate":"PSV_BYTE","offset":8277,"end":8998,"line":391,"site_sha256":"54e41639f24f6acfa3c15537ce3a2ba0d4ebcc7050a4eabdfeeee02de62e9ead"},"source_fields":{"SpriteMax":3},"id":"otv-character:M03_01:8277","kind":"CharacterOpenBS","task":"Task540","children":[{"slot":"Chara0","fields":{"Number":[4,0,7,0,0],"Position":[1044,0],"Priority":9,"Grayscale":1},"source_number":[4,0,7,0,0],"copy":0,"actor_instance":4,"pose_binding":{"use_id":101562,"asset_key":"CHR.cpk::ST_MIY07.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[473,630],"raster_size":[473,630]},"path":"res://media/a5/a5e47fa1cd7d8a3574495763f3ce76cf24af5280ee3c65a0744763f2efa02392.png","sha256":"a5e47fa1cd7d8a3574495763f3ce76cf24af5280ee3c65a0744763f2efa02392","bytes":192043,"source_catalog_use_id":101561,"source_catalog_asset_key":"SCRIPT.cpk::chr004.txt","source_native_request":{"cache_key":98000000,"line":384,"member":"chr004.txt","native_request_group":980,"part":0,"pose":[0,7,0,0],"texture_id":979},"source_slot_condition":{"copy":0,"owner":4,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Grayscale":1,"Number":[4,0,7,0,0],"Priority":9},"slot_line":396,"source_fields":{"SpriteMax":3},"source_number":[4,0,7,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[0,0,1,0,0],"Position":[640,0],"Priority":7,"Grayscale":1},"source_number":[0,0,1,0,0],"copy":0,"actor_instance":0,"pose_binding":{"use_id":101564,"asset_key":"CHR.cpk::ST_ASU01.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[473,630],"raster_size":[473,630]},"path":"res://media/84/84820c3b87c014158de9ef982a1d238242749ec2310010431750b3713d79b284.png","sha256":"84820c3b87c014158de9ef982a1d238242749ec2310010431750b3713d79b284","bytes":263600,"source_catalog_use_id":101563,"source_catalog_asset_key":"SCRIPT.cpk::chr000.txt","source_native_request":{"cache_key":16600000,"line":9,"member":"chr000.txt","native_request_group":166,"part":0,"pose":[0,1,0,0],"texture_id":165},"source_slot_condition":{"copy":0,"owner":0,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Grayscale":1,"Number":[0,0,1,0,0],"Priority":7},"slot_line":403,"source_fields":{"SpriteMax":3},"source_number":[0,0,1,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara2","fields":{"Number":[101,0,1,0,0],"Position":[236,0],"Priority":8,"Grayscale":1},"source_number":[101,0,1,0,0],"copy":0,"actor_instance":101,"pose_binding":{"use_id":101566,"asset_key":"CHR.cpk::ST_KUR01.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/81/819e7152c19a52280074efa7928cde45590f98de090e25918c8ccc28bea47475.png","sha256":"819e7152c19a52280074efa7928cde45590f98de090e25918c8ccc28bea47475","bytes":215654,"source_catalog_use_id":101565,"source_catalog_asset_key":"SCRIPT.cpk::chr101.txt","source_native_request":{"cache_key":75700000,"line":9,"member":"chr101.txt","native_request_group":757,"part":0,"pose":[0,1,0,0],"texture_id":756},"source_slot_condition":{"copy":0,"owner":101,"ready_gate":"original pose/material availability","slot":"Chara2","slot_fields":{"Grayscale":1,"Number":[101,0,1,0,0],"Priority":8},"slot_line":410,"source_fields":{"SpriteMax":3},"source_number":[101,0,1,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"10664":{"source_site":{"coordinate":"PSV_BYTE","offset":10664,"end":11198,"line":515,"site_sha256":"69ece3030187a07eb379e6148479b04a24cdcdaeafa86e49e896729ebe5be254"},"source_fields":{"SpriteMax":2},"id":"otv-character:M03_01:10664","kind":"CharacterOpenBS","task":"Task660","children":[{"slot":"Chara0","fields":{"Number":[4,0,7,7,0],"Position":[944,0],"Priority":9},"source_number":[4,0,7,7,0],"copy":0,"actor_instance":4,"pose_binding":{"use_id":101572,"asset_key":"CHR.cpk::ST_MIY07G.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[473,630],"raster_size":[473,630]},"path":"res://media/14/14caf25fb567ec43bb087b02f28ea4836662c757281739b8e7a1536f8b8605da.png","sha256":"14caf25fb567ec43bb087b02f28ea4836662c757281739b8e7a1536f8b8605da","bytes":217991,"source_catalog_use_id":101571,"source_catalog_asset_key":"SCRIPT.cpk::chr004.txt","source_native_request":{"cache_key":98700000,"line":419,"member":"chr004.txt","native_request_group":987,"part":0,"pose":[0,7,7,0],"texture_id":986},"source_slot_condition":{"copy":0,"owner":4,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Number":[4,0,7,7,0],"Priority":9},"slot_line":520,"source_fields":{"SpriteMax":2},"source_number":[4,0,7,7,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[101,0,1,7,0],"Position":[336,0],"Priority":8},"source_number":[101,0,1,7,0],"copy":0,"actor_instance":101,"pose_binding":{"use_id":101574,"asset_key":"CHR.cpk::ST_KUR01G.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/1c/1c13668a00c7ec3cdace2768ebe2c067f4cf90a4360182fef7f31e36c0837ace.png","sha256":"1c13668a00c7ec3cdace2768ebe2c067f4cf90a4360182fef7f31e36c0837ace","bytes":211223,"source_catalog_use_id":101573,"source_catalog_asset_key":"SCRIPT.cpk::chr101.txt","source_native_request":{"cache_key":76400000,"line":44,"member":"chr101.txt","native_request_group":764,"part":0,"pose":[0,1,7,0],"texture_id":763},"source_slot_condition":{"copy":0,"owner":101,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Number":[101,0,1,7,0],"Priority":8},"slot_line":526,"source_fields":{"SpriteMax":2},"source_number":[101,0,1,7,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"8718":{"source_site":{"coordinate":"PSV_BYTE","offset":8718,"end":9103,"line":393,"site_sha256":"83b6a81ab571792bcb2b4d1841265370658385a9861dc1b27d5cf9731289c977"},"source_fields":{"SpriteMax":1,"Fade":0,"FadeWait":1},"id":"otv-character:M06_02:8718","kind":"CharacterOpen","task":"Task510","children":[{"slot":"Chara0","fields":{"Number":[211,0,2,8,0],"Position":[640,0]},"source_number":[211,0,2,8,0],"copy":0,"actor_instance":211,"pose_binding":{"use_id":102602,"asset_key":"CHR.cpk::ST_SAK02H.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[556,630],"raster_size":[556,630]},"path":"res://media/b3/b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e.png","sha256":"b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e","bytes":193118,"source_catalog_use_id":102601,"source_catalog_asset_key":"SCRIPT.cpk::chr211.txt","source_native_request":{"cache_key":111100000,"line":99,"member":"chr211.txt","native_request_group":1111,"part":0,"pose":[0,2,8,0],"texture_id":1110},"source_slot_condition":{"copy":0,"owner":211,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Number":[211,0,2,8,0]},"slot_line":398,"source_fields":{"Fade":0,"FadeWait":1,"SpriteMax":1},"source_number":[211,0,2,8,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"10325":{"source_site":{"coordinate":"PSV_BYTE","offset":10325,"end":10875,"line":468,"site_sha256":"0d7599b7f5301031658315456c63f077d5fff348cdb37b1356fb7c4a3ecb2983"},"source_fields":{"SpriteMax":2},"id":"otv-character:M06_02:10325","kind":"CharacterOpenBS","task":"Task580","children":[{"slot":"Chara0","fields":{"Number":[211,0,1,0,0],"Position":[336,0],"Priority":8,"Grayscale":1},"source_number":[211,0,1,0,0],"copy":0,"actor_instance":211,"pose_binding":{"use_id":102607,"asset_key":"CHR.cpk::ST_SAK01.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[556,630],"raster_size":[556,630]},"path":"res://media/0d/0dc97501ce899e19586856967ad1730b8d4ab1c5c9b197f036fd412a2d3b7356.png","sha256":"0dc97501ce899e19586856967ad1730b8d4ab1c5c9b197f036fd412a2d3b7356","bytes":206731,"source_catalog_use_id":102606,"source_catalog_asset_key":"SCRIPT.cpk::chr211.txt","source_native_request":{"cache_key":109300000,"line":9,"member":"chr211.txt","native_request_group":1093,"part":0,"pose":[0,1,0,0],"texture_id":1092},"source_slot_condition":{"copy":0,"owner":211,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Grayscale":1,"Number":[211,0,1,0,0],"Priority":8},"slot_line":473,"source_fields":{"SpriteMax":2},"source_number":[211,0,1,0,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[4,0,4,2,0],"Position":[944,0],"Priority":9,"Grayscale":1},"source_number":[4,0,4,2,0],"copy":0,"actor_instance":4,"pose_binding":{"use_id":102609,"asset_key":"CHR.cpk::ST_MIY04B.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[520,630],"raster_size":[520,630]},"path":"res://media/ef/eff63715090ab3bc1a5796e4912c12fbb3f036eb61e1c8e1ccb680a431462c57.png","sha256":"eff63715090ab3bc1a5796e4912c12fbb3f036eb61e1c8e1ccb680a431462c57","bytes":272895,"source_catalog_use_id":102608,"source_catalog_asset_key":"SCRIPT.cpk::chr004.txt","source_native_request":{"cache_key":95200000,"line":244,"member":"chr004.txt","native_request_group":952,"part":0,"pose":[0,4,2,0],"texture_id":951},"source_slot_condition":{"copy":0,"owner":4,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Grayscale":1,"Number":[4,0,4,2,0],"Priority":9},"slot_line":480,"source_fields":{"SpriteMax":2},"source_number":[4,0,4,2,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"11962":{"source_site":{"coordinate":"PSV_BYTE","offset":11962,"end":12339,"line":554,"site_sha256":"00a26198ff8cbc6f6913f77111e6aaac223fbec7420b1fc5e21070a9ba9c20f1"},"source_fields":{"SpriteMax":1},"id":"otv-character:M06_02:11962","kind":"CharacterOpenBS","task":"Task670","children":[{"slot":"Chara0","fields":{"Number":[211,0,2,8,0],"Position":[640,0],"Priority":9},"source_number":[211,0,2,8,0],"copy":0,"actor_instance":211,"pose_binding":{"use_id":102613,"asset_key":"CHR.cpk::ST_SAK02H.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[556,630],"raster_size":[556,630]},"path":"res://media/b3/b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e.png","sha256":"b3dbd95e798dc409ec7bd6b57055c692fa2fb60ed2bd2c581f35c29e3e298d2e","bytes":193118,"source_catalog_use_id":102612,"source_catalog_asset_key":"SCRIPT.cpk::chr211.txt","source_native_request":{"cache_key":111100000,"line":99,"member":"chr211.txt","native_request_group":1111,"part":0,"pose":[0,2,8,0],"texture_id":1110},"source_slot_condition":{"copy":0,"owner":211,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Number":[211,0,2,8,0],"Priority":9},"slot_line":559,"source_fields":{"SpriteMax":1},"source_number":[211,0,2,8,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"43402":{"source_site":{"coordinate":"PSV_BYTE","offset":43402,"end":43811,"line":2090,"site_sha256":"8b487ed1ff0d9eb496fbd0c34f0f6bab62ddc4146f850d64e2e0c1e8659ab4a5"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M08_01:43402","kind":"CharacterOpen","task":"Task2340","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,5,0],"Position":[640,0],"Color":[255,236,220,255]},"source_number":[1,0,1,5,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103159,"asset_key":"CHR.cpk::ST_HIY01E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/e5/e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831.png","sha256":"e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831","bytes":217413,"source_catalog_use_id":103158,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38200000,"line":34,"member":"chr001.txt","native_request_group":382,"part":0,"pose":[0,1,5,0],"texture_id":381},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Color":[255,236,220,255],"Number":[1,0,1,5,0]},"slot_line":2094,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[1,0,1,5,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"45069":{"source_site":{"coordinate":"PSV_BYTE","offset":45069,"end":45679,"line":2160,"site_sha256":"c2cd00fb26b197b3daa7654e44741f849ed52cd08648a5c7e5bd52b73ac5fb4b"},"source_fields":{"SpriteMax":2},"id":"otv-character:M08_01:45069","kind":"CharacterOpenBS","task":"Task2400","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,9,0],"Position":[336,0],"Priority":8,"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[1,0,1,9,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103162,"asset_key":"CHR.cpk::ST_HIY01I.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/11/1123f7980d203493859a874f3a2e6c4423f21e821afd783e5a72267e851b048b.png","sha256":"1123f7980d203493859a874f3a2e6c4423f21e821afd783e5a72267e851b048b","bytes":220557,"source_catalog_use_id":103161,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38600000,"line":54,"member":"chr001.txt","native_request_group":386,"part":0,"pose":[0,1,9,0],"texture_id":385},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[1,0,1,9,0],"Priority":8},"slot_line":2165,"source_fields":{"SpriteMax":2},"source_number":[1,0,1,9,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}},{"slot":"Chara1","fields":{"Number":[100,0,2,4,0],"Position":[944,0],"Priority":9,"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[100,0,2,4,0],"copy":0,"actor_instance":100,"pose_binding":{"use_id":103164,"asset_key":"CHR.cpk::ST_KAA02D.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/94/94b9ec0f3efadd10dc7adf8e0ffadae97767f18f591fa3b2bedadb84bbc9648a.png","sha256":"94b9ec0f3efadd10dc7adf8e0ffadae97767f18f591fa3b2bedadb84bbc9648a","bytes":173335,"source_catalog_use_id":103163,"source_catalog_asset_key":"SCRIPT.cpk::chr100.txt","source_native_request":{"cache_key":49600000,"line":79,"member":"chr100.txt","native_request_group":496,"part":0,"pose":[0,2,4,0],"texture_id":495},"source_slot_condition":{"copy":0,"owner":100,"ready_gate":"original pose/material availability","slot":"Chara1","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[100,0,2,4,0],"Priority":9},"slot_line":2173,"source_fields":{"SpriteMax":2},"source_number":[100,0,2,4,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]},"47325":{"source_site":{"coordinate":"PSV_BYTE","offset":47325,"end":47770,"line":2257,"site_sha256":"3d11bff47d17c9b2cbc15d4e63dfbd2618e1a20d7b1679e73c0b1d78ac7536b5"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M08_01:47325","kind":"CharacterOpen","task":"Task2470","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,4,0],"Position":[336,0],"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[1,0,1,4,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103172,"asset_key":"CHR.cpk::ST_HIY01D.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/ec/ec98c9bd0233a1b415d361f29a74d7ec44bb6a7ded42d3faadafc436a5eaf920.png","sha256":"ec98c9bd0233a1b415d361f29a74d7ec44bb6a7ded42d3faadafc436a5eaf920","bytes":221138,"source_catalog_use_id":103171,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38100000,"line":29,"member":"chr001.txt","native_request_group":381,"part":0,"pose":[0,1,4,0],"texture_id":380},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[1,0,1,4,0]},"slot_line":2261,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[1,0,1,4,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"48005":{"source_site":{"coordinate":"PSV_BYTE","offset":48005,"end":48452,"line":2284,"site_sha256":"33c4b668971ad4aa72b264c7e1ddc1fed0a5ebdf105d772f6dc65214de67cf95"},"source_fields":{"SpriteMax":1,"FadeWait":0},"id":"otv-character:M08_01:48005","kind":"CharacterOpen","task":"Task2490","children":[{"slot":"Chara0","fields":{"Number":[100,0,2,5,0],"Position":[944,0],"Grayscale":1,"Gamma":[3.0,1.4,0.6]},"source_number":[100,0,2,5,0],"copy":0,"actor_instance":100,"pose_binding":{"use_id":103175,"asset_key":"CHR.cpk::ST_KAA02E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[525,630],"raster_size":[525,630]},"path":"res://media/68/688a0afc0de8b0eeca2158ee647fce71fa4a78ec578acc4ba8a1a2ba957b4c5f.png","sha256":"688a0afc0de8b0eeca2158ee647fce71fa4a78ec578acc4ba8a1a2ba957b4c5f","bytes":167044,"source_catalog_use_id":103174,"source_catalog_asset_key":"SCRIPT.cpk::chr100.txt","source_native_request":{"cache_key":49700000,"line":84,"member":"chr100.txt","native_request_group":497,"part":0,"pose":[0,2,5,0],"texture_id":496},"source_slot_condition":{"copy":0,"owner":100,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Gamma":[3,1.4,0.6],"Grayscale":1,"Number":[100,0,2,5,0]},"slot_line":2288,"source_fields":{"FadeWait":0,"SpriteMax":1},"source_number":[100,0,2,5,0],"surface":"ordinary","trigger":"original task reached","within_tag":"NoJump"}}}]},"49281":{"source_site":{"coordinate":"PSV_BYTE","offset":49281,"end":49678,"line":2333,"site_sha256":"2a7c69461ac728b6b04c7da975b96f8699e9a40c4d28dd826376fb3b3e94d30b"},"source_fields":{"SpriteMax":1},"id":"otv-character:M08_01:49281","kind":"CharacterOpenBS","task":"Task2530","children":[{"slot":"Chara0","fields":{"Number":[1,0,1,5,0],"Position":[640,0],"Color":[255,236,220,255]},"source_number":[1,0,1,5,0],"copy":0,"actor_instance":1,"pose_binding":{"use_id":103178,"asset_key":"CHR.cpk::ST_HIY01E.png","geometry":{"native_bindings":{},"native_origin":null,"native_size":[444,630],"raster_size":[444,630]},"path":"res://media/e5/e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831.png","sha256":"e57e63862d05737467756fd0212b73d7e690381ac25fbb8397df83c8e4e94831","bytes":217413,"source_catalog_use_id":103177,"source_catalog_asset_key":"SCRIPT.cpk::chr001.txt","source_native_request":{"cache_key":38200000,"line":34,"member":"chr001.txt","native_request_group":382,"part":0,"pose":[0,1,5,0],"texture_id":381},"source_slot_condition":{"copy":0,"owner":1,"ready_gate":"original pose/material availability","slot":"Chara0","slot_fields":{"Color":[255,236,220,255],"Number":[1,0,1,5,0]},"slot_line":2338,"source_fields":{"SpriteMax":1},"source_number":[1,0,1,5,0],"surface":"staged","trigger":"original task reached","within_tag":"NoJump"}}}]}}

# Direct, post-route tests of real owners. These calls do not advance story.
func execute(host: Node, player: Variant) -> Dictionary:
	if not is_instance_valid(host) or not is_instance_valid(player) or player._playing:
		return {"ok":false,"errors":["story-not-retired"]}
	var first := Time.get_ticks_msec()
	var result := {"adoption":[]}
	var old := str(Art.stats().mode)
	if old=="static":
		Art.configure("standard")
	if Art.available() and player._presentation and player._presentation._catalog:
		var board := SubViewport.new()
		board.size=Vector2i(1280,720)
		board.disable_3d=true
		board.render_target_update_mode=SubViewport.UPDATE_ALWAYS
		host.add_child(board)
		var gate := Clock.new()
		board.add_child(gate)
		gate.set_process(false)
		gate.set_meta(&"_wingless_motion_owner",gate)
		gate.actors=People.new()
		gate.add_child(gate.actors)
		gate.actors.setup(gate)
		gate.actors.configure({"actors":true,"mode":"standard"})
		var catalog: Variant=player._presentation._catalog
		for sequence: Array in [
				["M08_01",["43402"],"45069","1",250,false,false],
				["M08_01",["47325","48005"],"49281","1",250,true,true]]:
			result.adoption.append(_repeat_vita(gate,catalog,sequence))
		gate.remove_meta(&"_wingless_motion_owner")
		board.free()
		await host.get_tree().process_frame
	else:
		_errors.append("media-unavailable")
	if old=="static":
		Art.configure(old)
	return {"ok":_errors.is_empty(),"errors":_errors,"elapsed_ms":Time.get_ticks_msec()-first,"turns":result}


func _mount_vita(people: Variant, scene: String, slots: Array, parent: Node2D, staged: bool) -> bool:
	for id: String in slots:
		var row: Dictionary = VITA_SCENES[id]
		people._pins[row.id]={"scene":scene,"row":row}
		for child: Dictionary in row.children:
			var tex: Texture2D=people._texture(child.pose_binding,row,scene)
			var table: Dictionary=people._staged if staged else people._actors
			if tex==null or not people._open(table,parent,child,tex,staged,row.source_fields):
				return false
			var actor: Dictionary=table[str(int(child.actor_instance))]
			actor.saved_origin={"scene":scene,"id":row.id,"use_id":child.pose_binding.use_id,
				"fingerprint":people.saved_texture_fingerprint}
			if not staged:
				people._bind_story(actor,row,scene)
	return true


func _match_owner(real: CanvasItem, passive: CanvasItem, dynamic: bool) -> bool:
	var echo: Variant=passive.get_node_or_null(Pages.ECHO)
	var live: Variant=real.get_node_or_null(Hooks.CHILD)
	if not echo or echo.donor!=real or passive.has_node(Hooks.CHILD) or passive.has_meta(Hooks.META) \
			or real.has_node(Pages.HOLD) or passive.has_node(Pages.HOLD) or passive.self_modulate.a!=0.0:
		return false
	echo.refresh()
	if dynamic:
		return live!=null and live.snapshot().ready and not live.pending() and echo.base==live._shown.base \
			and echo.rig==live._rig and real.self_modulate.a==0.0 and echo.material==live.material \
			and (passive.get_transform()*echo.transform).is_equal_approx(real.get_transform()*live.transform)
	return live==null and echo.base==real.get("texture") and echo.rig==null \
		and (passive.get_transform()*echo.transform).is_equal_approx(real.get_transform())


func _repeat_vita(gate: Clock,catalog: Variant, seq: Array) -> Dictionary:
	var scenario: String=seq[0]
	var key: String=seq[3]
	var delayed: int=seq[4]
	var active: bool=seq[5]
	var cancelled: bool=seq[6]
	var label: String="vita/"+seq[2]
	gate.active=active
	gate._row={"source":"OTV","scene":scenario,"step":seq[2],"epoch":"otv-test","visit_id":"after-home"}
	var people := VitaActors.new()
	var front := Node2D.new()
	var spare := Node2D.new()
	for part: Node in [people,front,spare]:
		gate.add_child(part)
	people.set_process(false)
	people._catalog=catalog
	var opened := _mount_vita(people,scenario,seq[1],front,false) and _mount_vita(people,scenario,[seq[2]],spare,true)
	var report := {"pc":seq[2],"scene":scenario,"dynamic":active,"cancelled":cancelled,"handoff":delayed}
	_check(opened,label+"/open")
	if opened and people._actors.has(key) and people._staged.has(key):
		people._process(0.6)
		var first: Sprite2D=people._actors[key].node
		var last: Sprite2D=people._staged[key].node
		var original := [first.get_transform(),last.get_transform(),first.material,last.material]
		gate.actors.set_process(false)
		var left: Dictionary=people._portrait_rows(people._actors)[key]
		var right: Dictionary=people._portrait_rows(people._staged)[key]
		people.begin_pose_pages()
		people.set_pose_elapsed(float(delayed-1)/1000.0)
		report["initial"]=_match_owner(first,last,active)
		report["old_page"]=_explain(gate,first,last,left,right,"old",active)
		_check(report.initial,label+"/before-handoff")
		people.set_pose_elapsed(8.0/60.0 if delayed==133 else 0.25)
		var previous := people.adopt_staged_logical()
		gate.actors.set_process(false)
		report["adopted"]=_match_owner(last,first,active)
		report["new_page"]=_explain(gate,last,first,left,right,"new",active)
		_check(report.adopted and not people._native_handoff and people._pose_elapsed_ms==0,label+"/instant")
		_check(original==[first.get_transform(),last.get_transform(),first.material,last.material],label+"/transforms")
		if not cancelled:
			people.finish_adoption(previous,spare,front)
			_check(front.get_child_count()==0 and spare.get_child_count()>0 and people._outgoing_actors.is_empty(),label+"/accepted")
	else:
		_errors.append(label+"/missing-slot")
	people.retire_display()
	_check(spare.get_child_count()+front.get_child_count()==0 and gate._stock_nodes.is_empty(),label+"/clear")
	gate.actors.reset(label)
	for part: Node in [people,front,spare]:
		part.free()
	gate.active=false
	return report



# Retain all original assertions. Distinguish a rejected source, a delay,
# an unauthorised copy, a different material, and native matrix precision.
func _explain(gate: Clock, real: Sprite2D, passive: Sprite2D,
		left: Dictionary, right: Dictionary, target: String, active: bool) -> Dictionary:
	var echo: Variant=passive.get_node_or_null(Pages.ECHO)
	var live: Variant=real.get_node_or_null(Hooks.CHILD)
	var a := Vector2i(left.node.texture.get_size())
	var b := Vector2i(right.node.texture.get_size())
	var version := Modes.pair(gate._row,left.asset,a,right.asset,b)
	var result := {"pair":version,"context":gate._stock_context().get("scene"),
		"old_size":[a.x,a.y],"new_size":[b.x,b.y],"left":left.asset.get("use_id"),
		"right":right.asset.get("use_id"),"old_id":Modes.resolve(gate._row,left.asset,a).get("id",""),
		"new_id":Modes.resolve(gate._row,right.asset,b).get("id",""),"target":target,
		"live":live!=null,"echo":echo!=null,"stock_layers":gate._stock_nodes.size(),
		"passive_meta":passive.has_meta(Hooks.META),"passive_child":passive.has_node(Hooks.CHILD),
		"current_hold":real.has_node(Pages.HOLD),"passive_hold":passive.has_node(Pages.HOLD),
		"alpha":[real.self_modulate.a,passive.self_modulate.a],"raw":[str(real.transform),str(passive.transform)],
		"active":active}
	if live:
		var snap: Dictionary=live.snapshot()
		result["ready"]=snap.ready
		result["id"]=snap.id
		result["pending"]=live.pending()
	if echo:
		echo.refresh()
		var x: Transform2D=passive.transform*echo.transform
		var y: Transform2D=real.transform*live.transform if live else real.transform
		result["donor"]=echo.donor==real
		result["material"]=echo.material==(live.material if live else real.material)
		result["mesh"]=echo.rig==(live._rig if live else null)
		result["texture"]=echo.base==(live._shown.base if live else real.texture)
		result["transform_check"]=x.is_equal_approx(y)
		result["xx"]=[x.x.x,x.x.y,x.y.x,x.y.y,x.origin.x,x.origin.y]
		result["yy"]=[y.x.x,y.x.y,y.y.x,y.y.y,y.origin.x,y.origin.y]
		var error := 0.0
		for p: Vector2 in [Vector2.ZERO,Vector2(4096,0),Vector2(0,4096),Vector2(4096,4096)]:
			error=maxf(error,(x*p).distance_to(y*p))
		result["max_corner"]=error
	return result
