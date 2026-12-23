"""Build the visual-only default view supplement from the approved source rows."""
from pathlib import Path
import sys,hashlib,json,os,re
HERE=Path(__file__).resolve().parent
Y=HERE.parents[1]
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
DATA=ROOT/'成品/我们没有翅膀 重制版/formal_data'
TMP=ROOT/'临时/Wingless-Stage210-20261220/stage/tmp'
TMP.mkdir(parents=True,exist_ok=True)
for k in ('TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','XDG_CACHE_HOME'):os.environ[k]=str(TMP)
sys.dont_write_bytecode=True
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
BASE=ROOT/'临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck'
PIN='f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
def sha(b):return hashlib.sha256(b).hexdigest()
def files():
    b=BASE.read_bytes()
    assert sha(b)==PIN
    return parse(b)
def patch(source,old,new):
    assert source.count(old)==1,old
    return source.replace(old,new)
def changes(base):
    c=base['formal/session_cues.gd'].decode()
    p=base['formal/presentation.gd'].decode()
    assert sha(c.encode())=='47338fd3579e9532e0b7d5cdf149902c8aed07cc750e88840ccbfd99b181ecf2'
    assert sha(p.encode())=='0e01d0557da595136e85ae2ea2a7e153a44f4f65da6a2071a08261674070d952'
    c=patch(c,'\tvar active_inputs := default_inputs\n','''\tvar active_inputs := default_inputs
\tif not whole and scene.source == "OT" and scene.scene == "s01_14j1.sob":
\t\tvar interval := _bridge_interval(scene)
\t\tif not interval.is_empty():
\t\t\tactive_inputs = active_inputs + [interval]
''')
    c+='''
# The chapter card can start directly on BG05A without a live 14i tail.
# Keep that actual page. No alternate visit, H251 owner or spare is asserted.
# From +1268 the source copies the visible page or prepares a fresh background,
# then loads / clears the only actor in slot 0. Rejoin the default plan at +10688.
func _bridge_interval(scene: Dictionary) -> Dictionary:
\tif inherited_plan.plan_sha != "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01" \\
\t\t\tor inherited_plan.program_sha != "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6":
\t\treturn {}
\tvar pin: Dictionary = inherited_plan.scene_pin(scene.scene)
\tif pin.get("entry_step") != scene.entry or pin.get("scene_sha256") != "8bfeb1d9bbcfcf1c591d62727510cc8863931ed6ca9b0011a27c3613c09b6c6b":
\t\treturn {}
\tvar alt: Dictionary = pin.alternate_overlay
\tvar anchors := {}
\tfor index in range(2,29):
\t\tanchors["g08:ot_s01_14j1:stage[%d]" % index] = true
\tvar before: Array = []
\tvar skip: Array = []
\tvar shift: Array = []
\tvar count := 0
\tfor slot: Dictionary in alt.before:
\t\tif not anchors.has(slot.anchor):
\t\t\tcontinue
\t\tvar bound: Dictionary = slot.duplicate(true)
\t\tfor cue: Dictionary in bound.actions:
\t\t\tif cue.command != "ot.stage_approx" or cue.get("whole_upgrade_source",false):
\t\t\t\treturn {}
\t\t\tcue["ot_bridge_interval"] = inherited_plan.program_sha
\t\t\tcount += 1
\t\tbefore.append(bound)
\tfor row: Dictionary in alt.approx_suppress:
\t\tif anchors.has(row.id):
\t\t\tskip.append(row)
\tfor row: Dictionary in alt.approx_reanchor:
\t\tif anchors.has(row.to_anchor):
\t\t\tshift.append(row)
\tif count != 37 or before.size() != 27 or skip.size() != 27 or shift.size() != 3:
\t\treturn {}
\treturn {"leaf":"presentation-ot-approx-cues-v1.json",
\t\t"sha256":(inherited_plan.plan_sha + "/ot-14j1-1268-10340/v1").sha256_text(),
\t\t"data":{"source":scene.source,"scene":scene.scene,"scene_sha256":pin.scene_sha256,
\t\t\t"suppress":[],"before":before,"approx_suppress":skip,"approx_reanchor":shift}}
'''
    p=patch(p,'\tif action.get("whole_upgrade_source")!=true:return _ot_approx_program\n','''\tif action.has("ot_bridge_interval"):
\t\t# A separately pinned visual interval on the default timeline. Session
\t\t# already checked each same-visit line predecessor and all source gates.
\t\tif action.get("whole_upgrade_source") == true or action.has("whole_upgrade_visit") \\
\t\t\t\tor location.get("scene") != "s01_14j1.sob" or location.get("source") != "OT" \\
\t\t\t\tor action.get("ot_bridge_interval") != _inherited_program_sha \\
\t\t\t\tor _inherited_program_sha != "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6" \\
\t\t\t\tor _inherited_plan_sha != "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01":
\t\t\treturn null
\t\tvar pc := int(action.get("origin",{}).get("site",{}).get("offset",-1))
\t\tif pc < 1268 or pc > 10340:
\t\t\treturn null
\t\treturn _inherited_program
\tif action.get("whole_upgrade_source")!=true:return _ot_approx_program
''')
    validator='formal/session_cue_catalog.gd'
    guard=base[validator].decode()
    graph=[]
    for name in ['VALIDATORS','A1_EXTRA']:
        members=re.search(r'const '+name+r' := \[(.*?)\]',guard,re.S)[1]
        graph.extend(re.findall(r'"res://([^"]+)"',members))
    assert len(graph)==11 and graph[0]=='formal/session_cues.gd'
    after={'formal/session_cues.gd':c.encode(),'formal/presentation.gd':p.encode()}
    def graph_hash(overrides):
        return sha('\n'.join(sha(overrides.get(name,base[name])) for name in graph).encode())
    old=graph_hash({})
    assert old=='0335af479a45c1e714208df76561a180b548a9a2050041c0760481c878e4a4c8'
    after[validator]=patch(guard,old,graph_hash(after)).encode()
    optional='formal/presentation_optional_inputs.gd'
    owner=base[optional].decode()
    graph=re.findall(r'"res://([^"]+)"',owner[owner.index('const CODE_SCRIPTS'):owner.index('const INPUTS :=')])
    old=graph_hash({})
    assert len(graph)==19 and old=='fcee127bf238089528a5cfc5e358899ccf9aee947db3d6fd6648c24b78a7cb6b'
    after[optional]=patch(owner,old,graph_hash(after)).encode()
    return after
if __name__=='__main__':
    base=files()
    for name,b in changes(base).items():
        target=HERE/'project'/name
        if '--write' in sys.argv:
            target.parent.mkdir(exist_ok=True,parents=True)
            target.write_bytes(b)
        assert target.read_bytes()==b
        print(name,sha(b))
