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
	var result := {"adoption":[],"sizes":_measure_atlases()}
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
		result["strict"]=_strict_views(result.sizes)
		var catalog: Variant=player._presentation._catalog
		for sequence: Array in [
				["M08_01",["43402"],"45069","1",250,false,false],
				["M08_01",["47325","48005"],"49281","1",250,true,true]]:
			result.adoption.append(_repeat_vita(gate,catalog,sequence))
		result["old_alias"]=_aliases()
		result["slots"]=await _numeric(gate)
		result["native"]=_native(gate)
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
	for item: Dictionary in [left,right]:
		var script_tex: Texture2D=item.node.texture
		var shown := {"kind":script_tex.get_class(),"wh":[script_tex.get_width(),script_tex.get_height()]}
		if script_tex is AtlasTexture:
			shown["area"]=str(script_tex.region)
			shown["margin"]=str(script_tex.margin)
		result["texture-"+str(item.asset.use_id)]=shown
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

const VIEWS_07 := [[0,[0.0,0.0,2002.0,2635.248291015625],[233.20013427734375,476.68597412109375,331.0,476.7516174316406],[2002,2646],[2333,3112],[2333,3112],[2333,3111]],[2,[0.0,0.0,1926.0,2341.024169921875],[158.6067657470703,512.3092041015625,428.0,512.3092041015625],[1926,2354],[2354,2853],[2354,2853],[2354,2853]],[3,[0.0,0.0,1980.0,3472.01123046875],[579.6365356445312,526.8031616210938,1351.0,526.9888916015625],[1980,3486],[3331,3999],[3331,3999],[3331,3998]],[4,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[5,[0.0,0.0,1940.0,2691.25634765625],[475.20404052734375,640.4903564453125,900.5157470703125,640.6627197265625],[1940,2715],[2840,3331],[2840,3331],[2840,3331]],[6,[526.1146850585938,0.0,892.5116577148438,1067.5938720703125],[0.0,122.1700210571289,0.4883492588996887,122.40613555908203],[1936,1089],[893,1190],[893,1190],[892,1189]],[7,[0.0,0.0,1940.0,2888.92431640625],[265.2865905761719,445.9346618652344,411.3467102050781,446.5488586425781],[1940,2905],[2351,3335],[2351,3335],[2351,3334]],[9,[0.0,0.0,1940.0,2888.92431640625],[265.2865905761719,445.9346618652344,411.3467102050781,446.5488586425781],[1940,2905],[2351,3335],[2351,3335],[2351,3334]],[10,[521.88232421875,0.0,892.577880859375,1051.9117431640625],[0.0,115.077392578125,0.8054397702217102,115.7383041381836],[1936,1089],[893,1167],[893,1167],[892,1166]],[11,[0.0,0.0,946.0,1075.9952392578125],[28.87388038635254,257.2602844238281,54.0,258.0047607421875],[946,1082],[1000,1334],[1000,1334],[1000,1333]],[12,[0.0,0.0,1943.0,3328.135986328125],[468.9659118652344,730.6155395507812,1164.0,730.8641357421875],[1943,3350],[3107,4059],[3107,4059],[3107,4058]],[13,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,714.0,673.1270141601562],[2286,3342],[3000,4000],[3000,4000],[3000,3999]],[14,[0.0,0.0,1976.0,1734.5458984375],[51.95582580566406,931.6819458007812,376.0,932.4541625976562],[1976,1744],[2352,2667],[2352,2667],[2352,2666]],[16,[0.0,0.0,2125.0,2857.826171875],[280.39581298828125,474.56719970703125,816.6666870117188,476.15252685546875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[17,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[19,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1214.9404296875,962.4268798828125],[2016,4408],[3230,5336],[3230,5336],[3230,5336]],[20,[0.0,0.0,926.0,1071.35302734375],[91.46971893310547,255.97988891601562,205.0,256.6470031738281],[926,1084],[1131,1328],[1131,1328],[1131,1327]],[21,[0.0,0.0,2184.0,3975.638916015625],[800.05224609375,1357.9765625,1814.810546875,1362.138916015625],[2184,4000],[3998,5337],[3998,5337],[3998,5337]],[23,[0.0,0.0,2295.0,2893.165771484375],[243.13619995117188,438.77032470703125,480.6719055175781,439.53033447265625],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[24,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,125.0,444.8648376464844],[2215,2905],[2340,3335],[2340,3335],[2340,3334]],[25,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,713.1253662109375,674.86376953125],[2286,3342],[2999,4001],[2999,4001],[2999,4000]],[27,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1151.111083984375,962.4406127929688],[2080,4408],[3231,5336],[3231,5336],[3231,5336]],[31,[0.0,0.0,2125.0,2857.826171875],[280.39581298828125,474.56719970703125,816.6666870117188,476.15252685546875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[32,[0.0,0.0,888.0,1078.871337890625],[79.53819274902344,255.15457153320312,132.0,256.1286926269531],[888,1084],[1020,1335],[1020,1335],[1020,1334]],[33,[0.0,0.0,1998.0,2427.46044921875],[178.9609375,574.0977783203125,297.0,574.53955078125],[1998,2439],[2295,3002],[2295,3002],[2295,3001]],[34,[0.0,0.0,1936.0,2760.90478515625],[244.60305786132812,499.6162109375,507.7587585449219,499.7926025390625],[1936,2772],[2443,3260],[2443,3260],[2443,3259]],[35,[0.0,0.0,946.0,1075.9952392578125],[28.87388038635254,257.2602844238281,54.0,258.0047607421875],[946,1082],[1000,1334],[1000,1334],[1000,1333]],[36,[0.0,0.0,1938.0,3776.85693359375],[904.5299072265625,1290.0777587890625,1862.0,1294.0318603515625],[1938,3800],[3800,5070],[3800,5070],[3800,5070]],[37,[526.0469970703125,0.0,892.5458984375,1067.5081787109375],[0.0,122.1112289428711,0.8374609351158142,122.32510375976562],[1936,1089],[893,1189],[893,1189],[892,1189]],[38,[0.0,0.0,2365.0,2689.988037109375],[72.18470001220703,643.1506958007812,135.0,644.0119018554688],[2365,2705],[2500,3334],[2500,3334],[2500,3333]],[39,[0.0,0.0,1938.0,3776.85693359375],[904.5299072265625,1290.0777587890625,1862.0,1294.0318603515625],[1938,3800],[3800,5070],[3800,5070],[3800,5070]],[41,[0.0,0.0,2041.0,3266.55810546875],[648.7986450195312,1068.8397216796875,1286.0106201171875,1069.4342041015625],[2041,3289],[3327,4335],[3327,4335],[3327,4335]],[42,[0.0,0.0,2395.0,3114.445556640625],[710.3804931640625,218.37796020507812,1175.2725830078125,221.07357788085938],[2395,3130],[3570,3335],[3570,3335],[3570,3335]],[43,[0.0,0.0,926.0,1071.35302734375],[91.46971893310547,255.97988891601562,205.0,256.6470031738281],[926,1084],[1131,1328],[1131,1328],[1131,1327]],[44,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[45,[0.0,0.0,888.0,1078.7860107421875],[79.51702880859375,255.0279998779297,132.0,255.2139434814453],[888,1084],[1020,1334],[1020,1334],[1020,1333]],[46,[0.0,0.0,888.0,1078.7860107421875],[79.53819274902344,255.0279998779297,132.0,255.2139434814453],[888,1084],[1020,1334],[1020,1334],[1020,1333]],[47,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,713.1253662109375,674.86376953125],[2286,3342],[2999,4001],[2999,4001],[2999,4000]],[48,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[49,[0.0,0.0,2072.0,3965.60302734375],[840.0444946289062,1367.5440673828125,1929.716796875,1370.1112060546875],[2072,3984],[4001,5335],[4001,5335],[4001,5335]],[50,[0.0,0.0,520.0,1093.6922607421875],[160.0201416015625,240.27627563476562,288.0,240.30770874023438],[520,1102],[808,1334],[808,1334],[808,1333]],[51,[526.0740356445312,0.0,892.5900268554688,1067.501953125],[0.0,122.10209655761719,0.40996113419532776,122.49798583984375],[1936,1089],[893,1190],[893,1190],[892,1189]],[52,[0.0,0.0,2080.0,3266.66943359375],[609.7542114257812,1069.02587890625,1246.0,1069.33056640625],[2080,3289],[3326,4336],[3326,4336],[3326,4335]],[53,[0.0,0.0,1940.0,2888.70947265625],[265.14453125,445.65057373046875,411.3467102050781,446.7638244628906],[1940,2905],[2351,3335],[2351,3335],[2351,3334]],[54,[0.0,0.0,2065.0,2774.827392578125],[342.0966491699219,558.3446655273438,435.0,559.172607421875],[2065,2790],[2500,3334],[2500,3334],[2500,3333]],[55,[0.0,0.0,2395.0,3114.445556640625],[710.3804931640625,218.37796020507812,1175.2725830078125,221.07357788085938],[2395,3130],[3570,3335],[3570,3335],[3570,3335]],[56,[0.0,0.0,2125.0,2858.1435546875],[280.39581298828125,474.24981689453125,816.6666870117188,475.83514404296875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[57,[0.0,0.0,888.0,1078.7860107421875],[79.51702880859375,255.0279998779297,132.0,255.2139434814453],[888,1084],[1020,1334],[1020,1334],[1020,1333]],[59,[480.8520812988281,0.0,972.1956787109375,1050.095947265625],[0.0,115.52261352539062,0.804333508014679,115.90409088134766],[1936,1089],[973,1166],[973,1166],[972,1165]],[60,[0.0,0.0,2365.0,2689.988037109375],[72.18470001220703,643.1506958007812,135.0,644.0119018554688],[2365,2705],[2500,3334],[2500,3334],[2500,3333]],[62,[0.0,0.0,2008.0,3974.399658203125],[984.4379272460938,1357.2410888671875,1994.672607421875,1358.9337158203125],[2008,4000],[4002,5333],[4002,5333],[4002,5332]],[64,[0.0,0.0,1938.0,3776.85693359375],[904.5299072265625,1290.0777587890625,1862.0,1290.14306640625],[1938,3800],[3800,5067],[3800,5067],[3800,5066]],[65,[0.0,0.0,2190.0,3426.8134765625],[348.5989990234375,573.15869140625,630.0,573.9608764648438],[2190,3444],[2820,4000],[2820,4000],[2820,3999]],[67,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1214.9404296875,962.4268798828125],[2016,4408],[3230,5336],[3230,5336],[3230,5336]],[68,[0.0,0.0,2125.0,3114.445556640625],[710.6723022460938,218.37796020507812,1446.0,218.55450439453125],[2125,3130],[3571,3333],[3571,3333],[3571,3332]],[69,[0.0,0.0,1936.0,2760.90478515625],[244.60305786132812,499.6162109375,509.0,500.0952453613281],[1936,2772],[2445,3261],[2445,3261],[2445,3260]],[70,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,713.1253662109375,674.86376953125],[2286,3342],[2999,4001],[2999,4001],[2999,4000]],[72,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[73,[0.0,0.0,1980.0,2492.07275390625],[568.593505859375,174.75035095214844,877.0,174.92726135253906],[1980,2504],[2857,2667],[2857,2667],[2857,2666]],[74,[0.0,0.0,2190.0,3426.8134765625],[348.5989990234375,573.15869140625,630.0,573.9608764648438],[2190,3444],[2820,4000],[2820,4000],[2820,3999]],[75,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[76,[0.0,0.0,1980.0,3472.098388671875],[579.723388671875,526.9176635742188,1350.0,527.1368408203125],[1980,3486],[3330,3999],[3330,3999],[3330,3999]],[77,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1151.111083984375,962.4406127929688],[2080,4408],[3231,5336],[3231,5336],[3231,5336]],[78,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,713.1253662109375,674.86376953125],[2286,3342],[2999,4001],[2999,4001],[2999,4000]],[79,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1152.0,961.739013671875],[2080,4408],[3232,5336],[3232,5336],[3232,5335]],[80,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[81,[0.0,0.0,1980.0,2492.07275390625],[568.593505859375,174.75035095214844,877.7777709960938,176.342529296875],[1980,2504],[2857,2668],[2857,2668],[2857,2668]],[82,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1151.111083984375,962.4406127929688],[2080,4408],[3231,5336],[3231,5336],[3231,5336]],[83,[0.0,0.0,1940.0,2691.25634765625],[475.20404052734375,640.4903564453125,900.5157470703125,640.6627197265625],[1940,2715],[2840,3331],[2840,3331],[2840,3331]],[84,[521.9135131835938,0.0,892.5172729492188,1051.886962890625],[0.0,115.0384750366211,0.8660298585891724,115.76305389404297],[1936,1089],[893,1167],[893,1167],[892,1166]],[85,[0.0,0.0,1940.0,2691.25634765625],[475.20404052734375,640.4903564453125,900.5157470703125,640.6627197265625],[1940,2715],[2840,3331],[2840,3331],[2840,3331]],[86,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1214.9404296875,962.4268798828125],[2016,4408],[3230,5336],[3230,5336],[3230,5336]],[87,[0.0,0.0,888.0,1078.91748046875],[79.62410736083984,255.11790466308594,132.0,256.08251953125],[888,1084],[1020,1335],[1020,1335],[1020,1334]],[88,[0.0,0.0,2125.0,2858.1435546875],[280.39581298828125,474.24981689453125,816.0,474.8564453125],[2125,2870],[2941,3333],[2941,3333],[2941,3332]],[89,[532.2251586914062,0.0,892.6624755859375,1068.351806640625],[0.0,121.79972839355469,0.3374975025653839,122.64818572998047],[1936,1089],[893,1191],[893,1191],[892,1190]],[91,[0.0,0.0,1960.0,3965.46533203125],[840.2484741210938,1367.309814453125,2041.0,1367.5345458984375],[1960,3984],[4001,5333],[4001,5333],[4001,5332]],[93,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[94,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,713.1253662109375,674.86376953125],[2286,3342],[2999,4001],[2999,4001],[2999,4000]],[95,[0.0,0.0,1943.0,3328.135986328125],[468.9659118652344,730.6155395507812,1164.446044921875,732.4701538085938],[1943,3350],[3107,4060],[3107,4060],[3107,4060]],[96,[0.0,0.0,886.0,1156.0540771484375],[36.01244354248047,177.58871459960938,50.0,177.94593811035156],[886,1162],[936,1334],[936,1334],[936,1333]],[97,[0.0,0.0,2365.0,2689.988037109375],[72.18470001220703,643.1506958007812,135.0,644.0119018554688],[2365,2705],[2500,3334],[2500,3334],[2500,3333]],[98,[0.0,0.0,2085.0,2857.921142578125],[295.2358093261719,474.6947326660156,856.0,475.07879638671875],[2085,2870],[2941,3333],[2941,3333],[2941,3332]],[99,[0.0,0.0,834.0,1143.38525390625],[118.0794906616211,189.8713836669922,342.0,190.61477661132812],[834,1148],[1176,1334],[1176,1334],[1176,1333]],[101,[0.0,0.0,888.0,1078.8751220703125],[79.62410736083984,255.16026306152344,132.0,256.1248779296875],[888,1084],[1020,1335],[1020,1335],[1020,1334]],[102,[0.0,0.0,2125.0,2858.1435546875],[280.39581298828125,474.24981689453125,816.6666870117188,475.83514404296875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[103,[0.0,0.0,2125.0,2858.1435546875],[280.39581298828125,474.24981689453125,816.6666870117188,475.83514404296875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[104,[0.0,0.0,1940.0,2888.92431640625],[265.2865905761719,445.9346618652344,410.0,446.0756530761719],[1940,2905],[2350,3335],[2350,3335],[2350,3334]],[106,[521.9135131835938,0.0,892.5172729492188,1051.9425048828125],[0.0,115.1258316040039,0.4826965630054474,116.05748748779297],[1936,1089],[893,1168],[893,1168],[892,1167]],[107,[0.0,0.0,2190.0,3426.8134765625],[348.5989990234375,573.15869140625,630.0,573.9608764648438],[2190,3444],[2820,4000],[2820,4000],[2820,3999]],[108,[0.0,0.0,946.0,1075.9952392578125],[28.87388038635254,257.2602844238281,54.0,258.0047607421875],[946,1082],[1000,1334],[1000,1334],[1000,1333]],[109,[0.0,0.0,866.0,1110.003662109375],[96.76984405517578,223.44081115722656,134.0,223.99630737304688],[866,1116],[1000,1334],[1000,1334],[1000,1333]],[110,[0.0,0.0,1943.0,3328.2001953125],[469.1065673828125,730.5510864257812,1164.446044921875,732.40576171875],[1943,3350],[3107,4060],[3107,4060],[3107,4060]],[111,[0.0,0.0,1940.0,2691.25634765625],[475.20404052734375,640.4903564453125,900.5157470703125,640.6627197265625],[1940,2715],[2840,3331],[2840,3331],[2840,3331]],[112,[0.0,0.0,1976.0,3964.89697265625],[839.8861694335938,1367.2569580078125,2024.0,1368.10302734375],[1976,3984],[4000,5333],[4000,5333],[4000,5332]],[113,[0.0,0.0,888.0,1078.871337890625],[79.53819274902344,255.15457153320312,132.0,256.1286926269531],[888,1084],[1020,1335],[1020,1335],[1020,1334]],[114,[0.0,0.0,1940.0,2888.92431640625],[265.2865905761719,445.9346618652344,411.3467102050781,446.5488586425781],[1940,2905],[2351,3335],[2351,3335],[2351,3334]],[115,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[116,[0.0,0.0,2295.0,2893.318115234375],[243.13619995117188,438.97039794921875,480.6719055175781,439.3779296875],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[118,[0.0,0.0,1998.0,2427.468994140625],[179.15423583984375,574.110595703125,297.0,574.5309448242188],[1998,2439],[2295,3002],[2295,3002],[2295,3001]],[119,[0.0,0.0,2002.0,2332.422119140625],[199.51934814453125,555.0916748046875,460.1468200683594,555.2410278320312],[2002,2353],[2462,2887],[2462,2887],[2462,2887]],[122,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1151.111083984375,962.4406127929688],[2080,4408],[3231,5336],[3231,5336],[3231,5336]],[123,[0.0,0.0,2395.0,3114.445556640625],[710.3804931640625,218.37796020507812,1176.0,218.55450439453125],[2395,3130],[3571,3333],[3571,3333],[3571,3332]],[124,[0.0,0.0,1943.0,3328.135986328125],[468.9659118652344,730.6155395507812,1164.446044921875,732.4701538085938],[1943,3350],[3107,4060],[3107,4060],[3107,4060]],[125,[0.0,0.0,2184.0,3975.638916015625],[800.05224609375,1357.9765625,1814.810546875,1362.138916015625],[2184,4000],[3998,5337],[3998,5337],[3998,5337]],[126,[0.0,0.0,1940.0,2888.92431640625],[265.2865905761719,445.9346618652344,410.0,446.0756530761719],[1940,2905],[2350,3335],[2350,3335],[2350,3334]],[127,[0.0,0.0,2008.0,3975.429931640625],[984.4379272460938,1357.621337890625,1994.672607421875,1357.9034423828125],[2008,4000],[4002,5333],[4002,5333],[4002,5332]],[128,[0.0,0.0,2085.0,2857.921142578125],[295.2358093261719,474.6947326660156,855.099853515625,476.0574951171875],[2085,2870],[2940,3333],[2940,3333],[2940,3333]],[129,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[130,[0.0,0.0,1938.0,3776.85693359375],[904.5299072265625,1290.0777587890625,1862.0,1294.0318603515625],[1938,3800],[3800,5070],[3800,5070],[3800,5070]],[131,[0.0,0.0,926.0,1071.35302734375],[91.46971893310547,255.97988891601562,205.0,256.6470031738281],[926,1084],[1131,1328],[1131,1328],[1131,1327]],[132,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1152.0,961.739013671875],[2080,4408],[3232,5336],[3232,5336],[3232,5335]],[133,[526.0740356445312,0.0,892.5900268554688,1067.6192626953125],[0.0,122.28199005126953,0.40996113419532776,122.38077545166016],[1936,1089],[893,1190],[893,1190],[892,1189]],[134,[0.0,0.0,888.0,1078.8751220703125],[79.62410736083984,255.16026306152344,132.0,256.1248779296875],[888,1084],[1020,1335],[1020,1335],[1020,1334]],[135,[0.0,0.0,2190.0,3426.8134765625],[348.5989990234375,573.15869140625,630.0,573.9608764648438],[2190,3444],[2820,4000],[2820,4000],[2820,3999]],[136,[0.0,0.0,886.0,1156.0540771484375],[36.01244354248047,177.58871459960938,50.0,177.94593811035156],[886,1162],[936,1334],[936,1334],[936,1333]],[137,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[138,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[139,[0.0,0.0,2070.0,2772.2490234375],[324.82623291015625,560.7337646484375,430.671142578125,562.5315551757812],[2070,2785],[2500,3334],[2500,3334],[2500,3334]],[141,[0.0,0.0,1975.0,2888.845458984375],[265.265869140625,446.0760498046875,375.0,446.62786865234375],[1975,2905],[2350,3335],[2350,3335],[2350,3334]],[142,[0.0,0.0,828.0,1110.0101318359375],[134.84829711914062,223.4499053955078,172.0,223.98988342285156],[828,1116],[1000,1334],[1000,1334],[1000,1333]],[143,[0.0,0.0,2002.0,2635.248291015625],[233.20013427734375,476.68597412109375,331.9378356933594,477.2354431152344],[2002,2646],[2333,3112],[2333,3112],[2333,3112]],[144,[0.0,0.0,1940.0,2888.70947265625],[265.14453125,445.65057373046875,411.3467102050781,446.7638244628906],[1940,2905],[2351,3335],[2351,3335],[2351,3334]],[145,[0.0,0.0,2125.0,2857.826171875],[280.39581298828125,474.56719970703125,816.6666870117188,476.15252685546875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[146,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[148,[0.0,0.0,2065.0,2774.827392578125],[342.0966491699219,558.3446655273438,435.0,559.172607421875],[2065,2790],[2500,3334],[2500,3334],[2500,3333]],[149,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1216.0,961.7252807617188],[2016,4408],[3232,5336],[3232,5336],[3232,5335]],[150,[0.0,0.0,1936.0,2760.90478515625],[244.60305786132812,499.6162109375,507.7587585449219,499.7926025390625],[1936,2772],[2443,3260],[2443,3260],[2443,3259]],[155,[0.0,0.0,1936.0,2760.90478515625],[244.60305786132812,499.6162109375,509.0,500.0952453613281],[1936,2772],[2445,3261],[2445,3261],[2445,3260]],[156,[0.0,0.0,1936.0,2760.90478515625],[244.60305786132812,499.6162109375,507.7587585449219,499.7926025390625],[1936,2772],[2443,3260],[2443,3260],[2443,3259]],[157,[0.0,0.0,888.0,1078.7860107421875],[79.53819274902344,255.0279998779297,132.0,255.2139434814453],[888,1084],[1020,1334],[1020,1334],[1020,1333]],[160,[0.0,0.0,1980.0,3472.098388671875],[579.723388671875,526.9176635742188,1350.0,527.1368408203125],[1980,3486],[3330,3999],[3330,3999],[3330,3999]],[162,[0.0,0.0,1975.0,2888.845458984375],[265.265869140625,446.0760498046875,375.0,446.1546630859375],[1975,2905],[2350,3335],[2350,3335],[2350,3334]],[163,[0.0,0.0,1943.0,3328.135986328125],[468.9659118652344,730.6155395507812,1164.446044921875,732.4701538085938],[1943,3350],[3107,4060],[3107,4060],[3107,4060]],[164,[0.0,0.0,776.0,1155.5697021484375],[106.11463165283203,178.37387084960938,164.0,178.4302520751953],[776,1162],[940,1334],[940,1334],[940,1333]],[166,[0.0,0.0,2115.0,2857.958740234375],[280.0230712890625,474.7449951171875,825.0,475.0413513183594],[2115,2870],[2940,3333],[2940,3333],[2940,3332]],[167,[0.0,0.0,2295.0,2893.318115234375],[243.13619995117188,438.97039794921875,480.6719055175781,439.3779296875],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[168,[0.0,0.0,2072.0,3965.60302734375],[840.0444946289062,1367.5440673828125,1929.716796875,1370.1112060546875],[2072,3984],[4001,5335],[4001,5335],[4001,5335]],[169,[0.0,0.0,834.0,1143.25830078125],[118.0794906616211,189.9983673095703,342.0,190.7417449951172],[834,1148],[1176,1334],[1176,1334],[1176,1333]],[170,[0.0,0.0,2295.0,2893.318115234375],[243.13619995117188,438.97039794921875,480.6719055175781,439.3779296875],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[172,[0.0,0.0,1943.0,3328.743408203125],[469.1065673828125,730.8667602539062,1164.446044921875,731.8626098632812],[1943,3350],[3107,4060],[3107,4060],[3107,4059]],[173,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[174,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1214.9404296875,962.4268798828125],[2016,4408],[3230,5336],[3230,5336],[3230,5336]],[176,[0.0,0.0,826.0,1109.930908203125],[136.83865356445312,223.33786010742188,174.0,224.06903076171875],[826,1116],[1000,1334],[1000,1334],[1000,1333]],[177,[0.0,0.0,2095.0,2858.43408203125],[295.1241760253906,474.6396179199219,845.0,475.56591796875],[2095,2870],[2940,3334],[2940,3334],[2940,3333]],[178,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1214.9404296875,962.4268798828125],[2016,4408],[3230,5336],[3230,5336],[3230,5336]],[179,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1151.111083984375,962.4406127929688],[2080,4408],[3231,5336],[3231,5336],[3231,5336]],[180,[0.0,0.0,2184.0,3975.638916015625],[800.05224609375,1357.9765625,1814.810546875,1362.138916015625],[2184,4000],[3998,5337],[3998,5337],[3998,5337]],[181,[0.0,0.0,2016.0,4374.27490234375],[703.9990844726562,961.63330078125,1214.9404296875,962.4268798828125],[2016,4408],[3230,5336],[3230,5336],[3230,5336]],[183,[0.0,0.0,2215.0,2890.13525390625],[90.0311050415039,443.9717712402344,124.90601348876953,445.33807373046875],[2215,2905],[2339,3335],[2339,3335],[2339,3335]],[184,[0.0,0.0,2080.0,4374.2607421875],[640.08056640625,961.61328125,1151.111083984375,962.4406127929688],[2080,4408],[3231,5336],[3231,5336],[3231,5336]],[185,[0.0,0.0,826.0,1109.930908203125],[136.83865356445312,223.33786010742188,174.0,224.06903076171875],[826,1116],[1000,1334],[1000,1334],[1000,1333]],[186,[0.0,0.0,1975.0,2888.845458984375],[265.265869140625,446.0760498046875,375.0,446.62786865234375],[1975,2905],[2350,3335],[2350,3335],[2350,3334]],[187,[0.0,0.0,1980.0,3472.098388671875],[579.723388671875,526.9176635742188,1350.0,527.1368408203125],[1980,3486],[3330,3999],[3330,3999],[3330,3999]],[188,[0.0,0.0,2041.0,3266.55810546875],[648.7986450195312,1068.8397216796875,1286.0106201171875,1069.4342041015625],[2041,3289],[3327,4335],[3327,4335],[3327,4335]],[191,[0.0,0.0,2000.0,3965.819091796875],[839.4944458007812,1367.9119873046875,1999.0,1368.1807861328125],[2000,3984],[3999,5334],[3999,5334],[3999,5333]],[192,[0.0,0.0,888.0,1078.871337890625],[79.53819274902344,255.15457153320312,132.0,256.1286926269531],[888,1084],[1020,1335],[1020,1335],[1020,1334]],[193,[0.0,0.0,1940.0,2888.92431640625],[265.2865905761719,445.9346618652344,411.3467102050781,446.5488586425781],[1940,2905],[2351,3335],[2351,3335],[2351,3334]],[194,[0.0,0.0,850.0,1245.7781982421875],[284.2689208984375,87.35118865966797,579.0,88.2218017578125],[850,1252],[1429,1334],[1429,1334],[1429,1333]],[196,[521.9135131835938,0.0,892.5172729492188,1051.9425048828125],[0.0,115.1258316040039,0.8660298585891724,115.70748901367188],[1936,1089],[893,1167],[893,1167],[892,1166]],[197,[0.0,0.0,2295.0,2893.318115234375],[243.13619995117188,438.97039794921875,480.6719055175781,439.3779296875],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[198,[0.0,0.0,1980.0,3472.01123046875],[579.6365356445312,526.8031616210938,1350.0,527.2240600585938],[1980,3486],[3330,3999],[3330,3999],[3330,3999]],[200,[0.0,0.0,2008.0,3975.95263671875],[983.9124145507812,1358.509765625,1992.0,1359.04736328125],[2008,4000],[4000,5335],[4000,5335],[4000,5334]],[201,[0.0,0.0,1938.0,3776.85693359375],[904.5299072265625,1290.0777587890625,1862.0,1294.0318603515625],[1938,3800],[3800,5070],[3800,5070],[3800,5070]],[202,[0.0,0.0,1980.0,3472.098388671875],[579.723388671875,526.9176635742188,1350.0,527.1368408203125],[1980,3486],[3330,3999],[3330,3999],[3330,3999]],[203,[0.0,0.0,1980.0,2492.07275390625],[568.1812744140625,174.75035095214844,875.5555419921875,176.342529296875],[1980,2504],[2855,2668],[2855,2668],[2855,2668]],[205,[526.1856079101562,0.0,892.3673706054688,1067.4453125],[0.0,122.15874481201172,0.6326349377632141,122.55463409423828],[1936,1089],[893,1190],[893,1190],[892,1189]],[206,[0.0,0.0,2286.0,3326.873046875],[389.96337890625,673.1270141601562,713.1253662109375,674.86376953125],[2286,3342],[2999,4001],[2999,4001],[2999,4000]],[207,[0.0,0.0,1936.0,2760.90478515625],[244.60305786132812,499.6162109375,507.7587585449219,499.7926025390625],[1936,2772],[2443,3260],[2443,3260],[2443,3259]],[209,[0.0,0.0,2295.0,2893.318115234375],[243.13619995117188,438.97039794921875,480.6719055175781,439.3779296875],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[210,[0.0,0.0,2295.0,2893.165771484375],[243.13619995117188,438.77032470703125,480.6719055175781,439.53033447265625],[2295,2905],[2775,3332],[2775,3332],[2775,3332]],[211,[0.0,0.0,2125.0,2858.1435546875],[280.39581298828125,474.24981689453125,816.6666870117188,475.83514404296875],[2125,2870],[2941,3333],[2941,3333],[2941,3333]],[212,[526.1856079101562,0.0,892.3673706054688,1067.4453125],[0.0,122.15874481201172,0.007634963374584913,122.38796997070312],[1936,1089],[892,1189],[892,1189],[892,1189]],[215,[0.0,0.0,1940.0,2691.25634765625],[475.20404052734375,640.4903564453125,900.5157470703125,640.6627197265625],[1940,2715],[2840,3331],[2840,3331],[2840,3331]],[216,[0.0,0.0,2080.0,4374.76904296875],[640.08056640625,961.1051025390625,1151.111083984375,961.9324340820312],[2080,4408],[3231,5336],[3231,5336],[3231,5335]],[217,[521.88232421875,0.0,892.577880859375,1051.9117431640625],[0.0,115.077392578125,0.42210644483566284,115.08830261230469],[1936,1089],[893,1167],[893,1167],[892,1166]],[218,[0.0,0.0,886.0,1156.0540771484375],[36.01244354248047,177.58871459960938,50.0,177.94593811035156],[886,1162],[936,1334],[936,1334],[936,1333]],[219,[0.0,0.0,2070.0,2772.2490234375],[324.82623291015625,560.7337646484375,430.0,560.7509155273438],[2070,2785],[2500,3333],[2500,3333],[2500,3332]],[220,[0.0,0.0,850.0,1245.7781982421875],[284.2689208984375,87.35118865966797,579.0,88.2218017578125],[850,1252],[1429,1334],[1429,1334],[1429,1333]],[221,[0.0,0.0,946.0,1075.8470458984375],[28.74126625061035,257.4084167480469,54.0,258.1529235839844],[946,1082],[1000,1334],[1000,1334],[1000,1333]],[222,[450.6361083984375,0.0,1013.5916137695312,1061.43603515625],[0.0,128.0719757080078,0.4084150493144989,128.5640106201172],[1936,1089],[1014,1190],[1014,1190],[1013,1189]],[223,[0.0,0.0,2041.0,3266.55810546875],[648.7986450195312,1068.8397216796875,1286.0106201171875,1069.4342041015625],[2041,3289],[3327,4335],[3327,4335],[3327,4335]],[224,[0.0,0.0,494.0,991.2242431640625],[209.97154235839844,341.8142395019531,506.0,342.7757568359375],[494,996],[1000,1334],[1000,1334],[1000,1333]]]

# No image or pixels are created. The placeholder supplies the master dimensions
# only. All region and margin numbers are from the verified portrait selections.
func _measure_atlases() -> Dictionary:
	var observed := []
	var mismatch := 0
	var combined := 0
	var split := 0
	for item: Array in VIEWS_07:
		var dims: Array=item[3]
		var region: Array=item[1]
		var margin: Array=item[2]
		var master := PlaceholderTexture2D.new()
		master.size=Vector2(dims[0],dims[1])
		var view := AtlasTexture.new()
		view.atlas=master
		view.region=Rect2(region[0],region[1],region[2],region[3])
		view.margin=Rect2(margin[0],margin[1],margin[2],margin[3])
		var logical := [view.get_width(),view.get_height()]
		if logical!=item[4]:
			mismatch+=1
		if logical==item[5]:
			combined+=1
		if logical==item[6]:
			split+=1
		observed.append([item[0],logical[0],logical[1]])
	_check(observed.size()==182,"atlas/missing-view")
	return {"observed":observed,"vs_identity":mismatch,"sum_first":combined,"truncate_first":split}


# Reuse the already measured atlas dimensions. Test all enrolled OT Vita
# requests without opening any images beyond the two original M08 exchanges.
func _strict_views(measured: Dictionary) -> Dictionary:
	var path := "res://motion/identity/source-OTV.json"
	var sha := FileAccess.get_sha256(path)
	var answer := {"sha":sha,"registered":0,"wrong_sizes":0,"controls":0,"sites":0,"mismatches":[]}
	var source: Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
	if not source is Dictionary or not source.has_all(["views","scenes"]):
		_errors.append("strict-view/no-source")
		return answer
	var sizes := {}
	for seen: Array in measured.observed:
		sizes[seen[0]]=Vector2i(seen[1],seen[2])
	for scene: String in source.scenes:
		var context := {"source":"OTV","scene":scene,"step":"after-home"}
		for item: Array in source.scenes[scene]:
			var ordinal := int(item[3])
			if not sizes.has(ordinal):
				continue
			var view: Array=source.views[ordinal]
			var size: Vector2i=sizes[ordinal]
			var query := {"source":"OTV","scene":scene,"site":item[0],"use_id":int(item[1]),"role":item[2],"asset_key":view[1]}
			var accepted := Modes.resolve(context,query,size)
			if accepted.get("id","")==view[0] and accepted.get("size",[])==[size.x,size.y] and view[6]=="vita_atlas":
				answer.registered+=1
			elif answer.mismatches.size()<8:
				answer.mismatches.append([int(item[1]),ordinal,accepted.get("id","")])
			for offset: Vector2i in [Vector2i.RIGHT,Vector2i.LEFT,Vector2i.UP,Vector2i.DOWN]:
				if Modes.resolve(context,query,size+offset).is_empty():
					answer.wrong_sizes+=1
			if Modes.resolve(context.merged({"scene":"unsupported"},true),query,size).is_empty():
				answer.controls+=1
			answer.sites+=1
	_check(answer.sites==850 and answer.registered==850 and answer.wrong_sizes==3400 and answer.controls==850,"strict-view/coverage")
	return answer

const ALIASES := [{"layers":{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0},"0":{"asset":{"operation":"file","files":{"main":"res://media/69/69650ca60c60970dfb1d89ab4227046e1ff50d4d2ecea7c95c3320ab3acbd245.png"},"geometry":{"native_bindings":{"elg_bpp":32.0,"elg_offset_x":176.0,"elg_offset_y":53.0,"elg_type":1.0},"native_origin":[176.0,53.0],"native_size":[372.0,547.0],"raster_size":[372.0,547.0]},"asset_key":"OT:CHR.LPK/hiy05h.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy05h.elg","role":"portrait_pose","scene":"s02_13b.sob","site":2824.0,"source":"OT","use_id":26197.0}},"rect":[176.0,53.0,372.0000305175781,547.0],"canvas":[800.0,600.0],"z":20,"clip_to_canvas":true,"opacity":1.0}},"ot_stage_scope":{"source":"OT","scene":"s02_13b.sob","visit_id":"qa"},"ot_approx_stage":{"schema":"wingless-ot-approx-stage-state/1","scope":{"source":"OT","scene":"s02_13b.sob","visit_id":"qa"},"model":{"visible_index":1,"schema":"ot-portrait-groups-model/1","logical_to_physical":[1,0],"publication_pending":false,"physical":[{"slots":[{"occupied":true,"asset_key":"HIY05G","image_id":1,"renderer_id":1,"layout":[400,0],"position":[176,53],"native_origin":[176,53],"native_size":[372,547],"alpha":255,"rank":0,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":1,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":2,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":3,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":4,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":5,"effect_word":0}],"tasks":{},"retiring_tasks":[]},{"slots":[{"occupied":true,"asset_key":"HIY05H","image_id":2,"renderer_id":3,"layout":[400,0],"position":[176,53],"native_origin":[176,53],"native_size":[372,547],"alpha":255,"rank":0,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":1,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":2,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":3,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":4,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":5,"effect_word":0}],"tasks":{},"retiring_tasks":[]}]},"transition":{"active":{}},"extra_layers":[{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0}},{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0}}],"assets":{"HIY05G":{"operation":"replace_rgba","files":{"base":"res://media/fb/fb5db4e52c06311a912c71049c874449225a9188414c065bd73798ee05e1d1ee.png","patch":"res://media/71/717d13b6878f359240165852369a46a15cbc98789c59c49dab5933f756d8281f.png"},"geometry":{"base_size":[669.0,985.0],"composition":"replace_rgba_without_alpha_blend","coordinate_space":"accepted_master_local","native_bindings":{"elg_bpp":32.0,"elg_offset_x":176.0,"elg_offset_y":53.0,"elg_type":1.0},"native_origin":[176.0,53.0],"native_size":[372.0,547.0],"patch_rect":[260.0,140.0,461.0,299.0],"raster_size":[669.0,985.0],"texture_scale":[1.7983870967741935,1.80073126142596]},"asset_key":"OT:CHR.LPK/hiy05g.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy05g.elg","role":"portrait_set","scene":"s02_13b.sob","site":2380.0,"source":"OT","use_id":26195.0}},"HIY05H":{"operation":"file","files":{"main":"res://media/69/69650ca60c60970dfb1d89ab4227046e1ff50d4d2ecea7c95c3320ab3acbd245.png"},"geometry":{"native_bindings":{"elg_bpp":32.0,"elg_offset_x":176.0,"elg_offset_y":53.0,"elg_type":1.0},"native_origin":[176.0,53.0],"native_size":[372.0,547.0],"raster_size":[372.0,547.0]},"asset_key":"OT:CHR.LPK/hiy05h.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy05h.elg","role":"portrait_pose","scene":"s02_13b.sob","site":2824.0,"source":"OT","use_id":26197.0}}}},"chapter01":{"prior":{},"transition":{},"pending":{"layers":{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0},"0":{"asset":{"operation":"replace_rgba","files":{"base":"res://media/fb/fb5db4e52c06311a912c71049c874449225a9188414c065bd73798ee05e1d1ee.png","patch":"res://media/71/717d13b6878f359240165852369a46a15cbc98789c59c49dab5933f756d8281f.png"},"geometry":{"base_size":[669.0,985.0],"composition":"replace_rgba_without_alpha_blend","coordinate_space":"accepted_master_local","native_bindings":{"elg_bpp":32.0,"elg_offset_x":176.0,"elg_offset_y":53.0,"elg_type":1.0},"native_origin":[176.0,53.0],"native_size":[372.0,547.0],"patch_rect":[260.0,140.0,461.0,299.0],"raster_size":[669.0,985.0],"texture_scale":[1.7983870967741935,1.80073126142596]},"asset_key":"OT:CHR.LPK/hiy05g.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy05g.elg","role":"portrait_set","scene":"s02_13b.sob","site":2380.0,"source":"OT","use_id":26195.0}},"rect":[176,53,372,547],"canvas":[800,600],"z":20,"opacity":1.0,"clip_to_canvas":true}}}}},{"layers":{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0},"0":{"asset":{"operation":"file","files":{"main":"res://media/db/db191161ac4766b742c1896dacb946db6003320cd19ca708c4f665ab9b4fac37.png"},"geometry":{"native_bindings":{"elg_bpp":32.0,"elg_offset_x":207.0,"elg_offset_y":19.0,"elg_type":1.0},"native_origin":[207.0,19.0],"native_size":[388.0,581.0],"raster_size":[1940.0,2905.0],"texture_scale":[5.0,5.0]},"asset_key":"OT:CHR.LPK/hiy01m.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy01m.elg","role":"portrait_set","scene":"s02_13b.sob","site":3292.0,"source":"OT","use_id":26201.0},"ot_portrait_effect_word":1},"rect":[407.0,19.0,388.0,581.0],"canvas":[800.0,600.0],"z":19,"clip_to_canvas":true,"opacity":1.0}},"ot_stage_scope":{"source":"OT","scene":"s02_13b.sob","visit_id":"qa"},"ot_approx_stage":{"schema":"wingless-ot-approx-stage-state/1","scope":{"source":"OT","scene":"s02_13b.sob","visit_id":"qa"},"model":{"visible_index":0,"schema":"ot-portrait-groups-model/1","logical_to_physical":[0,1],"publication_pending":false,"physical":[{"slots":[{"occupied":true,"asset_key":"HIY01M","image_id":3,"renderer_id":4,"layout":[600,0],"position":[407,19],"native_origin":[207,19],"native_size":[388,581],"alpha":255,"rank":1,"effect_word":1},{"occupied":true,"asset_key":"TEN02C","image_id":4,"renderer_id":5,"layout":[200,0],"position":[-22,-25],"native_origin":[178,-25],"native_size":[485,625],"alpha":255,"rank":0,"effect_word":1},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":2,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":3,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":4,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":5,"effect_word":0}],"tasks":{},"retiring_tasks":[]},{"slots":[{"occupied":true,"asset_key":"HIY05H","image_id":2,"renderer_id":3,"layout":[400,0],"position":[176,53],"native_origin":[176,53],"native_size":[372,547],"alpha":255,"rank":0,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":1,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":2,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":3,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":4,"effect_word":0},{"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,"layout":[400,0],"position":[0,0],"native_origin":[0,0],"native_size":[0,0],"alpha":255,"rank":5,"effect_word":0}],"tasks":{},"retiring_tasks":[]}]},"transition":{"active":{}},"extra_layers":[{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0}},{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0}}],"assets":{"HIY01M":{"operation":"file","files":{"main":"res://media/db/db191161ac4766b742c1896dacb946db6003320cd19ca708c4f665ab9b4fac37.png"},"geometry":{"native_bindings":{"elg_bpp":32.0,"elg_offset_x":207.0,"elg_offset_y":19.0,"elg_type":1.0},"native_origin":[207.0,19.0],"native_size":[388.0,581.0],"raster_size":[1940.0,2905.0],"texture_scale":[5.0,5.0]},"asset_key":"OT:CHR.LPK/hiy01m.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy01m.elg","role":"portrait_set","scene":"s02_13b.sob","site":3292.0,"source":"OT","use_id":26201.0}},"HIY05H":{"operation":"file","files":{"main":"res://media/69/69650ca60c60970dfb1d89ab4227046e1ff50d4d2ecea7c95c3320ab3acbd245.png"},"geometry":{"native_bindings":{"elg_bpp":32.0,"elg_offset_x":176.0,"elg_offset_y":53.0,"elg_type":1.0},"native_origin":[176.0,53.0],"native_size":[372.0,547.0],"raster_size":[372.0,547.0]},"asset_key":"OT:CHR.LPK/hiy05h.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy05h.elg","role":"portrait_pose","scene":"s02_13b.sob","site":2824.0,"source":"OT","use_id":26197.0}}}},"chapter01":{"prior":{},"transition":{},"pending":{"layers":{"0.0":{"asset":{"files":{"main":"res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"},"operation":"file","geometry":{"raster_size":[744.0,1094.0]},"runtime_binding":null},"rect":[625.0,95.00001525878906,670.0,984.9999389648438],"canvas":[1920.0,1080.0],"z":11,"opacity":1.0},"0":{"asset":{"operation":"file","files":{"main":"res://media/69/69650ca60c60970dfb1d89ab4227046e1ff50d4d2ecea7c95c3320ab3acbd245.png"},"geometry":{"native_bindings":{"elg_bpp":32.0,"elg_offset_x":176.0,"elg_offset_y":53.0,"elg_type":1.0},"native_origin":[176.0,53.0],"native_size":[372.0,547.0],"raster_size":[372.0,547.0]},"asset_key":"OT:CHR.LPK/hiy05h.elg","ot_unified_picture":true,"image_selection_request":{"asset_key":"OT:CHR.LPK/hiy05h.elg","role":"portrait_pose","scene":"s02_13b.sob","site":2824.0,"source":"OT","use_id":26197.0}},"rect":[176,53,372,547],"canvas":[800,600],"z":20,"opacity":1.0,"clip_to_canvas":true}}}}}]

const OTR_PAGES := [{"pc":10972,"render":{"effect":{"type":-1},"from":21,"ms":300,"to":22},"sides":[{"request":{"asset_key":"OTR:chr.lpk:asu02.elg","role":"character_image","scene":"s03c_06a.tob","site":"s03c_06a.tob@10632","source":"OTR","use_id":699781},"size":[946,1082],"rect":[172,59,473,541]},{"request":{"asset_key":"OTR:chr.lpk:asu02j.elg","role":"character_image","scene":"s03c_06a.tob","site":"s03c_06a.tob@10972","source":"OTR","use_id":699783},"size":[946,1082],"rect":[172,59,473,541]}]},{"pc":8090,"render":{"effect":{"a":128,"b":0,"subtype":0,"type":2},"from":11,"ms":500,"to":12},"sides":[{"request":{"asset_key":"OTR:chr.lpk:asu03d.elg","role":"character_image","scene":"s03c_06a.tob","site":"s03c_06a.tob@7634","source":"OTR","use_id":699839},"size":[888,1084],"rect":[185,58,444,542]},{"request":{"asset_key":"OTR:chr.lpk:asu02i.elg","role":"character_image","scene":"s03c_06a.tob","site":"s03c_06a.tob@8041","source":"OTR","use_id":699841},"size":[473,541],"rect":[172,59,473,541]}]}]

const TestStage := preload("res://formal/presentation_stage.gd")
const TestNative := preload("res://formal/otr_aya06_runtime.gd")


class Shapes extends RefCounted:
	var picture := PlaceholderTexture2D.new()

	func texture(_row: Dictionary, _flags := {}) -> Texture2D:
		return picture

	func restore_miy_stage(value: Dictionary, _ref: Dictionary) -> Dictionary:
		return value

	func prepare_platform_stage_restore(value: Dictionary, _source: String) -> Dictionary:
		return value

	func restore_scoped_actor_layer(asset: Dictionary, _layer: Dictionary, _ref: Dictionary) -> Dictionary:
		return asset

	func restore_retired_portrait_recipe(asset: Dictionary, _source: String) -> Dictionary:
		return asset

	func restore_product_actor(asset: Dictionary, _layer: Dictionary, _ref: Dictionary, _key: String) -> Dictionary:
		return asset


func _aliases() -> Dictionary:
	var positives := 0
	var rejected := 0
	for raw: Dictionary in ALIASES:
		var value: Dictionary = raw.duplicate(true)
		var ref: Dictionary = value.ot_stage_scope.duplicate()
		var stripped := TestStage._verified_legacy_alias(value,ref)
		var expected: Dictionary = raw.duplicate(true)
		expected.layers.erase("0.0")
		expected.chapter01.pending.layers.erase("0.0")
		for extra: Dictionary in expected.ot_approx_stage.extra_layers:
			extra.erase("0.0")
		if stripped == expected and value == raw and not is_same(value,stripped):
			positives += 1
		for i: int in 18:
			var bad: Dictionary = raw.duplicate(true)
			var source := ref.duplicate()
			var approx: Dictionary = bad.ot_approx_stage
			var prev: Dictionary = bad.chapter01.pending.layers
			var index: int = approx.model.visible_index
			var active: Dictionary = approx.model.physical[index].slots[0]
			match i:
				0: source.visit_id = "other"
				1: source.scene = "other"
				2: source.source = "OTR"
				3: bad.layers["0.0"].asset.files.main = "unknown"
				4: bad.layers["0.0"].rect[2] += 2
				5: approx.extra_layers[0].erase("0.0")
				6: prev.erase("0.0")
				7: approx.extra_layers[1]["0.0"].opacity = 0.9
				8: approx.transition.active = {"id":1}
				9: approx.model.publication_pending = true
				10: prev["0"].asset.image_selection_request.site += 1
				11: active.occupied = false
				12: active.position[0] += 1
				13: active.effect_word += 1
				14: bad.layers["0"].z += 1
				15: bad.layers.erase("0")
				16: bad.chapter01.prior = {"active":true}
				17: approx.extra_layers[1]["0"] = {}
			var copy := bad.duplicate(true)
			if is_same(TestStage._verified_legacy_alias(bad,source),bad) and bad == copy:
				rejected += 1
			else:
				_check(false,"alias-negative/"+str(i))
	_check(positives==2 and rejected==36,"alias-counts")
	return {"positive":positives,"negative":rejected}


func _numeric(gate: Clock) -> Dictionary:
	var board := TestStage.new()
	board.size = Vector2(1920,1080)
	gate.add_child(board)
	board.set_process(false)
	gate.active = false
	var library := Shapes.new()
	var raw: Dictionary = JSON.parse_string('{"slot":0,"operation":"chr_add","canvas":[1920,1080],"rect":[625,95,670,985],"z":11}')
	var label := "slots/"
	var count := 0
	for index: int in 6:
		raw.slot = float(index)
		var key := str(index)
		await board.apply("stage.sprite_show",raw,{},library,false,"OT")
		var body: Variant = board._sprite_nodes.get(key)
		_check(body != null and board._sprite_nodes.size()==1 and raw.slot is float,label+key+"/create")
		if body == null:
			board.clear()
			continue
		await board.apply("stage.layer_show",{"slot":index,"operation":"chr_expr"},{},library,false,"OT")
		await board.apply("stage.sprite_place",{"slot":float(index),"position":[20,40]},{},library,false,"OT")
		await board.apply("stage.sprite_z",{"slot":float(index),"z":42},{},library,false,"OT")
		var same: bool = body == board._sprite_nodes[key] and board._sprite_data[key].z==42 \
				and body.position.is_equal_approx(Vector2(20,40))
		await board.apply("stage.sprite_move",{"slot":float(index),"position":[30,55],"duration_ms":450},{},library,false,"OT")
		var saved := board.snapshot()
		var covered: bool = saved.layers.has(key) and saved.layers[key].get("motion",{}).get("kind")=="move"
		board.clear()
		board.restore(saved,library,{"source":"OT"})
		if covered and same and board._sprite_nodes.has(key) and not board._remaining_motion(key).is_empty():
			count += 1
		else:
			_check(false,label+key+"/position-depth-save")
		await board.apply("stage.sprite_remove",{"slot":float(index)},{},library,false,"OT")
		_check(board._sprite_nodes.is_empty(),label+key+"/remove")
	var controls := 0
	for case: Array in [["0.0","OT"],["00","OT"],["0:0","OT"],[0.5,"OT"],[6.0,"OT"],[-1.0,"OT"],[false,"OT"],[0.0,"OTV"],[0.0,""]]:
		await board.apply("stage.cutin",{"slot":case[0]},{},library,false,case[1])
		if board._sprite_nodes.size()==1 and board._sprite_nodes.has(str(case[0])):
			controls += 1
		await board.apply("stage.layer_remove",{"slot":case[0]},{},library,false,case[1])
		_check(board._sprite_nodes.is_empty(),label+str(case[0])+"/literal")
	await board.apply("stage.sprite_show",{"slot":0.0},{},library,false,"OT")
	await board.apply("stage.sprite_show",{"slot":"0.0"},{},library,false,"OT")
	var pair := board.snapshot()
	board.clear()
	board.restore(pair,library,{"source":"OT"})
	_check(pair.layers.size()==2 and board._sprite_nodes.has_all(["0","0.0"]),label+"string-survives")
	_check(count==6 and controls==9,label+"counts")
	board.clear()
	board.free()
	return {"positions_and_motion":count,"non_target":controls,"literal_keys":pair.layers.keys()}


func _native(gate: Clock) -> Array:
	var stamps := []
	var stage := TestStage.new()
	stage.size = Vector2(800,600)
	gate.add_child(stage)
	stage.set_process(false)
	gate._row = {"source":"OTR","scene":"s03c_06a.tob","step":"line-76","epoch":2,"visit_id":"after-home"}
	var owner := {"_stage":stage,"_generation":17}
	for sample: Dictionary in OTR_PAGES:
		var rt := TestNative.new()
		var rows := []
		var images := []
		for record: Dictionary in sample.sides:
			var n: TextureRect = stage._texture_node(stage)
			var picture := PlaceholderTexture2D.new()
			picture.size = Vector2(record.size[0],record.size[1])
			n.texture = picture
			n.position = Vector2(record.rect[0],record.rect[1])
			n.size = Vector2(record.rect[2],record.rect[3])
			rows.append({"0":{"node":n,"asset":record.request}})
			images.append(picture)
		var left: TextureRect = rows[0]["0"].node
		var right: TextureRect = rows[1]["0"].node
		var is_mosaic: bool = sample.render.effect.type == 2
		var boundary: int = 250 if is_mosaic else 150
		var label := "otr/"+str(sample.pc)
		rt._owner = {"generation":17}
		rt._overlay = stage._texture_node(stage)
		rt._overlay.material = ShaderMaterial.new()
		rt._overlay.material.shader = TestNative.EffectShader
		rt._begin_poses(owner,rows[0],rows[1],sample.pc,sample.render)
		_check(rt._pose_pairs.has("0:0"),label+"/identified")
		rt._active = {"start":0,"ms":sample.render.ms,"effect":sample.render.effect}
		var ok := true
		for at: int in [0,boundary-1,boundary,boundary+1]:
			rt._clock = at
			rt.tick(0.0,owner)
			var after: bool = at >= boundary
			ok = ok and left.texture==images[0 if is_mosaic or not after else 1] \
					and right.texture==images[1 if is_mosaic or after else 0] and rt._poses_changed == after \
					and rt._fault.is_empty() and not left.has_node(Pages.ECHO) and not right.has_node(Pages.ECHO)
		_check(ok,label+"/original-pages")
		rt._drop_overlay()
		_check(rt._pose_targets.is_empty() and rt._pose_pairs.is_empty(),label+"/cleanup")
		stamps.append({"pc":sample.pc,"threshold":boundary,"pages":ok})
	stage.free()
	return stamps
