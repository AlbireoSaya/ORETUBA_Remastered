extends RefCounted
const FastArt := preload("res://fast/art.gd")
const Integrity := preload("res://fast/integrity.gd")
## Proven branch art is independent from a recommendation. The caller checks option availability.

const Catalog := preload("res://formal/gallery_catalog.gd")
const Domain := preload("res://formal/progress_domain.gd")

const ATLAS_SHA := "a1fb4ea9cd356dc4fcab5e84c1477cf20cd822bf33b9254e01602a0142f13ed9"
const WRITE_TABLE := "presentation-ot-cg-writes-v1.json"
const WRITE_TABLE_SHA := "1edec07bc022fd036296c73bbd2592579bd57d2221729ec29d74b0f735384487"
const CUE_TABLE := "presentation-ot-cg-state-only-v1.json"
const CUE_TABLE_SHA := "afb6f252271da28d9bc3e07b3c72ffb851dfe5a0d5fde7d22678237ef5cade9b"
const SPAN_CUE_TABLE := "presentation-ot-stage-cg-span-cues-v1.json"
const SPAN_CUE_TABLE_SHA := "afaa6d95b23a50ed4261fee5f421a1aa5cd1100146debbf5c89e0964c8fd104e"
const SPAN_TABLE := "presentation-ot-stage-cg-spans-v1.json"
const SPAN_TABLE_SHA := "c5dff11910288f32d9053cb38d0fe5badb67862aa35d2a119510f53c0f237d77"

# Rebuilt by tools/build_flow_guide_cg.py from the frozen atlas, gallery source
# receipts and admitted writes. Includes only exclusive CGs before branch rejoin.
const PROVEN_CG := {
	"NP:np-v101-bgi1539:data01100.arc:start_oretuba@start_oretuba/CODE/2060": {
		"row-0": [
			"picture:1280x720:9bf0a048979077a361a264bca1726f9fa419014abda51a3d8f89c460562b812a"
		],
		"row-1": [
			"picture:1280x720:4a1f7a8595dc05c977eb0a36354d69e9d3b72769ae66edc202072773d32868d4"
		],
		"row-2": [
			"picture:1280x720:a37eb444d3f99bd576d3afd608552066494ff1df7f985f49b4f9251639cabbb7"
		],
		"row-3": [
			"picture:1280x720:f5762730ca64798feeb6fdcf09e7572638ae7d58781eeb6e5fc403a474d213ca"
		]
	},
	"NP:np-v101-bgi1539:data01100.arc:start_oretuba@start_oretuba/CODE/5516": {
		"row-0": [
			"picture:1280x720:063fb6f57b273f97d73fc8446261d39e4d0e403e25c1d190943645bd2a2b8a26",
			"picture:1280x720:35e9dda0cde495a7208a9029928c37cf8b5be0ae775da7962204a02ee597aaaf",
			"picture:1280x720:9564d3099bac90a1699e83461d37dcb874b19918937e5b8ed3add4cca37cc780",
			"picture:1280x720:99402ad3c67c614e901d1e8aaabd5349613254af371a7b6acbf51a7781276edc",
			"picture:1280x720:9d942d43911160156a2ccc2d4ac500c26427d188af330e732de5283ef3a2ff8a",
			"picture:1280x720:9ff51d183a5cb3f939101aa0b65c6dcec5fd2efc0e39cbf2fdd4537bb90bffb9",
			"picture:1280x720:b689ed359e341a9949afd8bf1cf9ec2fe18c62c23de97881bb4e87f18a5e8b12",
			"picture:1280x720:cf9315de626607869717a88a90b80380f92af53e1cc35829edd1d34a18b41fa7"
		],
		"row-1": [
			"picture:1280x720:64ba0456c2e8cf47657a8b3ed4cbae5b6f302331f89e9b3d67d28d206d08f76c",
			"picture:1280x720:66980be0e7527af420ae92ff29c0908789377e8771ab5c0b7b9c0ff7be220ade",
			"picture:1280x720:67f3743a0d177bc00e0f6dd9da1bf65c5f69aa3e5086d3d418c78fbf252fbe0d",
			"picture:1280x720:89f627b0fa46e6e07e4927b8877dff1a7c3f436a2014c84a566b3ff9daae17fc",
			"picture:1280x720:9309666692e633b8f78d99ec6beabb2e33a260767c1676777d606a9d13c5dbb3",
			"picture:1280x720:9ef0b781f8dd724249584738632c12c8dd29350644830f49d7c7e5eff66f8f51",
			"picture:1280x720:a789f852b5b09ebbe3a7f65dd5d25bdad29c58d5f9e147fb44ab520341c1a786",
			"picture:1280x720:c3be20913aadb1548ef73320cbc81ce2c7de21e920cb2d36d2a2bae89389bcad"
		]
	},
	"NP:np-v101-bgi1539:data01100.arc:start_oretuba@start_oretuba/CODE/6300": {
		"row-0": [
			"picture:1280x720:063fb6f57b273f97d73fc8446261d39e4d0e403e25c1d190943645bd2a2b8a26",
			"picture:1280x720:35e9dda0cde495a7208a9029928c37cf8b5be0ae775da7962204a02ee597aaaf",
			"picture:1280x720:9564d3099bac90a1699e83461d37dcb874b19918937e5b8ed3add4cca37cc780",
			"picture:1280x720:99402ad3c67c614e901d1e8aaabd5349613254af371a7b6acbf51a7781276edc",
			"picture:1280x720:9d942d43911160156a2ccc2d4ac500c26427d188af330e732de5283ef3a2ff8a",
			"picture:1280x720:9ff51d183a5cb3f939101aa0b65c6dcec5fd2efc0e39cbf2fdd4537bb90bffb9",
			"picture:1280x720:b689ed359e341a9949afd8bf1cf9ec2fe18c62c23de97881bb4e87f18a5e8b12",
			"picture:1280x720:cf9315de626607869717a88a90b80380f92af53e1cc35829edd1d34a18b41fa7"
		],
		"row-1": [
			"picture:1280x720:64ba0456c2e8cf47657a8b3ed4cbae5b6f302331f89e9b3d67d28d206d08f76c",
			"picture:1280x720:66980be0e7527af420ae92ff29c0908789377e8771ab5c0b7b9c0ff7be220ade",
			"picture:1280x720:67f3743a0d177bc00e0f6dd9da1bf65c5f69aa3e5086d3d418c78fbf252fbe0d",
			"picture:1280x720:89f627b0fa46e6e07e4927b8877dff1a7c3f436a2014c84a566b3ff9daae17fc",
			"picture:1280x720:9309666692e633b8f78d99ec6beabb2e33a260767c1676777d606a9d13c5dbb3",
			"picture:1280x720:9ef0b781f8dd724249584738632c12c8dd29350644830f49d7c7e5eff66f8f51",
			"picture:1280x720:a789f852b5b09ebbe3a7f65dd5d25bdad29c58d5f9e147fb44ab520341c1a786",
			"picture:1280x720:c3be20913aadb1548ef73320cbc81ce2c7de21e920cb2d36d2a2bae89389bcad"
		]
	},
	"OT:s01_02e.sob@native-choice-20960": {
		"row-1": [
			"picture:800x600:21ae5e7d7615bd1d789e6e2d760ccb5312d93cbd3d91f2073e4025b49f9a7bd8",
			"picture:800x600:fd8e2699497c807525f244a28529665e6dd9a92f45978fd64d6e632ae76d6b22"
		]
	},
	"OT:s01_04l.sob@native-choice-19192": {
		"row-1": [
			"picture:800x600:077bccc88aca4bab5df84b8f17de8bfd3d5d95edcf747eda7ec3d75f6895695e",
			"picture:800x600:08006f17523777a922c7efe2e10b1044da3f8ddf7140b0196c17d06a6992ac1c",
			"picture:800x600:6b63501fa27cbdf1bd9e4e4defe4b637fb79ce79c314117ea127dd553d235926"
		]
	},
	"OT:s01_08d4.sob@native-choice-54664": {
		"row-0": [
			"picture:800x600:e8d6c35f256129297f8ddcc7c26b8fcc0da67ab024cfccf0c48d4afe0d4bb256"
		]
	},
	"OT:s01_12b.sob@native-choice-23796": {
		"row-0": [
			"picture:800x600:2401ffe64dafde0aca4e975671a825fee1b4ad0df02d4edd8c27fe90814ab602",
			"picture:800x600:29f207a7ae330c45de67d00ce2b23cc2b8542a8c6081b1d106f5bd4825743739",
			"picture:800x600:3439f4ed3d35e136f0fb1d345a655eaf74285472b75ea31ac7e41dc8546e8292",
			"picture:800x600:40b6f4c5adbf99350106725df6fbf0c596dd6c3634b8d93d4eb65e656afc2450",
			"picture:800x600:67c6143ddc587e2c0b8bfb251575d41e255c86e9a8024bed7bc39ede0a09db66",
			"picture:800x600:94ff98803e05353a2759d48f7cc50514b25ba89d7bcc0fabc2e525c7b4be1a0a",
			"picture:800x600:be3f4a370ea15e431c62df227c17b010c9b717a4c4ab6237f335ba9f7167ff59",
			"picture:800x600:f42452af6261a736aab7ba3bc36fd2aac1ee84d2aff75dafe92eb6a2099b881f"
		]
	},
	"OT:s02_06f.sob@native-choice-26964": {
		"row-1": [
			"picture:800x600:5c82675c6f09bbfa07e41199969a43b25c64e6e2b2333017fc48ddbde065c7f2"
		]
	},
	"OT:s02_09c.sob@native-choice-14216": {
		"row-0": [
			"picture:800x600:cc85fea2c21525981c7f0aaba31e108bd78617e2c0800fd779ce570c8ba91f21"
		]
	},
	"OTA:11_3d0@ota:11_3d0:10223": {
		"row-2": [
			"picture:800x600:7b3fd366b9e1b8910fc87357dd961aeb8cc11390e5af61e00799b6a879baddde"
		]
	},
	"OTA:13_3c0@ota:13_3c0:9546": {
		"row-1": [
			"picture:800x600:30f92214b203b258345abd074ec56b2ee2834669b61a9658ff709cb680c08053"
		]
	}
}

var _catalog := Catalog.new()
var _rows: Dictionary = {}
var gate_banks: Array[String] = []
var _images: Dictionary = {}
var _root := ""


static func _tables_match(data_root: String, atlas_path: String) -> bool:
	return (not data_root.is_empty() and not atlas_path.is_empty()
			and _matches(atlas_path, ATLAS_SHA)
			and _matches(data_root.path_join(WRITE_TABLE), WRITE_TABLE_SHA)
			and _matches(data_root.path_join(CUE_TABLE), CUE_TABLE_SHA)
			and _matches(data_root.path_join(SPAN_CUE_TABLE), SPAN_CUE_TABLE_SHA)
			and _matches(data_root.path_join(SPAN_TABLE), SPAN_TABLE_SHA))


func inputs_match(data_root: String, atlas_path: String) -> bool:
	return data_root == _root and _tables_match(data_root, atlas_path) \
		and Integrity.file(data_root.path_join(Catalog.FILE)) == Catalog.SHA


func configure(data_root: String, atlas_path: String) -> bool:
	_rows.clear()
	_images.clear()
	gate_banks.clear()
	if not _tables_match(data_root, atlas_path) or not _catalog.configure(data_root):
		return false
	var expected := {}
	for options: Dictionary in PROVEN_CG.values():
		for images: Array in options.values():
			for image_id: String in images:
				expected[image_id] = true
	var found := {}
	for row: Dictionary in _catalog.rows():
		if row.kind == "cg" and expected.has(row.id):
			found[row.id] = row
	if found.size() != expected.size():
		return false
	for row: Dictionary in found.values():
		for gate: Array in row.gates:
			if gate[0] not in gate_banks:
				gate_banks.append(gate[0])
	_rows = found
	_root = data_root
	return true


func needs_flags(menu_id: String, row_id: String, mode: String) -> bool:
	if mode != Domain.PERSONAL or _rows.is_empty():
		return false
	for image_id: String in PROVEN_CG.get(menu_id, {}).get(row_id, []):
		if not _rows[image_id].gates.is_empty():
			return true
	return false


# The title gallery in cleared mode already grants every entry. A choice
# still has its own branch artwork. Do not infer unread history by clearing
# shared flags, and never let an index or digest cache confer permission.
func choice_hint(menu_id: String, row_id: String, profile: Dictionary, mode: String,
		visited: Callable, host, detail: Variant=null) -> String:
	if detail is Dictionary:detail["cg_count"]=0
	if _rows.is_empty() or mode not in [Domain.PERSONAL,Domain.CLEARED]:
		return ""
	var options: Dictionary = PROVEN_CG.get(menu_id,{})
	if not options.has(row_id) or not is_instance_valid(host) or not host.has_method("all_ages_enabled"):
		return ""
	var filtered: bool = host.all_ages_enabled()
	var complete := mode == Domain.CLEARED
	var count:=0
	for image_id: String in options[row_id]:
		if filtered and not host._age_rating.allows_gallery_entry(image_id,"picture"):
			continue
		var row: Dictionary = _rows[image_id]
		if not complete:
			if not _access_known(row,profile,visited) or _catalog.entitled(row,profile,mode,visited):
				continue
		var path := _root.path_join(row.image.file)
		if not FastArt.exists(path):
			continue
		if not _images.has(image_id):
			_images[image_id] = _matches(path,row.image.sha256)
		if _images[image_id]:
			count+=1
			# Only the live player's tooltip needs the number of pictures.
			# Keep the flowchart's first-hit shortcut and never rescan on hover.
			if not detail is Dictionary:break
	if detail is Dictionary:detail["cg_count"]=count
	return ("branch_cg" if complete else "cg") if count>0 else ""

# Keep the collection predicate distinct from branch guidance.
func has_new_cg(menu_id: String, row_id: String, profile: Dictionary, mode: String,
		visited: Callable, host = null) -> bool:
	return mode == Domain.PERSONAL and choice_hint(menu_id,row_id,profile,mode,visited,host) == "cg"


static func _access_known(row: Dictionary, profile: Dictionary, visited: Callable) -> bool:
	if row.gates.is_empty():
		return visited.is_valid()
	for gate: Array in row.gates:
		var flags: Variant = profile.get(gate[0], {})
		if not flags is Dictionary:
			return false
		var value: Variant = flags.get(str(int(gate[1])), 0)
		if not (value is int or (value is float and is_finite(value) and value == floor(value))):
			return false
	return true


static func _matches(path: String, sha: String) -> bool:
	return FastArt.exists(path) and FastArt.source_sha(path) == sha
