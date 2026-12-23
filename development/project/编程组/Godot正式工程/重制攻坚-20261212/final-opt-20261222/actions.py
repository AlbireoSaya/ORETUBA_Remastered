"""Avoid three quadratic scans of long OT action lists during restoration."""
from overlay import edit,read

def install(src,new):
    new['fast/actions.gd']=read('fast/actions.gd').encode()
    codes='preload("res://fast/actions.gd").index'
    k='formal/ot_approx_program.gd'
    t=new.get(k,src[k]).decode()
    for name in ('row','a'):
        before=f' for {name}:Dictionary in ordered:\n  if {name}.id not in pin.alternate_program_action_ids:'
        if name=='a':before=before.replace('a.id not in','not a.id in')
        after=f' var action_ids:Variant={codes}(pin.alternate_program_action_ids)\n for {name}:Dictionary in ordered:\n  if {name}.id not in action_ids:'
        t=edit(t,before,after)
    for typ in ('Variant','String'):
        # Inherited preflight originally consults this field only if there is UI.
        before=f' for id:{typ} in ui_ids:\n  if id not in pin.preserve_default_program_UI_ids:'
        if typ=='Variant':before=before.replace('id not in','not id in')
        after=f' var ui_set:Variant={codes}(pin.preserve_default_program_UI_ids) if not ui_ids.is_empty() else []\n for id:{typ} in ui_ids:\n  if id not in ui_set:'
        t=edit(t,before,after)
    new[k]=t.encode()
    k='formal/presentation_catalog.gd'
    t=new[k].decode()
    before='\tfor row: Dictionary in ordered:\n\t\tif row.id not in scope.allowed:'
    t=edit(t,before,'\tvar allowed_ids:Variant='+codes+'(scope.allowed)\n'+before.replace('in scope.allowed','in allowed_ids'))
    new[k]=t.encode()
