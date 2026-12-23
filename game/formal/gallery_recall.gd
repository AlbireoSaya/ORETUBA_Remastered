extends RefCounted
## Binds a gallery card to its original start and return.

const OTA := preload("res://formal/ota_gallery_entry.gd")
const NP_SCENES := {
	"a01_c0": ["a01_c0/CODE/0", "a01_c0/CODE/28808"],
	"a05_b1": ["a05_b1/CODE/0", "a05_b1/CODE/28024"],
	"a05_c1": ["a05_c1/CODE/0", "a05_c1/CODE/28712"],
}

var _entry := {}
var _base_profile := {}


func active() -> bool:
	return not _entry.is_empty()


func begin(session: RefCounted, row: Dictionary) -> Dictionary:
	if active() or row.get("kind") != "recall":
		return {}
	_base_profile = session.profile().duplicate(true)
	_entry = row.duplicate(true)
	var event := {}
	match row.get("source"):
		"OT":
			event = _ot_start(session, row)
		"OTA":
			event = _ota_start(session, row)
		"NP":
			event = _np_start(session, row)
	if event.is_empty() or event.get("kind") == "blocked":
		end(session)
		return {}
	return event


func returned(event: Dictionary) -> bool:
	if not active():
		return false
	var ref: Dictionary = event.get("reference", event)
	match _entry.source:
		"OT":
			return event.get("kind") == "gallery" and event.get("scene") == "gallery.sob"
		"OTA":
			return event.get("kind") == "choice" and ref.get("scene") == "gallery"
		"NP":
			return event.get("kind") == "gallery_recall_end"
	return false


func end(session: RefCounted) -> void:
	if not active():
		return
	session.bind_gallery_np_return()
	session.abandon_ot_replay_projection()
	session.load_profile(_base_profile)
	_entry.clear()
	_base_profile.clear()


func _ot_start(session: RefCounted, row: Dictionary) -> Dictionary:
	var route: Variant = row.get("title_gate")
	if not route is Array or route.size() != 3:
		return {}
	var menu: Dictionary = session.open_ot_replay_gallery(int(route[0]), 7, true)
	if menu.get("kind") != "gallery":
		return {}
	var offered: Dictionary = session.select_ot_replay(int(route[1]), 7, int(route[2]), menu.token)
	return offered if _scene_matches(offered, row) else {}


func _ota_start(session: RefCounted, row: Dictionary) -> Dictionary:
	var scene: String = row.scene
	var pinned: Dictionary = OTA.Table.ENTRIES.get(scene, {})
	if pinned.is_empty() or int(row.get("start", -1)) != pinned.start or int(row.get("return_site", -1)) != pinned.ret.site:
		return {}
	var title: Dictionary = session.boot("after-story")
	if title.get("kind") != "choice" or title.get("scene") != "title":
		return {}
	var menu: Dictionary = session.choose(OTA.TITLE_OPTION)
	if menu.get("kind") != "choice" or menu.get("scene") != "gallery":
		return {}
	var event: Dictionary = session.choose(OTA.ITEM_PREFIX + scene)
	return event if _scene_matches(event, row) else {}


func _np_start(session: RefCounted, row: Dictionary) -> Dictionary:
	var entry: Array = _np_positions(row)
	var id: String = row.get("chapter_id", "")
	if entry.is_empty() or id != "NP:" + row.scene or row.get("start") != entry[0] \
			or not str(entry[1]).ends_with("/" + str(int(row.get("return_site", -1)))):
		return {}
	var event: Dictionary = session.boot_np_gallery_recall(entry[0], _np_return)
	return event if _scene_matches(event, row) else {}


func _np_return(reference: Dictionary, step: Dictionary) -> bool:
	var entry := _np_positions(_entry)
	return (not entry.is_empty() and _scene_matches(reference, _entry)
		and reference.get("step") == entry[1] and step.get("id") == entry[1]
		and step.get("np_node", {}).get("control", {}).get("kind") == "return")


static func _np_positions(row: Dictionary) -> Array:
	if row.get("source") != "NP":
		return []
	var scene: String = row.scene
	return NP_SCENES.get(scene.get_slice(":", scene.count(":")), [])


static func _scene_matches(event: Dictionary, row: Dictionary) -> bool:
	var ref: Dictionary = event.get("reference", event)
	return ref.get("source") == row.source and ref.get("scene") == row.scene


# Gallery-only replacement for a retired product JPG. The table is built from
# the unique original OT request within that step's adjacent dialogue lines.
# pin_backgrounds.py emits [stem, SOB offset, use_id, retired JPG SHA-256].
const ReplaySlots := preload("res://formal/ot_gallery_replay_table.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const REPLAY_BACKGROUNDS := {
	"g08:ot_s01_02f2:stage[29]": ["bg66", 13940, 5946, "4de1490e50885226006306d0040eaa0592bc3afe7b12d6be0ca272507cef886f"],
	"g08:ot_s01_02f2:stage[6]": ["bg66", 2912, 5903, "4de1490e50885226006306d0040eaa0592bc3afe7b12d6be0ca272507cef886f"],
	"g08:ot_s01_02f2:stage[9]": ["asu15", 4860, 5911, "49c92ea3a0af75f34ae3ad6562e73ec87a64ddc9dea48b09d556329626e59b54"],
	"g08:ot_s01_04n:stage[1]": ["bg73", 1012, 7680, "87fd561f44b4e1557ecf60ce123ce73607621fcb6993336bd356a29d18137b51"],
	"g08:ot_s01_12c1:stage[24]": ["miy06a", 10604, 13602, "26da4573707afeaa0e215491990f4cd4ecb50c35325871a90f6d7088e295bd95"],
	"g08:ot_s01_12c1:stage[29]": ["bg72a", 12828, 13616, "870dc888b76968f2d7692e269705d21350e67dfa985a11bcfda62b5d377dc8bd"],
	"g08:ot_s01_14k:bg[0]": ["asu16", 788, 16418, "542f8e26ba8b4a3d799e8568ad0651083a195e4f2dfbd5ffe27ed2f1cf6f1c2a"],
	"g08:ot_s01_14k:stage[0]": ["asu16", 788, 16418, "542f8e26ba8b4a3d799e8568ad0651083a195e4f2dfbd5ffe27ed2f1cf6f1c2a"],
	"g08:ot_s01_14k:stage[1]": ["asu16a", 5044, 16435, "d3eebdd1251606efe0b02f5d5cfc9312e493046359395f8e4a49a3d22e2156ab"],
	"g08:ot_s01_14k:stage[2]": ["asu16b", 7644, 16443, "ad26a67e892adb47b79d0be8619b70e5033ed44e70b6f436ad4ec7ce6cc637e9"],
	"g08:ot_s01_14k:stage[3]": ["asu16c", 13844, 16469, "9865bb2e02a349f7ba87a4902f17d48abbdf438a12f071a3810962bfc5bfb851"],
	"g08:ot_s01_14k:stage[4]": ["asu17", 17404, 16485, "d922bbe4a321952f4b49d59934bebaaad7a7f243b28f73ca0ee85b01010ba743"],
	"g08:ot_s01_14k:stage[5]": ["asu17a", 27732, 16533, "79e5e86ab5376eb06853721b4ef4254f8d8f4070a22da3f18077001575f04fbf"],
	"g08:ot_s01_14k:stage[6]": ["asu17b", 30504, 16548, "2508fc1002fc3ded65c99ab96a4eb1f7eb7be9413627285cd3e4c5f66a1006a3"],
	"g08:ot_s01_15a:stage[11]": ["asu14", 4320, 16704, "0971e045f19ccdc42aab0aee94ab159ba6db2bb984f71b47cb4b06c0e0527a2b"],
	"g08:ot_s01_15a:stage[12]": ["asu14b", 4764, 16707, "f28a38e2a9abf61516f661e007b51159e00511457de17afd0ab3ec517242eb31"],
	"g08:ot_s01_15a:stage[13]": ["asu14", 5116, 16709, "0971e045f19ccdc42aab0aee94ab159ba6db2bb984f71b47cb4b06c0e0527a2b"],
	"g08:ot_s01_15a:stage[15]": ["bg30", 5672, 16713, "aa020e13f1485b4b2bd54ca0e75263711441026b67f3084eada42ab83a933dfd"],
	"g08:ot_s01_15a:stage[2]": ["bg30", 1032, 16686, "aa020e13f1485b4b2bd54ca0e75263711441026b67f3084eada42ab83a933dfd"],
	"g08:ot_s02_14e:stage[27]": ["hiy16a", 10492, 27376, "544a89f6ab24c5ae6dbf18845df48cec4bb2e95a8bd5ed462533f06987a8d000"],
	"g08:ot_s02_14e:stage[31]": ["hiy16b", 12800, 27384, "a90e609925d47ac2f55dc08dfc40c2e947213e11c25160f97fb9c063dc11fe70"],
	"g08:ot_s02_14e:stage[32]": ["hiy16c", 13624, 27388, "9b157766b32047c778d27d2136622924b64e45bfe27ac1defccdd769a074ef15"],
	"g08:ot_s03_15g:bg[0]": ["nar17", 788, 42027, "fd5794a01922f8200992307267e603ae57e2d6c6be4e38bf14ccb4fb1380a7a2"],
	"g08:ot_s03_15g:stage[0]": ["nar17", 788, 42027, "fd5794a01922f8200992307267e603ae57e2d6c6be4e38bf14ccb4fb1380a7a2"],
	"g08:ot_s03_15g:stage[10]": ["nar17c", 8180, 42058, "93c50541da335a01cca3d8693fbe1f631dd0579361dea15390dbb8561fb99c95"],
	"g08:ot_s03_15g:stage[11]": ["nar19", 9304, 42062, "521bcadda9050aefe532ff745f3108a75ceab2880d6b145def670fb0f95717bc"],
	"g08:ot_s03_15g:stage[12]": ["nar19a", 10984, 42068, "d4e965e0e08385c110ae0b8b3f6fd834158b6da1831d98bc3754fc2e922797ee"],
	"g08:ot_s03_15g:stage[13]": ["nar19b", 11876, 42071, "8f4d3bdd1b9f820cb4c783dd16f711a1785bfb9922db0a5ab244b00926a3b0da"],
	"g08:ot_s03_15g:stage[14]": ["nar19c", 12584, 42074, "8b42bdbacc91ebe5dfab741427070d2ae68183cadd26bd88b776265f56d86dda"],
	"g08:ot_s03_15g:stage[15]": ["nar19a", 13568, 42078, "d4e965e0e08385c110ae0b8b3f6fd834158b6da1831d98bc3754fc2e922797ee"],
	"g08:ot_s03_15g:stage[16]": ["nar19c", 14092, 42080, "8b42bdbacc91ebe5dfab741427070d2ae68183cadd26bd88b776265f56d86dda"],
	"g08:ot_s03_15g:stage[17]": ["nar19a", 15904, 42087, "d4e965e0e08385c110ae0b8b3f6fd834158b6da1831d98bc3754fc2e922797ee"],
	"g08:ot_s03_15g:stage[18]": ["nar19c", 18820, 42099, "8b42bdbacc91ebe5dfab741427070d2ae68183cadd26bd88b776265f56d86dda"],
	"g08:ot_s03_15g:stage[19]": ["nar20", 21092, 42105, "a631fc758617b6c8db8c72622f25296ed007b65f85d83419b6e0ee7f517cfabd"],
	"g08:ot_s03_15g:stage[1]": ["nar18", 1404, 42029, "7435400481dde0467050990e4d91deee05570700bd7079a0cce54fd1b56583ed"],
	"g08:ot_s03_15g:stage[20]": ["nar20a", 22168, 42110, "0b19ed3a3266f0e6bc02252bf25653c2fd2617006cb10807fb1f9e777ad0b85d"],
	"g08:ot_s03_15g:stage[21]": ["nar20b", 23880, 42118, "296331870f5035e03e9c8f5c92630ef244bd40a0f5f399d21759522c1405630b"],
	"g08:ot_s03_15g:stage[22]": ["nar20c", 25448, 42125, "33fe3cc58337dbe5dc3d8be8be100622a3d4b75a4d5a2ddbdda46404379a0d0f"],
	"g08:ot_s03_15g:stage[23]": ["nar20b", 25984, 42128, "296331870f5035e03e9c8f5c92630ef244bd40a0f5f399d21759522c1405630b"],
	"g08:ot_s03_15g:stage[24]": ["nar20c", 27112, 42136, "33fe3cc58337dbe5dc3d8be8be100622a3d4b75a4d5a2ddbdda46404379a0d0f"],
	"g08:ot_s03_15g:stage[25]": ["nar20c", 30992, 42150, "33fe3cc58337dbe5dc3d8be8be100622a3d4b75a4d5a2ddbdda46404379a0d0f"],
	"g08:ot_s03_15g:stage[26]": ["nar21", 32344, 42157, "c054ac584a369cafa79c44a64a53d41b72bd33bae37dd4c3915d5fd42a555a9f"],
	"g08:ot_s03_15g:stage[27]": ["nar21a", 33236, 42161, "b6efa6690b75f889d3783d56a42e3367e6c904f732df189294cf366a35109ff2"],
	"g08:ot_s03_15g:stage[28]": ["nar21b", 34128, 42164, "6c36c2de60c71a0649111d0b4341d5939a33d9fb7fa70f6d0687200253f651dc"],
	"g08:ot_s03_15g:stage[29]": ["nar21a", 34980, 42168, "b6efa6690b75f889d3783d56a42e3367e6c904f732df189294cf366a35109ff2"],
	"g08:ot_s03_15g:stage[2]": ["nar18a", 1836, 42030, "088331972913f94087aa2ec3c493ef16699d829e94cfb6c4425c65abfab325e9"],
	"g08:ot_s03_15g:stage[30]": ["nar21b", 36620, 42173, "6c36c2de60c71a0649111d0b4341d5939a33d9fb7fa70f6d0687200253f651dc"],
	"g08:ot_s03_15g:stage[31]": ["nar21a", 38216, 42179, "b6efa6690b75f889d3783d56a42e3367e6c904f732df189294cf366a35109ff2"],
	"g08:ot_s03_15g:stage[32]": ["nar21b", 39508, 42185, "6c36c2de60c71a0649111d0b4341d5939a33d9fb7fa70f6d0687200253f651dc"],
	"g08:ot_s03_15g:stage[33]": ["nar21a", 40032, 42188, "b6efa6690b75f889d3783d56a42e3367e6c904f732df189294cf366a35109ff2"],
	"g08:ot_s03_15g:stage[34]": ["nar21", 40516, 42191, "c054ac584a369cafa79c44a64a53d41b72bd33bae37dd4c3915d5fd42a555a9f"],
	"g08:ot_s03_15g:stage[35]": ["nar21b", 40868, 42193, "6c36c2de60c71a0649111d0b4341d5939a33d9fb7fa70f6d0687200253f651dc"],
	"g08:ot_s03_15g:stage[36]": ["nar21a", 43560, 42205, "b6efa6690b75f889d3783d56a42e3367e6c904f732df189294cf366a35109ff2"],
	"g08:ot_s03_15g:stage[37]": ["nar21b", 44452, 42210, "6c36c2de60c71a0649111d0b4341d5939a33d9fb7fa70f6d0687200253f651dc"],
	"g08:ot_s03_15g:stage[38]": ["nar21a", 46316, 42218, "b6efa6690b75f889d3783d56a42e3367e6c904f732df189294cf366a35109ff2"],
	"g08:ot_s03_15g:stage[39]": ["nar21c", 47076, 42221, "c2f1c05bee62f9459f7923d17ecd472949a0070103f3f5e43ab075a548497c6d"],
	"g08:ot_s03_15g:stage[3]": ["nar18b", 2636, 42034, "3700fc8482890316d65f690d5a7a298984ea32afee3824d92c5c79547af31862"],
	"g08:ot_s03_15g:stage[40]": ["nar21b", 49532, 42229, "6c36c2de60c71a0649111d0b4341d5939a33d9fb7fa70f6d0687200253f651dc"],
	"g08:ot_s03_15g:stage[41]": ["nar21c", 49964, 42232, "c2f1c05bee62f9459f7923d17ecd472949a0070103f3f5e43ab075a548497c6d"],
	"g08:ot_s03_15g:stage[43]": ["nar14", 52872, 42240, "72c764e852dfa7b32078dcedd2fc1b20c95468b9aef13bd0b5db059e8656467b"],
	"g08:ot_s03_15g:stage[44]": ["nar14a", 53672, 42244, "b03ab598b0347dcdf5554029ce3d3fffd639eb56e00d898371a60d610f6d3db6"],
	"g08:ot_s03_15g:stage[4]": ["nar18c", 3344, 42037, "5e159c38ad670ab755f3326b7e80a8d204a1eca8d7094e6ddc796598aa275648"],
	"g08:ot_s03_15g:stage[5]": ["nar18b", 4012, 42040, "3700fc8482890316d65f690d5a7a298984ea32afee3824d92c5c79547af31862"],
	"g08:ot_s03_15g:stage[6]": ["nar18c", 4548, 42043, "5e159c38ad670ab755f3326b7e80a8d204a1eca8d7094e6ddc796598aa275648"],
	"g08:ot_s03_15g:stage[7]": ["nar18b", 6648, 42051, "3700fc8482890316d65f690d5a7a298984ea32afee3824d92c5c79547af31862"],
	"g08:ot_s03_15g:stage[8]": ["nar17", 7040, 42053, "fd5794a01922f8200992307267e603ae57e2d6c6be4e38bf14ccb4fb1380a7a2"],
	"g08:ot_s03_15g:stage[9]": ["nar17b", 7656, 42056, "d5ecacfad99e02f5ddd1bd0fb3ca369fd66cd7dec8afeba403193bacdac54f45"],
	"g08:ot_s03_21b:stage[22]": ["nar23", 24520, 43865, "e47dce56ecdf87d3d36782734f13e0d831364caf6d87a7490404e0097d3a6302"],
	"g08:ot_s03_21b:stage[24]": ["nar23a", 27828, 43882, "aabaedf2bacab22c4a5a33afe6fc3f57bec6fe750b16ac52bf78f9465e0dd141"],
	"g08:ot_s03_21b:stage[25]": ["nar23b", 29556, 43891, "32ae3b18c1dc99e42c8d75caa56dbd3cd4ce5ffd71508dbed7a0199904f911e0"],
	"g08:ot_s03_21b:stage[26]": ["nar23c", 32472, 43903, "b31bd731dec10346b728eadfb392831b3e7309dc5821b7e7d74d29fd6048a9d0"],
	"g08:ot_s03_21b:stage[27]": ["nar24", 35344, 43914, "5f28df66f50c14c13554b8862d58732ce6200cc17b5d968c2193c4619fbec737"],
	"g08:ot_s03_21b:stage[28]": ["nar24a", 39916, 43935, "9fdf0bf985fe0bf9d707d3b14c6a186b5fb77eee41be36708a1b87fa9d29d185"],
	"g08:ot_s03_21b:stage[29]": ["nar24a", 42648, 43945, "9fdf0bf985fe0bf9d707d3b14c6a186b5fb77eee41be36708a1b87fa9d29d185"],
	"g08:ot_s03_21b:stage[30]": ["nar24b", 44000, 43951, "a62aebab9f009c9c3639f396d3be4262e431b502145952cb53509d0a08050cbd"],
	"g08:ot_s03_21b:stage[31]": ["nar24c", 45856, 43958, "0d2dd3b36fbaaae62808b6e5a6fae67c97fdac91bbc967b9f17f2b344fb967d9"],
	"g08:ot_s03_21b:stage[3]": ["nar22", 1592, 43767, "837806c35f6fd56ba2427236382442a8355dfd5de4d43d3c631048c84d08eafb"],
	"g08:ot_s03_21b:stage[6]": ["nar22", 4892, 43781, "837806c35f6fd56ba2427236382442a8355dfd5de4d43d3c631048c84d08eafb"],
	"g08:ot_s03_21b:stage[7]": ["nar22a", 10200, 43803, "2339d8605e901be73ead0eff1bc4c46909d8fd22f0a28cc69fdceaa3e0caa1ed"],
	"g08:ot_s03_21b:stage[8]": ["nar22b", 13760, 43818, "2ce03f4decbfd8a791fdbc207f6b555c35db2068de62f4ae76ab60d2147d6dd9"],
	"g08:ot_s03_21b:stage[9]": ["nar22c", 17968, 43832, "8f727ab9d88a8290295e19cd8652a91305ab84301e579c9c68edadef701e810e"],
	"g08:ot_s04_03b:bg[0]": ["bg01", 636, 47711, "98cfd699f6e0d0dbe8315629bb179db050fab15374a92d9becf3eb6a8b32acfa"],
	"g08:ot_s04_03b:stage[14]": ["xx_07", 11728, 47774, "7bb1b7860c599db451446556020b9f87cdbc336213773263afc5554361981da1"],
	"g08:ot_s04_03b:stage[1]": ["bg01", 636, 47711, "98cfd699f6e0d0dbe8315629bb179db050fab15374a92d9becf3eb6a8b32acfa"],
	"g08:ot_s04_03b:stage[2]": ["yy_18", 1332, 47717, "53df7371225f403c343fec48767d9e002b1d0587e07e9b36f1955b018f2d71ce"],
	"g08:ot_s04_03b:stage[5]": ["bg01", 1884, 47722, "98cfd699f6e0d0dbe8315629bb179db050fab15374a92d9becf3eb6a8b32acfa"],
	"g08:ot_s04_03b:stage[6]": ["bg72", 3212, 47732, "130e9deda987b778a8d1bfbafb5b3166d2401967c4c6c91f8b3f1b35191f85b7"],
	"g08:ot_s04_05e:bg[0]": ["kob20", 788, 50037, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[0]": ["kob20", 788, 50037, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[10]": ["kob20a", 8324, 50081, "c53618f25d9ad35e25c60e8543e86b2c4054c2b9b5fa72163e27557d2eb54f41"],
	"g08:ot_s04_05e:stage[11]": ["kob20", 8624, 50083, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[12]": ["kob20c", 8924, 50085, "74b0b384a107433d748b5d50e66f0a10c31a6a4d6f89fe8c1534bc4c7702dae1"],
	"g08:ot_s04_05e:stage[17]": ["kob21", 11424, 50099, "3f77d0a82143eb48f763159cf29b01b5d6cf353b0aac9181573422056ee4919e"],
	"g08:ot_s04_05e:stage[1]": ["kob20", 1712, 50043, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[21]": ["kob21b", 14080, 50119, "c6847ab5421f7a76c1282fab5c456a29a50a4d2433a55ca3f35d9d2a3495b06f"],
	"g08:ot_s04_05e:stage[22]": ["kob21", 14880, 50122, "3f77d0a82143eb48f763159cf29b01b5d6cf353b0aac9181573422056ee4919e"],
	"g08:ot_s04_05e:stage[23]": ["kob21a", 20200, 50157, "21dc9715c6ebc90904fde06da6a13921c1da8e22a1dceac5b29262b3b4ea1cd8"],
	"g08:ot_s04_05e:stage[24]": ["kob21b", 22432, 50168, "c6847ab5421f7a76c1282fab5c456a29a50a4d2433a55ca3f35d9d2a3495b06f"],
	"g08:ot_s04_05e:stage[25]": ["kob21c", 26504, 50186, "4531068ff840b0bf3ccf0545373ef06acd69b9dfbf9706f4e7f44510a8e206bb"],
	"g08:ot_s04_05e:stage[26]": ["kob21b", 28184, 50196, "c6847ab5421f7a76c1282fab5c456a29a50a4d2433a55ca3f35d9d2a3495b06f"],
	"g08:ot_s04_05e:stage[27]": ["kob21c", 31888, 50211, "4531068ff840b0bf3ccf0545373ef06acd69b9dfbf9706f4e7f44510a8e206bb"],
	"g08:ot_s04_05e:stage[28]": ["kob21", 34784, 50225, "3f77d0a82143eb48f763159cf29b01b5d6cf353b0aac9181573422056ee4919e"],
	"g08:ot_s04_05e:stage[29]": ["kob22", 36132, 50233, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[2]": ["kob20", 2392, 50047, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[30]": ["kob22", 37836, 50246, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[31]": ["kob22", 39624, 50255, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[32]": ["kob22", 40756, 50262, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[33]": ["kob22b", 41608, 50267, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[34]": ["kob22", 42092, 50270, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[35]": ["kob22a", 42392, 50273, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[36]": ["kob22", 43244, 50278, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[37]": ["kob22a", 45496, 50292, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[38]": ["kob22", 47952, 50306, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[39]": ["kob22a", 48344, 50309, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[3]": ["kob20a", 2764, 50049, "c53618f25d9ad35e25c60e8543e86b2c4054c2b9b5fa72163e27557d2eb54f41"],
	"g08:ot_s04_05e:stage[40]": ["kob22b", 50916, 50324, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[41]": ["kob22a", 51696, 50329, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[42]": ["kob22", 52272, 50334, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[43]": ["kob22b", 52572, 50336, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[44]": ["kob22b", 53380, 50341, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[45]": ["kob22", 54048, 50345, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[46]": ["kob22b", 54624, 50349, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[47]": ["kob22a", 55128, 50351, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[48]": ["kob22b", 55428, 50353, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[49]": ["kob22a", 56576, 50360, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[4]": ["kob20", 3620, 50053, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[50]": ["kob22b", 57264, 50363, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[51]": ["kob22", 57564, 50366, "7a71ae700893981957337a9bbb3187af4445fd2c433dd28187e1e83fd0568aea"],
	"g08:ot_s04_05e:stage[52]": ["kob22a", 57956, 50369, "faafc3b4b80a60e5bcb526986beb728eb01868bb4c33feac31c7c386d515f876"],
	"g08:ot_s04_05e:stage[53]": ["kob22b", 58532, 50372, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[54]": ["kob22b", 60556, 50383, "cbb4a70efdb07f9f0c160d4c1cfd8a262fe9e4b807a49b3c7a40b5fddc779e0b"],
	"g08:ot_s04_05e:stage[55]": ["kob22c", 61028, 50385, "1d9f86de7d9661cae3a3c46b6a1c1267949b4319a0750a7633a969bf72a22f02"],
	"g08:ot_s04_05e:stage[5]": ["kob20a", 4752, 50061, "c53618f25d9ad35e25c60e8543e86b2c4054c2b9b5fa72163e27557d2eb54f41"],
	"g08:ot_s04_05e:stage[6]": ["kob20", 5808, 50066, "fefb7b585c85600475213665f3b7bd6144098847b666a812b66f275ac3aeb131"],
	"g08:ot_s04_05e:stage[7]": ["kob20a", 6496, 50070, "c53618f25d9ad35e25c60e8543e86b2c4054c2b9b5fa72163e27557d2eb54f41"],
	"g08:ot_s04_05e:stage[8]": ["kob20b", 7092, 50074, "60bb9435eb9b8996d12e78722efac98c94e779800cad8f66bb03362c1926838a"],
}


static func _live_slot(location: Dictionary, action: Dictionary) -> Dictionary:
	var visit: Variant = action.get("ot_recall_visit")
	if not visit is Dictionary or location.get("source") != "OT" or visit.get("G892") != 1 \
			or visit.get("scene") != location.get("scene") or location.get("step") != action.get("id"):
		return {}
	for field: String in ["epoch", "visit_id"]:
		if not location.get(field) is String or location[field].is_empty() \
				or action.get(field) != location[field] or visit.get(field) != location[field]:
			return {}
	for slot: Dictionary in ReplaySlots.TABLE:
		if slot.scene == visit.scene and slot.admitted and slot.child_source_sha256 == visit.get("source_sha256") \
				and slot.scene_sha256 == visit.get("scene_sha256") and slot.H699_action == visit.get("selection"):
			return slot
	return {}


static func recover_background(location: Dictionary, action: Dictionary, row: Dictionary, catalog, original: Dictionary) -> Dictionary:
	if action.get("command") != "stage.background" or action.get("priority") != "production_fallback" \
			or row.get("status") != "staged" or row.get("reason") != "explicit_product_fallback" \
			or row.get("kind") != "image" or row.get("operation") != "file" or row.has("image_selection_request"):
		return original
	var slot := _live_slot(location, action)
	if slot.is_empty() or not REPLAY_BACKGROUNDS.has(action.id) or catalog.picture_library_status() != "active":
		return original
	var ref: Dictionary = row.get("reference", {})
	var pin: Array = REPLAY_BACKGROUNDS[action.id]
	var path: String = "res://media/%s/%s.jpg" % [pin[3].left(2), pin[3]]
	var product: String = "legacy_game:story_assets/bg__%s.jpg" % pin[0]
	if ref.get("source") != "OT" or ref.get("scene") != slot.scene or ref.get("step_id") != action.id \
			or ref.get("product_asset") != product or action.get("media", {}).get("product_asset") != product \
			or row.get("files", {}).get("main") != path or not catalog.physical_path(path).is_empty() \
			or pin[1] < slot.entry.entry_pc or pin[1] >= slot.return.gate_pc:
		return original
	var asset := original.merged({"asset_key": "OT:PIC.LPK/%s.elg" % pin[0]}, true)
	var bound := Pictures.bind_at(catalog, slot.scene, pin[1], asset, Pictures.DISPLAY_BACKGROUND, pin[2])
	if not bound.ok or bound.asset.get(Pictures.MARKER) != true:
		return original
	return bound.asset


# The normal visit's verifier stays closed to G892=1. The Gallery receipt
# grants only the shared SOB body after the one verified branch exit.
static func resolve_body(location: Dictionary, action: Dictionary, catalog, program, prefix) -> Dictionary:
	var denied := {"ok": true, "status": "ot_stage_approx_fallback", "reason": "recall_body_unproved"}
	var slot := _live_slot(location, action)
	if slot.is_empty() or slot.entry.mode != "source_replay_prefix_candidate" or not program.last_error.is_empty() \
			or catalog.picture_library_status() != "active" or action.get("command") != "ot.stage_approx" \
			or action.get("kind") != "action" or action.get("verified_source_cue") != true or action.get("status") != "selected" \
			or action.get("origin", {}).get("system") != "original_source" or action.get("source_flags", {}).get("892") != 1 \
			or action.has("source_scope_receipt") or action.has("whole_upgrade_source"):
		return denied
	var scope: Dictionary = action.ot_recall_visit
	var expected: Dictionary = prefix._find(slot.scene)
	var operation: String = "%s/%s/replay-prefix/%s" % [location.epoch, location.visit_id, slot.scene]
	if scope.get("prefix") != operation or expected.get("source_sha256") != slot.child_source_sha256 \
			or expected.get("scene_sha256") != slot.scene_sha256 or expected.get("continuation_pc") != slot.entry.entry_pc \
			or expected.get("source_return", {}).get("gate_pc") != slot.return.gate_pc \
			or expected.get("branch", {}).get("no_external_static_ingress") != true:
		return denied
	var exits: Array = expected.branch.get("branch_exits", [])
	if exits.size() != 1 or exits[0].get("opcode") != 6 or exits[0].get("target") != expected.continuation_pc:
		return denied
	var row: Dictionary = program._scene(slot.scene).get(action.id, {})
	if row.is_empty() or not program.last_error.is_empty() or row.args != action.get("args") \
			or row.origin_site != action.origin.get("site") or row.wait != action.get("wait") \
			or row.origin_site.get("coordinate") != "SOB_CODE" or row.origin_site.offset < expected.continuation_pc \
			or row.origin_site.offset >= slot.return.gate_pc or row.origin_site.offset in expected.normal_branch_skipped_source_pcs \
			or row.get("source_scope_required_flags", {}).get("892") != 0 or row.has("source_ui_entry") \
			or row.has("source_suffix_scope") or row.has("prior") or not row.get("blockers", []).is_empty():
		return denied
	for field: String in ["approx_chain", "approx_source_predecessor", "approx_guard_skip", "source_scope_required_flags"]:
		if row.get(field) != action.get(field):
			return denied
	var gate: String = program.gate_status(row.args, action.source_flags)
	if gate == "disabled" and row.get("approx_guard_skip") == true:
		return {"ok": true, "status": "ot_stage_approx_guard_skipped", "program_id": row.id}
	if gate != "enabled":
		return denied
	var selected := row.duplicate(true)
	for op: Dictionary in selected.operations:
		var approved := Pictures.bind_operation(catalog, slot.scene, selected.origin_site, op)
		if not approved.ok:
			return Pictures.load_failure(approved.status, approved)
		op.bindings = approved.bindings
		for key: String in op.bindings:
			var asset: Dictionary = op.bindings[key]
			if op.method == "actor":
				asset = catalog.admit_pc_portrait(asset, asset.get("image_selection_request", {}))
				op.bindings[key] = asset
			if asset.get(Pictures.MARKER) != true or catalog.texture(asset) == null:
				return Pictures.load_failure("ot_recall_picture_unavailable", asset.get("image_selection_request", {}))
	return {"ok": true, "status": "ot_approx_program_admitted", "row": selected}



static func is_replay_span(location: Dictionary, action: Dictionary) -> bool:
	return location.get("scene") in ["s01_14k.sob", "s03_15g.sob"] and action.get("verified_source_cue") == true \
			and action.get("command") in ["ot.stage_cg_shot", "ot.stage_cg_wait"] \
			and action.get("source_flags", {}).get("892") == 1 and not _live_slot(location, action).is_empty()


# The regular host still owns all non-gallery transactions. Share its
# verified tables only. A replay has a distinct pending shot and receipt.
class ReplaySpan extends "res://formal/ot_stage_cg_span.gd":
	var _pins: Dictionary

	func _init(host, pins: Dictionary):
		_pins = pins
		_entry = host._entry
		_caps = host._caps
		_pure = host._pure
		_cg = host._cg
		_scenes = host._scenes
		_writes = host._writes
		last_error = host.last_error

	func _proved_prior(scene: String, prior: Dictionary, stage, catalog) -> bool:
		if super._proved_prior(scene, prior, stage, catalog):
			return true
		var id: String = prior.get("legacy_step_id", "")
		if not _pins.has(id) or not id.begins_with("g08:ot_" + scene.get_basename() + ":stage[") \
				or not stage._sprite_nodes.is_empty() or not stage._sprite_data.is_empty() \
				or not stage._background.is_visible_in_tree() or not is_equal_approx(stage._background.modulate.a * stage._background.self_modulate.a, 1.0):
			return false
		var pin: Array = _pins[id]
		var key: String = "OT:PIC.LPK/%s.elg" % pin[0]
		var state: Dictionary = stage._background_data
		var asset: Dictionary = state.get("asset", {})
		var req: Dictionary = asset.get("image_selection_request", {})
		if prior.get("legacy_product_asset") != "legacy_game:story_assets/bg__%s.jpg" % pin[0] \
				or asset.get(PicturesR02.MARKER) != true or asset.get("asset_key") != key \
				or req.size() != 6 or req.get("source") != "OT" or req.get("scene") != scene or req.get("asset_key") != key \
				or req.get("site") != pin[1] or req.get("use_id") != pin[2] or req.get("role") != "named_cg_or_overlay":
			return false
		var desc: Dictionary = prior.get("source_descriptor", {})
		var geom: Dictionary = desc.get("geometry", {})
		var args: Dictionary = state.get("args", {})
		var old: Dictionary = _entry._step(scene, id)
		if desc.get("operation") != "file" or not _entry._same_array(geom.get("native_origin"), [0,0]) or not _entry._same_array(geom.get("native_size"), [800,600]) \
				or old.get("media",{}).get("product_asset") != prior.legacy_product_asset:
			return false
		if args == old.get("args"):
			if asset.get("files", {}).get("main") != "res://media/%s/%s.jpg" % [pin[3].left(2), pin[3]]:
				return false
		elif not _same_asset(asset, desc) or not _entry._same_array(args.get("canvas"), [800,600]) or not _entry._same_array(args.get("rect"), [0,0,800,600]):
			return false
		var selected: Dictionary = catalog.picture_selection(req, {"original_site_admitted":true})
		var parts: Array = selected.get("rendition", {}).get("parts", [])
		if selected.get("rendition", {}).get("operation") != "file" or parts.size() != 1 or parts[0].get("role") != "main":
			return false
		var digest: String = desc.files.main.get_file().get_basename()
		var raster: Array = geom.raster_size
		# Only NAR17 at the first site uses the approved historical 2x
		# rendition of an 800x600 prior. The stage still uses native units.
		if pin[2] == 42027:
			if digest != "9d1ed2ed5e1d31bfc01c8f4cfb9e09ac670fc00bf9f453b7d3665f1bd7dc2054" or not _entry._same_array(raster, [800,600]):
				return false
			digest = "d93c1eaab1af914bb5b687dc23a0b469273728623d72191f5f5347617bc1b43f"
			raster = [1600,1200]
		if parts[0].get("sha256") != digest or not _entry._same_array(parts[0].get("raster_size"), raster):
			return false
		var tex: Texture2D = catalog.texture(asset)
		return tex != null and tex == stage._background.texture and tex.get_size() == Vector2(raster[0], raster[1])
