# Nested and failed reads operate on detached, synthetic scripts in QA_OUT.
const QAInputs = preload("res://formal/session_cue_catalog.gd")
const QAPacks = preload("res://formal/session_cue_packs.gd")
const QAManuscript = preload("res://formal/manuscript.gd")
var _outer_ref: WeakRef
var _nested_ref: WeakRef
var _accepted := {}
var _fixture := ""
var _read_scope: SessionCode


func _scope_cases() -> void:
	_read_scope = SessionCode.new()
	var session := _read_scope
	var store = session._store
	var original_supplements := QAManuscript._supplements
	QAManuscript._supplements = {"unused":{}}
	var script := {"schema":"vn-execution/1","source":"OT","scene":"demo","entry":"a",
		"steps":[{"kind":"line","id":"a","anchor":{"probe":["original"]}},{"kind":"end","id":"b"}]}
	_fixture = JSON.stringify(script)
	_write_fixture("demo.json",_fixture)
	script.scene = "earlier"
	var earlier := JSON.stringify(script)
	_write_fixture("earlier.json",earlier)
	script.scene = "demo"
	script.source = "OTR"
	var other_source := JSON.stringify(script)
	_write_fixture("otr.json",other_source)
	store._pack_root = folder
	store._scene_files = {"OT":{"demo":{"file":"demo.json","sha256":_fixture.sha256_text()},
		"earlier":{"file":"earlier.json","sha256":earlier.sha256_text()}},
		"OTR":{"demo":{"file":"otr.json","sha256":other_source.sha256_text()}}}
	# A packed empty overlay, with a valid entry proof, exercises the normal
	# cue projection and its retirement and ordering checks.
	var catalog := QAInputs.new()
	var empty := QAPacks.pack([])
	catalog._bytes = empty.bytes
	for scene: String in ["demo","earlier"]:
		var key := "OT:"+scene
		catalog.scenes[key] = PackedInt32Array([0,empty.bytes.size(),empty.size])
		var plan = session._cues.opening_plan
		plan._packed = true
		plan.rows[scene] = QAPacks.pack({"entry_step":"a","retire_legacy_ids":[]})
		plan.patches[key] = empty
	session._cues._catalog = catalog
	session._cues._patches = catalog.scenes
	_accepted = _qa_projection()
	checks.fixture_projection = _accepted.get("entry") == "a" and _accepted.has("cue_revision")
	checks.scope_returns = session.with_slot_projection(_outer_scope)
	checks.leave_scope = session._slot_projection==null and _outer_ref.get_ref()==null
	checks.rollback_clean = not session.with_slot_projection(_reject_scope) and session._slot_projection==null
	checks.allow_retry = session.with_slot_projection(_retry_scope) and session._slot_projection==null
	checks.final_independent = _qa_projection()==_accepted
	QAManuscript._supplements = original_supplements


func _qa_projection(scene: String = "demo", view: Variant = "opening", source: String = "OT") -> Dictionary:
	return _read_scope._load_target_scene({"source":source,"scene":scene},view)


func _outer_scope() -> bool:
	var session := _read_scope
	var store = session._store
	_outer_ref = session._slot_projection
	var live = _outer_ref.get_ref()
	checks.starts_empty = live.doc.is_empty()
	var a := _qa_projection()
	checks.kept = a==_accepted and live.doc==a and not is_same(a,live.doc)
	a.steps[0].anchor.probe[0]="local"
	var b := _qa_projection()
	checks.unmodified = b==_accepted and not is_same(a.steps,b.steps) and not is_same(live.doc.steps[0].anchor,b.steps[0].anchor)
	b.steps[0].anchor.probe[0]="different"
	checks.still_private = live.doc==_accepted and _qa_projection()==_accepted
	checks.earlier = _qa_projection("earlier").get("scene")=="earlier" and live.doc==_accepted
	checks.different_source = _qa_projection("demo",false,"OTR").get("source")=="OTR" and live.doc==_accepted
	checks.wrong_plan = _qa_projection("demo","inherited").is_empty() and live.doc==_accepted
	checks.scope_again = session.with_slot_projection(_nested_scope)
	checks.back_to_parent = session._slot_projection.get_ref()==live and _nested_ref.get_ref()==null and _qa_projection()==_accepted
	var plan = session._cues.opening_plan
	var before: Dictionary = plan.rows.demo
	plan.rows.demo = QAPacks.pack({"entry_step":"invalid","retire_legacy_ids":[]})
	checks.repeat_plan_check = _qa_projection().is_empty()
	plan.rows.demo = before
	checks.restore_plan = _qa_projection()==_accepted and session._cues.last_error.is_empty()
	QAManuscript._supplements.demo = {"source":"OT","scene":"demo","scene_sha256":"bad"}
	checks.supplement_rejected = _qa_projection().is_empty()
	QAManuscript._supplements.erase("demo")
	var corrupted := _fixture.replace('"b"','"c"')
	_write_fixture("demo.json",corrupted)
	checks.same_length_denied = corrupted != _fixture and corrupted.length()==_fixture.length() and _qa_projection().is_empty()
	store._scene_files.OT.demo.sha256 = corrupted.sha256_text()
	checks.renewed_source = _qa_projection().steps[1].id=="c" and live.doc.steps[1].id=="b"
	store._scene_files.OT.demo.sha256 = _fixture.sha256_text()
	store._scene_files.OT.demo.file = "absent.json"
	checks.absent_rejected = _qa_projection().is_empty()
	store._scene_files.OT.demo.file = "demo.json"
	_write_fixture("demo.json",_fixture)
	store._pack_root = folder.path_join("unrelated-root")
	checks.other_root = _qa_projection().is_empty()
	store._pack_root = folder
	checks.allowed_rollback = _qa_projection()==_accepted and store.last_error.is_empty()
	return true


func _nested_scope() -> bool:
	_nested_ref = _read_scope._slot_projection
	checks.separate_operation = _outer_ref.get_ref()!=_nested_ref.get_ref() and _nested_ref.get_ref().doc.is_empty()
	checks.inner_owner = _qa_projection("earlier").get("scene")=="earlier" and _nested_ref.get_ref().doc.scene=="earlier"
	return true


func _reject_scope() -> bool:
	_outer_ref = _read_scope._slot_projection
	checks.reject_lifetime = not _qa_projection().is_empty()
	return false


func _retry_scope() -> bool:
	checks.failed_owner_expired = _outer_ref.get_ref()==null and _read_scope._slot_projection.get_ref().doc.is_empty()
	return _qa_projection()==_accepted
