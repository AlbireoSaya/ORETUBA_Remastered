extends RefCounted
const AudioView=preload("res://formal/otv_audio_scene_view.gd")
const SeRuntime=preload("res://formal/presentation_se_otv.gd")
var bgm_plan
var se_plan
var stage_pilot
var host
func apply(doc:Dictionary,admission:Dictionary)->Dictionary:
 if doc.get("source")!="OTV" or doc.get("scene")!="M01_01" or admission.get("source")!="OTV" or admission.get("scene")!="M01_01" or admission.get("entry")!=doc.get("entry") or admission.get("exact_donor_ack")!=true or admission.get("fresh_normal_no_jump")!=true or admission.get("visual_preview_only")!=true:return {}
 if bgm_plan==null or se_plan==null or stage_pilot==null or host==null:return {}
 if not se_plan.scene_preflight("M01_01",func(t):return SeRuntime.media_check(host,t)):return {}
 var audio:=AudioView.new();audio.bgm=bgm_plan;audio.se=se_plan
 var av:Dictionary=audio.apply(doc,admission,true,true)
 if av.is_empty():return {}
 var idx:Dictionary={};for i:int in doc.steps.size():idx[doc.steps[i].id]=i
 var marker_rows:Dictionary={}
 var by_anchor:Dictionary={}
 for step:Dictionary in av.steps:
  if step.get("verified_otv_bgm_cue")==true:
   by_anchor.get_or_add(bgm_plan.pins[step.id].anchor,[]).append(step)
  elif step.get("verified_otv_se_cue")==true:
   by_anchor.get_or_add(se_plan.pins[step.id].anchor,[]).append(step)
  else:marker_rows[step.id]=step
 for row:Dictionary in stage_pilot._program.actions:
  var preceding:Variant=row.previous_baseline_line;var next:Variant=row.following_baseline_line
  var anchor:String=next[1] if next is Array else doc.steps[-1].id
  var i:int=idx[anchor]-1
  while i>=0 and doc.steps[i].kind=="action" and doc.steps[i].get("priority")=="production_fallback":i-=1
  if preceding is Array and (i<0 or doc.steps[i].id!=preceding[1]):return {}
  if i+1<idx[anchor]:anchor=doc.steps[i+1].id
  var a={"id":row.id,"kind":"action","command":"otv.stage_pilot","args":{"row":row.duplicate(true)},"origin":{"system":"original_source","locator":"M01_01","site":row.site.duplicate(true)},"wait":"complete","verified_otv_stage_pilot":true}
  by_anchor.get_or_add(anchor,[]).append(a)
 for id:String in ["g08:otv_M01_01:bg[0]","g08:otv_M01_01:stage[0]"]:
  var old:Dictionary=marker_rows.get(id,{})
  if old.get("command")!="stage.background" or old.get("priority")!="production_fallback" or old.get("media",{}).get("product_asset")!="legacy_game:story_assets/bg__bg_black.jpg":return {}
  old=old.duplicate(true);old["omit_legacy_if_otv_stage_pilot"]=true;marker_rows[id]=old
 var steps:Array=[];var leading:Dictionary={};var last:=-1
 for old:Dictionary in doc.steps:
  if by_anchor.has(old.id):
   var a:Array=by_anchor[old.id]
   a.sort_custom(func(x,y):return x.origin.site.offset<y.origin.site.offset)
   leading[old.id]=a[0].id
   for cue:Dictionary in a:
    if int(cue.origin.site.offset)<=last:return {}
    steps.append(cue);last=int(cue.origin.site.offset)
  steps.append(marker_rows[old.id])
 if not stage_pilot.begin(admission):return {}
 if not SeRuntime.adopt_reference_donor(host,se_plan,admission):
  stage_pilot.clear();return {}
 var view:=doc.duplicate(false);view["steps"]=steps;view["cue_leading"]=leading
 return view
