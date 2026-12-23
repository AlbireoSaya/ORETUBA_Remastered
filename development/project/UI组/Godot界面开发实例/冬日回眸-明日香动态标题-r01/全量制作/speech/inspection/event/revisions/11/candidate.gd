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
	"18":["cg:aki61a",["80ad50f579fe838c7b3f47903520423bf8d60d6cca62fcc6cedfa21a5907ac0c","a0606c55ad7e134874c389b2d9d04193378a387f12fefbf08877fd2ee6083cf0","40ee9ca89df776a70e278ca3d29a83da1f23749020b337983e9f3b551c2b2bad","2cdb98cf3f33c10f44c05df6fc5c571c4e5455b0531d04ede4baadee850585a9","0c4b7ef49305d70b2c5f6e488fe28f53f35aa8c7f20c34e25d85056298a7c042","7d0fecc8c4f2c58c2c832499e7750a39ce5e6ad56551804a4adc83b4b4aaa264","9b509fa84f9e49ef7289c27fffbd3777ec5a139b802bb0de1e2b8b682552ee2b","7d0fecc8c4f2c58c2c832499e7750a39ce5e6ad56551804a4adc83b4b4aaa264"],[[0,727,216,546,444]],[[0,0,1440,216],[0,216,727,444],[1273,216,167,444],[0,660,1440,420]]],
	"27":["cg:asu20",["97a9f612b0ff9d5214fcdd23009b04db327bc6512e7b32b13940f9e9662da3fc","29438beef6342bf3481b5f6ee90520e5751d9cfb9ce3dcc401071df8931f0b88","5609132a081785c606512d2430a5732e4d0cc0da3d0305c59f0541601344abe2","f34bf743a6737998ed20a8432f666a4a8c81d3c4ecc25e9ec40cc0ab9196b76c","015c7436588f6add0ed79e73b10845f5b09b5a65b83727d97ed4033f1369133d","af5b351ab4c39ee64228a1db89b85d6804b213f4e154104c3e6224f1a5acdd2d","8b0ac02158ed3890f3d60f7d1cdf3ab55800f93311e9d2574200a65d65570fdb","af5b351ab4c39ee64228a1db89b85d6804b213f4e154104c3e6224f1a5acdd2d"],[[0,745,203,449,356]],[[0,0,1440,203],[0,203,745,356],[1194,203,246,356],[0,559,1440,521]]],
	"28":["cg:asu21",["4743ec1a43f2b50e5fa8905c53c06ff485f36c29de79f2b17b5e31c49ef067de","f47aa18745ac49360a78e036e3bc77fb7e9246ed2f5f8b0877914de44a6a78eb","46b0c5549e53fac15f11e7f104eefa5ce3df224f3546273b085d77040c526483","c7b11567c82647b21e065f5b587d6c630dae8b9d07d9218f29b5aa682a2bd5c2","745bb1a9e9ba44d5e1785cb5432372ffb42b66239cff079f176ff4ca2b41183b","49152f4787536037ab131aa46934066481c0e681ce93d96c58a830f0afa0b335","1a16edd8523468bc80af0cebf73958044a033f083d400af8529769ba256a5a5a","49152f4787536037ab131aa46934066481c0e681ce93d96c58a830f0afa0b335"],[[0,271,103,270,246]],[[0,0,1440,103],[0,103,271,246],[541,103,899,246],[0,349,1440,731]]],
	"29":["cg:asu21a",["c52beaf6345513b7504a41857c318b5f0b1a7acd8148ada0731df83bfdeb7468","15a5d913ad53ac0b4bba22cd919a38752fc53027c4f618f424d995f0b609dc11","69f1e37c5f0b4716d025a2921f704dfdac3b1e83872d83ca8c5272cb84c67e4d","ab61e905985b13c98d4ce5fc9966ca11b2b8e002473181c24a31c381b900615d","cc49e1f8d74063c5620722e04e4a1353eca51117e6694594313f40c8e299f409","91fbab6401d049680b60929d1c501fa520b9de8e5945b594ab9ca106bcda3ae1","990e4fd680d903901913ea30fbd7fffd0d7ff72bf54d074d3a7a92f634ece306","91fbab6401d049680b60929d1c501fa520b9de8e5945b594ab9ca106bcda3ae1"],[[0,271,103,270,246]],[[0,0,1440,103],[0,103,271,246],[541,103,899,246],[0,349,1440,731]]],
	"42":["cg:cg_ari01",["257d766d479ae6a748b364645f7a462621e8ff6733c7d529151cc84aa541161a","f97380bb369dc1e25e122e06c28529efe7163b52210542199bde4b4703011236","b21cda15af8ebc422826eec8b6edf6c75d7472d4e1f837975ca978de7315a989","3a40f640632b9a564419cab3ea1a224f877d3190e881af592c6554bd1c202119","d7820cac95cb7a92defdd6bd41f705f40d2141f1cf7a60a7301e42e22f43f644","9874b947a775b0cd83dab1f8ac05db51085d243b20e1e045bbf4968a0658b5e5","4d0a7765e1e5f40150425258856c6af2a8e0959efe4b3827abccfc7bb86b855b","9874b947a775b0cd83dab1f8ac05db51085d243b20e1e045bbf4968a0658b5e5"],[[0,259,224,375,355]],[[0,0,1440,224],[0,224,259,355],[634,224,806,355],[0,579,1440,501]]],
	"44":["cg:cg_asu01",["036c34b7e80a1dbafcf6e626d9a26cb8164d5a610a88b0c7962c21cb38e631f6","e2462f3b58d19653bb1c99750a026ff15d340a51321fd847baa5811dd7758e1b","bd595c2383c55ba1f17ad88d5f6346dbf7c523e9204c8097fecffc6ced52df2d","8bd22728d1b3e3483e57c5c815ae1579e32f4d20b1218dc6e0ac4798cdd30d4c","c69b5cdc8f6247ee846d0a0efeb6e96b4c9a396a83f4a6cd707d6473b07d6de3","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4","37b580200879fabb98aaf70d815a41c6d258b05b792fa66a2ae7a3b47dcf0b19","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4"],[[0,258,195,414,318],[1,1126,34,259,224]],[[0,0,1440,34],[0,34,1126,161],[1385,34,55,161],[0,195,258,63],[672,195,454,63],[1385,195,55,63],[0,258,258,255],[672,258,768,255],[0,513,1440,567]]],
	"45":["cg:cg_asu02",["2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f"],[],[[0,0,1440,1080]]],
	"47":["cg:cg_asu05",["43002a4e13afc65c5371ca955831af0e8e5d4141103ba7650a05d80bc758c71d","d181543da2a7a6be029cfe0915e59ced6cb3b6a5e16314e16c26c26278e71480","42708d5873887aff87106a3989cc21a690b1d156c25ce76a9eb91f99b6e0f291","28f67bf0f74cb77e09082dbd9323478c71bda30042a7623efd5fbba1afe7dfa0","7b1672301468ceeb22b46942301b2bcee433e9366e314a16c7834a035c2a5804","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2","62805a986f5375d8170070531b562e5c12cc93fff4c76659815890494c2fbe1d","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2"],[[0,374,180,296,248],[2,1092,0,248,206],[3,151,531,242,196],[4,0,652,209,199]],[[0,0,1092,180],[1340,0,100,180],[0,180,374,26],[670,180,422,26],[1340,180,100,26],[0,206,374,222],[670,206,770,222],[0,428,1440,103],[0,531,151,121],[393,531,1047,121],[393,652,1047,75],[209,727,1231,124],[0,851,1440,229]]],
	"49":["cg:cg_asu07",["03b8ac9bc5963e1fd7fa8647040a19aa7c9023e084e7669af53a740fd8623e98","8f7cff53bd6b7b9074329aa516cd5c4a69dff6634957e146af421271c9f374fd","f5c6707144c5cf07f63a7bd27e3fddf31261c416d89c7b8466658e28051407ce","c2a15cff914df1c4786aaa7832fd77e01a1890c6ab7c431b0e6b0ba4e5810f9d","286f9b17469de2b0d293eb7d1796db629303c70124224c26ad75ccc8a1befed3","337d98481922c8f6a19136e42183d1164cde2607bef4dc0e95854e8c7341dbeb","bc7fd885ccd75005ae65c1a03d57d2259e027e6bc204c76e48a773040b0bf54d","337d98481922c8f6a19136e42183d1164cde2607bef4dc0e95854e8c7341dbeb"],[[0,169,144,274,247],[1,806,83,249,207]],[[0,0,1440,83],[0,83,806,61],[1055,83,385,61],[0,144,169,146],[443,144,363,146],[1055,144,385,146],[0,290,169,101],[443,290,997,101],[0,391,1440,689]]],
	"59":["cg:cg_har02",["8ff7315d7750843f606ce3d404aafc6972929f2d0c245c3bbcd73b31facce769","4b69c4a9b3738e0812e446f5f6eaf61e0c7750a639670ccd3ed7df8792d0d12e","5710ce8eac7e3a2e0177b6b9799893d19ed2842ae005e8c3a295f6808248c80a","f321e23d768423ebcfc4479ab3d37179423b30d58cca9bcf40aa17d0733cec11","790eb0121106662891eafc8062befeda66df50ce4373242c5971da8304b70379","21cece3c979d8b226d5f25c9e09b0c5ae571be0bb3dd732e7ac8b76db4517b12","950281031c5e5b2e650ebf1aa30ca20f23c3afcb6cf50a8e7fd755946a2a4658","21cece3c979d8b226d5f25c9e09b0c5ae571be0bb3dd732e7ac8b76db4517b12"],[[0,704,263,300,275]],[[0,0,1440,263],[0,263,704,275],[1004,263,436,275],[0,538,1440,542]]],
	"60":["cg:cg_har02a",["a66e1ccca24b3e2f4434edc7795e8ce348d4208f21c49477104921a3bad550b0","d5c13918b611da96984a4f77c36beeb696dbc49dd30c6e612a2e42d565125e22","e7928adbb6f3183179a5da749015f65b47aefc7dffc9d82a1eea86233cb500fd","2b047e945f22cbf911336c98332f4e06d4519660de022e125c5860401e11b2c0","60e35f73ca7934c015b23afca34dfcbc52bf65eb8724c4f082367ae7fb0949b4","0706f8a9018da7aae54652631dd92b7de969b0a803a77c1155cabf2acc0462de","ecfc777eea59910a1add37213fefe3cebed1608426b9be76c31307e0393e2c28","0706f8a9018da7aae54652631dd92b7de969b0a803a77c1155cabf2acc0462de"],[[0,704,263,300,275]],[[0,0,1440,263],[0,263,704,275],[1004,263,436,275],[0,538,1440,542]]],
	"65":["cg:cg_kin01",["14361eac88337b99e7b5432be2fd5d011b684b179c08ccdf7f47bc6ef2892ba0","f6e1bb6168a25ae7be0fe08494e452d3e23a5cb9308218afc8bd9467ac25e323","6ba02f1a3e99bd57ae39c9c9ea342a67a9e209e0baf0815a9d98f9930a5f983e","5046526b49c63c42a7f7ee5f11c52d6b3e449dfc2194e6fa427ca3033ebd3da2","d8c8073cb441ddfb8715acb7f780fa9e51fb3a88fb7cd7f5d27dbcb576cf8884","82a93368c60172ef61e8232dacc4f696c6aa31306af0ce670322a11ff7d0b38d","8508f57d884409b75c2cae9fcf56f19a79a3c4b798bb8c9eeac99b91306ee85b","82a93368c60172ef61e8232dacc4f696c6aa31306af0ce670322a11ff7d0b38d"],[[0,360,219,250,214]],[[0,0,1440,219],[0,219,360,214],[610,219,830,214],[0,433,1440,647]]],
	"70":["cg:cg_kob04b",["3421901eb354027a5378def0e23f144bba11f0b89f90711783ce8101d3142890","804bbe60ae9660dc6343a9fe3f3da35234f995590c6c9c9ddd191a44f50a67a0","047c56de91efaefc6518e6bce1cf8e828efbf6ac6cd6648c922c4062bad81da4","88e74251b5f44e6dd0fb6c4dde25378816d5944eb74df04cd58e5642b41b87d2","063ecb3788fcaa9b0154a09c70dd15dd4c3e245b8239fe9b87293a5e909a0af6","37d03b0c91c572d7216347c4de358bfa407f0d6d02682a56e82ced6129666a14","eb8879f676eca495aa6eb32faca872c4d6ed2d27f0952979e1b20c9a9c213e84","37d03b0c91c572d7216347c4de358bfa407f0d6d02682a56e82ced6129666a14"],[[0,805,290,328,300]],[[0,0,1440,290],[0,290,805,300],[1133,290,307,300],[0,590,1440,490]]],
	"77":["cg:cg_miy03",["bfc9b33fc9f8ebed159378492684e18198dd2df5f3d2f8b32a47653fdc513ec7","8a0159eb758141034121291a27a0c971802b07a087e9596eba105c913513886c","6e70d072738be134d93afe075004c7fe8922fb21f37cdc624688ce70d29f6722","1000a2d51701ed97171601d380de9201c31cc29fcaecc1f75e7a8908197ead5a","09b621fbd9a6726ed88e29d6aaf5700d1a6053a157dfc8b14c9906cf6559fc74","a32070db89037a44b54f64e1b974bbc760225d83e07b149bc26dd41912a9174d","aac3361d60645fb9c77e4d510262f8d10aac8185b5df0088346f66025aefa789","a32070db89037a44b54f64e1b974bbc760225d83e07b149bc26dd41912a9174d"],[[0,583,236,249,228],[1,820,305,415,302]],[[0,0,1440,236],[0,236,583,69],[832,236,608,69],[0,305,583,159],[1235,305,205,159],[0,464,820,143],[1235,464,205,143],[0,607,1440,473]]],
	"80":["cg:cg_nar01",["d144235c70bd40ad538dda77ce9a8b6edddacce39acef80d368a7859e52eb001","b4080af169d79ef7b0981f7df3e0e52567ed681e13eccc12063191f47e2215ac","7ede9b29bbc8d790734d3869151a57648721930cf48361d376035579f3437cee","230f8cb4a80226f170fbb7239ee0b75f8ae2af54515d56dd243be7b9176b278c","1452b15d78587e1b5a79a32c084ec03a88041065a46b65362ff37d8c079c6c25","cb979183bb3b7d21874ad9ee42ff809237cf06354804a7167bac6f5448effd54","5fe01dc258e13ae06a6f16281920bc858a34bd7b471983b24a0c8d07b1189c5f","cb979183bb3b7d21874ad9ee42ff809237cf06354804a7167bac6f5448effd54"],[[0,351,223,531,432],[1,1190,135,152,153]],[[0,0,1440,135],[0,135,1190,88],[1342,135,98,88],[0,223,351,65],[882,223,308,65],[1342,223,98,65],[0,288,351,367],[882,288,558,367],[0,655,1440,425]]],
	"81":["cg:cg_nar01a",["0ef18b34db47944358438108ae91178a529bcb747b449de6e8b85c38d27e5056","aace778d851cadb42834b3f469e838cffa19f0901b95d2678a09c39c1c2d2656","0bbb586d2d5f25067298d88af16ae3d9eb4b9a6ccfec9f2ce5f199de58f9c9d4","232a860ecfddaa9823c46bb5a995f636f8245eeb494b584d7e99e117c064f1eb","be4a8676c2132000c3e49fc8b906db0789f7782350fce214766a2afa393943b6","c5794290665432cbd5943306644ff510205aa0773598b7363326fbf451de12d5","ff698da1d1054c83bf5828d33c147b95eb71c87f44a0fc0d8c450d0077fb1ad2","c5794290665432cbd5943306644ff510205aa0773598b7363326fbf451de12d5"],[[0,351,223,531,432]],[[0,0,1440,223],[0,223,351,432],[882,223,558,432],[0,655,1440,425]]],
	"82":["cg:cg_nar02",["550ff108579a241fe5ca06a9b790294dfe31a99ca3520e28f3d3f04713baacc0","fee1809a0ad8b98c7c629da3d298376abfda51ed7abcf67c58a3db9107eb0a95","6e62f2da9e593cb4f6c5320bb73717d7205f681df5ca1ce3cd28b43a1d3f4a2f","f617862fecdf4c79465d30504fd6bc080dea9992594501089073af086313d9c1","6164727efbb49d5b5de41be551d4ae11a2c28c591544117586035f5606234125","b8d4c5ce79660f8479134f1f007ac021fabb967759e1a2a6a76b33d72bd9331e","5472ee768eb7dbf0b6f3aa90a2d2fa801bbbf8c4db879c76070d3e62a38a7c0c","b8d4c5ce79660f8479134f1f007ac021fabb967759e1a2a6a76b33d72bd9331e"],[[0,601,392,447,274]],[[0,0,1440,392],[0,392,601,274],[1048,392,392,274],[0,666,1440,414]]],
	"84":["cg:cg_nar02b",["39be05f98c1a25afdf4ed75cf3a899787b3416fc7ded56850dcbdeafc4075e9c","5b808f7f7def1b98a04e913d4ade692f3c2a903543577f388b5ba05a8d8b331e","9a7d683014299793880681dbc91ed313c331203ec4cdc863bd705aaaa8fff31e","113cd76ac9c687c73f2bf0a1ea202b74e8afe7bdb5c6590818c95f9128afb476","2b357bafe498394431e69abe0041cccc42991e4c8da94b8baa1912141b4dc761","d90b317d8751a18b9b9e746f3570e8e4ec3ad33f9ec19a990b8f1f7a5aee7732","461c353911240d276236c9402d829e117b36bcb48c921301268a9a6c5bfdf4a1","d90b317d8751a18b9b9e746f3570e8e4ec3ad33f9ec19a990b8f1f7a5aee7732"],[[0,599,383,449,287]],[[0,0,1440,383],[0,383,599,287],[1048,383,392,287],[0,670,1440,410]]],
	"101":["cg:hiy14a",["ea64f9f33649a308b0c64c6895368fab2632625265ecca2d5ee9810dfba622cd","a38fdde8e765ffe6ef31091844170346411467d489c7a1e5a011b69980a23352","b55c06a03636b209e9eb9a2eb249d43b782f81346f991cfa10a3e73ae9485b4b","df602155b45eb066591109cc80441353b1021a62dcc93ddd74e6aec9cfd6ff6e","ff7f61d8415d6c67b8867c91b9902e6eb622852df6295a7d994470465a770a08","d3f7f2f12db76632cb1026c47bd40fb48fd45ba67ef033c2a716635fcb7d0051","73e49f9de016756a13a734523d7032aa62c4b0e615b65b5f0d5d3cf97721269c","d3f7f2f12db76632cb1026c47bd40fb48fd45ba67ef033c2a716635fcb7d0051"],[[0,159,211,332,246],[1,742,105,310,233]],[[0,0,1440,105],[0,105,742,106],[1052,105,388,106],[0,211,159,127],[491,211,251,127],[1052,211,388,127],[0,338,159,119],[491,338,949,119],[0,457,1440,623]]],
	"102":["cg:hiy14b",["70f63e504b44f063495c8394114295aba1c386f05563e684660e6a0542e39cd6","3212b7e57b9c7990d198422808d7a499060e2a3320abf9c229c914204c93dcd1","fdeecad96cdf72ba680446eb8181e88351f58e89da75e27806e1723d8267b6c4","c6c1aee290528dff096a5106e8db3105c680e1839d335968d69e752715f58413","1109e56b5bdc5c669d83a975b76cbecb5197347824240d329a9bc1a682db177c","4799f69c217bc778ea4d44d573e4cd83eaf7bf4339ee1bb74a350d0807f5b201","ce47467c25851f4db972a8586f047716e749f59035b68481008c06dafb1159a4","4799f69c217bc778ea4d44d573e4cd83eaf7bf4339ee1bb74a350d0807f5b201"],[[0,160,202,334,248],[1,742,105,310,233]],[[0,0,1440,105],[0,105,742,97],[1052,105,388,97],[0,202,160,136],[494,202,248,136],[1052,202,388,136],[0,338,160,112],[494,338,946,112],[0,450,1440,630]]],
	"103":["cg:hiy15",["9e125cbd4cc905b52b2da03831b692cd92b6400e0b59130e165cec227251c091","249fcf319952e738e03e6fbd23d623eca0a5fc9898f14d0674ccbb8813832210","d71513bebd37d5e728b4497a42da574603109959c1b6146d033229d8eeed6ff7","ee7f59356ea5c023fd47a3e8dac7a9ef8aed01d62286ab56770db5eb55936b1d","4ac00e1d51dcfcfbe0e5af6e3429795cf40a7621059cc2fc89da80168d9ccfcb","29df37ae67551bc08560affa323a12838126983cbde6c6c4a7b60a35fd8fb945","a9d8bdf3780d3ad5fc5a92ea0a9bfa4fc15ab4098a201c879ae740262f398537","29df37ae67551bc08560affa323a12838126983cbde6c6c4a7b60a35fd8fb945"],[[0,188,185,383,316]],[[0,0,1440,185],[0,185,188,316],[571,185,869,316],[0,501,1440,579]]],
	"107":["cg:hiy24b",["e65fa828494b03f424b06b2244100d0d1fef6553eeaadafab793cc45d9693d0d","684b40e2f67b467dda490fff0fe3ca3babf1d209f30abec7c4620d90a1f5e016","ceba60392876ec680e9c4ee988c1221a1c976bb32d9ebf7d2995b71f7a298912","6b591003a0253380e9dbd29d5ddb9b8d8660a66758cecb769b8bd782acf6c36f","a1925e9995ae1fac03bc3194eed2e262a535b1f99d820a7854d16394139d1002","12f92812e723a2cbc1f7e88c2d660228159609ae06a58f9e405b6f3860680181","219914fcb758ac3b7477c036d951f9c1a401a14e9f4f009a2583a66d00cba5eb","12f92812e723a2cbc1f7e88c2d660228159609ae06a58f9e405b6f3860680181"],[[0,173,201,379,349]],[[0,0,1440,201],[0,201,173,349],[552,201,888,349],[0,550,1440,530]]],
	"113":["cg:hiy62",["9b8252c020f53e9ad75f3ddbb4ff3dc6d9efb4d972a18d9a4d1ce1d10fa22eef","d2b382661b21bd9d9c010e62a7fc4bbe4eb60713e858d9f9677be41bb6c4d310","ed82a48db5d662b0d00f934c13e45f2df15bc616ada92593ddc815a439c741ae","dcd527032ce8ea44f9801f7f735e9f7a2c74ca4453c0c5f707422b964dd0c63d","c2b955e57839e812930ca4d376f8519007da3714bcde64ac4889a8dfaa45245c","1f80212dd5ab696d81f13f83237628b8f660429742e2080e293d5d1d26855244","fbce85880a13f5c80e10c4ab8ab50e0265f6b0047b9c3cefe3023e91398b9b07","1f80212dd5ab696d81f13f83237628b8f660429742e2080e293d5d1d26855244"],[[0,242,146,494,429]],[[0,0,1440,146],[0,146,242,429],[736,146,704,429],[0,575,1440,505]]],
	"114":["cg:hiy62a",["b2a85137de0c37ed6ac369e35e98d225d51337a1274f0d4650056aa20b4d8bcc","6da70478431036964eaa371eef3a2267a3b4abe2c425eb69066c5d1bf51f8842","903b6e6385df92daf02afa4e4901f6f8a6dd8b20fe06382cec08955ff9ead162","b6242c06c1de49ef5ee1218818e79dffc43e89d840fd55f2db6c3f4894f4b575","5966ffb72f2e034d362fa511c4c4b6585928f9a6bc749705be97299b123eca3a","1cc9d8399e23f5896cae9a08eaba813707b4b6dc4f8866de72100935e81220bc","c17545d318e599879816d7f71a694d109ef3bbfb1b4f0f20e4217a032864559d","1cc9d8399e23f5896cae9a08eaba813707b4b6dc4f8866de72100935e81220bc"],[[0,244,148,490,427]],[[0,0,1440,148],[0,148,244,427],[734,148,706,427],[0,575,1440,505]]],
	"130":["cg:kob27",["50516b894869b945dd98924cb4a6d7360e40b4dd49c265e96cbecfd6d5804fee","2c3974781c538c51ec16895eb5a8e5c0c592aa4f260c0992dd70bde1047eb035","700b4c76c93cc7a2c26ab262351813609bce1215ed9081536eba10fa91ef4378","19f91ce6e1b7708cfe44003043f49a257cc31523d8e8245029d252fd047a4859","a45268b88bab7b0d51e2f786365b7dd7554d1b58e10c454cca0105ef0718703e","9c797bed1dbd5b45fb0613395ccd300804d205b4a6e53ccb202bf8a208638553","fb4b6f8759f3cd9f77beb0a46c7ad68b2b24102f0fba76205bda0a4a7f8fab79","9c797bed1dbd5b45fb0613395ccd300804d205b4a6e53ccb202bf8a208638553"],[[0,468,417,500,241]],[[0,0,1440,417],[0,417,468,241],[968,417,472,241],[0,658,1440,422]]],
	"131":["cg:kob27a",["a317a3ec688c33feab46da3da60559e04a043512c4f654aae2ce50e87297667a","4e7867c2ddc4dfec5cd92f58d7a32840bc73b4cf7b3b32caacd75eea3ae2954e","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","85f71957644002edcece230989df53408fef40491ca240fab2bb9f75489fa7ae","51c60103378c6cfac650b1c251b0e4bfc6c81a66e1da8325bd90e364a489e3ad","85f71957644002edcece230989df53408fef40491ca240fab2bb9f75489fa7ae"],[],[[0,0,1440,1080]]],
	"135":["cg:kob61",["970c10e40942468f30980a768cf5b6a010559eea7bbeb85b017a98a90791c0c3","624b91854b4cfed8f10f179fd4b6827398faff0c2ba4f68defc304323edb2dbc","9680a3e0169c6dcbc8934c2428b3281a0807fc687d885dd735fb73f21f8c5627","ec4ff10549cf68ef0481a932d5ed3652188cca31c13b2341f6a87ddd92c0bff3","c748952408656d410b69436b45c0f22af6ab3f38ca6512d9dd1ef23d51d2d9fb","11d7d889dcc0bcf2db91dd5524fe8e98cce490d658a1fdfc8731a74d309b0f6d","3a55a821929e4bd69d4d8ec5111c0045b04b4dd28f97a202e5c5378bb5094c4f","11d7d889dcc0bcf2db91dd5524fe8e98cce490d658a1fdfc8731a74d309b0f6d"],[[0,168,410,365,229],[1,926,242,379,192]],[[0,0,1440,242],[0,242,926,168],[1305,242,135,168],[0,410,168,24],[533,410,393,24],[1305,410,135,24],[0,434,168,205],[533,434,907,205],[0,639,1440,441]]],
	"136":["cg:kob63",["23baaebc2a24116438f8c6537ef07c298699a2a432885ffedbba53b6167d787a","d495d9e738ce40be32c0ff3df41a01b1481d87e9fd21f3bd8c013f0d7735f582","6552c47bf9d2f2a79af89858c2cdece0630fb800d32424c10c70ea4d0fceeb98","f9f4d16ab900fcbc78a299f314d0379c253be18282b183927b0d4ced9a687f2a","ba83dc4bb835bb51d2645229dbd3c41c3459256fe1bc106c83c6b7f21ea5ce3a","71abbac7820e5879003283cabeaf186a48578896a33b0ce6c774fe4f23d32142","2455cfd67e8ed8b06739ca7a8f6580d3c5f127108dd0ac68aabceaab7120ffb0","71abbac7820e5879003283cabeaf186a48578896a33b0ce6c774fe4f23d32142"],[[0,591,259,306,192],[1,1019,136,310,183]],[[0,0,1440,136],[0,136,1019,123],[1329,136,111,123],[0,259,591,60],[897,259,122,60],[1329,259,111,60],[0,319,591,132],[897,319,543,132],[0,451,1440,629]]],
	"154":["cg:mis64b",["ecba57ca41e4a19f4a860f537d41395f93397028e5f8ce49b3b8e17482e1b4b2","a14f22391def9e183ce9c4aa44c3298cbff4490dee93cefc60c0b4079c552b9e","2857c4302b6b758857280d356df559f3078ac7c4affae795b61843f0d62aac94","54bffb4d7467baf39cdd1a6c4048ef4e87de218362e6937b90b7f9cd39261ad6","ad1bf640c6393348c583fb47059c3993a727515c40d42e6c43d2055c20d36039","5392958bdef8c71e476f36448b5bc5e024a5d031f94501e589844e8ba22b5e1f","a72404a3a9e39c5274e6f44328d8cb7549729849324b36ad5a6ddd460845e6df","5392958bdef8c71e476f36448b5bc5e024a5d031f94501e589844e8ba22b5e1f"],[[0,676,259,502,393]],[[0,0,1440,259],[0,259,676,393],[1178,259,262,393],[0,652,1440,428]]],
	"157":["cg:mis72",["c7ef100446bb8249fc5cbf2780cf085a21dfc6119e5b79c19ed44a02cdc2713e","b28260699f889a714431bb52b0bf4a25acbbf1daf1b84a5a8bec77e48ef05c56","a6dab603fd129f28956fc14f007db2588c8294216aca41259a355947c60a8b7e","976476f61a7d1e0d1df7157b6efef870030b5e5481d62a2d6a52ced6f32d5511","e0aad6dbd8c2e111c54058ef499801cc898f71682cbd06853a5930834f1fd70f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74","1d5dbf17111dbb88e4cc1462f4e5ac6e5f037cc9a4e497d28e6fd038df03844f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74"],[[0,386,172,271,286],[1,830,21,245,218]],[[0,0,1440,21],[0,21,830,151],[1075,21,365,151],[0,172,386,67],[657,172,173,67],[1075,172,365,67],[0,239,386,219],[657,239,783,219],[0,458,1440,622]]],
	"161":["cg:mis75",["b95e50c4cacd8879611911b6a53d15c16f530705179b5326b2fefb1d59061ac2","40cc997a882a0cf91d0b8d44c3db7fe4c90a48e75bb2761b70a20a3864f53619","8fc9182a7c251e12a08adf649b07f75ecf67988d5f7043eb56b54f31054ee9f3","5fba1d6ced88b473c74e87f7a854ea0c27b7f7bfed1dc850bc44c57f86fdd583","e1f1fe4adb63c170bfa691ab7d9a7fa726c1961c66e2678679137630a68506cd","06602229c7e8472c801a7e8bfba4b3c5f4f69e2b8bca6dcbcaedf5b141a95f36","8a4b6e60c92756494aecad2943672e6d897114292b62de1887fe48403d8d5543","06602229c7e8472c801a7e8bfba4b3c5f4f69e2b8bca6dcbcaedf5b141a95f36"],[[0,797,138,355,301]],[[0,0,1440,138],[0,138,797,301],[1152,138,288,301],[0,439,1440,641]]],
	"166":["cg:mis77",["f1016a9d3a5c1a2df4f291c433cbf590302f43514fc31161e6257a5c83c94758","4e7ebd1bbe6d5d89691df1a0e3cee38372020198b7a906f6b21e7e23e5da6aa7","42a4077f45d6d5f540351db10b08c972ad4667025e7bbb3eff4c53b63757feae","3b58941bda9890c7efe57056c0b2cf0e3d1068215bab6b08676f26fe8da3e883","4fffdfbdab9347cd60d704cd72eedca06b0dbda3c1cecc9bbbc7da710d35f988","20f43acea55e77aa9130529a8a084532f13267991068dbee50dc0109d557c4d7","c28e6bfcf3b94b99602e331b4e5ab32c6540272179bef13654b9d1b39e26eb33","20f43acea55e77aa9130529a8a084532f13267991068dbee50dc0109d557c4d7"],[[0,109,121,303,270],[1,797,81,256,219]],[[0,0,1440,81],[0,81,797,40],[1053,81,387,40],[0,121,109,179],[412,121,385,179],[1053,121,387,179],[0,300,109,91],[412,300,1028,91],[0,391,1440,689]]],
	"177":["cg:nar10b",["e9e641438e7e1a834540f8dee9c01a29f2fdbca8153b8f8fc08f9bcd18e3a730","449f34e1979f7971d225b4b9065879a2a781c940d699d26b1f87e57cca408e4a","5d420a78ad8756d28bf2c08b4c3ab901a92c633d7ae2383cf9435ef6f80317e6","e30bbebd3fbc236ca29eb1c9954393d82f517b7f8f924f6122bf8142d537d18d","f05d56edd5fe91a60b3507368d189eeba6880ef2f83c0baa31daee75fbae472d","9c2cdb8b1f3867f54b70ce47d28bd7cbd42c3c52e7135e6b1027ff773e5130a1","abcc1bb3d8a2fa6ab020d65233b8694d500dedf17b7d6f09f252f51299cc4789","9c2cdb8b1f3867f54b70ce47d28bd7cbd42c3c52e7135e6b1027ff773e5130a1"],[[0,779,265,427,272]],[[0,0,1440,265],[0,265,779,272],[1206,265,234,272],[0,537,1440,543]]],
	"179":["cg:nar11a",["0606427258e3edb1936e4bf0560acd488903334d3bcd5ac33ec1e17a6c98778c","95ef246c600c855232140844467ce1822bb623dc1537c163f963b895feda7f35","c767c1817785f34ef28255eb0aed3f5192d087e4cb274572fc2295a2253fdd48","07066c346027d4bac5ce8ce8ff506222f3a2c98262f56901bc3a83df24f7b8e7","6a0d068fd88e28ab56fa30f5b2a6dc7f1c6a9c61c2fb26e29d2efb51a80061dd","72df3c48f2d6bf36b063ced165b20c2ea9a8af86a9a46e12cc76e3762d1cb0fe","b5c432a50f251b63a55211c67135e01930fc18d0a8c4c07bc04f8cbe0797f03d","72df3c48f2d6bf36b063ced165b20c2ea9a8af86a9a46e12cc76e3762d1cb0fe"],[[0,893,238,284,156]],[[0,0,1440,238],[0,238,893,156],[1177,238,263,156],[0,394,1440,686]]],
	"180":["cg:nar13",["1d938fb119b131e12e2fcad0bb3227b5687353a6a70d53ebfb74c8072c5864aa","0a4b08695deb2a0b47589e13a25bb523539c5fb9be82cb8089b106175eb22fe5","e95c377299446845b0e2660a481d94db367638f4585b2c365ae53f3db49474b0","06cfc14d4d3db1aacec98b17663ca60767fe91047d6ac1d92f2f45257b908dd3","5699faa72e368379ae954db460584bd89a1ed6a63930fdb01e46c6337644328d","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e","57deb61ddd9ffbb35a89c66f72ad1d55232151bbee247c82b656c0067ffdc1d6","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e"],[[0,603,347,520,323]],[[0,0,1440,347],[0,347,603,323],[1123,347,317,323],[0,670,1440,410]]],
	"183":["cg:nar13c",["ab704aafe646694dcf446d1194a3174eb03319a9517426bf8cc7d7311db9f8e1","359b103b495d286320ee8d0a85ff4043c134d7a7d4bd1715215bd717ec0f1bfa","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9","e929d5c5c21c20aaaa3b739a9a2c13a91784be40d1fa6de6688c820ea5b8b696","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9"],[],[[0,0,1440,1080]]],
	"202":["cg:ota_yy_01",["47dea54221728c9b85e1fdd2b921ee0749af23b7ddef750745f08c2ebf1329fd","bfe0af9f9504fc66ab9a24816a2839e4effd7588853ef907358b4b6bce8674cb","c7b92d1e1d1bb4774f52112beaeac3af9510bb9a76da68b43bd1809d5d98784a","9f179bb4554c26e6989ef22905934f59bd58933352eeb542b5af67faad321ea5","c23fe6014a8f879a683ab37b61a0c6311eaee79749cf1eb7c1c45afa114d8cb5","8e07ecd752dd9c2eadc8c4f9f3ff54bd49de0b71a8bc1a6e0d688671d385ce00","7fc0e7abb168c63fc5138a57f52d6185db43ebea9b072c5145d91aef78cba26c","8e07ecd752dd9c2eadc8c4f9f3ff54bd49de0b71a8bc1a6e0d688671d385ce00"],[[0,467,249,193,149]],[[0,0,1440,249],[0,249,467,149],[660,249,780,149],[0,398,1440,682]]],
	"211":["cg:xx_67",["fb585172319fa52a2c0de742a85c39a4407d1b06b03968fab133fb4cc7acf93c","d59cf96f62f181a652cc8f6dbcd09524dee6b6595f47a95ed4df8be359acb66b","89e14e7036d88ee779f818029efd750dc6fa61b491101e13695862e61a5af614","3109ee392e2d82d7d9d7dbb33bc30a147e0303266fc9b3abc4deab6e13a141d9","5e4caf1863aeccf1f31d125bf131456458b8b6d20b95a6d6c5b7a2a2d02ff9fb","9bd8e789c239d9c4696dcf564a499be4ffcea3140a163bf1ff8c47609145a872","6938080f6b297963ef4296464e00c4a7f808d849572c34242eeb64f7d722dca7","9bd8e789c239d9c4696dcf564a499be4ffcea3140a163bf1ff8c47609145a872"],[[0,241,415,380,308],[1,736,88,409,351]],[[0,0,1440,88],[0,88,736,327],[1145,88,295,327],[0,415,241,24],[621,415,115,24],[1145,415,295,24],[0,439,241,284],[621,439,819,284],[0,723,1440,357]]],
	"212":["cg:xx_71",["e71d4720970a50f531e900ded94b625db8eb3afe4aa43abcb503422621818233","3697f8c8b86b124efa7ce6556fbe07ab6352efd4c33795959db748d01c5937a8","29380fc5e97698453772884b071e37b474d5bb75770641c8952f3480518331c9","e54c59898b91c6a7f46b504710c5b27e87e58432beb3b92085c9e5c1a5c5304a","94b83a63f44aae7388478247d53204142f3abadcba46b8512c3886e102acdee4","5adefebe98f737a332f8f4bc61cbc91a6a7833ba41b3bac72d91963b751e56de","6c24ee0ba79b72c461660db12c6675c8f1938178954d802811c4507312bb559b","5adefebe98f737a332f8f4bc61cbc91a6a7833ba41b3bac72d91963b751e56de"],[[0,773,186,317,148],[1,322,173,302,202]],[[0,0,1440,173],[0,173,322,13],[624,173,816,13],[0,186,322,148],[624,186,149,148],[1090,186,350,148],[0,334,322,41],[624,334,816,41],[0,375,1440,705]]],
	"223":["cg:yy_12",["24405a5fcb22ec11744b37ba3d3d6272f94c904bf9f344ce050f86fb392343b2","43ff77c92dc194211196205108e21037c3d4ce78f7f294f3b69e898126d17952","933838b17fb02f8c9c9d97f16d7ee3b76835570b979a6423074f9e2c206e82a4","a5e1b3ab781527a49fa5365892cd6c5f6688416aede37b6ac2ecc1a62574fa0b","5eaddef4cd40d12af96a196468dcdfeb592652af90dcf1ea089fc73e09bcbdab","37820d67f711f457b6bfa3989f56a7b21635113c705d62dac4f711bbfcda7181","5b07be3f4d02e472f77bbef4d5da545d0f3bd2e9a636f3873512b7938fc26b3b","37820d67f711f457b6bfa3989f56a7b21635113c705d62dac4f711bbfcda7181"],[[0,285,286,263,228]],[[0,0,1440,286],[0,286,285,228],[548,286,892,228],[0,514,1440,566]]],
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
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[8, 18, 27, 28, 29, 42, 44, 45, 47, 49, 59, 60, 65, 70, 77, 80, 81, 82, 84, 101, 102, 103, 107, 113, 114, 130, 131, 135, 136, 154, 157, 161, 166, 177, 179, 180, 183, 202, 211, 212, 223, 233, 237],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

