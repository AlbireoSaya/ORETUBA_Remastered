"""Generate the small, reproducible OT boundary patch from the unchanged stage01 PCK."""
from pathlib import Path
import sys,hashlib,json,os,re
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
Y=HERE.parents[1]
WORK=ROOT/'临时/Wingless-Jump211-20261220/story'
TMP=WORK/'tmp'
TMP.mkdir(parents=True,exist_ok=True)
for key in ('TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','XDG_CACHE_HOME'):
    os.environ[key]=str(TMP)
sys.dont_write_bytecode=True
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
BASE=ROOT/'临时/Wingless-Stage210-20261220/release/stage01/Wingless.pck'
PIN='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
DATA=ROOT/'成品/我们没有翅膀 重制版/formal_data'
def sha(b):return hashlib.sha256(b).hexdigest()
def patch(source,old,new):
    assert source.count(old)==1,old
    return source.replace(old,new)
def files():
    b=BASE.read_bytes()
    assert sha(b)==PIN
    return parse(b)

def changes(base):
    s=base['formal/session.gd'].decode()
    p=base['formal/presentation.gd'].decode()
    assert sha(s.encode())=='4fb78ad9344c835e5dadb2e80c294cc9b36a1acd65729c6bf5e0739123f3a0e8'
    assert sha(p.encode())=='4ebf4f9e0fafcbce3b503642ba4789ca00555270e0061121cdf9bff2cc02347e'
    s=patch(s,'\tvar input_pin:Dictionary=pin.duplicate(false)\n','''\tvar input_pin:Dictionary=pin.duplicate(false)
\t# Do not extend overlapping preflight to a restricted destination.
\tif selected_plan == _cues.whole_plan and (not _age_enabled or (_age_rating != null \\
\t\t\tand _age_rating.ready and protected_age_reference(ref).is_empty())):
\t\tvar pulse := _outgoing_pulse(actual_source_edge)
\t\tif not pulse.is_empty():
\t\t\tinput_pin["outgoing_pulse_ms"] = pulse
''')
    s+='''
# Only a real OT jump/dispatch after the last dialogue can carry this
# overlay. Inspect the executing view, including any native suppression.
func _outgoing_pulse(edge: Dictionary) -> Array:
\tif _reference.get("source") != "OT" or edge.get("kind") not in ["jump","dispatch"] \\
\t\t\tor edge.get("step") != _reference.get("step") or _scene.get("scene") != _reference.get("scene"):
\t\treturn []
\tvar steps: Array = _scene.steps
\tif steps.size() < 3 or steps[-1].id != edge.step or steps[-1].kind != edge.kind:
\t\treturn []
\t# Original visual and audio cues may follow the final line before H1.
\t# They keep their own guards and run normally before this check.
\tvar index := steps.size() - 2
\twhile index > 0 and steps[index].get("verified_source_cue") == true and steps[index].kind == "action":
\t\tindex -= 1
\tif index < 1 or steps[index].kind != "line":
\t\treturn []
\tindex -= 1
\twhile index > 0 and steps[index].get("verified_source_cue") == true and steps[index].kind == "action":
\t\tindex -= 1
\tvar fade: Dictionary = steps[index]
\tif fade.get("command") != "stage.fade" or fade.get("wait") != "none" \\
\t\t\tor fade.has(SessionCues.SPAN_SKIP) or fade.has(SessionCues.CONDITIONAL_SKIP) or fade.has(SessionCues.LEGACY_SKIP):
\t\treturn []
\tvar args: Dictionary = fade.get("args",{})
\tvar phases: Array = args.get("phase_ms",[])
\tif args.get("mode") != "black_pulse" or args.get("direction") != "out" or phases.size() != 2 \\
\t\t\tor phases[0] <= 0 or phases[1] <= 0 or phases[0] + phases[1] != args.get("duration_ms"):
\t\treturn []
\treturn phases.duplicate()
'''
    p=patch(p,'\tfor tween:Variant in _stage._tweens.values():\n\t\tif is_instance_valid(tween) and tween.is_running():return {}\n','''\tfor slot: Variant in _stage._tweens:
\t\tvar tween: Variant = _stage._tweens[slot]
\t\tif is_instance_valid(tween) and tween.is_running():
\t\t\tif slot != Stage.FADE_SLOT or marker.get("plan_sha256") != _whole_upgrade_plan_sha \\
\t\t\t\t\tor not _independent_under_pulse(pin):
\t\t\t\treturn {}
''')
    p+='''
# The legacy overlay draws above the source compositor. Its own clock
# runs through the independent seed and releases to zero without changing
# either logical page. A restored pulse may have only the second leg left.
func _independent_under_pulse(pin: Dictionary) -> bool:
\tvar times: Array = pin.get("outgoing_pulse_ms",[])
\tif times.size() != 2 or pin.get("initial_source_route",{}).get("independent_target_clear_group1") != true:
\t\treturn false
\tvar phases: Array = _stage._motion_specs.get(Stage.FADE_SLOT,{}).get("phases",[])
\tif phases.size() not in [1,2] or phases[-1].get("alpha") != 0.0:
\t\treturn false
\tvar tail := float(phases[-1].get("duration",0.0))
\tif tail <= 0.0 or tail > float(times[1])/1000.0 + 0.000001:
\t\treturn false
\tif phases.size() == 1:
\t\treturn true
\tvar head := float(phases[0].get("duration",0.0))
\treturn phases[0].get("alpha") == 1.0 and head > 0.0 and head <= float(times[0])/1000.0 + 0.000001 \\
\t\tand is_equal_approx(tail, float(times[1])/1000.0)
'''
    p=patch(p,'\t\tif pc < 1268 or pc > 10340:\n','''\t\tif (pc < 1268 or pc > 10340) and pc not in [21940,21992,22884,22936,24564,24616,27072,27124]:
''')
    c=base['formal/session_cues.gd'].decode()
    assert sha(c.encode())=='544f53854d4132ed0edf012e99e880628d0339f7dfeb366b3d5e04d2b84bda84'
    c=patch(c,'\t\tvar interval := _bridge_interval(scene)\n\t\tif not interval.is_empty():\n\t\t\tactive_inputs = active_inputs + [interval]\n','''\t\t# The three standalone CG spans require no existing OT host.
\t\t# The default route reaches them with a live owner from +13088.
\t\t# Replace just that pinned span overlay with its four complete
\t\t# source pairs, including the missing first shot at +21940.
\t\tvar spans := -1
\t\tfor i: int in default_inputs.size():
\t\t\tif default_inputs[i].leaf == "presentation-ot-stage-cg-span-cues-v1.json" \\
\t\t\t\t\tand default_inputs[i].sha256 == "afaa6d95b23a50ed4261fee5f421a1aa5cd1100146debbf5c89e0964c8fd104e":
\t\t\t\tspans = i
\t\tvar interval := _bridge_interval(scene,spans >= 0)
\t\tif not interval.is_empty():
\t\t\tactive_inputs = default_inputs + [interval]
\t\t\tif spans >= 0:
\t\t\t\t# Source progress belongs between each new shot and wait.
\t\t\t\t# Keep the original writes at their existing anchors. Only
\t\t\t\t# replace the superseded visual pair and its suppression.
\t\t\t\tvar writes: Dictionary = default_inputs[spans].duplicate(true)
\t\t\t\twrites.data.span_suppress = []
\t\t\t\tfor group: Dictionary in writes.data.before:
\t\t\t\t\tgroup.actions = group.actions.filter(func(a: Dictionary) -> bool:
\t\t\t\t\t\treturn a.command not in ["ot.stage_cg_shot","ot.stage_cg_wait"])
\t\t\t\tactive_inputs[spans] = writes
''')
    c=patch(c,'func _bridge_interval(scene: Dictionary) -> Dictionary:', 'func _bridge_interval(scene: Dictionary, include_shots: bool) -> Dictionary:')
    c=patch(c,'\tfor index in range(2,29):\n','''\tvar indices := range(2,29)
\tif include_shots:
\t\tindices.append_array(range(36,40))
\tfor index in indices:
''')
    c=patch(c,'\tif count != 37 or before.size() != 27 or skip.size() != 27 or shift.size() != 3:\n','''\tif before.size() != indices.size() or skip.size() != indices.size() \\
\t\t\tor count != (45 if include_shots else 37) or shift.size() != (5 if include_shots else 3):
''')
    c=patch(c,'(inherited_plan.plan_sha + "/ot-14j1-1268-10340/v1")','(inherited_plan.plan_sha + ("/ot-14j1-1268-10340+21940-27124/v2" if include_shots else "/ot-14j1-1268-10340/v1"))')
    p=slot_projection(p)
    after={'formal/session.gd':s.encode(),'formal/presentation.gd':p.encode(),'formal/session_cues.gd':c.encode()}
    validator='formal/session_cue_catalog.gd'
    guard=base[validator].decode()
    graph=[]
    for name in ['VALIDATORS','A1_EXTRA']:
        members=re.search(r'const '+name+r' := \[(.*?)\]',guard,re.S)[1]
        graph.extend(re.findall(r'"res://([^"]+)"',members))
    def seal(overrides):
        return sha('\n'.join(sha(overrides.get(name,base[name])) for name in graph).encode())
    assert len(graph)==11 and seal({})=='794f839b339fbc94cc8ae11fda4306b04818ab5e5765c67c259335dc98836e74'
    after[validator]=patch(guard,seal({}),seal(after)).encode()
    optional='formal/presentation_optional_inputs.gd'
    owner=base[optional].decode()
    graph=re.findall(r'"res://([^"]+)"',owner[owner.index('const CODE_SCRIPTS'):owner.index('const INPUTS :=')])
    assert len(graph)==19 and seal({})=='c5a45da0c19cdccb24a68dee54f1e172132619fbd716f8d9ce5d64e9d71a03be'
    after[optional]=patch(owner,seal({}),seal(after)).encode()
    return after

def slot_projection(p):
    ex=DATA/'执行稿/r07'
    item=next(row for row in json.loads((ex/'manifest.json').read_bytes())['scenes'] if row['source']=='OT' and row['scene']=='s01_14k.sob')
    data=(ex/item['file']).read_bytes()
    assert sha(data)=='06483798d84c92bb116a09e0dd8554bf6cc31d901ed36cb3f015922389d0029a'
    frames={}
    for step in json.loads(data)['steps']:
        if step['kind']!='line':continue
        pc=step['origin']['site']['source_address']
        if not 840<pc<17340:continue
        frames[step['id']]=next(shot for wait,shot in [(13896,13844),(7696,7644),(5096,5044),(840,788)] if pc>wait)
    assert len(frames)==175 and frames['line-11']==788 and frames['line-368']==13844
    p=patch(p,'var _ot_replay_span\n','var _ot_replay_span\nvar _ot_loaded_span\n')
    p=patch(p,'\t_ot_replay_span = null\n','\t_ot_replay_span = null\n\t_ot_loaded_span = null\n')
    p=patch(p,'\tif (_ot_stage_cg_span.has_pending() or replay_pending) and (action.has("actions")', '''\tvar loaded_pending: bool = _ot_loaded_span != null and _ot_loaded_span.has_pending()
\tif (_ot_stage_cg_span.has_pending() or replay_pending or loaded_pending) and (action.has("actions")''')
    p=patch(p,'\t\t\tif (replay_pending and not replay) or (replay and _ot_stage_cg_span.has_pending()):\n','''\t\t\t# The normal story and Gallery use the same physical image
\t\t\t# binding. Keep their admissions, pending jobs and flags separate.
\t\t\tvar bound_story: bool = location.get("source") == "OT" and location.get("scene") == "s01_14k.sob" \\
\t\t\t\tand action.get("verified_source_cue") == true and not action.has("ot_recall_visit") \\
\t\t\t\tand action.get("source_flags",{}).get("892") == 0 and action.get("source_flags",{}).get("905") == 0
\t\t\tif loaded_pending:
\t\t\t\tif not bound_story or replay or replay_pending or _ot_stage_cg_span.has_pending():
\t\t\t\t\treturn {"ok":false,"status":"cg_span_visit_changed"}
\t\t\t\treturn await _ot_loaded_span.run(location,action,_stage,_catalog,_ot_stage_capabilities)
\t\t\tif bound_story and command == "ot.stage_cg_shot" and not replay and not replay_pending \\
\t\t\t\t\tand not _ot_stage_cg_span.has_pending() and _jump_prior_bound():
\t\t\t\t_ot_loaded_span = ReplayPictures.ReplaySpan.new(_ot_stage_cg_span,ReplayPictures.REPLAY_BACKGROUNDS)
\t\t\t\treturn await _ot_loaded_span.run(location,action,_stage,_catalog,_ot_stage_capabilities)
\t\t\tif (replay_pending and not replay) or (replay and _ot_stage_cg_span.has_pending()):
''')
    p=patch(p,'\t\tselected = selected.merged({"presentation":_bridge_saved_view(runtime,selected.presentation)},true)\n','''\t\tvar restored := _bridge_saved_view(runtime,selected.presentation)
\t\tselected = selected.merged({"presentation":_jump_saved_view(runtime,restored)},true)
''')
    p+='''
# Only a bound main-story image can use the strict rendition comparison.
# The span independently verifies the exact asset, slot, use, raster and
# displayed texture, then performs its ordinary flag and wait checks.
func _jump_prior_bound() -> bool:
\tvar asset: Dictionary = _stage._background_data.get("asset",{})
\tvar req: Dictionary = asset.get("image_selection_request",{})
\tvar site: Variant = req.get("site")
\treturn asset.get(Pictures.MARKER) == true and req.get("source") == "OT" \\
\t\tand req.get("scene") == "s01_14k.sob" and (site == 788 or site == 5044 or site == 7644)

# Keep the serialized overlay and clock intact. At the first dialogue a
# quick save can catch the last legacy pulse before its clock runs out.
# Both legs of stage[41] are linear 1.2 s. Match the remaining durations
# to the actual saved opacity, not just a black tint or a fade direction.
func _jump_overlay_matches(stage: Dictionary) -> bool:
\tvar alpha: Variant = stage.get("black_alpha")
\tvar motion: Dictionary = stage.get("fade_motion",{})
\tif not (alpha is float or alpha is int) or not is_finite(alpha) or alpha < 0 or alpha > 1:
\t\treturn false
\tif motion.is_empty():
\t\treturn is_zero_approx(alpha)
\tvar parts: Variant = motion.get("phases")
\tif motion.size() != 1 or not parts is Array or parts.size() not in [1,2]:
\t\treturn false
\tfor phase: Variant in parts:
\t\tif not phase is Dictionary or phase.size() != 2 or not phase.has("alpha"):
\t\t\treturn false
\t\tvar duration: Variant = phase.get("duration")
\t\tif not (duration is float or duration is int) or not is_finite(duration) or duration <= 0 or duration > 1.200001:
\t\t\treturn false
\tif parts[-1].alpha != 0.0:
\t\treturn false
\tif parts.size() == 1:
\t\treturn absf(float(alpha) - float(parts[0].duration)/1.2) <= 0.0001
\treturn parts[0].alpha == 1.0 and is_equal_approx(parts[1].duration,1.2) \\
\t\tand absf(float(alpha) - (1.0-float(parts[0].duration)/1.2)) <= 0.0001

# Old saves from a fast advance can still display 14j1's final, fully
# settled black front and its EC28 spare during the first four 14k shots.
# Project the actual source frame without re-entering either scene, changing
# the visit or writing a cue/CG receipt. A protected slot has no stage here.
func _jump_saved_view(runtime: Dictionary, value: Dictionary) -> Dictionary:
\tvar ref: Dictionary = runtime.get("reference",{})
\tif ref.get("source") != "OT" or ref.get("scene") != "s01_14k.sob" or runtime.get("product_id") != "main" \\
\t\t\tor runtime.has("whole_upgrade_visit_v1") or runtime.get("entry_pending") != false \\
\t\t\tor not runtime.get("native_cursor",{}).is_empty() or _catalog == null or not Pictures.enabled(_catalog) \\
\t\t\tor _whole_upgrade_plan_sha != "bce295d23d6daa9a2347d8f9d30a9caf9408d63457a40fe9f56536e17a2bce13" \\
\t\t\tor _whole_upgrade_program_sha != "46446dcb3add4eac0a5a00cdb7ad846af6a513ba6b79bb58e494cb373cd341d3":
\t\treturn value
\tvar stage: Dictionary = value.get("stage",{})
\tvar prior: Dictionary = stage.get("ot_stage_scope",{})
\tvar visit: String = runtime.get("visit_id","")
\tif not visit.is_valid_int() or visit.to_int() < 2 \\
\t\t\tor prior != {"source":"OT","scene":"s01_14j1.sob","visit_id":str(visit.to_int()-1)} \\
\t\t\tor stage.get("background",{}).get("asset",{}).get("solid_color") != 0 \\
\t\t\tor not _jump_overlay_matches(stage) or not is_zero_approx(stage.get("eye_amount",1.0)):
\t\treturn value
\tvar event: Dictionary = runtime.get("event",{})
\tvar approx: Dictionary = runtime.get("approx_visit_v1",{})
\tvar ot: Dictionary = runtime.get("state",{}).get("ot",{})
\tvar flags: Dictionary = ot.get("flags",{})
\tif event.get("kind") != "line" or event.get("reference") != ref or event.get("step") != ref.get("step") \\
\t\t\tor event.get("visit_id") != visit or event.get("epoch") != runtime.get("epoch") \\
\t\t\tor runtime.get("normal_source_history_v1",{}) != {"schema":"ot-normal-source-history/1","epoch":runtime.epoch,"visit_id":visit} \\
\t\t\tor runtime.get("lighting_state_v1",{}).get("known") != true or not ot.get("replay_context",{}).is_empty() \\
\t\t\tor approx.get("normal_G892_zero") != true or approx.get("scene") != ref.scene \\
\t\t\tor approx.get("epoch") != runtime.epoch or approx.get("visit_id") != visit \\
\t\t\tor flags.get("905") != 0 or flags.get("892") != 0 or flags.get("787") != 0 or flags.get("788") != 0:
\t\treturn value
\tfor field: String in ["layers","pending_background","previous_background","previous_motion","eye_asset","eye_motion"]:
\t\tif not stage.get(field,{}).is_empty():
\t\t\treturn value
\tvar chapter: Dictionary = stage.get("chapter01",{})
\tvar spare: Dictionary = chapter.get("pending",{})
\tvar owner: Dictionary = stage.get("ot_approx_stage",{})
\tif chapter.has("opening") or chapter.get("phase") != 0 or not chapter.get("transition",{}).is_empty() \\
\t\t\tor not chapter.get("prior",{}).is_empty() or not chapter.get("quake",{}).is_empty() \\
\t\t\tor not spare.get("layers",{}).is_empty() or spare.get("background",{}).get("asset",{}).get("files",{}).get("main") != SavedBlack.SPARE \\
\t\t\tor owner.get("schema") != "wingless-ot-approx-stage-state/1" or owner.get("scope") != prior \\
\t\t\tor not owner.get("assets",{}).is_empty() or not owner.get("portrait_zoom_tasks",{}).is_empty() \\
\t\t\tor owner.get("extra_layers") != [{},{}] or owner.get("model",{}).get("publication_pending") != false \\
\t\t\tor not owner.get("transition",{}).get("active",{}).is_empty() or not owner.get("transition",{}).get("wait_context",{}).is_empty() \\
\t\t\tor not owner.get("effects",{}).get("camera",{}).is_empty() or not owner.get("effects",{}).get("pause",{}).is_empty():
\t\treturn value
\tvar frames: Dictionary = __FRAMES__
\tvar pc: int = frames.get(ref.step,-1)
\tif pc < 0:
\t\treturn value
\tvar row: Dictionary = _whole_upgrade_program._scene(ref.scene).get("ot-approx:s01_14k.sob:%d" % pc,{})
\tif row.get("origin_site",{}).get("offset") != pc or row.origin_site.get("callee") != 108632 \\
\t\t\tor not _whole_upgrade_program.enabled(row.args,flags) or row.operations.size() != 1:
\t\treturn value
\tvar bound := Pictures.bind_operation(_catalog,ref.scene,row.origin_site,row.operations[0])
\tif not bound.ok or bound.bindings.size() != 1:
\t\treturn value
\tvar asset: Dictionary = bound.bindings.values()[0]
\tif asset.get(Pictures.MARKER) != true or asset.get("image_selection_request",{}).get("site") != pc \\
\t\t\tor not _bridge_coords(asset.geometry.native_size,[800,600]) or _catalog.texture(asset) == null:
\t\treturn value
\tvar restored := stage.duplicate(false)
\t# Retire only the obsolete renderer. Keep the historical selector.
\trestored.erase("ot_stage_scope")
\trestored.erase("ot_approx_stage")
\trestored.erase("chapter01")
\tif not owner.get("dynamic_selector",{}).get("choices",{}).is_empty():
\t\trestored["ot_dynamic_selector"] = owner.dynamic_selector.duplicate(true)
\trestored["background"] = {"asset":asset,"args":{"canvas":[800,600],"rect":[0,0,800,600]}}
\treturn value.merged({"stage":restored},true)
'''.replace('__FRAMES__',json.dumps(frames,separators=(',',':')))
    return p

def write(out):
    baseline=files()
    chosen=changes(baseline)
    target=out/'project'
    summary={'base':PIN,'files':{}}
    for path,content in chosen.items():
        f=target/path
        f.parent.mkdir(parents=True,exist_ok=True)
        if f.exists():assert f.read_bytes()==content
        else:f.write_bytes(content)
        summary['files'][path]={'before':sha(baseline[path]),'after':sha(content),'bytes':len(content)}
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    write(HERE if len(sys.argv)==1 else HERE/sys.argv[1])
