"""Transfer one checked scene into a restore without rebuilding the cue list."""
from overlay import edit,read
def install(new):
    k='formal/session.gd'
    s=new[k].decode()
    s=edit(s,'legacy_ot := false, np_revision: Variant = null) -> Dictionary:',
        'legacy_ot := false, np_revision: Variant = null, review:=false, consume:=false) -> Dictionary:')
    s=edit(s,'\tvar scene := _store.load_scene(ref["source"], ref["scene"])','''	if (review or consume) and not legacy_ot:
		var reused:=_same_view(ref,whole,consume)
		if not reused.is_empty():return reused
	var scene := _store.load_scene(ref["source"], ref["scene"])''')
    s=edit(s,'\t\t_cues.last_error=""\n\tif projection.is_empty()', '''		_cues.last_error=""
		if review:_retain_view(ref,whole,projection)
	if projection.is_empty()''')
    s=edit(s,'\t\tprojection=_cues.apply(scene,whole,addition)','''		projection=_cues.apply(scene,whole,addition)
		if review and not legacy_ot and ref.source in ["OTA","OTV","OTR"]:
			_retain_side(ref,whole,scene,projection)''')
    s=edit(s,'var doc := _load_target_scene(cursor, whole_view, legacy_ot, np_revision)',
             'var doc := _load_target_scene(cursor, whole_view, legacy_ot, np_revision,true)')
    s=edit(s,'var doc := _load_target_scene(ref, "opening" if opening else "inherited")',
             'var doc := _load_target_scene(ref, "opening" if opening else "inherited",false,null,true)')
    s=edit(s,'_scene = _load_target_scene(_reference, _whole_view(_whole_upgrade_visit), _legacy_ot_view)',
             '_scene = _load_target_scene(_reference, _whole_view(_whole_upgrade_visit), _legacy_ot_view,null,false,true)\n\t_reviewed={}')
    # Never give a handler a mutable alias of the pending view's step.
    s=edit(s,'\t\tif step.get("resolver") in ["ot.plan_choice", "otr.ai_choice_01d"] and event.get("kind") != "choice"',
             '''		if not _reviewed.is_empty() and is_same(_reviewed.doc,doc):
			step=step.duplicate(true)
		if step.get("resolver") in ["ot.plan_choice", "otr.ai_choice_01d"] and event.get("kind") != "choice"''')
    new[k]=(s+'\n\n'+read('snapshot.gdpart')).encode()
