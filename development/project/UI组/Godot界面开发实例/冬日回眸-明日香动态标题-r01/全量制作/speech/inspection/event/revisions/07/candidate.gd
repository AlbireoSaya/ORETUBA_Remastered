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
const PARTNERS := {"78":"cg:cg_miy05a","130":"cg:kob27a","133":"cg:kob28a","180":"cg:nar13c","185":"cg:nar25a"}
const PHASES := ["art", "low", "high", "half", "shut", "first", "second", "repeat"]
const REFERENCE := {
	"1":["cg:ai_07",["74b8bbfff5509d730e5c8c6433efc88a49427699e14da5655a90c262c4be6653","25b234657bc20d0d76eeb8537825547d496c3bb124c3e66e685c567b40aa75a5","f41688f1013d9a44b4af9ad39c315e4552c9a50d5ac6aa5a1fa7af607d29eef6","66021f62e80d8ae0b843e5d4e6c2227a65c446ddf21aeeea046a6ce28881adba","f80b2050e3338d7d47b4e1dc476adef859874392a601196d3e1a305d8c0e0fe3","f09ce44630d5fa65b80b3bcc8f4a938ff7d86cb0212c09f55324af948c926033","4abb9ed73837383b49ec01fbaefe2ee6e59aee2459e4792ce9df018a36c6032a","f09ce44630d5fa65b80b3bcc8f4a938ff7d86cb0212c09f55324af948c926033"],[[0,141,243,434,253]],[[0,0,1440,243],[0,243,141,253],[575,243,865,253],[0,496,1440,584]]],
	"9":["cg:ai_36a",["8ddf6f9fad32bb0b69c2ee27a4f33e5e8cd8751c91abf3e523fa0d188c64ea67","331be800d3fa520d46929d967f3111f8bcdc88f2849f0cc52a53b34e85229e15","134a80fb41ec3be2602a27e448f99318f992f9a50a127783192478731721f15b","32267f484512ebd41ef85915115cfe7c16b929bd2ec5b85de2eb75f75cd492f3","833c013fbcb230750f6f5d1c3de1dbe358420b386dbbb78545ec24a8c6d3e110","9dc52f954e03c5722addcc9bf374d2bbefb6c5b2bb8be7407301454b53639c6c","4b4fad49cab6ae089f3f69d08f59d3b000c790dbb1524604d9b2853cd7ad6ddf","9dc52f954e03c5722addcc9bf374d2bbefb6c5b2bb8be7407301454b53639c6c"],[[0,564,110,358,299]],[[0,0,1440,110],[0,110,564,299],[922,110,518,299],[0,409,1440,671]]],
	"44":["cg:cg_asu01",["036c34b7e80a1dbafcf6e626d9a26cb8164d5a610a88b0c7962c21cb38e631f6","e2462f3b58d19653bb1c99750a026ff15d340a51321fd847baa5811dd7758e1b","bd595c2383c55ba1f17ad88d5f6346dbf7c523e9204c8097fecffc6ced52df2d","8bd22728d1b3e3483e57c5c815ae1579e32f4d20b1218dc6e0ac4798cdd30d4c","c69b5cdc8f6247ee846d0a0efeb6e96b4c9a396a83f4a6cd707d6473b07d6de3","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4","37b580200879fabb98aaf70d815a41c6d258b05b792fa66a2ae7a3b47dcf0b19","e36b0c96fede116036b391776b2559b0b680909ceaa211c98676187f5f11efa4"],[[0,258,195,414,318],[1,1126,34,259,224]],[[0,0,1440,34],[0,34,1126,161],[1385,34,55,161],[0,195,258,63],[672,195,454,63],[1385,195,55,63],[0,258,258,255],[672,258,768,255],[0,513,1440,567]]],
	"45":["cg:cg_asu02",["2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f","2a1f682c5d33bd2668994287963167ecb97cdbf63053be9c84f0c712bdf5d91f"],[],[[0,0,1440,1080]]],
	"47":["cg:cg_asu05",["43002a4e13afc65c5371ca955831af0e8e5d4141103ba7650a05d80bc758c71d","d181543da2a7a6be029cfe0915e59ced6cb3b6a5e16314e16c26c26278e71480","42708d5873887aff87106a3989cc21a690b1d156c25ce76a9eb91f99b6e0f291","28f67bf0f74cb77e09082dbd9323478c71bda30042a7623efd5fbba1afe7dfa0","7b1672301468ceeb22b46942301b2bcee433e9366e314a16c7834a035c2a5804","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2","62805a986f5375d8170070531b562e5c12cc93fff4c76659815890494c2fbe1d","3f4db374715cd84cb68e53d49775b7dc2c8bb5b4d61fd61528265b956e0623c2"],[[0,374,180,296,248],[2,1092,0,248,206],[3,151,531,242,196],[4,0,652,209,199]],[[0,0,1092,180],[1340,0,100,180],[0,180,374,26],[670,180,422,26],[1340,180,100,26],[0,206,374,222],[670,206,770,222],[0,428,1440,103],[0,531,151,121],[393,531,1047,121],[393,652,1047,75],[209,727,1231,124],[0,851,1440,229]]],
	"75":["cg:cg_miy01",["ecc031f255866ed35548b056846367ef3e28450e09e834440b9c02b109318edc","ffed216d4e98dfa0820f57f2f2938842d080eba15630f3d3ddf2613534ea1118","858970a2268412440e0ddcc3db0fea38cfd4f2a3be0764d3ee56f7b3e85c7318","cdf027ef7955b55b438d43ea12a5c1d22c813d3583a4806332c014c40dbb4643","05b15431c4c1db786320d1fce8b423f8ce1a2dd67a0b11b37628a77946c9506a","f946d665bcfc45fb51fb0e25a06812f9456bffd4724e4bd682e4686220f4a829","ec736adf28c1732aac035b0d99abe9d68ddfeceee5ee88d6ad0d8ddaaf39efd1","f946d665bcfc45fb51fb0e25a06812f9456bffd4724e4bd682e4686220f4a829"],[[0,458,125,305,296]],[[0,0,1440,125],[0,125,458,296],[763,125,677,296],[0,421,1440,659]]],
	"78":["cg:cg_miy05",["b9c887cf6c270d1dd40f909a511f12d2b0c39c4a315efee7fa1cc7a3f1f0b354","61e37bdb3e654cc3442f9031478af84da0ef2dddfd7f6dbef33e52c75632469b","6849e3f81326f14569d353644120e6d140ac8a022d7b2ba11d0ca1173003d6bb","42370e9b42a3b663201e9b587568803d79fc39db2cd9cc89489f3c305249ec6b","edbedf43cd190731a049aabe9e82d994e7e7cdd8f2f2b5fd5df063370b7fc3ed","5e12d4f9ac275f9ebf4272314cf1738265f2992368237aaf649aac5ae88bedad","ebe798344cf84ff07e1cca39786e14c73970fa6a5245fc6aab3e2015bba65b45","5e12d4f9ac275f9ebf4272314cf1738265f2992368237aaf649aac5ae88bedad"],[[0,684,270,321,242]],[[0,0,1440,270],[0,270,684,242],[1005,270,435,242],[0,512,1440,568]]],
	"79":["cg:cg_miy05a",["06dca4fc992c99e5f035a672b08c78301065babab2da771c00469b40e945dd5d","4088e04a1e57bd10ab07749542219733a166c68d862ec12972a7ffb275d60933","10f30dcb2006a1f42f593bd452e4e26a2d2cca4eca42556ed2e0129480606727","10f30dcb2006a1f42f593bd452e4e26a2d2cca4eca42556ed2e0129480606727","10f30dcb2006a1f42f593bd452e4e26a2d2cca4eca42556ed2e0129480606727","c9991740dde2e4ce7a1fd883aba089b2ae8bb463f7e4c7b8e194ce3b8a4653e9","2aeb26b820acd336796461cdce3e932af8256c7b6c9d2af4ae60e91e11108386","c9991740dde2e4ce7a1fd883aba089b2ae8bb463f7e4c7b8e194ce3b8a4653e9"],[],[[0,0,1440,1080]]],
	"89":["cg:hiy09",["cf5a4cb9b109f6c139dbeb052e90de9ce055825909832955af762bb86a01508c","31c5107ff396a3868f00c5cee19afabe32ba4fa7f9e919ae40bc3360b2e91b7d","bb238bb101a78a1f37fe5cd1e56fed7621ee09e62f40b8faf33a3bdbd915651a","7758e62328501d858f6364232797f8dd009fe10ae278b7281f695b8e14fb5125","26b3ae7b0b1e177d3c0b3466ddba37d67f120b9bd161b122408b846b37e327e6","2b655a98cf3ec6daa56199baf91460951d7e2f435d974aa178b09a0dac240d23","20923b1d7c656498be6f211b57fa80d35d57758a5d6a9539ef73f781351b2caf","2b655a98cf3ec6daa56199baf91460951d7e2f435d974aa178b09a0dac240d23"],[[0,361,257,227,328]],[[0,0,1440,257],[0,257,361,328],[588,257,852,328],[0,585,1440,495]]],
	"90":["cg:hiy10",["5041e7355ea75928e39bd7b8e0b1cbf0c6552ed3b90466666022e0527f1753c4","32bff50956b39a8abd179ac3c581bd5a2457f61e6708ea8cf5f3c3a8e09f35a1","1868a950b8874b403fa26e1b5c6c0c7f270ca727059a018cab31e020dcc06ee3","d3b7f1b0c7996860d04082e4b75da17a5ca3e03425bb71c2e720bf09afe95d5d","83583cd0cb3796b842a0f42420ae92e1dfadea41ae4c39fd80b4e92917542066","3889c3894a3658787312bc4c39656ab78c4228b4fe64297e8e83d6fea4e10efe","afcde633408f4fbeb4b492dd65f3742c0270f44261e1260d3d5d562c44cb9858","3889c3894a3658787312bc4c39656ab78c4228b4fe64297e8e83d6fea4e10efe"],[[0,147,139,297,288]],[[0,0,1440,139],[0,139,147,288],[444,139,996,288],[0,427,1440,653]]],
	"91":["cg:hiy10a",["869c3acc8a7d8d48acec60477b5069333a3917dbb3c419653e568a4d678daa52","1c68bc452061b29e926b7a09bebad6a60413d32167a7a3cad7928c806715e117","55837916c815e9caca92c0ec1db017497126fa98dfd2f41ba2489cfa99cae1cd","ef214db7db77006420665cc2d93e4d1e258e0cb47da5222a73fc6d09ea8be88e","933af917ff1473d0c5ca0d47625dfdd29a2f61c0425e8bb207603ea60ca307a2","ad478b558e9cd66ecb6f9c462bcad5a118ef2fb2bec908bd82cd62d39a4883b7","9e7487dcd4d4f9a4916b2d195330ce45f333afe8845e76a1f28ba88d2f70de49","ad478b558e9cd66ecb6f9c462bcad5a118ef2fb2bec908bd82cd62d39a4883b7"],[[0,151,143,296,286]],[[0,0,1440,143],[0,143,151,286],[447,143,993,286],[0,429,1440,651]]],
	"100":["cg:hiy14",["9302b1272504513464bada29e7b8f384e9dd06fa92598ff2df8afda1e481b2c7","fd1153a6e5c89135d2f2d9c14c8c06de30f601a106ead2891f67a937cf877710","6a23f3ee902f571eec9b78aa3f89c2b3d5f0e3dd3d523f9e2a206c8911fc22ba","239b7cf02b7ee54614bc3ed06c71410e45c47a3c0c93695f8c8978323063f62f","435948460cf1cf8f6567c6686068d8cae84c4a961006d23acc03297a69d12fc1","a3a17b5f3989412e29d0cce6382b83f54f7f9e3201c76ad7a329c5a67e1b2423","5e417fc7a8534edf6669793d58ad218313a2a5d24bc09643f789445651b18084","a3a17b5f3989412e29d0cce6382b83f54f7f9e3201c76ad7a329c5a67e1b2423"],[[0,152,191,353,271],[1,741,104,312,236]],[[0,0,1440,104],[0,104,741,87],[1053,104,387,87],[0,191,152,149],[505,191,236,149],[1053,191,387,149],[0,340,152,122],[505,340,935,122],[0,462,1440,618]]],
	"101":["cg:hiy14a",["ea64f9f33649a308b0c64c6895368fab2632625265ecca2d5ee9810dfba622cd","a38fdde8e765ffe6ef31091844170346411467d489c7a1e5a011b69980a23352","b55c06a03636b209e9eb9a2eb249d43b782f81346f991cfa10a3e73ae9485b4b","df602155b45eb066591109cc80441353b1021a62dcc93ddd74e6aec9cfd6ff6e","ff7f61d8415d6c67b8867c91b9902e6eb622852df6295a7d994470465a770a08","d3f7f2f12db76632cb1026c47bd40fb48fd45ba67ef033c2a716635fcb7d0051","73e49f9de016756a13a734523d7032aa62c4b0e615b65b5f0d5d3cf97721269c","d3f7f2f12db76632cb1026c47bd40fb48fd45ba67ef033c2a716635fcb7d0051"],[[0,159,211,332,246],[1,742,105,310,233]],[[0,0,1440,105],[0,105,742,106],[1052,105,388,106],[0,211,159,127],[491,211,251,127],[1052,211,388,127],[0,338,159,119],[491,338,949,119],[0,457,1440,623]]],
	"107":["cg:hiy24b",["e65fa828494b03f424b06b2244100d0d1fef6553eeaadafab793cc45d9693d0d","684b40e2f67b467dda490fff0fe3ca3babf1d209f30abec7c4620d90a1f5e016","ceba60392876ec680e9c4ee988c1221a1c976bb32d9ebf7d2995b71f7a298912","6b591003a0253380e9dbd29d5ddb9b8d8660a66758cecb769b8bd782acf6c36f","a1925e9995ae1fac03bc3194eed2e262a535b1f99d820a7854d16394139d1002","12f92812e723a2cbc1f7e88c2d660228159609ae06a58f9e405b6f3860680181","219914fcb758ac3b7477c036d951f9c1a401a14e9f4f009a2583a66d00cba5eb","12f92812e723a2cbc1f7e88c2d660228159609ae06a58f9e405b6f3860680181"],[[0,173,201,379,349]],[[0,0,1440,201],[0,201,173,349],[552,201,888,349],[0,550,1440,530]]],
	"130":["cg:kob27",["50516b894869b945dd98924cb4a6d7360e40b4dd49c265e96cbecfd6d5804fee","2c3974781c538c51ec16895eb5a8e5c0c592aa4f260c0992dd70bde1047eb035","700b4c76c93cc7a2c26ab262351813609bce1215ed9081536eba10fa91ef4378","19f91ce6e1b7708cfe44003043f49a257cc31523d8e8245029d252fd047a4859","a45268b88bab7b0d51e2f786365b7dd7554d1b58e10c454cca0105ef0718703e","9c797bed1dbd5b45fb0613395ccd300804d205b4a6e53ccb202bf8a208638553","fb4b6f8759f3cd9f77beb0a46c7ad68b2b24102f0fba76205bda0a4a7f8fab79","9c797bed1dbd5b45fb0613395ccd300804d205b4a6e53ccb202bf8a208638553"],[[0,468,417,500,241]],[[0,0,1440,417],[0,417,468,241],[968,417,472,241],[0,658,1440,422]]],
	"131":["cg:kob27a",["a317a3ec688c33feab46da3da60559e04a043512c4f654aae2ce50e87297667a","4e7867c2ddc4dfec5cd92f58d7a32840bc73b4cf7b3b32caacd75eea3ae2954e","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","bcff9e86a2adb671b11850aa47d964261779d78705f2a96a3d691ade4a5c4a02","85f71957644002edcece230989df53408fef40491ca240fab2bb9f75489fa7ae","51c60103378c6cfac650b1c251b0e4bfc6c81a66e1da8325bd90e364a489e3ad","85f71957644002edcece230989df53408fef40491ca240fab2bb9f75489fa7ae"],[],[[0,0,1440,1080]]],
	"133":["cg:kob28",["3d3e2737c574942657619e54e0eac0ab0c7f868dced3cb7932f4dbdb98b05850","04accf21821e658b5b0dc2396381b907bf8b13f9584b7750b72af00662c3b888","cb581886447a2b917e396115d46aadd472df2cae225e80f8ec6ce783eb9246b8","0500bfa168f57c2806b0b6d6c9509bd86f44e877ec41680e6486b3731b2acdbf","da9c22e00631a41ac7aa8077b7f7d816389c4335bb8502a6fad1e07aa6e56bd8","783fff3346d55097eac92f8d59ac2673bb47804c0078edf92b6e59baa10ed4bf","329a79e3585e7cc433051f775bba09ebfb88ac28353e22780f286d563f89ff68","783fff3346d55097eac92f8d59ac2673bb47804c0078edf92b6e59baa10ed4bf"],[[0,138,136,305,299]],[[0,0,1440,136],[0,136,138,299],[443,136,997,299],[0,435,1440,645]]],
	"134":["cg:kob28a",["a8f7ad68633638fc1865b3cec48e33ecb6abb7537c2e5f3bf5a9dd66f35e36b3","91488bb6e24fac23c1664abe681d95687596b6487d08874d32168dbff2559617","2a45ca11d1bfe16ad92d35afc9c7abc161ac446785615741327c0fc7d2ddbf7a","2a45ca11d1bfe16ad92d35afc9c7abc161ac446785615741327c0fc7d2ddbf7a","2a45ca11d1bfe16ad92d35afc9c7abc161ac446785615741327c0fc7d2ddbf7a","ce569c34dd6eef446d62ddf52bc6fbc8367d968f5ff9d1d61b0a6e3b1bb4f632","ba64dbc0032b9b466c3e9ad2291d49f6c2f54ff1520401dcc7311bd78d5336ef","ce569c34dd6eef446d62ddf52bc6fbc8367d968f5ff9d1d61b0a6e3b1bb4f632"],[],[[0,0,1440,1080]]],
	"157":["cg:mis72",["c7ef100446bb8249fc5cbf2780cf085a21dfc6119e5b79c19ed44a02cdc2713e","b28260699f889a714431bb52b0bf4a25acbbf1daf1b84a5a8bec77e48ef05c56","a6dab603fd129f28956fc14f007db2588c8294216aca41259a355947c60a8b7e","976476f61a7d1e0d1df7157b6efef870030b5e5481d62a2d6a52ced6f32d5511","e0aad6dbd8c2e111c54058ef499801cc898f71682cbd06853a5930834f1fd70f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74","1d5dbf17111dbb88e4cc1462f4e5ac6e5f037cc9a4e497d28e6fd038df03844f","98bea1f14d6d8a7f4db388a08d0e4537ef6fce87beea0130bc8f8475cb943f74"],[[0,386,172,271,286],[1,830,21,245,218]],[[0,0,1440,21],[0,21,830,151],[1075,21,365,151],[0,172,386,67],[657,172,173,67],[1075,172,365,67],[0,239,386,219],[657,239,783,219],[0,458,1440,622]]],
	"160":["cg:mis74a",["f3640322d01e9babab56ef8782ed8dcfd4cd322edbb4021a4db5a35e57f2e71f","fcbc18d398e664e533f6a3f34aa64160c5fe94a60324f70d17724c8a96eb4fb6","47c0315ce1cbd57800a7eee99f7e1fbcae2daf247b0e2856a43220b2c76b2825","7cbaa484be89c1ccb6cb7e167343d02b64a6b4087b5525bd1ed972184d21df56","cdf8764fdab69c99460664046881b9e965695a933ebf6950efe34f7cf8cec877","050660f9569a4a0dde1c1975c89b2ce68e94aea0791a72fe594c783cfe7de91f","a3db0b5a55cc43f81260cef81facb98094d4dfd2f8901e8b0425c29c59321960","050660f9569a4a0dde1c1975c89b2ce68e94aea0791a72fe594c783cfe7de91f"],[[0,245,176,361,307]],[[0,0,1440,176],[0,176,245,307],[606,176,834,307],[0,483,1440,597]]],
	"165":["cg:mis76",["f762af12711948848248237cc8f36d6fc2e049dc462279889a317480dd907c7c","5b8eda7637f372bbc53bf3fe1206e973f85f7517dff2215df5dcbadae15593c0","bf2a02e39e22bf8bac312138184024d9b431f7c326f8d87a6735632a35920da6","de884c6905bba7986192033a0947356e0b77057dde9133131a367bbf6aee4bd5","1137c124dbed9d2f69bd8e91c66b0a5adc0cbb3b6c807a45f171afc852b09d79","8421e0b55bd1fb520680a378a28c0dc3f8d8cb75ef38b59eb7e0d7a6622b7c73","d268da45e5192a8ac0e3406733069953fdd82100451c5f770ba64abee2393d13","8421e0b55bd1fb520680a378a28c0dc3f8d8cb75ef38b59eb7e0d7a6622b7c73"],[[0,484,236,478,231]],[[0,0,1440,236],[0,236,484,231],[962,236,478,231],[0,467,1440,613]]],
	"180":["cg:nar13",["1d938fb119b131e12e2fcad0bb3227b5687353a6a70d53ebfb74c8072c5864aa","0a4b08695deb2a0b47589e13a25bb523539c5fb9be82cb8089b106175eb22fe5","e95c377299446845b0e2660a481d94db367638f4585b2c365ae53f3db49474b0","06cfc14d4d3db1aacec98b17663ca60767fe91047d6ac1d92f2f45257b908dd3","5699faa72e368379ae954db460584bd89a1ed6a63930fdb01e46c6337644328d","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e","57deb61ddd9ffbb35a89c66f72ad1d55232151bbee247c82b656c0067ffdc1d6","8364e72e244be477c5d4b4669c1dd6ed595d771898accf0e07aa0222a5dc075e"],[[0,603,347,520,323]],[[0,0,1440,347],[0,347,603,323],[1123,347,317,323],[0,670,1440,410]]],
	"183":["cg:nar13c",["ab704aafe646694dcf446d1194a3174eb03319a9517426bf8cc7d7311db9f8e1","359b103b495d286320ee8d0a85ff4043c134d7a7d4bd1715215bd717ec0f1bfa","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","373a96359e8f3a748a921148870b0035229421ce7d8ad4aa3035c2f7bcdf1129","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9","e929d5c5c21c20aaaa3b739a9a2c13a91784be40d1fa6de6688c820ea5b8b696","226acc259fcde97163a7ca4d1a9296fd9ef85f6d5e5b7e0ac643d701502b46e9"],[],[[0,0,1440,1080]]],
	"185":["cg:nar25",["10e8f1bc3272c9d6bff12d9f93344051a658989de9fd89cb8f2e17f0cd28bb0a","ce1fbdd9b2dd2b70451594a79fe0585fb84204aebbd2b4a7f80e07f3eda66667","cebea8772dc9130c2b01d30590bbfd1ffc9aa8ede9f82d74c748ed1d34b1c296","ccbf02b53b94159a1caac1229e7f065328269e917d9b942da2a9e4e21894c887","e7ddc2fead367c0e1b5cd3d1661b7adff0c34d6f81c71ed0e13cd9227e959bd6","64fa8b9f955c8c2eb441ff0a73f9832f4e4081f57f33dff31a7773aa3710f7f1","31f22d7066bdd1c3647068aaf623f103144f741e5ac46bdf364bc2701c31ebae","64fa8b9f955c8c2eb441ff0a73f9832f4e4081f57f33dff31a7773aa3710f7f1"],[[0,734,262,502,356]],[[0,0,1440,262],[0,262,734,356],[1236,262,204,356],[0,618,1440,462]]],
	"186":["cg:nar25a",["7c4cde1e463e9f47ffa50cfd1abb86e79e4ad625984ab87ba36df8aef876bd44","c9b32726bfdcd58256860d8d8ca455e987c49045fbe8e838713bde5546a6af63","1f5f025b712bca4657cf634ce2b39c4e2fc166ddb51e79d0036aec1fd9e06ccf","1f5f025b712bca4657cf634ce2b39c4e2fc166ddb51e79d0036aec1fd9e06ccf","1f5f025b712bca4657cf634ce2b39c4e2fc166ddb51e79d0036aec1fd9e06ccf","466346cb56805f3203b33debc2a13438aa0a2768e44a3ec1d863be8cf8ec7e0a","2306569ca1c4920771b8300b98428d4344a3c341345e65c1f1fd53c11f1a2ab7","466346cb56805f3203b33debc2a13438aa0a2768e44a3ec1d863be8cf8ec7e0a"],[],[[0,0,1440,1080]]],
	"203":["cg:xx_01",["efa9e9f71df41b63f73409cee2ea0c10903a8a9e5413189c5815de888ae4402b","4297d15d0c19e495573c6fdde5568c9e0299dc3e6d3c300d27ef80961488eb2d","7d386dd2cc54cf2c12721d7fa73ca0d78d35e1678caee105c7ddb2880ac51d62","669bb074f842af91002900ac65f313fcf12a2acabdcf9b38e10d1d857e00acc6","fa77287106fbf7512e7624507803d9169511f6a2a767e04bbfa287dca9081e56","e2493f9c567adafcef923cdbb5b8bcff3c1b8d363b116617d56f472dbd40ac5e","126edf550384401c9e79bc842d23199a9b110a777bbc0f1913b4b4945326e026","e2493f9c567adafcef923cdbb5b8bcff3c1b8d363b116617d56f472dbd40ac5e"],[[1,103,468,254,240],[2,674,29,264,234]],[[0,0,1440,29],[0,29,674,234],[938,29,502,234],[0,263,1440,205],[0,468,103,240],[357,468,1083,240],[0,708,1440,372]]],
	"211":["cg:xx_67",["fb585172319fa52a2c0de742a85c39a4407d1b06b03968fab133fb4cc7acf93c","d59cf96f62f181a652cc8f6dbcd09524dee6b6595f47a95ed4df8be359acb66b","89e14e7036d88ee779f818029efd750dc6fa61b491101e13695862e61a5af614","3109ee392e2d82d7d9d7dbb33bc30a147e0303266fc9b3abc4deab6e13a141d9","5e4caf1863aeccf1f31d125bf131456458b8b6d20b95a6d6c5b7a2a2d02ff9fb","9bd8e789c239d9c4696dcf564a499be4ffcea3140a163bf1ff8c47609145a872","6938080f6b297963ef4296464e00c4a7f808d849572c34242eeb64f7d722dca7","9bd8e789c239d9c4696dcf564a499be4ffcea3140a163bf1ff8c47609145a872"],[[0,241,415,380,308],[1,736,88,409,351]],[[0,0,1440,88],[0,88,736,327],[1145,88,295,327],[0,415,241,24],[621,415,115,24],[1145,415,295,24],[0,439,241,284],[621,439,819,284],[0,723,1440,357]]],
	"214":["cg:yy_02",["f3d3fd77abd042f743b7e22a9e544c5678e982a4f0814d0c8fd809360a286fe5","448f2a444a64cd654a9a0c60fa0b0361a90f29d15f4635bb9d775a99f640ae23","f3d9f4d1d25ba29f3982c294f2745cb88fadc598faf9ee0512e47d31ede510ed","7f423ebea6a434313c08d29f287402bc1a656b8fb5305b08221ffa06cc5530cb","45353ebea3c7b66c281358f3a364a74b8bdbadb9dfef3821c6d7aaf9d5c88b33","123372080aac6c702adef24bab3d86b36004f51e418c0d5aa5e9284afbb4f7be","b1d8e39a8da8a9d5830c42db04011e3e11a5baa9ae9c38e4044e94f750405ea8","123372080aac6c702adef24bab3d86b36004f51e418c0d5aa5e9284afbb4f7be"],[[0,649,90,284,146]],[[0,0,1440,90],[0,90,649,146],[933,90,507,146],[0,236,1440,844]]],
	"221":["cg:yy_10a",["6e44c941e340d80d710957e534dc81f65253e68f780c53bb4db0f52554c7bb3b","cc3eaf7b023ec4487cb8556fd24a2edcd568b2f6a892ffda92dfa0d1c1825e08","2e71988425fb188d0e8b2b2a5c1bfe8fd4c306e9a520d0b25cb65536da3e0aba","f2640d059b704d60d75ae27bc1dabb1e3216e2bd3e9f3b5e08eb3ce01d2a8142","d9944960e07ab8aecba8be6d71bd1ac3d9ca81a867ede0359de8115490b21d62","f19cfa0fc82887160937bec4512ae4dfef224418b1b01aa82401f7d13a120b37","c791431dd8c5299c59971c47eafa3900266170f3b07ef38013b3c8e1a2268ee7","f19cfa0fc82887160937bec4512ae4dfef224418b1b01aa82401f7d13a120b37"],[[0,422,269,279,197]],[[0,0,1440,269],[0,269,422,197],[701,269,739,197],[0,466,1440,614]]],
	"233":["cg:e_asu01a",["6d75cdb7c5e1a2b42a88991d2780ae2e8539d922482900d54a89c76c4197b724","d6d9a33733757fb82df660ae1f6f79633a12267299067311a7909ddd10a8aa7d","63e490ca73a6a163b7216e9d516735d0fe0b1588257d58dcf4c23c20866ff9fe","4f4b4c9f4a8a0b39e59f1d4fcd42878d383911c9f2314fa7ff22e89fac38ac86","4e16af1becb8969488fc679cf151b9a9d6d4d756f08800cb0ef7bf2040679648","f567e5615439760e68cb0ceb459c415ac3622a8531a931e21a852dbdd89da8ee","b22acfa1e23e8a38b21c2f03f7e22d554029378f83acb8b442ada98039a1e702","f567e5615439760e68cb0ceb459c415ac3622a8531a931e21a852dbdd89da8ee"],[[0,252,197,418,318]],[[0,0,1440,197],[0,197,252,318],[670,197,770,318],[0,515,1440,565]]],
	"236":["cg:e_kob27b",["a756f1f6e966010835bfa008439e842fd01dd724db457c55d38c2eda5da60929","122d654fc4eaba13ab2acba4cac208af0cd0a96b28606daee4e26fe111b2bd0b","9b7dfd0f6a1800e574733f304af3dc6f7ead9da76bb36e15b1f001a9047a8cdb","c35e39a6e5d722e51497ae8a0d7d3b723a46cd6b75b1d400915bb553d404b521","1cd63bcf875e4dfc3dab0c486cc67cefeda8388167592fc61133b971df68f141","c73bfa4a98a0a1752c94642e0efbec56098039d86021a3232294edc62fa0094f","9fadad86400ee405f5bdab03cf52f15491b61fc2b13c3626869a0382089d2845","c73bfa4a98a0a1752c94642e0efbec56098039d86021a3232294edc62fa0094f"],[[0,405,397,624,276]],[[0,0,1440,397],[0,397,405,276],[1029,397,411,276],[0,673,1440,407]]],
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
	return {"ok":failures.is_empty() and total==REFERENCE.size(),"failures":failures,"begin":start,"count":total,"range":count,"switches":switches,"accepted":[1, 9, 44, 45, 47, 75, 78, 79, 89, 90, 91, 100, 101, 107, 130, 131, 133, 134, 157, 160, 165, 180, 183, 185, 186, 203, 211, 214, 221, 233, 236, 237],
		"order":ORDER,"cards":cards_sha,"shots":shots,"blank":empty,"manifest":FileAccess.get_sha256(target),
		"elapsed_us":Time.get_ticks_usec()-t}

