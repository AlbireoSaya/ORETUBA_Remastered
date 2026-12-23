extends RefCounted
## Recover the original wait boundary, independently of the saved device state.
const KEY := "otr_r24_bookmark_v1"
const SCENE := "s03_24.tob"


static func targets(runtime: Dictionary) -> bool:
	var ref: Dictionary = runtime.get("reference", {})
	return ref.get("source") == "OTR" and ref.get("scene") == SCENE


static func pair_matches(runtime: Dictionary, presentation: Dictionary) -> bool:
	if not targets(runtime):
		return not presentation.has(KEY)
	var saved: Variant = presentation.get(KEY)
	var run: Variant = runtime.get("state", {}).get("otr", {}).get("r24_coda")
	if not saved is Dictionary or not run is Dictionary or not run.get("frame") is Dictionary:
		return false
	var frame: Dictionary = run.frame
	return saved.get("schema") == KEY and runtime.get("entry_pending") == false \
		and runtime.get("event", {}).get("kind") == "line" and frame.get("role") == "ordinary" \
		and run.get("phase") == "live" and saved.get("frame") == frame \
		and frame.get("epoch") == runtime.get("epoch") and frame.get("body_visit") == runtime.get("visit_id") \
		and saved.get("step") == runtime.reference.get("step") \
		and saved.get("next") == run.get("next") and saved.get("pc") == run.get("voice_armed_at") \
		and saved.get("reads") == run.get("source_wait_order")


static func scope(runtime: Dictionary, story) -> Dictionary:
	if not targets(runtime) or runtime.get("product_id") != "main":
		return {}
	var state: Dictionary = runtime.get("state", {})
	var ot: Dictionary = state.get("ot", {})
	var parent: Dictionary = ot.get("parent", {})
	var otr: Dictionary = state.get("otr", {})
	var flags: Dictionary = otr.get("flags", {})
	var run: Dictionary = otr.get("r24_coda", {})
	var previous: Dictionary = otr.get("coda", {})
	var frame: Dictionary = run.get("frame", {})
	var gate: Dictionary = run.get("original_gate", {})
	var ref: Dictionary = runtime.reference
	var event: Dictionary = runtime.get("event", {})
	var pc := int(run.get("voice_armed_at", -1))
	var pin: Dictionary = story.line_voice(pc)
	if pin.is_empty() or ref.get("step") != "r24:%d" % pc or event.get("kind") != "line" \
			or event.get("reference") != ref or event.get("epoch") != runtime.get("epoch") \
			or event.get("visit_id") != runtime.get("visit_id") or runtime.get("entry_pending") != false \
			or run.get("phase") != "live" or run.get("next") != story.ordinal(pc) \
			or frame.get("role") != "ordinary" or frame.get("entry_site") != 146 \
			or not runtime.get("epoch") is String or not runtime.get("visit_id") is String \
			or not otr.get("owner") is String or str(otr.get("owner", "")).is_empty() \
			or frame.get("epoch") != runtime.epoch or frame.get("body_visit") != runtime.visit_id \
			or frame.get("source_owner") != otr.get("owner") or frame.get("frame_id") != parent.get("stack_frame_id") \
			or parent.get("epoch") != runtime.epoch or str(frame.get("frame_id", "")).is_empty() \
			or runtime.get("native_cursor") != {"source":"OTR","scene":SCENE,"coordinate":"TOB_FILE","site":146} \
			or not ot.get("pending", {}).is_empty() or gate.get("cache") != 0 \
			or previous.get("epoch") != runtime.epoch or previous.get("parent_frame_id") != frame.frame_id \
			or previous.get("body_visit") != frame.get("from_visit") or previous.get("body_done") != true \
			or previous.get("stage_started") != true or previous.get("r24_original_gate") != gate \
			or previous.get("silences") != {"2177":true,"4798":true} \
			or flags.get("609") != 0 or flags.get("608") != 1 or flags.get("734") != 0:
		return {}
	var read_steps: Array = []
	var read_waits: Array = []
	var last_wait := ""
	for line: Dictionary in story.source.public_line_alignment:
		if int(line.r_display_pc) >= pc:
			break
		read_steps.append(line.public_step)
		read_waits.append(int(line.r_wait_pc))
		last_wait = line.r_wait_sha256
	if run.get("step_order") != read_steps or run.get("source_wait_order") != read_waits \
			or run.get("last_wait_sha256", "") != last_wait:
		return {}
	return {"source":"OTR","scene":SCENE,"site":pc,"source_pc":pc,"record_sha256":story.at(pc).sha256,
		"epoch":runtime.epoch,"visit_id":runtime.visit_id,"source_owner":otr.owner,"frame_id":frame.frame_id,
		"actual_source_cursor":true,"actual_source_owner":true,"voice":pin.uri}
