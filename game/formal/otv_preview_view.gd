extends RefCounted
## Optional isolated target-reference M01_01 opening and BGM view.
## Fresh donor acknowledgment is distinct from native PSV transfer.
var bgm_plan
var stage_pilot
func apply(doc:Dictionary,admission:Dictionary)->Dictionary:
 if doc.get("source")!="OTV" or doc.get("scene")!="M01_01" or admission.get("source")!="OTV" or admission.get("scene")!="M01_01" or admission.get("entry")!=doc.get("entry") or admission.get("fresh_normal_no_jump")!=true or admission.get("exact_donor_ack")!=true or admission.get("chapter_prompt_absent")!=true:return {}
 if bgm_plan==null or stage_pilot==null:return {}
 var view:Dictionary=bgm_plan.apply_scene(doc,admission)
 if view.is_empty() or not bgm_plan.scenes.has("M01_01"):return {}
 var old_ids=["g08:otv_M01_01:bg[0]","g08:otv_M01_01:stage[0]"]
 var a:Array=[]
 var n:=0
 for step:Dictionary in view.steps:
  if step.id in old_ids:
   if step.get("command")!="stage.background" or step.get("priority")!="production_fallback" or step.get("media",{}).get("product_asset")!="legacy_game:story_assets/bg__bg_black.jpg":return {}
   n+=1
   step=step.duplicate(true);step["omit_legacy_if_otv_stage_pilot"]=true
  a.append(step)
 if n!=2 or a[0].id!=doc.entry or not stage_pilot.begin(admission):return {}
 var cues:Array=[]
 for row:Dictionary in stage_pilot._program.actions:
  cues.append({"id":row.id,"kind":"action","command":"otv.stage_pilot","args":{"row":row.duplicate(true)},"origin":{"system":"original_source","locator":"M01_01","site":row.site.duplicate(true)},"wait":"complete" if row.task=="Task150" else "none","verified_otv_stage_pilot":true})
 view.steps=cues+a
 view["cue_leading"][doc.entry]=cues[0].id
 return view
