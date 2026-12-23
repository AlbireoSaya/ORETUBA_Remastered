extends RefCounted
## Stable 06C front between the original wait at 9173 and the next
## actor replacement. Both pages must have actually been committed.
const SCENE := "s03c_06c.tob"
const RUNTIME_KEY := "otr_06c_bg20c_v1"
const PRESENTATION_KEY := "otr_06c_bg20c_pages_v1"
const RUNTIME_SCHEMA := "wingless-otr-06c-bg20c-checkpoint/1"
const PAGES_SCHEMA := "wingless-otr-06c-bg20c-pages/1"
const PROGRAM := "otr-visual-live:s03c_06c.tob:8852-9244"
const BG := {"source":"OTR","scene":SCENE,"site":SCENE+"@9005","use_id":700086.0,
	"asset_key":"OTR:pic.lpk:bg20c.elg","role":"background_image"}
const D := {"source":"OTR","scene":SCENE,"site":SCENE+"@9062","use_id":700087.0,
	"asset_key":"OTR:chr.lpk:kob03d.elg","role":"character_image"}
const BGM := "res://media/56/562e51f4cba4c51ad61dd47e3a3b198d3f5fc62e8b86672959f473276713bcce.ogg"
const ORIGINAL := {
	8864: ["9704a721b5945e789cec248f986df67654766aa97921ca6bfc3b98638a44c6c3","otr_live_bgm88_committed",null],
	9005: ["fea6364cfccf18d97f6524bbcf7584bf2091128d87465eb0f43ae19dc68417ef","otr_page_background_prepared",BG],
	9062: ["243198e2fbb07bc7de0e30addd6c67caa8fa214c5aae466fe22dd7bf15352128","source_actor_bound",D],
	9111: ["c88d4913456a1940f59457e66b363f8fe0aa4606444c30fc971a23b4cb0e106e","source_actor_placed_immediate",null],
	9173: ["d08d66276fb98cc2dca34df7a7a9129f0f9051d7149556c89f3b3812f9b2b29c","otr_renderer_visible_complete",null],
}
const CANVAS := {"canvas":[800,600],"rect":[0,0,800,600]}
const WHITE := {"asset":{"solid_color":16777215},"args":CANVAS}

static func accepts_line(ref: Dictionary) -> bool:
	return ref.get("source")=="OTR" and ref.get("scene")==SCENE \
		and ref.get("step") in ["line-46","line-47","line-48","line-49"]

static func receipt_stage(program: Dictionary, receipt: Dictionary) -> bool:
	if program.get("id")!=PROGRAM or receipt.get("status")!="otr_live_visual_committed" \
			or receipt.get("program_id")!=PROGRAM:
		return false
	var seen := []
	for row: Dictionary in program.get("source_records",[]):
		var pc := int(row.origin_site.get("start",-1))
		if ORIGINAL.has(pc) and row.origin_site.get("sha256")==ORIGINAL[pc][0]:
			seen.append(pc)
	if seen!=ORIGINAL.keys():
		return false
	seen.clear()
	for row: Dictionary in receipt.get("source_receipts",[]):
		var pc := int(row.get("source_pc",-1))
		if not ORIGINAL.has(pc):
			continue
		var expected: Array=ORIGINAL[pc]
		if row.get("status")!=expected[1] or row.get("request")!=expected[2]:
			return false
		var native: Dictionary=row.get("receipt",{})
		if native.get("ok")!=true:
			return false
		if pc==9173 and native.get("actual_visible_commit")!=true:
			return false
		if pc==8864 and native.get("physical_sha256")!=BGM.get_file().get_basename():
			return false
		seen.append(pc)
	return seen==ORIGINAL.keys()

static func same_owner(a: Dictionary,b: Dictionary) -> bool:
	for k: String in ["scene","epoch","visit_id","source_owner"]:
		if not a.get(k) is String or a[k].is_empty() or a[k]!=b.get(k):
			return false
	return a.scene==SCENE

static func checkpoint(ref: Dictionary, owner: Dictionary, receipt_owner: Dictionary) -> Dictionary:
	if not accepts_line(ref) or not same_owner(owner,receipt_owner):
		return {}
	return {"schema":RUNTIME_SCHEMA,"scene":SCENE,"step":ref.step,"epoch":owner.epoch,
		"visit_id":owner.visit_id,"source_owner":owner.source_owner,"prior_program":PROGRAM,"settled_pc":9173}

static func runtime_matches(runtime: Dictionary, pin: Variant, expected_owner: Dictionary) -> bool:
	return (pin is Dictionary and pin.size()==8 and pin.get("schema")==RUNTIME_SCHEMA
		and same_owner(pin,expected_owner) and pin.get("step")==runtime.reference.step
		and accepts_line(runtime.reference) and pin.get("prior_program")==PROGRAM
		and pin.get("settled_pc")==9173 and runtime.get("epoch")==pin.epoch and runtime.get("visit_id")==pin.visit_id)

static func stable_frame(stage: Dictionary) -> bool:
	var back: Dictionary=stage.get("background",{})
	var bg: Dictionary=back.get("asset",{})
	var layers: Dictionary=stage.get("layers",{})
	var actor: Dictionary=layers.get("0:0",{})
	var asset: Dictionary=actor.get("asset",{})
	var geometry: Dictionary=asset.get("geometry",{})
	var rect: Variant=actor.get("rect")
	if (bg.get("image_selection_request")!=BG or back.get("args")!=CANVAS
		or layers.size()!=1 or asset.get("image_selection_request")!=D
		or geometry.get("native_size")!=[251.0,498.0] or geometry.get("native_origin")!=[255.0,102.0]
		or actor.get("canvas")!=[800.0,600.0] or actor.get("z")!=20
		or actor.get("opacity",1.0)!=1.0 or actor.get("clip_to_canvas")!=true
		or not rect is Array or rect.size()!=4):
		return false
	for i: int in 4:
		if not (rect[i] is int or rect[i] is float) or not is_finite(float(rect[i])) \
				or absf(float(rect[i])-[605.0,102.0,251.0,498.0][i])>0.002:
			return false
	return true

static func pair_matches(runtime: Dictionary, value: Dictionary) -> bool:
	if not runtime.has(RUNTIME_KEY):
		return not value.has(PRESENTATION_KEY)
	var p: Variant=value.get(PRESENTATION_KEY)
	var stage: Variant=value.get("stage")
	var audio: Variant=value.get("sounds",{}).get("bgm",{})
	return (p is Dictionary and p.size()==4 and p.get("schema")==PAGES_SCHEMA
		and p.get("proof")==runtime.get(RUNTIME_KEY) and p.get("front") is int and p.front in [0,1]
		and p.get("sequence") is int and p.sequence in range(1,96)
		and stage is Dictionary and stable_frame(stage) and audio is Dictionary and audio.get("path")==BGM
		and audio.get("loop")==true and (audio.get("position") is float or audio.get("position") is int)
		and is_finite(float(audio.position)) and audio.position>=0)

