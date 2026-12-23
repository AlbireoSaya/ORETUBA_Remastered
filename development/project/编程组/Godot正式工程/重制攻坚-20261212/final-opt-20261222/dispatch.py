"""Build-time control-flow filter only for proven unhandled line hooks.
Changing the owners invalidates the filter. Never filter resolve, choices, entry,
NP calls or the story sites involved in switches between OT and OTR.
"""
from paths import *
from overlay import edit
import re

SCRIPTS={'formal/controls.gd':'2db72d47b288ad0dc6b5569b5359206b8a995365ee3bcd60faf7a348edc61091',
         'formal/controls_ot.gd':'beb00020900c9e430d03433676dbbdc87f141948509adca5b564324b4351ba63',
         'formal/side_host.gd':'bc4aaf51a886d1fd884bf6e8d43f18b2a0457b6f89ce3a0bd130c9ca7e692a14'}
def guards(full):
    for k,pin in SCRIPTS.items():assert sha(full[k])==pin,k
    ot=full['formal/controls_ot.gd'].decode()
    controls=full['formal/controls.gd'].decode()
    header=ot.split('const PRE_MENU_GATES := {',1)[1].split('\n}',1)[0]
    gates=dict(re.findall(r'"([^"]+\.sob)": \{"branch_line": "([^"]+)"',header))
    assert len(gates)==header.count('branch_line')==2
    special=set()
    for name in ('before_step','after_line','_r_coda_owns','_is_r_active'):
        body=controls.split('func '+name+'(',1)[1].split('\nfunc ',1)[0]
        special.update(re.findall(r'"([^"\n]+\.(?:sob|tob))"',body))
    assert {'s03_23a.sob','s03_23a.tob','s03c_01d.sob','s03c_04b.sob','s03_24.tob','s03c_01d2.tob'}==special
    return gates,sorted(special)

def install(src,new):
    gates,special=guards(src|new)
    path='formal/session.gd'
    t=new[path].decode()
    t=edit(t,'\t\tvar args := [_control_reference(), _state.duplicate(true), _epoch, _visit_id]',
       '''		if _skip_empty_hook(host,method,_reference,step):
			continue
		var args := [_control_reference(), _state.duplicate(true), _epoch, _visit_id]''')
    t+='''
# For these two calls the pinned hosts reject most steps based solely on the
# source, scene and id. Allocate the full isolated state only after routing.
# All ambiguous input and every actual handler use the original call path.
const _MENU_LINES:=%s
const _CROSSOVER_SCENES:=%s

func _skip_empty_hook(host:Object,method:StringName,ref:Dictionary,step:Dictionary)->bool:
	if method!=&"before_step" and method!=&"after_line":return false
	var source:Variant=ref.get("source")
	if not source is String or source.is_empty():return false
	var program:Script=host.get_script()
	if program==null:return false
	var scene:Variant=ref.get("scene")
	var id:Variant=step.get("id")
	if not scene is String or scene.is_empty() or not id is String or id.is_empty():return false
	if host==_side_host and program.resource_path==SIDE_HOST_PATH:
		return source in ["OT","OTR","OTV"]
	if source!="OT" or host!=_ot_host or program.resource_path not in [OT_HOST_PATH,OT_OPENING_HOST_PATH]:
		return false
	if scene in _CROSSOVER_SCENES:return false
	return _MENU_LINES.get(scene,"")!=id
'''%(json.dumps(gates,separators=(',',':')),json.dumps(special,separators=(',',':')))
    new[path]=t.encode()
