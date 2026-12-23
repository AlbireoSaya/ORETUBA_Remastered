extends RefCounted
## The four non-lexical consumers proved against raw SOBO CODE, scene
## execution and func_lib. The 698 original straight-line bindings retain
## their existing approved program pins.
const WAIT_SHA="a4aab8b793fb5ec2622b6bff23125d2d86c1302efefec089329f1fdcfa551bb5"
const EXPLICIT_PATHS={
	"02_03f.sob:26440": {
	 "source_sha256": "875bc655b50a3875ee60378d3d65eda1ce7e22d574ca7debb984dab1956b7af6",
	 "producer_sha256": "f1e3b812bc6e628c93b3202b05bcb2655445ad4afbf2004d4dd13ee9348ad7f9",
	 "asset_sha256": "6bb7fd1cc049a4668e534eded843183b7508ed35f2eaf01c32672b84af5d7b0a",
	 "body": {
	  "source_H455_pc": 26716,
	  "source_addr": 26712,
	  "display_sha256": "fc7ec92c5209093699c3136fa8667f6fa1dc19262c3c9474665e2cb0d30f7d96",
	  "body_helper_pc": 26748,
	  "wait_sha256": "a4aab8b793fb5ec2622b6bff23125d2d86c1302efefec089329f1fdcfa551bb5"
	 }
	},
	"02_03g.sob:352": {
	 "source_sha256": "b6f36a50769cad5cf653e63b61d620fc73a07af0988ae29eea8db860fb5596b1",
	 "producer_sha256": "40d7bd1c411c6de76fb3d9539dced116864718659275f7f2d053da224aadbb77",
	 "asset_sha256": "252640075d688be828afe25b2e33bec8d23fabb43332f0dd3d710dfc4c06194f",
	 "body": {
	  "source_H455_pc": 456,
	  "source_addr": 452,
	  "display_sha256": "b3c58fe849d81de1d15eac3cae0251ad3421bdfcebce57f77078da6e29a79f3c",
	  "body_helper_pc": 488,
	  "wait_sha256": "a4aab8b793fb5ec2622b6bff23125d2d86c1302efefec089329f1fdcfa551bb5"
	 }
	},
	"03_02b.sob:65816": {
	 "source_sha256": "c91fc710e69696297520e481260504fad491e2104ffd8c29123c5be3a18a13d1",
	 "producer_sha256": "6fb3ebc44e146b79277c28ff3d3cccf21dee864d48cf6ec4b0c77710ce8eb35e",
	 "asset_sha256": "0335c8e465095aab28f01eb0a45bde806b5a4d8b998f941501342d4bb2cbac61",
	 "body": {
	  "source_H455_pc": 65908,
	  "source_addr": 65904,
	  "display_sha256": "687f7c5d64f5ca45e773a8f5a32929f40b0291cafb19a506d7ade41298ea3cf5",
	  "body_helper_pc": 65940,
	  "wait_sha256": "a4aab8b793fb5ec2622b6bff23125d2d86c1302efefec089329f1fdcfa551bb5"
	 }
	},
	"p02_01c.sob:2584": {
	 "source_sha256": "0708d38d75dd483856f8d59f6084f29e005b534d413b589fb98389199b994f78",
	 "producer_sha256": "6762ce4b7596cecc3a0e88623bb923998ed61ea038fe9353b709b9d56c20e21b",
	 "asset_sha256": "e19959b6905b4e06efb0fa493eb96ea88c6a5d4a4ac233b88a6a4c9ff57961b2",
	 "body": {
	  "source_H455_pc": 2720,
	  "source_addr": 2716,
	  "display_sha256": "94a4eaece9a2a77271c2f58ae8d33fea65b623ebc93f0ea2657cd63de920b6cf",
	  "body_helper_pc": 2752,
	  "wait_sha256": "a4aab8b793fb5ec2622b6bff23125d2d86c1302efefec089329f1fdcfa551bb5"
	 }
	}
}


static func source_value(event:Dictionary,row:Dictionary)->String:
 var reloc:Variant=event.get("value_relocation")
 if not reloc is Dictionary or reloc.get("type")!="module" or reloc.get("operand_word_index")!=1 or (not reloc.get("cp932") is String):return ""
 var value:String=reloc.cp932
 if event.get("resolved_string",value)!=value or row.get("media",[]).size()!=1 or int(row.get("physical_slot",-1))!=6:return ""
 var pin:Dictionary=row.media[0]
 if pin.get("archive")!="SE.LPK" or value.replace("\\","/").to_lower()!="se/"+str(pin.get("member","")):return ""
 return value


static func body_pin(row:Dictionary)->Dictionary:
 if row.grade=="exact_raw_G134_write_and_straight_line_H455_consumer" and row.get("body") is Dictionary:
  var original:Dictionary=row.body
  return original if original.get("standard_body_helper")==true and original.get("body_helper_arg")==0 else {}
 if row.grade!="raw_G134_write_consumer_held" or row.get("body")!=null:return {}
 var proved:Dictionary=EXPLICIT_PATHS.get("%s:%d"%[row.scene,int(row.origin_site.offset)],{})
 if proved.is_empty() or proved.source_sha256!=row.source_sha256 or proved.producer_sha256!=row.origin_site.sha256 or proved.asset_sha256!=row.media[0].sha256:return {}
 return proved.body


static func matches_body(pin:Dictionary,event:Dictionary)->bool:
 var text:Dictionary=event.text
 return (pin.source_H455_pc==event.pc and pin.source_addr==text.operand_pc
  and pin.body_helper_pc==text.wait.pc and text.wait.get("sha256")==pin.get("wait_sha256",WAIT_SHA)
  and (not pin.has("display_sha256") or pin.display_sha256==text.display.get("sha256")))
