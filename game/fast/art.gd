extends RefCounted
const FastSound := preload("res://fast/sound.gd")
const FastArchive := preload("res://fast/archive.gd")
const SIBLINGS:={"a8a2b55c36d982cde2788fc9d9bf715c4e3f9a13692f19d2a8336e722da0e486":true,"5fe46dacd38c2a65aee140ef097068e278abbe829f43919598b98d7fbf05aee7":true,"9689803cfb4e759f415994178152fb20850b4576b5245eb3b64493ca2d4738eb":true,"e50a7d0af420d2c06f60a263db479445b4fb2b6b220aaca8fbfdee8b43fed57c":true,"5127181553ba114a7a7d97fb826e48190068fe2ab206d627e8cc670d89dcbeff":true,"5c8ee2aa81ecb56ac2332b937cef97140ee78974bab5858c502eb2ad801bc1da":true,"f3f7c8a818b73e8f8f119751ede89a745bb9bbd4ec1d712f05f9a5959f55821f":true,"b20e1c464b4ddb2dbaa2de206b10c80ec9f5f7e9d6a42ed898c02a64b503da9c":true,"28ca83dc2a03e63c8bd83d14acc984af24dc14c40f7d8c530524ebf6ccf56e6a":true,"d4d6b46a88b8c34ae66d25810258bbf411efffb7b9996b814485c6c41d0c9315":true,"6ff02916a0ca3fe904dce3a58bc1ab95fd6d3fe24ade6361d390c4067f6ff96c":true,"73d0e0fa964e05d663b94d331a8a36ab327b61a47426272298162ba3f96b659e":true,"e1f83b816545267d3c82902b94caa98aff64e0fa2fa44a35c0a5f214c4a55a01":true,"9aee4da794fdc7b097ff6923048bda7579230fff4c1ddfb3a89d2aeb738caae4":true,"adca46ee53441e163a783521f8235834365c171de62714080525b67b4b67537b":true,"64ace2b4318f0906c505955d754c67ce8729b4ac758fe5e04c71a6a6eb4870f6":true,"696a2dd74ea64a072427152a6ff04509ac80a82606e2ee1990bbe8b8e0fbd309":true,"5c97ddab671a5baa3a70e42812c3e4ef9b2802f213d5db849fc7817a26f6a75c":true,"0c4547146b126f03a6d834cd67dcde53669dff70932a403d1af757915b137f39":true,"1281723263e9fffb95b9ccdcc9917983a8330ff6153278347dee33c5f32d141a":true,"4446ca17e55969619cff93e172f73a0db8d92e7dc39f8a628e5d66fa5219222b":true,"33430eef7830a0396e709b7dd7bf7123e8520d492ccb001bd7ae8b719192d2d6":true,"d5d9c86ec495ac83154dbac591323b9f42021b06bbd73b717625122e4bb0c17a":true,"3f7c8717870d9f5b046f187a5cecda5180f860a9847629d64e01adfd4c1d47d8":true,"192ff31f5b37a7366125b499fb0f974cc3c95222cf7ae2eaa6dc3ef206948798":true,"aa89c3bc1c035c3ba68e08f9fab222fdd0abb4e980ac0fcf8e3ca57c0024296f":true,"37a9a9f0458061b2a4db805be63d449e4e22ba2f7483e2f89e56cee80f65fc6b":true,"eae830eb3f6761899ce85a92d4bba577aa5f210426fde07d5c40478cac807154":true,"1c15d3f2ea1d8dd426a4991c57dca93f726ce35d5789c48e0f20cde51071c805":true,"3a1fbe6853091ddb890c94cecd4e49c704986daa50cde54f76af5e22d668de68":true,"15057ae4a0b9e5d15e145f9a4efe927afbdeb17b73965fad9dcf3bf98335eb54":true,"b2c7c618f8dfac0d81816274a8d03f5cf2e23ace207b2a193aab8e771898edbc":true,"ca02c309096bb835130e3e4b2d1cba016f90fe73113110ed1fdccb4e6a67a198":true,"5c5f24b1ac9402f1a16ab63377b25c482ac563ce6bc4585a2e0671def030071d":true,"3f6c784af0a3fe3856c21c7b48f929e8ddc80cf7590f9d56d11932f22d9b2088":true,"6f06b1eff6b1f5eda61e984e3bfbc7fe1ea04aea97daca93c672203aa3e934fb":true,"031ae2d00fd1fda5296fa47b840d7d52d91389a970f60d53a478ba8d31f75b6f":true,"5cd5161bc12c3db45f18816763ca9f291a41c5e990ecf3c2fcdb4c76ffdda732":true,"a22cfea085b437d374f6993a2c98c128786caf55fd1aee6dcd8ea1b50de62678":true,"2a552e845ad7c7f6e9bd00a6961bfb615276d7330faacbc43fbc8b756ec17b93":true,"efa151f2b9af50472960183c04022b7e46a2b4aa66d857d4ff895bfa016ca6be":true,"3d7406275fca9e1ecac4c2c1dbe68813161443f8c76a6f39ef95258ec1dbb134":true,"4ce434f6ab973a2459246888128d8851976c8eadc37ba4027f09bedc2dfa6442":true,"ef34aaf6063a24e0686bacb59ee4b2481d85b2543b3931f9e70b24a4c5d0f73b":true,"d9e80afd2d6ab69890dafdd2e7a14ce925467a2aaf6f405608d95341acd8ff4f":true,"0d07a99f304dbb0d3362ee10695fa1b1e07cb010ab68bbf8f150bc996114a76e":true,"2be25a65c827b219571dbaad0e4888bad2aa21b97bfe7be801f20b7699df5b40":true,"a4f6f68730224fc6d07bc14a96f00a2da415804e38d86fe4f03dab4b2fd94488":true,"686ad35a61d0596fa0cda8060775002f54e7159c1258a05c7779e928c78e4f65":true,"02fb7294aca3f533cc26e4c0f8ed6ca4a32141ba0dac60ba1bf6b28313736ab1":true,"f455870c8b571fd801c396a6d42ac673bd5c0cafdfc35de06c0e75f6627fe654":true,"c7089d464405538f41a641ff97e1a9ba36cfb9b7f6eb39488aa79ffe3488a637":true,"3664eef5dea3fa60345eb4ae2bddfe25e0cde686307e69dd8d233c16bae2be54":true,"7e2160491f5006ccdef42eb83f1e7e3e23531a46a0d91b4e338fb571337c46f8":true,"770acce76865d97a8329347a2cff5ef0f835378a329e455df8f640e8ddfc83e5":true,"56dd8a2bebf68bd714a890b5c35790e2582991913ccc7f6a9cfbea234d827906":true,"dc58eb20281912f5189babaec9a366703f1efa1bf1278aeee8c30bbf66a78aec":true,"7a4ed3a800dd6ed1531193b02bb25f1826bacd1f0534f7aa57fe845bb1e8d201":true,"f897035cfa9409660704f65fe753362717fe56e0294251143a9c77107fd0db36":true,"4c13926e69a88941269492807850f898bf88c4a46193685266645301489d8335":true,"2400b37599817a5b0d846e971ad3c5e3a17eaa4aea4b288e90d5ee4c6fa9467e":true,"1548fe93cf89412976901ee67450960910f946c25aec617a598aa010a56847e5":true,"1b983f4095c7282851ee51517c3fd8471b4ebfb8875e149cc9e4440ac6e7b5ae":true,"0bb6a10dc5ab4afd87378f4204341e263d3e5999229fc249431381b534ddc307":true,"61e9884fe4d7e6553a794edd3ca0a9ca26864997ea7bc5764563dafb26fba167":true,"386b9c839dddbff0f7d0f47e7a600f3ce59a1c49f2d13f9247385b7de96d903d":true,"faf5ec678d0b8472e58a31fbba42073706688db24f018260d2c77223e15aa9e2":true,"f97db3b823d704db4568c48270cc14b3950371d97d7cdb25bc56770bd9efc19e":true,"4c42714d1ad95a79cb6429eb8e55b6880c1d763aab972022eebb646ab3095b5b":true,"c1049c27cc17d75754d0c3baeedcac83c202282f696e4c8cbd5c2279469c6312":true,"83fb1f2320e2c93b672a5e3abf27c57347520ab03ba526b022a3cbe66ea4760c":true,"40f8504874ed35fe3073d893b350555c3785fa7fb7ad09b9920dc72e88d2b859":true,"8e486ef540259f61a824b94f68e41559bc96a6d3cd510799b7f772326dc214a6":true,"6f362b3863bd95c835516036149c6cdb30c98c30e5a6da3a115b7185590f15d1":true,"98f4537c69682c9ad2bdba8d6417d6c0361a36664c5885308f5f4fdd8ddc7059":true,"2beac4f0a1f1ffcb0002906b91b26e17d4e4463673ccbd415aaaf412494bd1d8":true,"1ba3d0d92e3fd439a2453c661bbb4d55d02718e7a50b74067c3edcc63286cfc3":true,"61f3195215304633fbd25a38ef828b8dc92c46993cde8b50b7943a87d34e9626":true,"a4007eb1dc74a89d8ce81bb3ded187537ddc98a739495367a945a4abebd65367":true,"941ca5848e91431b0a34565cb9a88673750973612be1484e2e5077c6fddfaf23":true,"3c3099ded4c6b03a4af7e26cb0be735f13deb2cd97f14b4fb611cac9af814900":true,"922860ac681447b35ba0590bc0e46f686958e677078db6a2d779cf3d24eb3459":true,"05d35cc0e1c42632d7e418de3c61242ef20d5102e9ef8c26180965ddf82cf400":true,"1362c6e7968f21d0f60358e3efdc13eba542a5185acfd32bc81dded4d5492cb2":true,"5ea90b4f0ed89f7ff94cc57acc2d93b7b373884712c7cffc38846dfd8594807f":true,"bd0a3562136c0ed7eff8f50b0c6a472d7108b8052e884713e887d4b869d4fd42":true,"cf166d232fc9e1636c1d7b207f6818da17594b32f5599af294a040d8477f510f":true,"292285bbaf810a74152be667b00e7964e23425956b8f3645041f7729047048a4":true,"687d4df60098cef9d680cc6d9c80987507f54d31e505e812b86d13e1a8b98702":true,"6f58bd15c33d525f07ac620e4f2c6dfdc0d4005c74afa6186d56554f7e229f2d":true,"6b41b27cfa8e7d25a1853196e09701e7d56a187c62961fbcc121694d76695318":true,"a0cd91dfe7701156172144916a1851b0974191f03fb5f36a9ce6009e534b3674":true,"564cacbe88c1b522ecc4ecfcdc2764bcaaf3892cb485c348c155d9536eee6aa6":true,"d9abfd81828afe2ceabbf6fd8d099842cb2e11a656fe3b71aa5359a46dfa17a6":true,"7ce6bae282a421468f0c44887aec84f992372031ed3d780b38ac78a492f57edb":true,"557bcbaf886b41b1d78f7093456658e3b3d212f63a2ea3fef3cbc662b03688de":true,"9a0a485100ad7999259e62dda3eecb9f5fb29b151bba72749f220805ea9745e7":true,"cd75dcb9a349feabec3e71a8b2ce13a64d479aef46e962652efc8c4180c724e7":true,"12ff8ed70200f37fc7baca6751757f4bd4aafe5935a7c077ad837f814f93b498":true,"4ff3b6422a9616f06bb8268ac8fd7efaea5fa9e305ad41c65fd5e718dedbdc69":true,"7b2d3354edb3fb1869e786ed79903ceeabf78bd969692b4023c57bc823017487":true,"6f8c146035eacbb12c8e1e15b286feabe5ffb1dd58283df31eb2151bd76b70bc":true,"0275c1450b9a0b2f5a5b83d57ba83f600f55ddbad6f5445e342f25b19c4af627":true,"c70ca637feb07f9d3060b130254719f3b43fc7cf91673c1b97006b9033ee5d41":true,"1fc7502fe634ea48f314d369cdde84b27480956bc3528dd55fea3dfa77c465c7":true,"c5919505a7c2e0513c39bbb13db77cac7e880acf1d5ed43cb01d5b6d23550f94":true,"ed7bd936666e90db9d72454efc77c7dec9dca11d38edc80dd92eded2ca947eb0":true,"72532079d687c4daf2b61f66f7675ca974160711df37d596e98765c688dc24a1":true,"18c5a3be5175e7804b10002801fbe406b11259b05442a3a6dbf4b2f8b3094b41":true,"0314ad593c4018301867e3bd9eeba2f86134bcd5343cb95c9d2ea555ebb2e764":true,"3a5cf2408f0c270ce87df97e6b077c723da4e9df30ea7fd3d94f24dc37d12096":true,"515858a60c663456d3560f5fcc99b0c3bd3655cb981465e51245b226c78be286":true,"1fad4881789cb76f897663cb1a40347a1d8d1a1d9689630b61526a75bf6f63c2":true,"91fac778d3913e44bf67f98ab8360b11c1f9cecd13c1dbda950a797a58d490d0":true,"9f92e9a97967de64a8fc54aa22326d31fadef5b535a0ee99898b905bbe9af5df":true,"bf98464b8c00c1fdd011cffeb6cd990ae2eaebff7d9a9e577f3bb3b3859f712d":true,"f4f0f4b2ac4a079ac7c5628716ed2dbcfbc86629903e8a021efc96d5cc6aecd1":true,"dbab0d129553ed510b21ae83db22cd0545ec0366de4a0c189313ba0e2fe77e25":true,"e19e8000134a208389b40cddbbf59023fd7c673c41c677d3c3df1708f51c7a3e":true,"ea548309d3eaa019ff7165dd947e34eb5f697b5083c156bd64b282e728504a53":true,"2e43c05a8451587ad33899fe993de1ed9c91869df0baa6bda9e62b9671fc9f2a":true,"8208f584d12d7567b8933e1883cb6d08c09dfb1c643d026fe31d41f26ba7bf24":true,"8be051e9c21bd29cdba6c8888718becac17e6a73bc23d6ee0abda50e986dd712":true,"0137a5d3d2d9ae07b46898124124bbf288cfdf9c9c1de62ae6344971d6b07d58":true,"f2e4a55db3d94378bd5cb76f631374983bee1f7dff0196a109d3a2eb425b4385":true,"5301bb27166dcf14f7617010176df7dfd918dccd1fd80d97ae2f5348ea4e33ff":true,"b16ae87b3a09ae329eb611417595bdb05f56057918b9bf2d0d9c3a82c590127b":true,"3d0449c100430be445b88802d936e79757adfb612d88c94d4784d4367a439aa3":true,"7aa79e9179caa831c0bd04cda91dee92889113099355cf3212aa23548e4a114c":true,"60b3c47f2ef7edf474ca09f3674b26a98c448df95777c668259b9985c2fa758f":true,"81b6d8febe238b9e2e3adea4b8e823aa7568f3957e6b883cec03dc3e66f506fd":true,"5b1793824262244b14081cb1707a29fb60f501b4665061a2fbdd0803175fe075":true,"ee403386fff76ce37ff4015f3f15c9bd4e7041f14f2b0e455a3b8e909e72d9b1":true,"0c76dea9dc09b89c8b8962b5516e71c0d173e42618b6fa6dbc81198721aae6fc":true,"4f6211eda2d1943ea910d7410292bd5ea2006a9956d995633e1a328f7d5f4396":true,"76c5b12face1f94e14dc4cb0b5ef282420d720a99a28e84b5456bba781de96af":true,"efc59a6533656dcb1a9f8da0a9b1157c2b94658f61417897362afb8ee5741e09":true,"efd49700500d98af66f76f020a4a7fa7a9533b62bc63c1137a3e4122f7d8b409":true,"d8f7bba9cd5963fc7dc9461f510effdb816c528affa2e7679cc76fc970bbfd4b":true,"6074a492407c64353ea2b55778b4f05e3a95db70a98abea47f49ad4bdad2ead4":true,"18951d159066359def9071e33a359bb10301ecd84acaa1f0f94575d0125736a8":true,"38147e48df9dd4612d9c32700a5a643d9be29ad6c42e14449a8d269e4380ec63":true,"be073aed2ddbcb171375528992c0c7e236944f305e7ad20230f6c0ebfeb1083b":true,"bf3fd04b67fdf4942cafb0580571bf2c16d541decd9d58eaf131e833fbc39ae7":true,"774c1d18f9317b94e1e8d76630a1ba4844f8acb0198931643b309ca8f2f76773":true,"4484202df03db094a2051aa0efc97ab7a3d92b5698dc34b95718d6f8d4ebb509":true,"6459f2700c96a6869eea93c50ab3f486d1b37950470b6faf66d89f3e98bd5a4b":true,"e789b16787f63a4a7d5cc7b7e2004cc3ce4734a4f08f3bb1a18281bb2b88a244":true,"55e68be21043b37d09dfa752e6c92d0e5c25565f09ebcb29b90714cee32c2731":true,"ff984263e384751f5413e9330bf0c83bb0cdc624882b3affca7ba4a7f2a62778":true,"c15edff73df0a7bc1e52f8d8291cea3171d384ea39518a40ca8960d22399023d":true,"0c144f5838509f422155659b2ad9f3a13219f2b1c73f58d6a726da37684d9e28":true,"d7d6cc70030eff5459b09dd74b809b1a986f3b7b756bbe7954970108ab26413c":true,"1799ce396e213bb25ce850ef4660d76b82c09b4ab012c754bf56fb17279f2c5f":true,"062ed4d712d8350468ede1bf864628ab8ce544c449b0c78fffd3fbb9b1ecaef1":true,"3b31cae84cfc74c0ce705ae852f468526a57796d80ed50cedeb608b9a2fc07c9":true,"601f0e18a3599316658313c0349c5e4c2c7afe7a18653139a73a7be369cd3a5c":true,"f8a6ee622e53d9ccda21118192dcfae6967729df4541a6e4b13e81ba8b33cdff":true,"b17decb5d705acc22edfde2864d969048b08f790c3335450137c289b0723744a":true,"6ce3377d0eabce94820a774d2b07413f9b7f32096c2348431044c2e5aed5a37e":true,"1c85379e2c3a4d1bbac78ccd4d4f02e21e9d74af2c592c484a093c3aecbf3721":true,"ad3671468eaabbb8a1c469b57623fbaa9c2a6519b9f14b02fa138633c04be5e5":true,"b7ab0c61da1f84e2760e2814de089e7e66dbd7601f23cd7a3fbb91cd521d57c2":true,"7c976bb4273416398789c8cef487a1b58acbbf2090c8c66db693c0747dab07b1":true,"1e335a96e363de90a7e69d631a118df6a4748ea0f9e5d2d88862cac2db6e3a53":true,"5588e274f3fe3285844c17e00444d17aa739c93ac0e9b23475bcf8cbda09b57b":true,"839822f7856e62da3af2afa61e956f2d1b0179fb6db15015547a97be39955d34":true,"68f491094517994f503a01f7740c9df5cb55c6d8e0a7a788eef4a65a1a71783d":true,"0c0d72f0f041f0d9c6f113315022e376a4c32b27b51cc1b34161ef1a7d3ca4cb":true,"4ba5ac1b8d4b993c276ca2961f9b0971b02d0abd896e0ee9283b183c8cb75d9b":true,"9fe4b3e3e36a068485827c11be005b47f14136864fa32e547c9a18ae0ee8d98c":true,"02e166c895f08323fd259cb1dbf625b4d548ecc03ae52a89ca582c14c0f208ea":true,"80cc7956ea888b944fd3f69b57879c69d79191ae77efef0303033e7280d2b8d8":true,"67a82b0001acf3044a5210bdcc356c3e3a329fa30cf60e422c1f1642d42fba25":true,"d4c81765a4ed8cea568736e0185d7e93feca6e1c68ab71cd22b396504d4906b0":true,"925d49a271a7603b1c6b3eb4888e9cd66ff7b3f3072142c89e27ac54b4ad8f42":true,"2f74cbddc4d1c058841328a0f5357b86a79576dcd066a915d880e557ff399504":true,"185726294db68ddd1b5547e3d7cf104622bbfe3117bcd996c5b3505bc0bb198c":true,"3aac975c0fc27085b7055fc8a10d54f343dbc06842e2d790209309e9877f38e5":true,"bbc0cf229a4717ca8691e57fe2b250a45704ad0bfeeffe75607f03b2a8cdf081":true,"22ca0ddb866ad54cd06ba19ebc2e4f7c6c0209ef2a935f896d771f6784dbeee9":true,"e06c3cbd7376c0203ad3ce049f82525ec40c31f441f97c52e7c2b9927e4aaa4a":true,"48b600ed23d94abc25488bee1b1670031b44156fdb10fbfd970907ecb5ce3f65":true,"ab31848681f48df4726d91ba34a994a777edb6670d724e133003bc0cddee1bcf":true,"269699e4df0cd5323f420a8c3008388cfa9c6221f536c3feef157101fbed2662":true,"bbdc1b4e2e951d1cc61b49ef3637b8ecb1f48fd67facf207cc92fe2eda24109e":true,"0e40700957d3e5a02b33e8f827638b1acc41c0bdbf1550292e85bf25c019fc63":true,"410db3a275c1eeec6203a34492820cee2115749698457f285f1e6593a14d5270":true,"a39dffc03f0df463ace04765cff29fad8d7123619d70a9c8e38952ecd022cc73":true,"aa5b17833741322539162ab52f4dc55d0121a24f793bcb05698e6375ba5642fd":true,"252d552b57dfaa130f6d11e570e2fcf48dff843c12ee80cf85af74c5a07702ea":true,"1a9a1923da616cf530bca13e6fabff87d4a3a8c138082972f100d4bacab49b4f":true,"3a12362b243cfed416ca8dfdf4449709146aa8b0f978d4eebbc71cde9661ff89":true,"08847d0df790a1120a9f60f6453c470cdbe48ad483faee7bbc53ac4c690972a3":true,"43ff7f9af10710fa6599512926ae4fc7998a68565775e33db824020dfbde34b3":true,"1850d6432538a59fd9a77c0aff6d303ec901db100d0a164cf54c79ef6de067fc":true,"e9c8d8da12e664e63f1e3d6dd88b45531bd5ac1da3a2a36d77b2b6a47c40dd2e":true,"71fe218081d654e3a70566a6c324abf328ffa38a62df4b2c6a983b4160cbc735":true,"0442cf2effe2b1302a5afde7793146c15d8cac06474ee8b832ef1dec2f66e47d":true,"6562a9b57f0898690f1843e542098c7e9c3cbe653c60f3bea4fff9708cba1ce0":true,"9f044749329b0ef3482cae591c26f808b2287a5e5335a7755bcdac96c4da6fc1":true,"dbe75a1ca415330f557320c220aad3da39bb59147239ed73169951163f593aa2":true,"9c088021d16fec9626f50fa90887e3e3017c1124199eef17d98ca77a38320ed1":true,"4404edcff0d58ad5372b37695fc8657fdad8ac944681ad8f7d418a16638032e7":true,"8b71a6a54190f62c6e50b28f1ec7afde0fdeb323ee548e4b788d450cd7851700":true,"474625a8af70cedd0b57ad14e0d9f10e0599e4375f47fc476a0ccfe9d8d8bd89":true,"3cbf447a767b44a7889e137041421f1172e6f2af3a17da829aa71a550f100fd3":true,"32e6e3d213c0ee7580ebf03e9ff1d51e1f3c530f2617dbb4dc7c691b076a14a0":true,"dc99cacbe28f702e1ed607a1e22ead61f3322b03de545b6351d408f6dbbc912b":true,"6cc6c2ddc3558276270d09bb127ebcfbe56f6680c25f0d94b8b32e10ce70d634":true,"2b85745ac621b0c9b027d6cd2b756709645f5a7d967d929b7b9b0c8a52280a3b":true,"12eaf701a80d8e01760bb45ac7ff89bbc6b96971482f077fdee1eabc4a5d8963":true,"3ae9a0f2bb4ab19fb358c418dcf10e8dea7a4733a5d4b4d8984dfe08876a8598":true,"24ab70d1dc3d8f81a42c0ec6c57906986b07ebef17f32ac04d91ca4c8d24ce5f":true,"4559e6e201ee919cc40810faa64ac0cdbc8b97f14c5120e1f54992305a306bcd":true,"043f5385341b4888ec1cf0cd5ed6b64c30ba8168fad2e2a9c965499c464a1077":true,"51cc4a8be5afb10d94eb35f4dd6eb496f9d4a3f5ff2cc6aa71384a5833c77a85":true,"30ffe6d4f68a3ab25e953a213859a214db9b1f390af25c3e36177dc67a69139a":true,"5bd3e038078ba521fa4210ddd0f4bec2fec4d1c3aeda5625bed2eaf6d069abf0":true,"83b646992149ccbdaad8da470ad14039646c52247e5bf190b9619de74b3b3cc0":true,"0aa2a1a967ce347d079255fffbaea65579a30cf65caf8511f20e5d377a02e3c5":true,"96cf63a8f6fe1fdac87b6362cd52b60561ed85ffbc4d0ad8a2dd4f9ef6dbe9ff":true,"b52e8b310bf3c16e8b5cf4663bda232340fc4f55f9178023535f903130fd1c7d":true,"d1ad8fa3599d3bcd14d0301bac45e34172ff91f31ce34d695fc68930546db5ab":true,"0930e7c91c428aaa5cd1ec7d863cd3cfe1179ead6a9b55b19602aa5193611508":true,"c5261ba70525f1cd86fdec0e8c99dccf32d29a2fa752a279961ad6888b7c2c1f":true,"b10b20e487e6acf9e996f81efb0199a2272a929fef933700a28ebac220e82d0c":true,"9ddedc1f9f558c15b086b07a16bd70ba0ff0573b9210260474060cd5b76e73a6":true,"91ebe280c790a64aed2847703949f0497f5fed6c5357c91428c711bc89a31782":true,"b56ef19b9e4e04cbf5429d5c0d19de6257d842d0399b8a5616d59a32470c45e7":true,"57944723be3d76cfa00ffabcd24cb9e403126f7214eaf669fbf23d262b49402f":true,"ddf3588d7def8c0955141a4ef88472555ace09bd0eb7b3046801c04b82490062":true,"5b076afb87b719366b5c40a000f0fadb8d2006c11c2b51f7ecde8875925ab674":true,"4854c07eb05a94521b043943a0811b025539023b96d52070a3bcbef1e8a0904b":true,"9d438f70d6cf2abc4c55a1109d2c95092020652bfe179b7e3dbbd6646fefc6d8":true,"2c96b97a72ada4dd6b5926f285f1cefa7be2bf6871e7cc847dcacf763b0869e0":true,"6cf1096b2d4c59dd17075490d13093d0faab74d41570c24777603626a7b777e1":true,"ee56c9048357390ab8b155fc334afed227c0ab46c04c3a26f58eb8ae1f34acb0":true,"56cff9aa75407f08cc1934f0f2b27e1cdb6f77ff0bc16d22f9af67c1bfa545d1":true,"d24bc688b3d1d9d4e4f67313dd8e58c358f9c574334941433509e9a04c0f578a":true,"607edcf586c2377cb0ad8e460a3b9a78b5b9682fbd800aa1207aa1013246bf67":true,"a5efb71ba20ebc81e1d93078c5e95bd7886d26316459a8ee4fa328a1349915e4":true,"ca3c3219a1107648718149805b042c62159b409b83abb292abec6bf714807fea":true,"3df63f9b0a867da6f8aa4b98f07f50e691ea37772e70e96c36d6cd9a41d33663":true,"ac37fce7888c13a71691efcb9319e7679b9cc418a9d7fb94effccf0b5dee8aae":true,"97206dca9e8500c065406a7a2dc1446b98898799157772bc48c522a90654998b":true,"e768835751cb184c752a0c14b1ac7d4e1019f26a58bbbac27a956f0692d236b8":true,"2b6e93ce683621e2f27bc3182ffe1d1282db1cf64aa21da61489c6ce836903f6":true,"ea07f38e8e9a5e3dabc94397cbf63f10aea53fa88e7d2f9b8924d61e94b64a2c":true,"fbdd12083b23c8948cc066f99a0c5c8be9af313580a510f744e89fd2e8768df0":true,"ef2acc6987de4462271469f3e66203e62ea04f18f22951e2278044dc91ec98a1":true,"6609184c6d3fd15b39d209225c3bf718a6865828c913042b2ba52ddf90637ad0":true,"434504ed5cc7ed9b5dec9c4ece95a86e63b3779463f26ec960cea81161046341":true,"2a10761a10bb56108f2d65d09d5b87c253c664597b2dfdcfb58a79da35202edc":true,"5fd24611688a639ff891f888b9529a4851f11ab2c7a1f174167cbcb91c932f5e":true,"1dad840e1628f50a2009b2027d2a322c8642b1cd9ad06cd5fc0f4f47896f9021":true,"3656902d65d4d5d17e546151db412dac1ad888b6fab63925daa15a35bd4b6e99":true,"d0e6cba7f5dd7d79cc8fdd399f4f733b3ab58f82df7a884b9d13135a61867f8a":true,"9d2e0e2fab82801909695c64f7d60edf8125c5be82493026d1973f9ed1d16906":true,"ac27f90823267e974df98f272f121c3c0eecf32cd9ebde6e44e49b748b5f50fc":true,"cace7733e003c338c929ca469e18e663c0fb8972351942bb54c070e4dca0e969":true,"cae7ac7ad60fe71261f269baa12cddb09186416086f3e9722164e47de45bd1e2":true,"fa075442e63a7bdfa042867fe5424b29013bc52c8a0759af42927eba16e6badb":true,"bc68d4c2b3f2d49bbb09d9aa62ab36fafe65be83255b66c85c9df96321d5e060":true,"eb8b9b8b3d21c933a55558ccf5eb635657d0173f9aa2e15d5e1495df301865a6":true,"669b06a3e6f7b0f07a343bfcee1c12e066a86c5913c7ecc8ee0b164cff8d6e15":true,"a22174bbf636f1b158769234b4a902877278f2cefa921a777d7143164fe65715":true,"09d5ad053978696c06bc6bd5fe2d659fe7e76fbe1d90151c7d6d7e22f4861ff3":true,"aaee1ecb52c85459f4c803779371c4bccdf64dec56d6dbdd57e682d3fa1e8a45":true,"ffe5460fdc8c3a8149f6b6c2e4c0f5e2b3110efd86ba30cf165120a839f20223":true,"c90e50687bbbc704cc7d08b5daae61b3750e683d753a26ef1eba3163fab847fa":true,"7858c209a313c6cafff925ae1ea03ec1d20e2e280c816a670f23234d79c920d5":true,"d83f07392d4fcfbca191c9250dbc4a1934143f3402fd79631de4995032485c74":true,"1b1d1b7b4a304824d5a9c5a9af47ef13e666c91e51193bf1cf69bef32e458f97":true,"c49da52dcf641fee7cc596a4d7e60f7fe06a1e000e74ed4810e8cf91d3ccc8ac":true,"fb757468be242c894ab9ee008d243b23ccb345e4dbb6af7b1e0bd65812ca99c7":true,"881c9a0e8a2c32be33e5c74f0cafd82d472b723a718a1858113a94163e86c0e0":true,"b5428a9f3c57b6caaa66043f1639ee925cb816265ca48cada7628f48c7dfeed0":true,"b0b29791a7f86116883db0d251d0b364ae1eccd591cf43563f3d5d8035bc2e77":true}
static var _spare:=""
## Decode on the CPU. Only the presentation thread may publish textures or
## retain decoded images. Speculation never changes an admission decision.
const Data := preload("res://fast/data.gd")
const MIB := 1048576
const CPU_LIMIT := 64 * MIB
const WIRE_LIMIT := 12 * MIB
static var _table := Data.table("art")
static var _running := {}
static var _guards := {}
static var _published := {}
static var _upload_lock:=Mutex.new()
static var _resident := {}
static var _wire := {}
static var _scaled := {}
static var _scaled_size := 0
static var resizes := {"made":0,"reused":0,"peak":0}
static var _ram := 0
static var _bytes := 0
static var _budget := 0
static var _capture := OS.has_environment("WINGLESS_CAPTURE_MANAGED")
static var _packet_workers:=_packet_limit()


static func _packet_limit()->int:
	if not OS.has_environment("WINGLESS_CAPTURE_MANAGED"):return 8
	var lanes:=OS.get_environment("WINGLESS_CAPTURE_LANES").to_int()
	if lanes<1 or lanes>8:return 1
	# Offline captures also encode RGB video. Reserve worker capacity for
	# the other instances instead of asking each one for a full-image pool.
	return clampi(floori(float(OS.get_processor_count())/lanes)-1,1,6)


static var _stats := {"requested":0, "hits":0, "async_hits":0, "decoded":0, "started":0, "peak":0,"reused_bases":0}


static func info(path: String) -> Array:
	if not path.ends_with(".png") or path.length() < 80:
		return []
	var key := path.get_file().get_basename()
	var row: Array = _table.get(key, [])
	if row.is_empty():
		return []
	var subdir := "/portrait-reuse/" if row[8] == 2 else ("/gallery-catalog/" if row[8] == 1 else "/image-library/")
	return row if path.ends_with(subdir + "objects/" + key.left(2) + "/" + key + ".png") else []


static func _parent(path: String, key: String) -> String:
	return path.get_base_dir().get_base_dir().path_join(key.left(2)).path_join(key + ".png")


static func _packed(path: String,entry:Array=[]) -> String:
	var row:Array=info(path) if entry.is_empty() else entry
	return path.get_basename() + (".wfi" if row.size()==10 else ".webp")


static func exists(path: String) -> bool:
	if path.ends_with(".ogg"):return FastSound.exists(path)
	var row := info(path)
	if row.is_empty():
		return FastArchive.file_exists(path)
	return FileAccess.file_exists(_packed(path,row)) and (row[6] == "" or FileAccess.file_exists(_packed(_parent(path, row[6]))))


static func _wire_bytes(path: String, row: Array, fresh := false) -> PackedByteArray:
	var main := Thread.is_main_thread()
	if main and not fresh and _wire.has(path):
		return _wire[path]
	var bytes := Data.bounded(_packed(path,row), row[4], row[5])
	if main:
		if _wire.has(path):
			_bytes -= _wire[path].size()
			_wire.erase(path)
		if bytes.size() > 0 and bytes.size() <= WIRE_LIMIT:
			while not _wire.is_empty() and (_wire.size() >= 10 or _bytes + bytes.size() > WIRE_LIMIT):
				var first: String = _wire.keys()[0]
				_bytes -= _wire[first].size()
				_wire.erase(first)
			_wire[path] = bytes
			_bytes += bytes.size()
	return bytes


static func verified(path: String, row: Array, fresh := false) -> bool:
	if not fresh and Thread.is_main_thread() and _guards.has(path):fresh=true
	# A worker can already have verified the complete patch and its parent.
	# Avoid a second synchronous disk pass on the main thread. Explicit fresh
	# checks (especially restore, gallery and diagnostics) never use this path.
	if not fresh and Thread.is_main_thread() and not row.is_empty() and is_same(row, info(path)):
		if _running.has(path):
			_join(path, true)
		if _resident.has(path):
			return true
	if row.is_empty() or _wire_bytes(path, row, fresh).is_empty():
		return false
	if row[6] == "":
		return true
	var base := _parent(path, row[6])
	var original := info(base)
	return not original.is_empty() and original[6] == "" and original[1] == row[1] and original[2] == row[2] \
		and original[3] == row[3] and not _wire_bytes(base, original, fresh).is_empty()


static func source_sha(path: String) -> String:
	if path.ends_with(".ogg"):return FastSound.hash_file(path)
	var row := info(path)
	if row.is_empty():
		return FastArchive.get_sha256(path)
	return path.get_file().get_basename() if verified(path, row, true) else ""


static func _leaf(path: String, row: Array, demand:Demand=null) -> Image:
	if demand!=null and demand.leaf==path and not demand.pending.is_empty() and Thread.is_main_thread():
		return Scanlines.assemble(demand.pending,demand.first,_packet_workers)
	var buf := _wire_bytes(path, row)
	if row.size()==10:
		var layout:Array=row[9]
		if layout.size()!=3 or buf.size()<20 or int(layout[2])!=buf.decode_u16(10):return null
		var extent:=Vector2i(int(layout[0]),int(layout[1]))
		return Scanlines.decode(buf,extent,4 if row[3] else 3,true,_packet_workers,demand,path)
	var im := Image.new()
	if buf.is_empty() or im.load_webp_from_buffer(buf) != OK or im.is_empty():
		return null
	var format := Image.FORMAT_RGBA8 if row[3] else Image.FORMAT_RGB8
	if im.get_format() != format:
		im.convert(format)
	return im


static func _retain(path: String, im: Image, speculative: bool) -> void:
	if not Thread.is_main_thread() or im == null or _resident.has(path):
		return
	var count := im.get_data_size()
	var limit := CPU_LIMIT / 2 if _capture else CPU_LIMIT
	if count > limit:
		return
	while not _resident.is_empty() and (_resident.size() >= 16 or count + _ram > limit):
		var first: String = _resident.keys()[0]
		_ram -= _resident[first][0].get_data_size()
		_resident.erase(first)
	_resident[path] = [im, speculative]
	_ram += count
	_stats.peak = maxi(_stats.peak, _ram)


static func _copy(im: Image) -> Image:
	# Consumers convert and patch images in place. Never return the retained
	# Image object itself. Godot shares the packed data until it is changed.
	return Image.create_from_data(im.get_width(), im.get_height(), false, im.get_format(), im.get_data())


static func cached_image(path: String) -> Image:
	if not path.is_empty() and Thread.is_main_thread() and _resident.has(path):
		return _copy(_resident[path][0])
	return null


## Back/front pages often share a background at exactly the same raster.
## Store only bilinear results for the current CPU image, before opacity,
## composition and effects. A different crop, frame or raster has a new key.
static func resize_for_page(image: Image, extent: Vector2i) -> Image:
	var size:=extent.x*extent.y*4
	var limit:=(8 if _capture else 18)*MIB
	if not Thread.is_main_thread() or size<512*1024 or size>limit or image.has_mipmaps() or image.get_format()!=Image.FORMAT_RGBA8:
		return preload("res://fast/scale.gd").resize(image,extent)
	var digest:=Data.sha(image.get_data())
	var key:=str(image.get_width(),"/",image.get_height(),"/",extent.x,"/",extent.y,"/",digest)
	if not digest.is_empty() and _scaled.has(key):
		var loaded:Image=_scaled[key]
		_scaled.erase(key)
		_scaled[key]=loaded
		resizes.reused+=1
		return _copy(loaded)
	image=preload("res://fast/scale.gd").resize(image,extent)
	resizes.made+=1
	if digest.is_empty() or image.get_size()!=extent:return image
	while not _scaled.is_empty() and (_scaled_size+size>limit or _scaled.size()>=5):
		var first:String=_scaled.keys()[0]
		_scaled_size-=_scaled[first].get_data_size()
		_scaled.erase(first)
	_scaled[key]=_copy(image)
	_scaled_size+=size
	resizes.peak=maxi(resizes.peak,_scaled_size)
	return image


## An uploaded ImageTexture can otherwise force a synchronous GPU download
## a moment later for page transitions or a foreground crop. Keep only weak
## texture links, using the same byte-capped CPU image pool for pixel data.
static func published(tex: ImageTexture, im:Image, path: String = "") -> void:
	if not Thread.is_main_thread() or tex==null:
		return
	var id:=tex.get_instance_id()
	# The same ImageTexture may have been updated, or its token may
	# already have fallen out of the short table. Replace the CPU image
	# even if a one-shot invalidation ran between the two uploads.
	_unpublished(id)
	if im==null or im.has_mipmaps() or im.is_compressed() or im.get_size()!=Vector2i(tex.get_size()):return
	if not _resident.has(path) or _resident[path][0].get_format()!=im.get_format() or _resident[path][0].get_size()!=im.get_size() or _resident[path][0].get_data()!=im.get_data():
		path="upload:"+str(id)
		_retain(path,_copy(im),false)
	if not _resident.has(path):
		return
	var callback:=_unpublished.bind(id)
	if not tex.changed.is_connected(callback) and tex.changed.connect(callback,CONNECT_ONE_SHOT)!=OK:return
	_upload_lock.lock()
	if _published.size()>=64:
		_published.erase(_published.keys()[0])
	_published[id]=[weakref(tex),path,_resident[path][0].get_instance_id()]
	_upload_lock.unlock()


static func _unpublished(id: int) -> void:
	_upload_lock.lock()
	_published.erase(id)
	_upload_lock.unlock()
	# Signal emission can originate off-thread. Only the main thread
	# owns the byte counts and LRU. An evicted token alone denies access.
	if not Thread.is_main_thread():return
	var key:="upload:"+str(id)
	if _resident.has(key):
		_ram-=_resident[key][0].get_data_size()
		_resident.erase(key)


static func upload_token(texture:Texture2D)->Array:
	if not texture is ImageTexture or not Thread.is_main_thread():return []
	_upload_lock.lock()
	var pair:Array=_published.get(texture.get_instance_id(),[])
	_upload_lock.unlock()
	return pair if pair.size()==3 and pair[0].get_ref()==texture else []


## Refresh only the exact live upload. Never reconstruct, retain a new
## object or reset the speculative flag on the strength of a prediction.
static func touch_picture(texture: Texture2D) -> bool:
	if not texture is ImageTexture or not Thread.is_main_thread():return false
	var token:=upload_token(texture)
	if token.is_empty() or not _resident.has(token[1]) or _guards.has(token[1]):return false
	var entry:Array=_resident[token[1]]
	if entry[0].get_instance_id()!=token[2] or Vector2(entry[0].get_size())!=texture.get_size():return false
	_resident.erase(token[1])
	_resident[token[1]]=entry
	return true


static func pixels(texture: Texture2D) -> Image:
	if texture is ImageTexture and Thread.is_main_thread():
		var pair:=upload_token(texture)
		if not pair.is_empty() and _resident.has(pair[1]):
			var image:Image=_resident[pair[1]][0]
			if image.get_instance_id()==pair[2] and Vector2(image.get_size())==texture.get_size():
				return _copy(image)
	return texture.get_image() if texture != null else null


static func _decode(path: String, row: Array, prepared: Image = null, demand:Demand=null) -> Image:
	var patch:Image=demand.patch if demand!=null and demand.patch!=null else _leaf(path,row,demand)
	if patch == null:
		return null
	var target := Vector2i(int(row[1]), int(row[2]))
	if row[6] == "":
		return patch if patch.get_size() == target else null
	var base := _parent(path, row[6])
	var prior := info(base)
	if prior.is_empty() or prior[6] != "" or prior[3] != row[3] or prior[1] != row[1] or prior[2] != row[2]:
		return null
	var reused := Thread.is_main_thread() and _resident.has(base)
	if demand!=null and not Thread.is_main_thread():demand.patch=patch
	var original:Image=prepared if prepared!=null else (_resident[base][0] if reused else _leaf(base,prior,demand))
	if demand!=null and demand.pending.is_empty():demand.patch=null
	if original == null or original.get_size() != target:
		return null
	var main := Thread.is_main_thread()
	if main and not reused:
		_retain(base, original, false)
	var image := _copy(original) if main else original
	var slots: Array = row[7]
	if slots.is_empty() or slots.size() % 6 != 0:
		return null
	for i in range(0, slots.size(), 6):
		var box := Rect2i(int(slots[i]), int(slots[i+1]), int(slots[i+2]), int(slots[i+3]))
		var offset := Vector2i(int(slots[i+4]), int(slots[i+5]))
		if not Rect2i(Vector2i.ZERO, patch.get_size()).encloses(box) or not Rect2i(Vector2i.ZERO, target).encloses(Rect2i(offset, box.size)):
			return null
		image.blit_rect(patch, box, offset)
	return image


static func decode(path: String) -> Image:
	var row := info(path)
	if row.is_empty():
		return Image.load_from_file(path)
	if not Thread.is_main_thread():
		return _decode(path, row)
	_stats.requested += 1
	if _running.has(path):
		_join(path, true)
	if _resident.has(path):
		var pair: Array = _resident[path]
		_stats.hits += 1
		if pair[1]:
			_stats.async_hits += 1
			pair[1] = false
		_resident.erase(path)
		_resident[path] = pair
		return _copy(pair[0])
	if row[6]!="":
		var base:=_parent(path,row[6])
		if _running.has(base) and not _resident.has(base):
			_join(base,true)
			_stats["joined_parent"]=_stats.get("joined_parent",0)+1
	var result := _decode(path, row)
	if result == null:
		return null
	_stats.decoded += 1
	_retain(path, result, false)
	return _copy(result) if _resident.has(path) else result


class DecodeTask extends RefCounted:
	var parent:=""
	var demand:=Demand.new()
	var id := -1
	var cost := 0
	var image: Image
	var prepared: Image
	var path: String
	var row: Array


static func _work(task: DecodeTask) -> void:
	if not task.parent.is_empty():
		# This is only the patch. Never publish an incomplete image.
		task.demand.patch=_leaf(task.path,task.row,task.demand)
		return
	task.image = _decode(task.path,task.row,task.prepared,task.demand)
	if task.demand.pending.is_empty():task.prepared=null


static func _join(path:String,use:bool,background:=false)->void:
	var task: DecodeTask = _running[path]
	if use and _packet_workers>1:task.demand.request()
	if use and not task.parent.is_empty() and _running.has(task.parent):
		_join(task.parent,true)
	var result := WorkerThreadPool.wait_for_task_completion(task.id)
	if path==_spare:_spare=""
	if use and result==OK and not task.parent.is_empty():
		if _resident.has(task.parent) and (task.demand.patch!=null or not task.demand.pending.is_empty()):
			if background and task.demand.patch!=null and task.demand.pending.is_empty():
				# Nothing is requesting these pixels yet. Hand a private copy
				# and an already-decoded patch back to an idle worker.
				task.prepared=cached_image(task.parent)
				if task.prepared!=null:
					task.parent=""
					var merge:=WorkerThreadPool.add_task(_work.bind(task),false,"Assemble next picture")
					if merge>=0:
						task.id=merge
						_stats["offscreen"]=_stats.get("offscreen",0)+1
						return
					task.prepared=null
			task.image=_decode(task.path,task.row,null,task.demand)
			if task.image!=null:_stats["paired"]=_stats.get("paired",0)+1
	elif use and result==OK and task.image==null and not task.demand.pending.is_empty():
		_stats["promoted"]=_stats.get("promoted",0)+1
		_stats["retained_bands"]=_stats.get("retained_bands",0)+task.demand.first
		task.image=_decode(task.path,task.row,task.prepared,task.demand)
	task.prepared=null
	_running.erase(path)
	_budget -= task.cost
	if use and result == OK and task.image != null:
		_retain(task.path, task.image, true)


static func poll() -> void:
	if not Thread.is_main_thread() or _running.is_empty():
		return
	for path: String in _running.keys():
		if not _running.has(path):continue
		var task:DecodeTask=_running[path]
		if not task.parent.is_empty() and _running.has(task.parent) and not WorkerThreadPool.is_task_completed(_running[task.parent].id):continue
		if WorkerThreadPool.is_task_completed(task.id):
			_join(path,true,true)


# Gallery and chapter lookahead can run without a Presentation owner.
# Join even completed tasks before the engine destroys the worker pool.
static func _watch_shutdown() -> bool:
	var tree := Engine.get_main_loop() as SceneTree
	if tree == null or not is_instance_valid(tree.root) or not tree.root.is_inside_tree():
		return false
	var closing := tree.root.tree_exiting
	return closing.is_connected(release) or closing.connect(release, CONNECT_ONE_SHOT) == OK


static func warm(path: String, batch := false) -> bool:
	if not Thread.is_main_thread() or OS.has_feature("nothreads") or OS.get_processor_count() < 3:
		return false
	if _running.has(path) or _resident.has(path):
		return false
	var row := info(path)
	if row.is_empty() or (int(row[4]) < 24576 and row[6] == ""):
		return false
	var cost := int(row[1]) * int(row[2]) * 4
	var workers:=1 if _capture else 2
	var ceiling:=20 if _capture else 36
	if batch:
		workers=mini(2 if _capture else 5,maxi(1,OS.get_processor_count()-2))
		ceiling=32 if _capture else 84
	# A single extra parent is permitted on a capable local machine.
	# Capture always respects the smaller original in-flight limit.
	if _running.size() >= workers+int(not _spare.is_empty()) or _budget + cost > ceiling * MIB:
		return false
	if _running.is_empty() and not _watch_shutdown():
		return false
	var task := DecodeTask.new()
	task.path = path
	task.row = row
	task.cost = cost
	if row[6]!="":
		# Give the worker a private Image with shared, copy-on-write pixels.
		# No worker reads or mutates the main-thread resident dictionaries.
		var base:=_parent(path,row[6])
		task.prepared=cached_image(base)
		if task.prepared!=null:
			_stats.reused_bases += 1
		else:
			var extra:=not _capture and _spare.is_empty() and OS.get_processor_count()>=6
			# Keep both capture slots available to the next visible layers.
			# A stand-alone expression donor is only sampled during a join.
			# Keep its base local to the worker so it cannot evict the active face.
			var transient_donor:bool=not batch and row[8]==2 and cost>=4*MIB
			if not _capture and SIBLINGS.has(row[6]) and not transient_donor and not _running.has(base) and _budget+2*cost<=ceiling*MIB and (_running.size()+2<=workers or extra) and preload("res://fast/pressure.gd").headroom()>384*MIB:
				var prior:=info(base)
				if not prior.is_empty() and prior[6]=="" and prior[1]==row[1] and prior[2]==row[2] and prior[3]==row[3] and warm(base,batch):
					if extra:_spare=base
					_stats["parent_jobs"]=_stats.get("parent_jobs",0)+1
			if _running.has(base):task.parent=base
	task.id = WorkerThreadPool.add_task(_work.bind(task), false, "Wingless image lookahead")
	if task.id < 0:
		return false
	_running[path] = task
	_budget += cost
	_stats.started += 1
	if batch:_stats["batch_started"]=_stats.get("batch_started",0)+1
	return true


static func release() -> void:
	if not Thread.is_main_thread():
		return
	for path: String in _running.keys():
		_join(path, false)
	_resident.clear()
	_upload_lock.lock()
	_published.clear()
	_upload_lock.unlock()
	_scaled.clear()
	_scaled_size = 0
	_wire.clear()
	_bytes = 0
	_ram = 0


# A packet can only enter this reader after its full wire hash and byte count
# have been checked. Each VP8L member contains complete scanlines. The workers
# never see a canvas, a texture, a game cache or each other's Image instances.
class Scanlines extends RefCounted:
	var width:=0
	var height:=0
	var format:=Image.FORMAT_RGB8
	var payload:=PackedByteArray()
	var result:Image
	var id:=-1

	func unpack()->void:
		var im:=Image.new()
		if im.load_webp_from_buffer(payload)!=OK or im.is_empty() or im.get_width()!=width or im.get_height()!=height:return
		if im.get_format()!=format:im.convert(format)
		if im.get_format()==format:result=im
		payload.clear()

	func group(parts:Array[Scanlines],start:int,step:int)->void:
		for i in range(start,parts.size(),step):parts[i].unpack()

	static func decode(buf:PackedByteArray,expected:Vector2i,channels:int,parallel:bool,max_lanes:=8,demand:Variant=null,path:="")->Image:
		var size:=buf.size()
		if size<20 or buf.decode_u32(0)!=0x31424657:return null
		var w:=buf.decode_u16(4)
		var h:=buf.decode_u16(6)
		var c:=buf.decode_u16(8)
		var count:=buf.decode_u16(10)
		if count<2 or count>8 or c!=channels or c not in [3,4] or expected!=Vector2i(w,h) \
				or w<1 or w>16383 or h<=count or h>16383 or w*h>16000000:return null
		var pos:=12+count*4
		if pos>=size:return null
		var parts:Array[Scanlines]=[]
		for i in count:
			var length:=buf.decode_u32(12+4*i)
			if length<26 or length>size-pos or buf.decode_u32(pos)!=0x46464952 \
					or buf.decode_u32(pos+4)!=length-8 or buf.decode_u32(pos+8)!=0x50424557 \
					or buf.decode_u32(pos+12)!=0x4c385056 or buf[pos+20]!=47:return null
			var dims:=buf.decode_u32(pos+21)
			var band:=Scanlines.new()
			band.width=w
			band.height=floori(float(h*(i+1))/count)-floori(float(h*i)/count)
			if (dims&16383)+1!=w or ((dims>>14)&16383)+1!=band.height:return null
			band.format=Image.FORMAT_RGBA8 if channels==4 else Image.FORMAT_RGB8
			band.payload=buf.slice(pos,pos+length)
			pos+=length
			parts.append(band)
		if pos!=size:return null
		if demand!=null and max_lanes>1 and not Thread.is_main_thread():
			for i in count:
				if demand.wanted():
					demand.leaf=path
					demand.first=i
					demand.pending=parts
					return null
				parts[i].unpack()
				if parts[i].result==null:return null
			return assemble(parts,count,1)
		return assemble(parts,0,max_lanes if parallel else 1)

	static func assemble(parts:Array[Scanlines],first:int,capacity:int)->Image:
		var w:=parts[0].width
		var h:=0
		for band:Scanlines in parts:h+=band.height
		var count:=parts.size()
		if first<count:
			var parallel:=capacity>1 and Thread.is_main_thread() and not OS.has_feature("nothreads") and OS.get_processor_count()>=4
			var lanes:=clampi(capacity,1,count-first) if parallel else 1
			for i in lanes-1:
				var at:=first+i
				parts[at].id=WorkerThreadPool.add_task(parts[at].group.bind(parts,at,lanes),true,"Background image band")
			# One group stays on the caller. All tasks are joined on the
			# main thread, never by another worker from the same pool.
			for i in lanes:
				var at:=first+i
				if parts[at].id<0:parts[at].group(parts,at,lanes)
		var image:=Image.create_empty(w,h,false,parts[0].format)
		var offset:=0
		var valid:=image!=null and not image.is_empty()
		for part:Scanlines in parts:
			if part.id>=0 and WorkerThreadPool.wait_for_task_completion(part.id)!=OK:valid=false
			if part.result==null:valid=false
			if valid:
				image.blit_rect(part.result,Rect2i(0,0,w,part.height),Vector2i(0,offset))
				offset+=part.height
			part.result=null
		return image if valid and offset==h else null


class Demand extends RefCounted:
	# Only the request bit is shared while a job runs. The worker owns all
	# partial results until the caller has joined it, even on cancellation.
	var _mutex:=Mutex.new()
	var _requested:=false
	var first:=-1
	var leaf:=""
	var pending:Array[Scanlines]=[]
	var patch:Image

	func request()->void:
		_mutex.lock()
		_requested=true
		_mutex.unlock()

	func wanted()->bool:
		_mutex.lock()
		var requested:=_requested
		_mutex.unlock()
		return requested
