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
const PHASES := ["art", "low", "high", "half", "shut", "first", "second", "repeat"]
const REFERENCE := {
	"1":["cg:ai_07",["74b8bbfff5509d730e5c8c6433efc88a49427699e14da5655a90c262c4be6653","25b234657bc20d0d76eeb8537825547d496c3bb124c3e66e685c567b40aa75a5","f41688f1013d9a44b4af9ad39c315e4552c9a50d5ac6aa5a1fa7af607d29eef6","66021f62e80d8ae0b843e5d4e6c2227a65c446ddf21aeeea046a6ce28881adba","f80b2050e3338d7d47b4e1dc476adef859874392a601196d3e1a305d8c0e0fe3","f09ce44630d5fa65b80b3bcc8f4a938ff7d86cb0212c09f55324af948c926033","4abb9ed73837383b49ec01fbaefe2ee6e59aee2459e4792ce9df018a36c6032a","f09ce44630d5fa65b80b3bcc8f4a938ff7d86cb0212c09f55324af948c926033"],[[0,141,243,434,253]],[[0,0,1440,243],[0,243,141,253],[575,243,865,253],[0,496,1440,584]]],
	"44":["cg:cg_asu01",["036c34b7e80a1dbafcf6e626d9a26cb8164d5a610a88b0c7962c21cb38e631f6","e2462f3b58d19653bb1c99750a026ff15d340a51321fd847baa5811dd7758e1b","bd595c2383c55ba1f17ad88d5f6346dbf7c523e9204c8097fecffc6ced52df2d","8bd22728d1b3e3483e57c5c815ae1579e32f4d20b1218dc6e0ac4798cdd30d4c","c69b5cdc8f6247ee846d0a0efeb6e96b4c9a396a83f4a6cd707d6473b07d6de3","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4","37b580200879fabb98aaf70d815a41c6d258b05b792fa66a2ae7a3b47dcf0b19","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4"],[[0,258,195,414,318],[1,1126,34,259,224]],[[0,0,1440,34],[0,34,1126,161],[1385,34,55,161],[0,195,258,63],[672,195,454,63],[1385,195,55,63],[0,258,258,255],[672,258,768,255],[0,513,1440,567]]],
	"45":["cg:cg_asu02",["2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f"],[],[[0,0,1440,1080]]],
	"47":["cg:cg_asu05",["43002a4e13afc65c5371ca955831af0e8e5d4141103ba7650a05d80bc758c71d","d181543da2a7a6be029cfe0915e59ced6cb3b6a5e16314e16c26c26278e71480","42708d5873887aff87106a3989cc21a690b1d156c25ce76a9eb91f99b6e0f291","28f67bf0f74cb77e09082dbd9323478c71bda30042a7623efd5fbba1afe7dfa0","7b1672301468ceeb22b46942301b2bcee433e9366e314a16c7834a035c2a5804","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2","62805a986f5375d8170070531b562e5c12cc93fff4c76659815890494c2fbe1d","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2"],[[0,374,180,296,248],[2,1092,0,248,206],[3,151,531,242,196],[4,0,652,209,199]],[[0,0,1092,180],[1340,0,100,180],[0,180,374,26],[670,180,422,26],[1340,180,100,26],[0,206,374,222],[670,206,770,222],[0,428,1440,103],[0,531,151,121],[393,531,1047,121],[393,652,1047,75],[209,727,1231,124],[0,851,1440,229]]],
	"88":["cg:har03a",["9bcbedced7079c61627c58af8d321ac7abba267d82bf156c963df74ec6185bd9","3c58df6b65e6ff8c0003a93bae34794d725d217d3ee9253c51c4e7db03dbc008","1c04048ba504c9158e26e63d46a86fec0a8be884fad137c7e3562529b9cce0b8","9b7af0c642abd81ed427e87a6d15174f678c254b97cb994da5b7997d1a76e131","accb5ce4dde55c530b41c9c1760b513364150698ca8532062a44530624a071ce","38ca505619102bd3045ce4763d3d9e36d8fb1ec2c6021b1c002eae57cc7b663f","16aa382c358c7c69772e242f1049daaf4490e662c3a290e813ebb7b2bb512a83","38ca505619102bd3045ce4763d3d9e36d8fb1ec2c6021b1c002eae57cc7b663f"],[[0,453,169,375,247]],[[0,0,1440,169],[0,169,453,247],[828,169,612,247],[0,416,1440,664]]],
	"100":["cg:hiy14",["9302b1272504513464bada29e7b8f384e9dd06fa92598ff2df8afda1e481b2c7","fd1153a6e5c89135d2f2d9c14c8c06de30f601a106ead2891f67a937cf877710","6a23f3ee902f571eec9b78aa3f89c2b3d5f0e3dd3d523f9e2a206c8911fc22ba","239b7cf02b7ee54614bc3ed06c71410e45c47a3c0c93695f8c8978323063f62f","435948460cf1cf8f6567c6686068d8cae84c4a961006d23acc03297a69d12fc1","a3a17b5f3989412e29d0cce6382b83f54f7f9e3201c76ad7a329c5a67e1b2423","5e417fc7a8534edf6669793d58ad218313a2a5d24bc09643f789445651b18084","a3a17b5f3989412e29d0cce6382b83f54f7f9e3201c76ad7a329c5a67e1b2423"],[[0,152,191,353,271],[1,741,104,312,236]],[[0,0,1440,104],[0,104,741,87],[1053,104,387,87],[0,191,152,149],[505,191,236,149],[1053,191,387,149],[0,340,152,122],[505,340,935,122],[0,462,1440,618]]],
	"101":["cg:hiy14a",["ea64f9f33649a308b0c64c6895368fab2632625265ecca2d5ee9810dfba622cd","a38fdde8e765ffe6ef31091844170346411467d489c7a1e5a011b69980a23352","b55c06a03636b209e9eb9a2eb249d43b782f81346f991cfa10a3e73ae9485b4b","df602155b45eb066591109cc80441353b1021a62dcc93ddd74e6aec9cfd6ff6e","ff7f61d8415d6c67b8867c91b9902e6eb622852df6295a7d994470465a770a08","d3f7f2f12db76632cb1026c47bd40fb48fd45ba67ef033c2a716635fcb7d0051","73e49f9de016756a13a734523d7032aa62c4b0e615b65b5f0d5d3cf97721269c","d3f7f2f12db76632cb1026c47bd40fb48fd45ba67ef033c2a716635fcb7d0051"],[[0,159,211,332,246],[1,742,105,310,233]],[[0,0,1440,105],[0,105,742,106],[1052,105,388,106],[0,211,159,127],[491,211,251,127],[1052,211,388,127],[0,338,159,119],[491,338,949,119],[0,457,1440,623]]],
	"107":["cg:hiy24b",["e65fa828494b03f424b06b2244100d0d1fef6553eeaadafab793cc45d9693d0d","684b40e2f67b467dda490fff0fe3ca3babf1d209f30abec7c4620d90a1f5e016","ceba60392876ec680e9c4ee988c1221a1c976bb32d9ebf7d2995b71f7a298912","6b591003a0253380e9dbd29d5ddb9b8d8660a66758cecb769b8bd782acf6c36f","a1925e9995ae1fac03bc3194eed2e262a535b1f99d820a7854d16394139d1002","12f92812e723a2cbc1f7e88c2d660228159609ae06a58f9e405b6f3860680181","219914fcb758ac3b7477c036d951f9c1a401a14e9f4f009a2583a66d00cba5eb","12f92812e723a2cbc1f7e88c2d660228159609ae06a58f9e405b6f3860680181"],[[0,173,201,379,349]],[[0,0,1440,201],[0,201,173,349],[552,201,888,349],[0,550,1440,530]]],
	"157":["cg:mis72",["c7ef100446bb8249fc5cbf2780cf085a21dfc6119e5b79c19ed44a02cdc2713e","b28260699f889a714431bb52b0bf4a25acbbf1daf1b84a5a8bec77e48ef05c56","a6dab603fd129f28956fc14f007db2588c8294216aca41259a355947c60a8b7e","976476f61a7d1e0d1df7157b6efef870030b5e5481d62a2d6a52ced6f32d5511","e0aad6dbd8c2e111c54058ef499801cc898f71682cbd06853a5930834f1fd70f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74","1d5dbf17111dbb88e4cc1462f4e5ac6e5f037cc9a4e497d28e6fd038df03844f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74"],[[0,386,172,271,286],[1,830,21,245,218]],[[0,0,1440,21],[0,21,830,151],[1075,21,365,151],[0,172,386,67],[657,172,173,67],[1075,172,365,67],[0,239,386,219],[657,239,783,219],[0,458,1440,622]]],
	"160":["cg:mis74a",["f3640322d01e9babab56ef8782ed8dcfd4cd322edbb4021a4db5a35e57f2e71f","fcbc18d398e664e533f6a3f34aa64160c5fe94a60324f70d17724c8a96eb4fb6","47c0315ce1cbd57800a7eee99f7e1fbcae2daf247b0e2856a43220b2c76b2825","7cbaa484be89c1ccb6cb7e167343d02b64a6b4087b5525bd1ed972184d21df56","cdf8764fdab69c99460664046881b9e965695a933ebf6950efe34f7cf8cec877","050660f9569a4a0dde1c1975c89b2ce68e94aea0791a72fe594c783cfe7de91f","a3db0b5a55cc43f81260cef81facb98094d4dfd2f8901e8b0425c29c59321960","050660f9569a4a0dde1c1975c89b2ce68e94aea0791a72fe594c783cfe7de91f"],[[0,245,176,361,307]],[[0,0,1440,176],[0,176,245,307],[606,176,834,307],[0,483,1440,597]]],
	"165":["cg:mis76",["f762af12711948848248237cc8f36d6fc2e049dc462279889a317480dd907c7c","5b8eda7637f372bbc53bf3fe1206e973f85f7517dff2215df5dcbadae15593c0","bf2a02e39e22bf8bac312138184024d9b431f7c326f8d87a6735632a35920da6","de884c6905bba7986192033a0947356e0b77057dde9133131a367bbf6aee4bd5","1137c124dbed9d2f69bd8e91c66b0a5adc0cbb3b6c807a45f171afc852b09d79","8421e0b55bd1fb520680a378a28c0dc3f8d8cb75ef38b59eb7e0d7a6622b7c73","d268da45e5192a8ac0e3406733069953fdd82100451c5f770ba64abee2393d13","8421e0b55bd1fb520680a378a28c0dc3f8d8cb75ef38b59eb7e0d7a6622b7c73"],[[0,484,236,478,231]],[[0,0,1440,236],[0,236,484,231],[962,236,478,231],[0,467,1440,613]]],
	"185":["cg:nar25",["10e8f1bc3272c9d6bff12d9f93344051a658989de9fd89cb8f2e17f0cd28bb0a","ce1fbdd9b2dd2b70451594a79fe0585fb84204aebbd2b4a7f80e07f3eda66667","cebea8772dc9130c2b01d30590bbfd1ffc9aa8ede9f82d74c748ed1d34b1c296","ccbf02b53b94159a1caac1229e7f065328269e917d9b942da2a9e4e21894c887","e7ddc2fead367c0e1b5cd3d1661b7adff0c34d6f81c71ed0e13cd9227e959bd6","64fa8b9f955c8c2eb441ff0a73f9832f4e4081f57f33dff31a7773aa3710f7f1","31f22d7066bdd1c3647068aaf623f103144f741e5ac46bdf364bc2701c31ebae","64fa8b9f955c8c2eb441ff0a73f9832f4e4081f57f33dff31a7773aa3710f7f1"],[[0,734,262,502,356]],[[0,0,1440,262],[0,262,734,356],[1236,262,204,356],[0,618,1440,462]]],
	"187":["cg:nar61",["5588d31cd27b95e982e4c7f12e8257914be36a654395ba13c67dd0a4e6d58cc9","51e727be44a33b857f84d92689eb5adebe34260cad7430cda2c061ed7cc26803","dd90905990d3c40265ea4db84d8a314a819a2fcf4967d9804cd890ec93f4a5bc","954ea27eb4c65b14ba2a7fcc3edc066c8f288b129308d767015318767627a307","3a6af1dcc855358ac816e1d9de458c009805f48da275c832f52c61928457b38b","b06042ebfbba34c9de1450a4278f3c5b6c554fe72a9850bec8af4c7e1c5f4276","6741fdac94c140f4a740360d3f20c03e7cedb1c1064d09b7584deea1f955e598","b06042ebfbba34c9de1450a4278f3c5b6c554fe72a9850bec8af4c7e1c5f4276"],[[0,598,102,272,229]],[[0,0,1440,102],[0,102,598,229],[870,102,570,229],[0,331,1440,749]]],
	"196":["cg:ore09a",["cb3d8ee5c31682edfc7f628e61d43d71700d1ecdcf74b54685cad780d90ccd36","647ded3e632e9b5f69603278961fac7a31ae46b01285c96f41c914acfc396728","8be3c280317a6d328a64a79134e381f0f15b0e575147924214933db37934d937","290b4c27df6d662af17a3a751fc2d77943c349c16e660cd173bac5cf5c5858dc","504e88edb71609a5ff18cb108eec630637af33c00bde3d104ca52c214b12ff42","df55d3eba40e69e0e7f875179bb1fd18860a9d54e6de94f47dcc68a45ef29926","3ffe64683a0d16efc98c466b3c23bbb814451aadeba4e6d54f4ee1d167b2eef8","df55d3eba40e69e0e7f875179bb1fd18860a9d54e6de94f47dcc68a45ef29926"],[[0,1075,280,297,294]],[[0,0,1440,280],[0,280,1075,294],[1372,280,68,294],[0,574,1440,506]]],
	"197":["cg:ore09b",["9dd575caf3991791af498259d2c1f37f7cca8517b8306c190e386e19841c362d","390ec49f740392d6b1a8564177e3bf7b75c70a5cb004a187807c29490261d2c8","5facc019f460707c0b8f7867db02d79e338b1e2ba81521c4b902cdd2ce69fd60","305675dbaf39b040d0b79faa40e5e1210444cb87fd0cef4b916f5fe4efa1b802","677e0c605523c1bf4fccf73796a47b471c4cebe726846840eebcff7113bf87f1","403e11c5b7823f29c44b5dacc65ba905a07ca5963e0fc6bb32902b4cfd815144","a787c2055610f93af002af4cd2004367ac2963eb40cea40540a511eaa3d7afbe","403e11c5b7823f29c44b5dacc65ba905a07ca5963e0fc6bb32902b4cfd815144"],[[0,1076,292,287,277]],[[0,0,1440,292],[0,292,1076,277],[1363,292,77,277],[0,569,1440,511]]],
	"203":["cg:xx_01",["efa9e9f71df41b63f73409cee2ea0c10903a8a9e5413189c5815de888ae4402b","4297d15d0c19e495573c6fdde5568c9e0299dc3e6d3c300d27ef80961488eb2d","7d386dd2cc54cf2c12721d7fa73ca0d78d35e1678caee105c7ddb2880ac51d62","669bb074f842af91002900ac65f313fcf12a2acabdcf9b38e10d1d857e00acc6","fa77287106fbf7512e7624507803d9169511f6a2a767e04bbfa287dca9081e56","e2493f9c567adafcef923cdbb5b8bcff3c1b8d363b116617d56f472dbd40ac5e","126edf550384401c9e79bc842d23199a9b110a777bbc0f1913b4b4945326e026","e2493f9c567adafcef923cdbb5b8bcff3c1b8d363b116617d56f472dbd40ac5e"],[[1,103,468,254,240],[2,674,29,264,234]],[[0,0,1440,29],[0,29,674,234],[938,29,502,234],[0,263,1440,205],[0,468,103,240],[357,468,1083,240],[0,708,1440,372]]],
	"218":["cg:yy_08",["fc278ca1fc8f569a01f5bc9a3eaaa3c40528fed71d90c6cea6e511b78a189a52","0ebcd286750f8b5c4f79bcfb52fe204a542b5af73627cab9976fe40897f5eddc","bd435bf9adb4e843b64be6ff5b0e8b19fbf1f453ea606bcc18b364453d0a22e1","c28e0df3b7a915584cef42d23a7f7d369a0136d05645c909d120818a68c324c6","6a6f59482736c95833a706e8067c50fffe6f8acfb9d487a1f5b6bf5223364b5a","cbb46e2172f466f08e743ce6de797254cc2eb2c36ec33a18796dcbf1da3ec9bc","66f555b0309613f242f56c56069ec558e452b4cd2f56815b388b046cf36dfb7b","cbb46e2172f466f08e743ce6de797254cc2eb2c36ec33a18796dcbf1da3ec9bc"],[[1,175,143,174,151]],[[0,0,1440,143],[0,143,175,151],[349,143,1091,151],[0,294,1440,786]]],
	"219":["cg:yy_09",["f0f58b6192d07926611751dac3bf1c836161d652cb1e73f215cf5be59e3f81a9","b45b1633e47c816cbe867eec72b8c9a58b4d21b036595735e3329e4c5c703df0","4076ded63450be60541c78a985e6918e060bc325e92925767d4174f439793ad2","5bb98ba96480ed98fa38299219b47c280fa6f167e32c1b5879ac0ebf2ff44163","016690f2214fbb008d6367f302eb0b3cc27ec5d1a645fb258d51c1458dc908fa","13e4d47035a2e640f143c85f055643673af8087aa65946fdedc9392d8ce436bd","0705218890924eed9f3558a4ff65d4593adfda65691edd7466129498b882fdec","13e4d47035a2e640f143c85f055643673af8087aa65946fdedc9392d8ce436bd"],[[0,546,266,192,160]],[[0,0,1440,266],[0,266,546,160],[738,266,702,160],[0,426,1440,654]]],
	"221":["cg:yy_10a",["6e44c941e340d80d710957e534dc81f65253e68f780c53bb4db0f52554c7bb3b","cc3eaf7b023ec4487cb8556fd24a2edcd568b2f6a892ffda92dfa0d1c1825e08","2e71988425fb188d0e8b2b2a5c1bfe8fd4c306e9a520d0b25cb65536da3e0aba","f2640d059b704d60d75ae27bc1dabb1e3216e2bd3e9f3b5e08eb3ce01d2a8142","d9944960e07ab8aecba8be6d71bd1ac3d9ca81a867ede0359de8115490b21d62","f19cfa0fc82887160937bec4512ae4dfef224418b1b01aa82401f7d13a120b37","c791431dd8c5299c59971c47eafa3900266170f3b07ef38013b3c8e1a2268ee7","f19cfa0fc82887160937bec4512ae4dfef224418b1b01aa82401f7d13a120b37"],[[0,422,269,279,197]],[[0,0,1440,269],[0,269,422,197],[701,269,739,197],[0,466,1440,614]]],
	"222":["cg:yy_11",["6978d773ede844004db94087af9008650d8df315cb3fed45142e75d7819481bb","38de4ec7bc8dbbc081322ad9d523246e673d6d31d91b7e59b6f514623548e0f3","0baffa75a89417643c63c2474b8cc20d4bd541abac3838136294472e32111635","2a89b8beb960c4c9c3712e39391866e65a9f2cbbedd41c9019da1af766477573","a5928e8797d29230d89cb1e7eaf0a519a4cc9fa547920a3cdaa2ab1019c23a7f","4f3be5cf5a83f56b724ce93ff636207c7024013768340c5830e286180ec1c3bb","a2b4a71406f9e274698425dbb34f5d485d7b46c095841eeddfd04f7a33b08775","4f3be5cf5a83f56b724ce93ff636207c7024013768340c5830e286180ec1c3bb"],[[0,551,300,178,130]],[[0,0,1440,300],[0,300,551,130],[729,300,711,130],[0,430,1440,650]]],
	"233":["cg:e_asu01a",["6d75cdb7c5e1a2b42a88991d2780ae2e8539d922482900d54a89c76c4197b724","d6d9a33733757fb82df660ae1f6f79633a12267299067311a7909ddd10a8aa7d","63e490ca73a6a163b7216e9d516735d0fe0b1588257d58dcf4c23c20866ff9fe","4f4b4c9f4a8a0b39e59f1d4fcd42878d383911c9f2314fa7ff22e89fac38ac86","4e16af1becb8969488fc679cf151b9a9d6d4d756f08800cb0ef7bf2040679648","f567e5615439760e68cb0ceb459c415ac3622a8531a931e21a852dbdd89da8ee","b22acfa1e23e8a38b21c2f03f7e22d554029378f83acb8b442ada98039a1e702","f567e5615439760e68cb0ceb459c415ac3622a8531a931e21a852dbdd89da8ee"],[[0,252,197,418,318]],[[0,0,1440,197],[0,197,252,318],[670,197,770,318],[0,515,1440,565]]],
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
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[1, 44, 45, 47, 88, 100, 101, 107, 157, 160, 165, 185, 187, 196, 197, 203, 218, 219, 221, 222, 233, 237],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

