extends Node2D
## Skin a continuous rectangular sheet. One common lattice for the original
## and all of its variants. Hair and fingers share edges with the same face.
const Motion := preload("res://motion/cg/paper.gdshader")
# Generated from the admitted card digest and the existing actor/eye order.
# Each side is an ordered (local y, x) polyline. The original plate supplies
# the hair outside it, including at intermediate closures.
const FINISH := {
	"012890f9537252bbedba02e4e4456b84d3e3f4f84eb00c07e4e1f70ffde3a9ea": {"0":{"code":1},"1":{"code":1,"right":[8,37,15,33,27,26,27,26]},"2":{"code":1},"3":{"code":1,"right":[-7,28,-2,36,6,31,18,24],"keep":[0,1,2,4]}},
	"02bdf715bee24732226f1a9fe9059547da87a8db6d6d00e7df947822954c66b0": {"0":{"code":1},"1":{"code":1,"right":[5,86,18,75,43,68,43,68]}},
	"083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261": {"0":{"code":1,"left":[4,-20,11,-18,20,-15,20,-15],"floor":{"14":19.2,"15":18.7,"16":16.1}},"1":{"code":1}},
	"092af131d35c0670859e102357ace79c377fc476c846fa47f1c727ac9bfb87cc": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1},"4":{"code":1},"5":{"code":1},"6":{"code":1},"7":{"code":1}},
	"0aa48772004821fee488cd2a4408375afa5c3e8a52a24829c521c1e3840ee962": {"0":{"code":1},"1":{"code":1}},
	"0c1dd7946307c8db39401c143ccf8a5fbd322051aad8815cd5e5abd2d479b653": {"0":{"code":1,"pad":[1.6,0.0],"left":[-37,-81,-14,-80,9,-90,18,-96.1],"floor":{"0":24.7,"1":34.9}},"1":{"code":1,"right":[18,106,33,101,63,96,96,84],"floor":{"11":72.8,"12":61.5,"15":34.0,"16":33.5}}},
	"0e466539d5e004f3c66b7620eb8b99a84288f411499cd155f8b1e560c6661742": {"0":{"code":1,"left":[-14,-21,1,-26,23,-25,23,-25]},"1":{"code":1,"right":[-15,23,-3,29,19,26,19,26]},"2":{"code":1}},
	"0e9ab4528482f3c846bbda1f7c5f079d1fa82553d8f7f0bceb2a96f6e5bc2528": {"0":{"code":1,"pad":[11.0,0.0],"left":[-24,-50,-13,-55,-7,-58,8,-40],"floor":{"0":6.4,"1":10.5}},"1":{"code":24,"pad":[7.0,7.2],"right":[-17,62.0,-5.0,68.1,10.0,61.7,59.0,48],"keep":[1,2,3],"top":{"0":-29.1,"1":-36.5,"16":-19.2}}},
	"1051b380dbd5a5b4370a525e297dc957e6d8f1519dbe0d8c78dcb9f123341728": {"0":{"code":1,"floor":{"2":71.0,"10":65.0,"11":54.0,"12":46.0,"13":38.0,"14":30.0}}},
	"10f1d3d0c25cda17481816e39d3973019188febafac81822e34a1f616043117f": {"0":{"code":1,"pad":[16.0,0.0],"left":[-16,-72,-1,-82,16,-89,29,-78],"floor":{"0":26.1}},"1":{"code":1,"pad":[0.0,8.5],"right":[-8,86.5,9,88.0,15,82.1,46,57],"keep":[0,1,2],"top":{"16":-9.3}}},
	"117dcd42269345c8d5725617bcbc1eebd4de5d9c1015a9d307691f27c11cf50f": {"0":{"code":1},"1":{"code":1,"right":[10,34,22,31,34,27,34,27]},"2":{"code":1},"3":{"code":1,"right":[-7,28,-2,36,6,31,18,24],"keep":[0,1,2,4]}},
	"1235056e1294c7d25d6b6ddb1f3a9aa51db2f96a3f0f7ce92346d2e7379468da": {"0":{"code":9},"1":{"code":1,"right":[-15,30.3,-2,35.2,6,32.4,24,27.1],"keep":[0,2]}},
	"13560c063cf5dbbf5300b1f685e3817e0786506dc1d746bcbbf1bcdf66ad63db": {"0":{"code":1},"1":{"code":3,"right":[-25,59,-7,54,12,47,65,35.3]},"2":{"code":1,"right":[1,88,17,80.5,47,80.5,47,80.5]}},
	"16566b6c598a05fb4747268a99c7c3076fb446faf7d923b6988f07b1f474c525": {"0":{"code":1,"left":[-24,-50,-5,-51,11,-60,45,-52]},"1":{"code":12,"right":[-24,38,8,55,18,54,42,38]},"2":{"code":1,"left":[0,-55,14,-44,55,-37,55,-37]},"3":{"code":13,"pad":[0.0,9.0],"right":[-13,68,11,78,25,67,60,61],"floor":{"15":28.9,"16":24.5}}},
	"167a71b540519d13e6bd2b91d62d5bf341cc26b29a768c9caa3ab6c4fb46bdc0": {"0":{"code":1},"1":{"code":1}},
	"16ffc25e4c92cf45388bec5dc49aeff283b83156e192fcac6c7085377030ef89": {"0":{"code":1},"1":{"code":1,"right":[28,77,39,70,67,65,67,65]}},
	"17ed6af05466f25940ccd323a1a24291d2e6cf63f6d5737253253a01b072e9f2": {"0":{"code":1,"left":[-20,-31,-2,-40,9,-43,33,-36]},"1":{"code":1},"2":{"code":1,"left":[-18,-23,-6,-30,10,-29,36,-16]},"3":{"code":1}},
	"184c44749a1ac68f4a8520dc8cfebec33e0475edae3c2e5b0eefba1e69aca13e": {"0":{"code":1,"roots":[[86,106,109,33],[133,139,140,22],[164,171,173,24],[198,229,232,46],[258,290,296,48]],"left":[228,106,260,91,276,87.9,314,102.7]},"1":{"code":1,"roots":[[504,528,504,43],[555,571,551,31],[624,636,621,28],[654,674,650,39],[726,744,723,35]],"right":[259,763.3,278,761.8,312,752.8,347,742.9]}},
	"1860bd1a71cf279784c15058461847551e5eb9636340152abb0924584845ce28": {"0":{"code":1},"1":{"code":1,"pad":[0.0,2.4],"left":[-30,-42,-22,-50,-14,-53,-14,-53],"right":[9,53,40,46,40,46,40,46]}},
	"19f7fbb64a6e5edcf907e4a0ab63c3a554e3116037d3e5666c22dff930faccb4": {"0":{"code":1,"left":[-32,-46.7,-11,-54.7,5,-54.4,57,-42.2],"keep":[0,1,2,3],"floor":{"13":59.8}},"1":{"code":1,"floor":{"11":68.1,"12":64.8,"13":58.1}}},
	"1c4efecdbb5f84a624b4487142b55f7f6a52cca920d8127d39ec59bcea6b44cd": {"0":{"code":14},"1":{"code":15}},
	"1d2de31a58bd95b1f1ebe5d18cbe0d494953d3736ec630d4269184fed0d6efbc": {"0":{"code":1},"1":{"code":1,"right":[6,37,13,34,30,28,30,28]}},
	"1f431bc6159cd5c92bb02fe364e12c9d787cee54ae1f836d5a8808652522ca3d": {"0":{"code":1,"left":[-13,-34,2,-41,10,-37,27,-29]},"1":{"code":1},"2":{"code":1,"left":[-16,-30,-4,-36,8,-31,24,-25]},"3":{"code":1,"keep":[0,1,2],"top":{"12":-26,"13":-23.8,"14":-20.1,"15":-14.9,"16":-8.4}}},
	"227a348a815876e4e9a85147a0f179a71e823f634c31f15af43690b0e4459bf1": {"0":{"code":1,"left":[15,-69,43,-56.8,64,-45.8,92,-22.6]},"1":{"code":11,"right":[-17,62,30,75.5,42,58.5,79,49],"keep":[0,1,2,4]}},
	"2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd": {"0":{"code":1,"pad":[1.65,0.0],"top":{"0":-12.1,"1":-12.9,"2":-13.5}},"1":{"code":1,"pad":[0.0,2.1],"top":{"14":-12.45,"15":-12.63,"16":-12.75}}},
	"2586b7ad4df5b1bf3ce7e64cf15841ea8a80e9087b5f37cb79c7f8195904353e": {"0":{"code":1},"1":{"code":1}},
	"263687b285db4ade6e4a6d4b20d7de5320dadec0f5deead0b4eeb428ba11f027": {"0":{"code":1},"1":{"code":1,"right":[-17.0,58.6,-8.0,57.1,8.0,53.5,21.0,49.6]}},
	"28d052f3a7b2a77b08cbe317180adc2f1b62a9b9cb258ae0447da638ef3dae57": {"0":{"code":1},"1":{"code":2,"pad":[1.0,2.0],"right":[-40,55.7,-28,55.7,-8,49.7,35,32.5],"keep":[0,3],"top":{"13":-48.4,"14":-46.2,"15":-41.0,"16":-34.0}}},
	"294a28258f7d4aff924bd8f3a5aa7cd2486a45d89121a7683ea3b77b5967ff27": {"0":{"code":1},"1":{"code":1}},
	"296088205db488aada0cfb3fc368e06d4edc0aa5c6e37aa954cd8afd649de111": {"0":{"code":1},"1":{"code":1,"floor":{"1":26.5,"2":33.5,"3":43.5,"12":45.1,"13":40.6,"14":35.9}}},
	"2c85dac70a93b5b5b7e40cb212c4c46fd1dbfafd895b3757ba640d5f623f68e7": {"0":{"code":1},"1":{"code":1}},
	"2e4d1fb577978ce89e9f7c16b7ee5294bb3ab645a5fb65a82303d7e49f4b158f": {"0":{"code":1},"1":{"code":1,"floor":{"1":26.5,"2":33.5,"3":43.5,"12":45.1,"13":40.6,"14":35.9}}},
	"2e959f574a1ffe813a8f4853dda73ffd1f2ae627486da582c8ac7ce2176379af": {"0":{"code":1}},
	"2efeba435ce0435993634a5b589f626866e61be4ddfebe1922f99e67c1e1a7f3": {"0":{"code":1,"pad":[9.0,0.0],"left":[-10,-37,-2,-42,13,-47,16,-40],"floor":{"0":16.2}},"1":{"code":1}},
	"2f7758595b077977c2a7fd43045ff9c0fd43ee0b5751d454b60cd19e492421a5": {"0":{"code":1,"left":[-36,-79,-5,-89,27,-94,95,-73],"keep":[0,1,3]},"1":{"code":1,"right":[9,106,47,96,88,86,88,86],"floor":{"11":81.6,"12":73.5,"15":28.0}}},
	"3004020e9dbc672734f6b8ba12ad85c69e743f026471e27b0ace890a50fd52bc": {"0":{"code":1}},
	"32f7e599c6b67b03bc2207cf146672c320e5689b2b2abc0d89df154a471b6d9e": {"0":{"code":1},"1":{"code":1},"2":{"code":1,"floor":{"14":43.0,"15":42.5,"16":32.0}},"3":{"code":1,"floor":{"11":44.5,"12":44.0,"13":40.5}}},
	"3656902d65d4d5d17e546151db412dac1ad888b6fab63925daa15a35bd4b6e99": {"0":{"code":1},"1":{"code":1}},
	"37325420fbec0c497a7126add223681a69d12f703ae47fd7dbf55d0bfbd4e53a": {"0":{"code":1,"left":[-2,-42,45,-31,45,-31,45,-31]},"1":{"code":1},"2":{"code":1},"3":{"code":1,"right":[-24,41,1,49,16,49,46,30],"keep":[0,1,3]}},
	"37ac4386edf6fe14d52ba6e463e0cd01ef03c0aff5c855be432dff2cc0348c2f": {"0":{"code":1},"1":{"code":1,"right":[-10,44,3,35,10,29,32,25.1]},"2":{"code":1,"left":[0,-28.5,12,-25.5,23,-21.7,31,-19.5]},"3":{"code":1}},
	"393549119eb4600a5012fe951196bcd25f5cb9d0126053d255f774770f466ab7": {"0":{"code":1},"1":{"code":1,"right":[-23,49,-4,60,18,61,56,56],"keep":[0,1,3,4]}},
	"3c33f92048ec701acb1212afb933b07db6cea43ff69d7a8e6b22e3e8daa17121": {"0":{"code":1},"1":{"code":1}},
	"3cceb41b55837d3770a010908a963db7f387ddc2846de4d7aca1fa2994929cdc": {"0":{"code":1,"left":[-34,-78,-5,-81,15,-90,74,-76],"keep":[0,2]},"1":{"code":1,"right":[6,111,24,104,64,94,64,94]}},
	"3df63f9b0a867da6f8aa4b98f07f50e691ea37772e70e96c36d6cd9a41d33663": {"0":{"code":1},"1":{"code":1,"floor":{"11":46.7,"12":42.7,"13":40.0}}},
	"434504ed5cc7ed9b5dec9c4ece95a86e63b3779463f26ec960cea81161046341": {"0":{"code":1},"1":{"code":1,"floor":{"1":2.1,"2":21.0,"3":25.5,"4":24.5}}},
	"434c879cd48e0483dfcb6a471c2fda4ef858d23b2ab3b7ec18723e837900daf9": {"0":{"code":1,"left":[-9,-53.4,0,-50.3,23,-44.1,52,-37.2]},"1":{"code":1}},
	"434fb3e6c18ce92980e6f24efc67e4586c00afe3669beab502faf36e6a7f09ca": {"0":{"code":1,"left":[-8,-81,12,-65,26,-59,60,-49],"keep":[0,1,3]},"1":{"code":1,"right":[-2,88,18,78,42,70,69,59],"keep":[0,1,2,3]}},
	"46c3b9cee6ea417803f3e8d84e949ddffffb1622713dc3706425bdd0a9d1d8a9": {"0":{"code":1,"left":[-48,-47,-21,-56,16,-54,68,-42]},"1":{"code":1,"right":[-26,59,0,69,35,69,74,55]}},
	"46ee7dd41b4e3f5cc5234e2dd9b8ee707e75ac030dccd2fd4eacaeadd9916a7f": {"0":{"code":1},"1":{"code":6,"brow":[-54,-37.3,-39,-38.8,-13,-43.3,14,-47.4],"brow_width":1.95}},
	"4854c07eb05a94521b043943a0811b025539023b96d52070a3bcbef1e8a0904b": {"0":{"code":26,"pad":[10.0,0.0],"left":[-18,-53.5,-6,-62.0,6,-61.0,15,-53],"floor":{"0":13.6,"1":14.0}},"1":{"code":27,"pad":[0.0,10.0],"right":[-4,67,8,75,23,76,47,61],"top":{"16":-2.1},"floor":{"12":56.4}}},
	"48b070b871be5fc33a10cc16142153e260af2dda1c0cd497c35886677d3d9888": {"0":{"code":1},"1":{"code":1}},
	"4a1662a7e6bd0d9349e57a37c16a9f6021917f4cd008178de6c218da555603d9": {"0":{"code":1,"left":[-30,-72,-13,-67,-6,-70,1,-81],"keep":[0,1,2]},"1":{"code":7,"right":[-9,95,18,88,53,67,87,44],"keep":[0,1,3,4]}},
	"4a6218c7b667c081ba9cd4c98bf7bc4f1da8e2a699a3777740f89d2977d009a3": {"0":{"code":1,"left":[-6,-32,3,-25,16,-22,16,-22],"floor":{"7":15.9,"8":18.1,"9":18.7,"10":18.9,"11":18.3,"12":16.3}}},
	"4b3de68c9280f35453423d27a4d6c53033a74ba703fb2f2c11828035c8b47cac": {"0":{"code":1},"1":{"code":1,"top":{"11":-46.0,"12":-45.7,"13":-43.2,"14":-35.0,"15":-17.0}}},
	"4eb317ae1cfbb13a12002ba93ba7a05829a5c73edbd050ab45b8f107521e6775": {"0":{"code":1},"1":{"code":1}},
	"4ebd5892a15adfb967c182f9785bbbc525ea084c34b49fd07635058e98dd436e": {"0":{"code":1,"roots":[[83,92,91,19],[119,134,131,23],[143,154,154,19],[163,168,169,16]]},"1":{"code":1,"roots":[[248,253,251,15],[267,273,273,15],[282,289,287,16],[306,312,309,14],[348,353,349,12]]}},
	"4ebf3439e24ece6b5c21e8247d87d1f700eefad96f0a73627f9c4eccbf82f0d7": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1}},
	"563f9ac955ef521c02909259c056f61f98a7911a3e7b95476f0dfac1e8dceefc": {"0":{"code":1},"1":{"code":1}},
	"57d3ccda37c90115ddb09b7d6bbfb3adbcaa0100b9064abc9c7bbe7e9fd83969": {"0":{"code":1},"1":{"code":1}},
	"5b19c44ba7099c7289e51e09d4811936a44ded5cc4a4ad13b0e85d9df54eca33": {"0":{"code":1,"left":[-14,-21,1,-26,23,-25,23,-25]},"1":{"code":1,"right":[-15,23,-3,29,19,26,19,26]},"2":{"code":1},"3":{"code":1},"4":{"code":1},"5":{"code":1,"right":[-14,20,0,32,15,26,27,24]}},
	"5bd3e038078ba521fa4210ddd0f4bec2fec4d1c3aeda5625bed2eaf6d069abf0": {"0":{"code":18,"pad":[0.0,14.8],"left":[-16,-38,-1,-45,7,-40,24,-34],"right":[-20,53.3,-12,60.3,-5,63.1,6,56.0],"keep":[1],"top":{"14":-21.2,"15":-20.7,"16":-19.8},"floor":{"16":13.5}},"1":{"code":1},"2":{"code":1,"pad":[5.2,5.5],"left":[-13,-37,-4,-41.5,3,-41.5,13,-36]},"3":{"code":1}},
	"5e62af8c1734dcf321f738290488419f6999fd755d538d15747595154291f993": {"0":{"code":1,"pad":[3.0,0.0],"floor":{"4":24,"5":26.7,"6":27.8,"7":27.0,"8":25.8,"9":25.1}},"1":{"code":1,"floor":{"11":25.0,"12":25.5,"13":24.0,"14":19.7}}},
	"605c61758e0e84b6bcd970ecbb9af19a26dc5d9127ea18280c5501fd339e1214": {"0":{"code":1,"roots":[[106,136,107,34],[170,179,169,17],[289,298,295,18],[316,327,314,23],[349,356,356,15]],"right":[126,352,151,354,185,348,264,331]}},
	"60865097e5532ad814080bc2f36304cac19e43bc71df6178506176707807ce4e": {"0":{"code":1},"1":{"code":1}},
	"64296488e6cb3351517a36cc557368ab9f22f07884aa01ae18111da695222f30": {"0":{"code":1,"pad":[0.0,5.0],"left":[-17,-48,1,-51,24,-43,42,-37],"keep":[0,2,3],"floor":{"16":3.5}},"1":{"code":1},"2":{"code":1,"pad":[5.2,5.5],"left":[-13,-37,-4,-41.5,3,-41.5,13,-36],"top":{"0":-12.8},"floor":{"16":3.5}},"3":{"code":1}},
	"649d39d13fd59789032819ac85bb7483b47cf86bc40477934ba15a70b00ab858": {"0":{"code":1,"left":[-30,-72,-13,-67,-6,-70,1,-81],"keep":[0,1,2]},"1":{"code":7,"right":[-9,95,18,88,53,67,87,44],"keep":[0,1,3,4]},"2":{"code":1}},
	"6700a760189de955c6caa0cf39ef74cb51b42b544b8b0eb19b495a16ea06f8cd": {"0":{"code":1,"left":[-26,-32,-3,-37,21,-30,50,-24],"keep":[0,1]},"1":{"code":25,"pad":[0.0,10.2],"right":[-19,55,-8,61,2.0,62.5,14,52],"top":{"16":-22.4}},"2":{"code":1,"left":[7,-31,16,-25,27,-20,27,-20]},"3":{"code":1}},
	"68d40d388bd079ed13a400d42d0d0ee8d5bbb5ad37ce8308eac0ef1350959248": {"0":{"code":1},"1":{"code":1}},
	"68dcb576d3adf80e4f6bee395f41320c376bb84d378e1d7907bb21200f6c6b4e": {"0":{"code":1},"1":{"code":1}},
	"6ba6a01e375a76cfa6ed1da2133099ea91eb3518e74bee4e6dca2ff6ae9786ee": {"0":{"code":1,"pad":[0.0,6.5],"left":[-23,-48,8,-63,20,-52,59,-42]},"1":{"code":23,"pad":[0.0,2.0],"right":[-19.0,88.0,2.0,114.0,24.0,120.9,51.0,85.0]}},
	"6d85ee06cabe182d565d01446f9468eaec56769110fff64e675c66bd446e9184": {"0":{"code":5,"left":[-24,-63.7,24,-86.6,48,-70,104,-56.5],"keep":[0,1,3,4],"floor":{"2":44.0,"3":46.5,"4":48.0,"5":47.0}},"1":{"code":1}},
	"713904f7253e062609ae58e71a02ab5a526f2fb72e0befe60d3a90be95bea499": {"0":{"code":1,"pad":[0.0,8.1],"right":[-40,84,-16,90,-8,95.5,9,95.5]}},
	"727f44d62548a421d4a35c1886f6392c9f66bf0c89264d8838966a4b7725d11a": {"0":{"code":1,"right":[-31,45,-1,66,26,57,63,47],"keep":[1,2,3]},"1":{"code":1,"pad":[11.8,12.2],"left":[-26,-48,-11,-55.4,-5,-52,3,-41.8],"right":[-29,48,-17,56,-8,55,0,45]},"2":{"code":1,"right":[-19,53,-5,64,9,65,54,43]}},
	"7361635f9500c2a809eca915f145ec4510d99606326172e6360671f2c8c38e06": {"0":{"code":1},"1":{"code":1,"right":[0,39.8,13,34,39,26.8,39,26.8]}},
	"76bbf82a76890e7cb7df8b189d464d0aa5b1c69e5ca9782d0472d2e8f3b9a569": {"0":{"code":1},"1":{"code":1}},
	"7a4f75507f5949d79e56c1b78c6262351a329a3d4cd4fab9e3c5de756b1eff0f": {"0":{"code":1,"pad":[3.4,0],"left":[-6,-29,0,-32,13,-31.3,18,-27]},"1":{"code":1}},
	"7a7b806e2d62b598985fd37f1de66cea9243ccf258c7829c4b52897f7d1160f8": {"0":{"code":1,"pad":[0.0,8.1],"right":[-40,84,-16,90,-8,95.5,9,95.5]}},
	"7b0e771bb23d01eef2a494edb75bfad8a28504b14bc5b6c2a8ea558674cf0e3a": {"0":{"code":1},"1":{"code":1}},
	"7f97b1762ac4fc372ad913105d562184f46ca0b765853887f3a80a10ea510512": {"0":{"code":1},"1":{"code":1,"right":[6.0,35.1,14.0,34.7,22.0,31.7,30.0,28.9],"floor":{"13":23.3,"14":24.6,"15":22.2,"16":18.7}},"2":{"code":1},"3":{"code":1,"right":[-7,28,-2,36,6,31,18,24],"keep":[0,1,2,4]}},
	"8032b198f3fe63ab47ec33396ccaadfb8f0fdc9849fd7d5b12edae38eb7adb70": {"0":{"code":1},"1":{"code":1,"pad":[0,9],"right":[14,83,33,77,65,60,65,60]}},
	"85d660fb137603f73e7ba2f0b399c86b9fc1e00271a6fbab1c35c0a5d86f23c1": {"0":{"code":22,"left":[-18,-50,5,-62,21,-68,63,-43]},"1":{"code":3,"right":[-20,49,-4,45,14,39,54,31.8]}},
	"86e05528d5b74810ab78dd72e4c055244cbaa7c052d430b28cff88157b8f8ccd": {"0":{"code":1},"1":{"code":1}},
	"8790d0c1454a03a804c13e5837efbb1e1e479549c903dfef7e7d2ebbc987d53e": {"0":{"code":20,"pad":[8.0,0.0],"left":[-14,-57,-3,-70,16,-69.5,35,-53],"floor":{"0":25.2}},"1":{"code":21,"left":[-33,-33,-19,-41,-6,-50,6,-57],"keep":[1],"brow":[-57,-40.3,-43,-39.1,-28,-39.7,-6,-46.5],"brow_width":2.25}},
	"88cee42911352e35fe6eceae3b5951051b2c3dced02d99aa9b299e596f5cacdd": {"0":{"code":1,"pad":[14.0,0.0],"left":[-12,-72,-1,-80,19,-86,27,-81],"floor":{"0":26.1}},"1":{"code":1,"pad":[0.0,5.0],"right":[-9,84,6,86,21,70,51,54],"keep":[0,1,2]}},
	"892ba07ba958a18d93c7cdaae3a1354b77f3187e15d258901ee49d176bf3e82c": {"0":{"code":1,"left":[-13,-34,2,-41,10,-37,27,-29]},"1":{"code":1},"2":{"code":1,"left":[-16,-30,-4,-36,8,-31,24,-25]},"3":{"code":1,"keep":[0,1,2],"top":{"12":-26,"13":-23.8,"14":-20.1,"15":-14.9,"16":-8.4}}},
	"8a1333ecd287f35c865a61c74f3f7f8b9a2ab9ec110ddcf813d0e7d1966e03e2": {"0":{"code":1},"1":{"code":1}},
	"8a3569ff5ce1261e92a8de70ae403b4f04bf7401bfa9055545d11501b04d297b": {"0":{"code":1},"1":{"code":1,"middle":{"3":22.8,"4":24.7}}},
	"8ece719f0f40209e0ead11f19c74e1cd055e7ba45ca762dfde942f37a834834e": {"0":{"code":1},"1":{"code":1}},
	"904e7c42069f9dc717ce2f544721ca4a1029a50da1b32f363c57ed7a81e12e6c": {"0":{"code":1},"1":{"code":1,"right":[1,19,16,14,16,14,16,14],"floor":{"0":8.1,"1":14.4,"2":15.5,"3":15.8,"4":15.9,"5":16.0,"6":16.1,"7":16.2,"8":16.3,"9":16.0,"10":14.9,"11":12.9}},"2":{"code":1},"3":{"code":1,"right":[-11,17,0,21,20,17,20,17]},"4":{"code":1,"left":[2,-21,17,-16,17,-16,17,-16]},"5":{"code":1},"6":{"code":1,"left":[1,-22,18,-16,18,-16,18,-16]},"7":{"code":1}},
	"9257057b3d9bf79272b2c093b257a4776530582a0dd0e670fc76af183ec7c050": {"0":{"code":1},"1":{"code":8,"right":[-17,66,15,89,24,84,50,70]}},
	"95ca153daa3b439bc222264a13f6879f829e423ffb4b1cbb12b27d8e5f795034": {"0":{"code":1},"1":{"code":1}},
	"96204907f21c126ee9bd02e82329348799bd3d2709a56bea5cb9d0d5d59b91ae": {"0":{"code":1,"left":[-19,-39,-8,-43,13,-47,44,-40],"keep":[0,1,2,4]},"1":{"code":1,"pad":[0.0,2.4],"left":[-28,-46,-18,-50,-12,-54,-12,-54],"right":[-12,43,4,54,15,54,43,37],"keep":[1,2,3,4]}},
	"964f56191e104b4a42cc0d863fed5d33096491f63a52ae956b4f03d4c322a5ce": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1}},
	"969bdfc2374e7ee873243a7459d0c7de6286b1df786e153b38a7b5584d30c991": {"0":{"code":1,"left":[-40,-56.5,-17,-64.8,6,-65.6,67,-50.9],"keep":[0,1,2,3]},"1":{"code":1}},
	"98b81351f5eb3b8d8e4c18e55a29046b01b72178386da95f793ad31684ac9fed": {"0":{"code":1,"left":[-43,-50,-11,-69,14,-66,67,-52],"keep":[0,1,2]},"1":{"code":1,"right":[21,79,39,74,78,61,78,61]}},
	"98d520745cc08632758cf986c6da1905504df966196372d9f18315e1bf51cb26": {"0":{"code":1,"pad":[0.0,6.0],"left":[-9,-42,6,-41,25,-37,25,-37],"floor":{"15":21.4,"16":13.3}},"1":{"code":1}},
	"9a14d13242c9bb54752dca0ab5cbed0bbdcbad856ca0eeb707272d973c3e776e": {"0":{"code":1,"left":[1,-31,7,-27,24,-24,24,-24]},"1":{"code":1,"right":[-6,37.8,3,42,7.8,38.2,15,34.5]}},
	"9af25bee4d093f327a7cc3836e3ec605bd734c14bb321788d8164e4ec8c0968e": {"0":{"code":1},"1":{"code":1}},
	"9c61ac8a5594bfe4859c49e0ab6d840d20d00278a13843bdf0a0cb97950a8911": {"0":{"code":1},"1":{"code":1,"floor":{"10":54.9,"11":50.2,"12":44.8,"13":40.9,"14":36.2}}},
	"9d16bb882ab2d2bce841260259c8685984f6ab8ca8555cde9882032969cb4560": {"0":{"code":1},"1":{"code":1,"right":[28,77,39,70,67,65,67,65]}},
	"9da6452e4f9f1e882778fa651169743ceba488eea540fd0841c0c14cd5591fba": {"0":{"code":1,"floor":{"13":233.4,"14":224.4}},"1":{"code":1}},
	"9f4d6434a7ad8e5404abd6f4cd7ef8562a83bcd0ef0cc3fb48b28fbe21fd4baf": {"0":{"code":1},"1":{"code":1}},
	"9f7ec441e5f025a005c932b884c96743eac59060b440524a99976ef3a2b80b6c": {"0":{"code":1},"1":{"code":1,"right":[7,92,24,84,43,77,72,60],"keep":[0,1,2,3]}},
	"a294b1281d7f9c47e08a7582562685ce7d4e2878d504056f8973d2766809ee12": {"0":{"code":1},"1":{"code":1}},
	"a3e5cf8d53310e7b6489e5d2f6ef7e524f5ee2878f8bcab73384e77f415a085b": {"0":{"code":1},"1":{"code":1,"right":[-21,29,1,39,14,31,33,22],"keep":[1,2]},"2":{"code":1,"right":[-11,36.4,1,34.1,8,32.8,16,30.9]},"3":{"code":1,"right":[2,43,9,38,21,34,21,34],"keep":[0,1,3]}},
	"a4ed9336d24d75993b65b97f51b1f55ef37ddf8072c68223dc2e097ee2d455b6": {"0":{"code":1},"1":{"code":1,"right":[28,77,39,70,67,65,67,65]}},
	"a64936ea32d44213e98e0a43cd6077c042b64d24a87bc687b1fb3b62b5f8f108": {"0":{"code":1}},
	"a667f6321ca2ab3f1433457b3611a4599d08cb9e0ce890607005b94f01645e6b": {"0":{"code":1},"1":{"code":1,"right":[-11,44,2,36,11,30,34,25.7]},"2":{"code":1,"left":[0,-28.5,12,-25.5,23,-21.7,31,-19.5]},"3":{"code":1}},
	"a71d68241c553dcab9da403bd74dc445e427eed2213fe33f8f2abcc45e522b38": {"0":{"code":1},"1":{"code":1,"right":[-18,59,-5,64,19,52,52,48],"keep":[1,2,3]}},
	"aa019a85d8a63a270983bc02eea5eb6a766077cec79f815aeeb82c05414480c9": {"0":{"code":1},"1":{"code":1}},
	"aba2268e253812df4c520c4eb06e97bc49ae0fc8748372debab4e979b6a95dde": {"0":{"code":1},"1":{"code":1}},
	"ac097ec9f7b30582e67ba6ffec9aeb300b0a8687f0d6e377378208071ee72b8d": {"0":{"code":1,"pad":[1.4,0.0],"left":[-33,-74,-4,-76,10,-82,18,-89.2],"keep":[0,1,2,4],"floor":{"0":23.6,"1":33.3}},"1":{"code":1,"right":[22,95,32,91,60,84,79,79],"floor":{"11":72.2,"12":48.4}}},
	"ac37fce7888c13a71691efcb9319e7679b9cc418a9d7fb94effccf0b5dee8aae": {"0":{"code":1},"1":{"code":1}},
	"ad73a2ced35e68bd6eb7f90541a21ceccdb439619ed6aee90abf2a1a37643b62": {"0":{"code":1},"1":{"code":1,"right":[28,77,39,70,67,65,67,65]}},
	"adc3c0e5e206f281fc4f524baf6a942bdbf22dfc8e0257668526260e26d9cefd": {"0":{"code":1},"1":{"code":1,"right":[22,69,36,61,69,53,69,53],"floor":{"11":58.0,"12":52.8}}},
	"ae3ea818929d54aed681157e2f75c4a9b730f1f557c717feeaca97f6e0ee34dc": {"0":{"code":1,"left":[8,-51,27,-46,47,-40,47,-40]},"1":{"code":1},"2":{"code":1},"3":{"code":1,"right":[20,54,34,49,56,40,56,40]}},
	"b06c55cb8af63f9a60c4e308e60befcb78592fa46530542a8a8c3c1158cb1cee": {"0":{"code":1},"1":{"code":1}},
	"b1287005c62cce28bea3c0d605676ae9688b3dc7b0122c58d8332464a56489a2": {"0":{"code":1},"1":{"code":1,"right":[-21,29,-4,45,7,44,37,29],"keep":[1,2,3,4]}},
	"b1d4400cd57d796431eb9b8f79e767b38c9b218203cd36beac77998eef958f9e": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1,"right":[-2,28.5,8,25.9,20,21.6,31,14.4]}},
	"b26852fb0f08c089338fb79266ff9e24756850bb22acaa40971d1958772247ab": {"0":{"code":1,"left":[-19,-40,3,-42,17,-29,30,-19]},"1":{"code":1,"right":[-8,46,3,45,13,38,24,35]},"2":{"code":1,"left":[-17,-45,4,-47,27,-43,64,-32]},"3":{"code":1,"right":[-10,36,8,32,22,29,48,24]}},
	"b680cd1b395b93b2a51fa8e781a95248a73339f8acef771084d3c8156ae26d34": {"0":{"code":1,"floor":{"1":29.0,"2":37.0,"3":36.0,"10":35.0,"11":30.0,"12":28.5,"14":24.0,"16":13.5}}},
	"b6e8697dfba2f41c78e26c3b70091ee023d960cd3bf048b4d0769fc661a8687f": {"0":{"code":1,"pad":[0.0,8.6],"left":[-16,-37,4,-41,17,-34,44,-27],"right":[-26,41.1,-14.0,47.8,-9.0,50.2,4.0,43.0],"keep":[0,1]},"1":{"code":1}},
	"b824a8c1d4545eefeda9627dd77f0d4e805d19ca225209e2bc120d60dda26058": {"0":{"code":17},"1":{"code":1,"right":[0,49,15,46,35,44,35,44]},"2":{"code":1,"left":[0,-37,10,-32,21,-28.4,37,-23.8]},"3":{"code":1}},
	"b83f6f39b8c2ebe01c4a72d45ac3ec4966c36babf9cbb163987f8a6a7a7d8456": {"0":{"code":1},"1":{"code":1,"right":[-7,36,9,30.7,32,25.1,32,25.1]}},
	"b8a81bb7b3c1d8f0ada1f611adb405ee3678d2d6bbbf84f0c537e49105b55aab": {"0":{"code":1,"left":[5,-35,17,-32,17,-32,17,-32]},"1":{"code":4,"right":[-11,42,-2,46.5,7,46,19,43],"top":{"3":-8.45,"4":-9.05,"8":-11.9,"13":-9.9},"floor":{"13":14.4,"14":14.1}}},
	"b915dfc499ed3de7b7896b07c9cc930e7d79704793b6774df255053fd43c7fdc": {"0":{"code":1},"1":{"code":1,"right":[-15.0,42.5,-4.0,40.9,6.0,39.2,20.0,36.1]}},
	"b9aa67455dca22fc52cdd267937edf033125eabe44cb730f4751f7044a1ebfb9": {"0":{"code":1},"1":{"code":1}},
	"ba9cd23f7dd03ec1b577ecd982cfc25ad3a6413a6bca6f03dc50b52c3c086a7a": {"0":{"code":1},"1":{"code":1,"right":[-4,55,11,51.2,27,44.8,47,33.5]}},
	"bad1d1c46790a64e8f4a1c6c6a21aa7f03e247c53ab77f0418084fc0016928ad": {"0":{"code":1},"1":{"code":1}},
	"baf5502446111c95120688c5f524778a1b804ecd8f2e585e9288c52507d3bab1": {"0":{"code":1,"keep":[1,2,3],"top":{"6":-34.05,"7":-36.8,"8":-38.25,"9":-39.8,"10":-40.3,"11":-39.2,"12":-37.4,"13":-35.5,"14":-32.4}},"1":{"code":1,"right":[-22,30,-3,42,12,42,44,22],"keep":[1,2,3]}},
	"bbbb5c48af69cbe03e21e6e17643967465fecf1e2ea0b2db1954aadb1b9ddc72": {"0":{"code":1},"1":{"code":1,"pad":[0.0,9.8],"right":[7,79,22,74,49,62,49,62]}},
	"bc1300ae6fac8d9fda0349fc72013d1f46c6db733219ca273070b59cffaad610": {"0":{"code":1,"left":[-40,-52,-22,-61,0,-75,12,-82],"keep":[1,2,3,4]},"1":{"code":1}},
	"bd7b86bed76253083ef284a3abeddc2a111d5a4eec3de40b46264288c8a0040f": {"0":{"code":1},"1":{"code":1,"right":[12,37,23,30,45,20,45,20]}},
	"be4d9cda2c66586ab48da5f331d1e94ead7fd9e168e21d20c7e51d0c27e00a14": {"0":{"code":1},"1":{"code":1}},
	"bf4276364927e1c803d37cb9e083577fdbd6b0dc2416647198128cf45781a52c": {"0":{"code":1,"left":[15,-69,41,-56.8,61,-46.3,88,-23.5]},"1":{"code":10,"right":[-14,64.5,27,79,48,54.5,75,47],"keep":[0,1,2,4]}},
	"c2197eb3724985cca64ddb795801fa5977cfbeea5daa61212d7b79b58e883b09": {"0":{"code":1,"left":[-22.0,-77.2,-8.0,-75.7,4.0,-76.3,19.0,-82.6]}},
	"c37329b1516efb9f771e4fdb5f321ad48aa60dc1bd3b269e8effd91380bd6f51": {"0":{"code":1,"left":[0,-41,6,-38,25,-33,25,-33],"floor":{"6":22,"7":24,"8":25.5,"9":26.1,"10":26.1,"11":26.2,"12":24,"13":23.4}}},
	"c4b048eafd1bac0868b6c636a53621e47931d5da985ea70f1a5df4776b151666": {"0":{"code":1},"1":{"code":1,"right":[-4,42,9,43,17,35,31,28]}},
	"c5df2b88d102dfb3ffed45fc47cf38ee04ded4e52ecd2b5addfb61863704f395": {"0":{"code":1},"1":{"code":19,"right":[-12,66,1,63,18,56,43,49],"keep":[0,1,3]}},
	"c72452a2712458e77cc380ebed3cfd158b12875ac5f67ec6749167169b9f195b": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1},"4":{"code":1},"5":{"code":1},"6":{"code":1},"7":{"code":1}},
	"c81cb160ce440c3f29c8f0af71fe928514ce86685f9cbeb465b16f72b308e158": {"0":{"code":1,"left":[-12.0,-37.8,-3.0,-35.3,4.0,-34.9,14.0,-31.6]},"1":{"code":1}},
	"c946919979457131802cd7c98d7856d76268f0d95ec8b7262f468618f886dc32": {"0":{"code":1},"1":{"code":1,"right":[14,34,36,30,36,30,36,30]},"2":{"code":1},"3":{"code":1,"right":[-7,28,-2,36,6,31,18,24],"keep":[0,1,2,4]}},
	"cb8a5d513b44b0e9d2a46aa8f4102a4616158f8714eaf2dd0544a199c442e0ba": {"0":{"code":1},"1":{"code":1}},
	"cc08fc894c50d20c59e34e377f683e38344f94def313241452f65205cb3551f4": {"0":{"code":1},"1":{"code":1}},
	"cc150c85a2caa5a7dbb0ef195c6bde01265f3dcc11a5a92cdccd93664250a917": {"0":{"code":1},"1":{"code":1,"right":[8,68,35,62,55,55,81,41]}},
	"d15c283256abf11a137e2a4e065eebd2f46b0f99098751379d6cb1abc85c365a": {"0":{"code":1,"left":[3,-41,17,-37,17,-37,17,-37]},"1":{"code":1,"right":[-14,45,-4,51,5,52.5,18,49],"top":{"14":-11.25},"floor":{"14":15.8,"15":13.7}}},
	"d16877b3e7bd5d2066251dbc4c46e1998ecd023fea157f7458d74fe88e3769a3": {"0":{"code":1},"1":{"code":28}},
	"d34a918d939c78fee2d7b1fc5c5425b494c2993588e134141266dcef5959fa3c": {"0":{"code":1},"1":{"code":1},"2":{"code":1}},
	"d6298cd133d608c47753d8df9013e1fedc2f703bda28c5b6fe50da282f042ddf": {"0":{"code":1},"1":{"code":1}},
	"d784a2c559bba2ade428a7441b88d321a82e43ef3a1fe4c1815690b5b3cae465": {"0":{"code":1},"1":{"code":1}},
	"d926b47fcd1c7cab4a96bdc8097ef19de1cd93312d6d0e91711e9d952da7bcaa": {"0":{"code":29,"left":[-29,-34,-8,-44,14,-44,47,-33]},"1":{"code":1}},
	"d9a83293ed15be44a0261af746a48e1b021d4137805f24cbb9716dcf56f9c7cc": {"0":{"code":1,"left":[-4,-43,1,-41,17,-37,17,-37],"floor":{"6":14,"7":18.6,"8":20.1,"9":21.7,"10":21.6,"11":20.6,"12":20.2,"13":18.1,"14":13.0}}},
	"d9e6b0cded283be4a96e4fe22f9866c03ab4321083bd73994fbb4102b9c1caa4": {"0":{"code":1},"1":{"code":1,"right":[0,39.8,13,34,39,26.8,39,26.8]}},
	"ddd81e8a4ba63d3e2138c952cdc24d0ac98253979dc26ade069f9a300124fafd": {"0":{"code":1,"left":[-13,-34,0,-42,15,-32,40,-17],"keep":[1,2]},"1":{"code":1,"right":[-17,42,6,47,24,37,41,32],"keep":[0,2,3,4]},"2":{"code":1},"3":{"code":1}},
	"deee3b3be2dcf97889fcfba6f5204096f26b975fa717301c11e9e01ec6ceb526": {"0":{"code":1,"roots":[[53,75,72,34],[106,119,121,27],[138,144,145,23],[230,234,230,10],[288,299,282,22]],"left":[238,39.6,267,46.6,302,58.8,333,70.9]},"1":{"code":1,"roots":[[480,518,480,48],[539,574,532,46],[616,638,616,34],[642,664,648,34],[700,716,701,27]],"right":[245,753,265,750.8,277,755.7,300,756]}},
	"df0b78c920930446137571cd233ee8b509c19f2cecb159bd268d79c8d044ee13": {"0":{"code":1},"1":{"code":1,"right":[-16.0,61.4,-7.0,60.7,9.0,57.1,22.0,52.1]}},
	"e5d544c7902117999e01b38cf8fb58ccee9ff05f63e98db90882890365316a96": {"0":{"code":1},"1":{"code":1,"floor":{"1":2.1,"2":21.0,"3":25.5,"4":24.5}}},
	"e60edfb004619e7ea6d201c65ae450ffc391f7a0c87af1c0714bf368e523d026": {"0":{"code":1,"left":[2,-37,20,-33,20,-33,20,-33]},"1":{"code":1}},
	"eb1b7e055351b08422012068ec731479baa162bc9751acec032a25a83521d999": {"0":{"code":1}},
	"eba4474ff4b85738c530c72cc3e07ca6a295451ab3c7fc7fcc1a87d2adbcff88": {"0":{"code":1,"roots":[[84,89,91,21],[109,120,125,28],[201,204,198,14],[213,229,217,27],[249,259,244,26]],"left":[195.0,67.1,210.0,71.1,227.0,76.2,245.0,82.2]},"1":{"code":1,"roots":[[414,424,404,28],[463,479,457,39],[487,495,475,33],[507,526,487,46],[542,549,524,41]],"right":[152,583,200,576,246,568,263,559]}},
	"ed9860364221fcba7dc7508b3e1df9df43c366f364b35ba995dba09d2e9db0ee": {"0":{"code":1},"1":{"code":1}},
	"edeecf97b2a43a06871b90e77acd7abc975effb26e331ca718e169f218e5c27f": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1}},
	"ee376962ebc3495c0c74e0c4e27a033b7c01fe4ee920e0c79cf13e338efb89d9": {"0":{"code":1},"1":{"code":1}},
	"ee4069cd8a9da4036066aff9e5ceb52267c1be597abb8f8e0cc4688ca4b8616d": {"0":{"code":1},"1":{"code":1}},
	"f3dc04ff1a3482806ca5c1c5d490a09a901d498d907451abbeb8a4a5fe96ff61": {"0":{"code":1,"left":[11,-43,28,-36,39,-28,51,-17]},"1":{"code":1,"right":[-16,27,7,40,24,31.5,41,24],"keep":[1,2,3]},"2":{"code":1,"left":[-20,-27,-7,-24,14,-20,35,-16],"brow":[-19,-39.2,-6,-33,5,-29.3,22,-27.5],"brow_width":1.55},"3":{"code":1}},
	"f42ab758253c8be230fe2b23fd839bcb8867b1474c5c86eb0adcfab72fb27962": {"0":{"code":1,"pad":[0,7.1],"left":[-16,-42,-2,-46,9,-43,24,-39],"keep":[1,2,3],"top":{"14":-22.8,"15":-23.6,"16":-21.5}},"1":{"code":1},"2":{"code":1},"3":{"code":1}},
	"f52a263c9da0c9ae51b7f27b73212c272813855966c6d2182ca799f3b0bdebf8": {"0":{"code":1},"1":{"code":16}},
	"f5468a2ee61cdacca14d9aca315a2b99b622d4fe226a289e54c27f90aa756c29": {"0":{"code":1,"left":[-16,-17,-7,-21,2,-26,12,-27]},"1":{"code":1}},
	"f670023a386ae5b2a7cf3e935d2db514adb4c19ac9e8282350de01dbb87bae89": {"0":{"code":1,"floor":{"14":191,"15":181.6}},"1":{"code":1}},
	"f770d843d6bc2b8a1caa1076120cb843cdce9dcd8773220737463047976a61f2": {"0":{"code":1},"1":{"code":1,"right":[0,39.8,13,34,39,26.8,39,26.8]}},
	"f7a6d1f618fa724f8d2a83c3f3093cd1d7fd6ab3070f24d39f09ae7d9917a591": {"0":{"code":1},"1":{"code":1}},
	"fa70930c3024ba8f02bb9c87f142157c2508fa847b2b8c36b408505f61e0f168": {"0":{"code":1},"1":{"code":1}},
	"fc8bc18f059e200e8484375cb900a167a10ec08bb48f5ad4da61cae1dec48de3": {"0":{"code":1},"1":{"code":1}},
	"ff3da1a6aee78c3fc953100bb632cbd9d0f8dbe0568206a545c0a28e96a77071": {"0":{"code":1},"1":{"code":1},"2":{"code":1}}
}
const COLS := 161
const ROWS := 121
const MAX_ACTORS := 10
const MAX_ZONES := 80
const MAX_EYES := 8
const SAMPLES := 17
const PARTS := ["head", "coat", "arm", "lock", "pin", "cuts"]
var _original: Sprite2D
var _mesh: MeshInstance2D
var _mat: ShaderMaterial
var _people: Array = []
var _tempo := PackedVector4Array()
var _gesture := PackedVector4Array()
var _detail := {}
var _blink := PackedFloat32Array()

func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_original = Sprite2D.new()
	_original.centered = false
	add_child(_original)
	_mesh = MeshInstance2D.new()
	_mesh.visible = false
	add_child(_mesh)
	_mat = ShaderMaterial.new()
	_mat.shader = Motion
	_mesh.material = _mat

static func _lattice() -> ArrayMesh:
	var points := PackedVector2Array()
	points.resize(COLS*ROWS)
	var indices := PackedInt32Array()
	indices.resize((COLS - 1)*(ROWS - 1)*6)
	var pos := 0
	for y in ROWS:
		for x in COLS:
			var i := y*COLS+x
			points[i] = Vector2(float(x)/(COLS-1), float(y)/(ROWS-1))
			if x < COLS-1 and y < ROWS-1:
				indices[pos] = i
				indices[pos+1] = i+1
				indices[pos+2] = i+COLS+1
				indices[pos+3] = i
				indices[pos+4] = i+COLS+1
				indices[pos+5] = i+COLS
				pos += 6
	var data: Array = []
	data.resize(Mesh.ARRAY_MAX)
	data[Mesh.ARRAY_VERTEX] = points
	data[Mesh.ARRAY_TEX_UV] = points
	data[Mesh.ARRAY_INDEX] = indices
	var lattice := ArrayMesh.new()
	lattice.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,data)
	return lattice

static func _v4s(n: int) -> PackedVector4Array:
	var out := PackedVector4Array()
	out.resize(n)
	return out


const ApprovedMedia := preload("res://motion/asset_io.gd")
const LASH_PAIR := {"184c44749a1ac68f4a8520dc8cfebec33e0475edae3c2e5b0eefba1e69aca13e":{"eligible":true,"file":"res://motion/assets/09625060e46746159138ad63ebfa3ace170da3b48ebf6f5f6b1197d39c1d448c.blob","id":"cg:kob27a","sha256":"09625060e46746159138ad63ebfa3ace170da3b48ebf6f5f6b1197d39c1d448c"},"4ebd5892a15adfb967c182f9785bbbc525ea084c34b49fd07635058e98dd436e":{"eligible":true,"file":"res://motion/assets/8f002e4c197153dfa5a5ee16e8f1360800217630c5d8247859a3d9939f44f09a.blob","id":"cg:kob28a","sha256":"8f002e4c197153dfa5a5ee16e8f1360800217630c5d8247859a3d9939f44f09a"},"605c61758e0e84b6bcd970ecbb9af19a26dc5d9127ea18280c5501fd339e1214":{"eligible":true,"file":"res://motion/assets/613630c83f089ee4db483bbe84c159c1fe571698e166bd8973ade0322f659df6.blob","id":"cg:cg_miy05a","sha256":"613630c83f089ee4db483bbe84c159c1fe571698e166bd8973ade0322f659df6"},"deee3b3be2dcf97889fcfba6f5204096f26b975fa717301c11e9e01ec6ceb526":{"eligible":true,"file":"res://motion/assets/8e68fb0ab48e6fe9df6dfc0244aa168ab0fb7d4f7e3deeef6d41f47d85652ff3.blob","id":"cg:nar13c","sha256":"8e68fb0ab48e6fe9df6dfc0244aa168ab0fb7d4f7e3deeef6d41f47d85652ff3"},"eba4474ff4b85738c530c72cc3e07ca6a295451ab3c7fc7fcc1a87d2adbcff88":{"eligible":true,"file":"res://motion/assets/e9ffc7301b44adc495bc1d39fcea629f920c21f2fe450745ae7ce136c4c10be4.blob","id":"cg:nar25a","sha256":"e9ffc7301b44adc495bc1d39fcea629f920c21f2fe450745ae7ce136c4c10be4"}}

func _lash_reference(card:Dictionary) -> void:
	var ref:Dictionary=LASH_PAIR.get(card.get("sha256",""),{})
	var lens:Texture2D=null
	var start:=Time.get_ticks_usec()
	if not ref.is_empty():
		lens=ApprovedMedia.texture(ref)
		if lens!=null and lens.get_size()!=Vector2(card.size[0],card.size[1]):
			lens=null
	_mat.set_shader_parameter(&"cg_original_lid",lens)
	_mat.set_shader_parameter(&"cg_has_lid",lens!=null)
	_detail.closed_brush=ref.id if lens!=null else ""
	_detail.lid_us=Time.get_ticks_usec()-start if lens!=null else 0

func bind_art(card: Dictionary, art: Texture2D) -> void:
	_original.texture = art
	_original.visible = true
	_mesh.visible = false
	_mesh.texture = null
	_people = []
	_detail = {"reason":str(card.get("reason","")), "mode":"static", "people":0, "eyes":0,
		"group":str(card.get("group","")), "size":card.get("size",[])}
	_lash_reference(card)
	var pose: Array = card.get("people",[])
	if card.get("mode","") != "motion" or pose.is_empty() or pose.size() > MAX_ACTORS:
		return
	if _mesh.mesh == null:
		_mesh.mesh = _lattice()
	var roots := _v4s(MAX_ACTORS)
	var heads := _v4s(MAX_ACTORS)
	var body := _v4s(MAX_ACTORS)
	var field := _v4s(MAX_ZONES)
	var turns := _v4s(MAX_ZONES)
	var charts := _v4s(MAX_EYES)
	var spans := _v4s(MAX_EYES)
	var metrics := _v4s(MAX_EYES)
	var shades := _v4s(MAX_EYES)
	var strands := _v4s(MAX_EYES*5)
	var strand_inks := _v4s(MAX_EYES*5)
	var curves := _v4s(MAX_EYES*SAMPLES)
	var knots := _v4s(MAX_EYES*4)
	var skin := _v4s(MAX_EYES)
	var corrections: Dictionary = FINISH.get(card.get("sha256",""),{})
	var finishes := _v4s(MAX_EYES)
	var edges := _v4s(4*MAX_EYES)
	var brows := _v4s(2*MAX_EYES)
	var margins := _v4s(MAX_EYES)
	var count := 0
	var eye_count := 0
	for i in pose.size():
		var a: Dictionary = pose[i]
		var axis := Vector2(a.axis[0],a.axis[1]).normalized()
		roots[i] = Vector4(a.neck[0],a.neck[1],axis.x,axis.y)
		var stops := PackedInt32Array([count])
		for part: String in PARTS:
			for z: Array in a.get(part,[]):
				if count >= MAX_ZONES:
					_detail.reason = "标定区超出网格上限"
					return
				if part == "cuts":
					field[count] = Vector4(z[0],z[1],z[2],z[3])
				else:
					var angle := deg_to_rad(float(z[4]))
					field[count] = Vector4(z[0],z[1],1.0/float(z[2]),1.0/float(z[3]))
					turns[count] = Vector4(cos(angle),sin(angle),z[5],z[6])
				count += 1
			stops.append(count)
		heads[i] = Vector4(stops[0],stops[1],stops[2],stops[3])
		body[i] = Vector4(stops[4],stops[5],stops[6],a.bias)
		for e: Dictionary in a.get("eyes", []):
			if eye_count >= MAX_EYES:
				_detail.reason = "眼部标定超出上限"
				return
			var k := eye_count
			charts[k] = Vector4(e.origin[0],e.origin[1],cos(e.angle)/e.factor,sin(e.angle)/e.factor)
			spans[k] = Vector4(e.lo,e.hi,e.weight,i)
			var unit: Array = e.get("metric",[1.0,1.0])
			var shade: Array = e.get("shade",[0.0,0.0,0.0])
			var fringe: Array = e.get("fringe",[])
			var adjust: Dictionary = corrections.get(str(k),{})
			var pad: Array = adjust.get("pad",[0.,0.])
			margins[k] = Vector4(pad[0],pad[1],e.get("side",0.),0.)
			var floor_y: Dictionary = adjust.get("floor",{})
			var top_y: Dictionary = adjust.get("top",{})
			var middle_y: Dictionary = adjust.get("middle",{})
			if adjust.has("roots"):
				fringe = []
				for root_line: Array in adjust.roots:
					fringe.append(root_line+[0.,0.,0.])
			var brow: Array = adjust.get("brow",[])
			if brow.size()==8:
				brows[2*k] = Vector4(brow[0],brow[1],brow[2],brow[3])
				brows[2*k+1] = Vector4(brow[4],brow[5],brow[6],brow[7])
			if adjust.has("keep"):
				var kept: Array = []
				for point in adjust.keep:
					kept.append(fringe[int(point)])
				fringe = kept
			finishes[k] = Vector4(adjust.get("code",0),1. if adjust.has("left") else 0.,1. if adjust.has("right") else 0.,adjust.get("brow_width",0.))
			for side in 2:
				var path: Array = adjust.get("left" if side==0 else "right",[])
				if path.size()==8:
					edges[4*k+side*2] = Vector4(path[0],path[1],path[2],path[3])
					edges[4*k+side*2+1] = Vector4(path[4],path[5],path[6],path[7])
			var hairs := mini(5,fringe.size())
			var marks: Array = e.get("knots",[])
			metrics[k] = Vector4(unit[0],unit[1],hairs,1. if not marks.is_empty() else 0.)
			if marks.size() == SAMPLES:
				for j in 4:
					var x := 4*j
					knots[4*k+j] = Vector4(marks[x],marks[x+1],marks[x+2],marks[x+3])
			for j in hairs:
				var strand: Array = fringe[j]
				strands[k*5+j] = Vector4(strand[0],strand[1],strand[2],strand[3])
				strand_inks[k*5+j] = Vector4(strand[4],strand[5],strand[6],0.)
			shades[k] = Vector4(shade[0],shade[1],shade[2],0.)
			skin[k] = Vector4(e.skin[0],e.skin[1],e.skin[2],e.style)
			for j in SAMPLES:
				var v: Array = e.line[j]
				curves[k*SAMPLES+j] = Vector4(top_y.get(str(j),v[0]),v[1],floor_y.get(str(j),v[2]),middle_y.get(str(j),v[3]))
			eye_count += 1
	_tempo = _v4s(MAX_ACTORS)
	_gesture = _v4s(MAX_ACTORS)
	_blink.resize(MAX_ACTORS)
	_blink.fill(0.0)
	_mesh.texture = art
	_mesh.scale = art.get_size()
	_people = pose
	var holds_paper:bool=card.get("sha256","")=="2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd"
	_mat.set_shader_parameter(&"cg_holds_paper",holds_paper)
	if holds_paper:
		_detail.reason="手握蓝色纸卷，另一只手落在纸面。"
	_mat.set_shader_parameter(&"cg_sheet",Vector4(card.rect[0],card.rect[1],card.rect[2],card.rect[3]))
	_mat.set_shader_parameter(&"cg_cast_size",_people.size())
	_mat.set_shader_parameter(&"cg_joints",roots)
	_mat.set_shader_parameter(&"cg_indices_a",heads)
	_mat.set_shader_parameter(&"cg_indices_b",body)
	_mat.set_shader_parameter(&"cg_zone",field)
	_mat.set_shader_parameter(&"cg_turn",turns)
	_mat.set_shader_parameter(&"cg_eye_count",eye_count)
	_mat.set_shader_parameter(&"cg_chart",charts)
	_mat.set_shader_parameter(&"cg_bounds",spans)
	_mat.set_shader_parameter(&"cg_metrics",metrics)
	_mat.set_shader_parameter(&"cg_shades",shades)
	_mat.set_shader_parameter(&"cg_strands",strands)
	_mat.set_shader_parameter(&"cg_strand_inks",strand_inks)
	_mat.set_shader_parameter(&"cg_line",curves)
	_mat.set_shader_parameter(&"cg_knots",knots)
	_mat.set_shader_parameter(&"cg_complexion",skin)
	_mat.set_shader_parameter(&"cg_finish",finishes)
	_mat.set_shader_parameter(&"cg_hair_edges",edges)
	_mat.set_shader_parameter(&"cg_brow",brows)
	_mat.set_shader_parameter(&"cg_margins",margins)
	_detail.merge({"people":_people.size(), "eyes":eye_count, "regions":count,
		"mode":"dynamic", "rect":card.rect},true)

static func _lift(t: float, period: float, phase: float) -> float:
	var c := fposmod(t/period + phase + .018*sin(.73*t+5.47*phase),1.)
	var h := smoothstep(0.,.363,c)*(1.-smoothstep(.412,.947,c))
	return (1.93*h-.91)*(.89+.075*sin(.411*t+3.88*phase))

static func _lid(age: float) -> float:
	return smoothstep(0.,.126,age)*(1.-smoothstep(.182,.420,age))

func apply_frame(state: Dictionary, manual: float) -> void:
	var t := float(state.get("t",0.0))
	var raw := _people.is_empty() or bool(state.get("original",false))
	_original.visible = raw
	_mesh.visible = not raw
	_detail.original = raw
	if raw:
		return
	for i in _people.size():
		var p: Dictionary = _people[i]
		var period := float(p.period)
		var phase := float(p.phase)
		var neck_lag := .124+.017*float(i%5)
		var arm_lag := .240+.026*float(i%5)
		var lead := _lift(t,period,phase)
		var neck := _lift(t-neck_lag,period,phase)
		var arm := _lift(t-arm_lag,period,phase)
		var sway := .26*sin(t*.714+TAU*phase) - .14*_lift(t-arm_lag-.12,period,phase)
		var turn := .17*cos(t*.88+phase*TAU) + .054*neck - .105*sway
		var breeze := .67*sin(t*1.85+phase*TAU) + .22*sin(t*2.71+phase*4.) - .18*arm
		if state.has("breath"):
			lead = clampf(float(state.breath),-1.,1.)
			neck = lead
			arm = lead
			sway = 0.
			turn = 0.
			breeze = 0.
		var interval := 4.83+phase*.91+.33*float(i%3)
		var age := fposmod(t-1.02-1.16*i-phase*.37,interval*2.)
		var close := maxf(_lid(t-manual),maxf(_lid(age),_lid(age-interval+.42)))
		_blink[i] = clampf(float(state.get("closure",close)),0.,1.)
		_tempo[i] = Vector4(lead,neck,arm,sway)
		_gesture[i] = Vector4(deg_to_rad(float(p.roll)*turn),breeze,p.gain,_blink[i])
	_mat.set_shader_parameter(&"cg_pulse",_tempo)
	_mat.set_shader_parameter(&"cg_gesture",_gesture)
	_mat.set_shader_parameter(&"cg_wire",bool(state.get("wire",false)))

func details() -> Dictionary:
	var out := _detail.duplicate()
	var channels: Array = []
	for i in _people.size():
		var v := _tempo[i]
		channels.append({"shoulder":v.x,"neck":v.y,"arm":v.z,"closure":_blink[i]})
	out.channels = channels
	return out

