extends RefCounted
## Actual target-widget projection of OTR native op115. The target has no
## separate original ten shortcut objects; its product toolbar remains
## accessible by established host design. No choice result or text mutation.
static func preflight(ui)->bool:
 return ui!=null and ui.attached()and ui.pending.is_empty()and not ui.choice_active
static func begin_hide(ui)->Dictionary:
 if not preflight(ui):return {"ok":false,"status":"otr_window_owner_unverified"}
 var checkpoint={"dialogue":ui.dialogue.visible,"nameplate":ui.nameplate.visible,"choice":ui.choice.visible,"shortcut_analogue_bound":is_instance_valid(ui.shortcuts),"shortcut_visible":ui.shortcuts.visible if is_instance_valid(ui.shortcuts)else false,"text":ui.message.text,"native_word":0}
 ui.dialogue.hide();ui.nameplate.hide()
 if is_instance_valid(ui.shortcuts):ui.shortcuts.hide()
 return {"ok":true,"status":"otr_window_hide_projection_complete","checkpoint":checkpoint,"fidelity":"original visibility word exact; target widget projection approximate; product toolbar remains accessible"}
static func rollback(ui,pin:Dictionary)->void:
 if not preflight(ui):return
 ui.dialogue.visible=bool(pin.dialogue);ui.nameplate.visible=bool(pin.nameplate);ui.choice.visible=bool(pin.choice)
 if pin.get("shortcut_analogue_bound")==true and is_instance_valid(ui.shortcuts):ui.shortcuts.visible=bool(pin.shortcut_visible)
