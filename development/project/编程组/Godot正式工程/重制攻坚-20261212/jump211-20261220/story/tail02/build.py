"""Generate the small, reproducible OT boundary patch from the unchanged stage01 PCK."""
from pathlib import Path
import sys,hashlib,json,os,re
HERE=Path(__file__).resolve().parents[1]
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
\tif selected_plan == _cues.whole_plan:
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
    write(HERE/'tail02')
