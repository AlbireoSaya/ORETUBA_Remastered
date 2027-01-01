extends RefCounted
const AudioView=preload("res://formal/otv_audio_scene_view.gd")
const BgmRuntime=preload("res://formal/presentation_audio_otv.gd")
const SeRuntime=preload("res://formal/presentation_se_otv.gd")
var bgm_plan
var se_plan
var stage_pilot
var host
var active:Dictionary={}
var actual:Dictionary={}
var carry:Dictionary={}
var last_error:Dictionary={}
var qa_allow_stage_only_missing_bgm:=false

# Saved routes must pass media checks and the exact ordered cue prefix
# before the player retires its current scene, including its visit IDs.
func prepare_scene(doc:Dictionary,admit:Dictionary,saved:Dictionary={})->Dictionary:
 last_error={}
 var sn:String=doc.get("scene","")
 if doc.get("source")!="OTV" or not stage_pilot._scenes.has(sn) or admit.get("source")!="OTV" or admit.get("scene")!=sn or doc.entry!=admit.get("entry") or admit.get("normal_source_entry")!=true or admit.get("visual_preview_only")!=true:return {}
 if sn=="M09_01" and admit.get("movie_boundary_preview")!=true:
  last_error={"reason":"native ending async movie/post-movie Stage ownership still needs split"};return {}
 if saved.is_empty() and host.has_method("_schedule_otv_song"):host._schedule_otv_song(bgm_plan,sn,{})
 var checks:=preload("res://fast/sound_checks.gd").new()
 checks.begin(host._catalog,sn,bgm_plan,se_plan)
 var report:Dictionary=stage_pilot.scene_preflight(sn,admit.get("allow_actor_count_projection")==true)
 checks.finish()
 if not report.ok:
  last_error=stage_pilot.scene_preflight(sn,admit.get("allow_actor_count_projection")==true);return {}
 var bgm_ready:bool=bgm_plan.scene_preflight(sn,func(t):return checks.available(host._catalog,t,true) or BgmRuntime.media_check(host,t))
 var se_ready:bool=se_plan.scene_preflight(sn,func(t):return checks.available(host._catalog,t,false) or SeRuntime.media_check(host,t))
 if not se_ready or (not bgm_ready and not qa_allow_stage_only_missing_bgm):
  last_error={"reason":"exact scene BGM/SE preflight incomplete","missing_audio":true};return {}
 var av:=AudioView.new();av.bgm=bgm_plan;av.se=se_plan
 var adoc:=av.apply(doc,admit,bgm_ready,se_ready)
 if adoc.is_empty():last_error={"reason":"audio scene plan invalid"};return {}
 var idx:Dictionary={};for i:int in doc.steps.size():idx[doc.steps[i].id]=i
 var marks:Dictionary={};var by_anchor:Dictionary={};var expected:Dictionary={}
 for s:Dictionary in adoc.steps:
  if s.get("verified_otv_bgm_cue")==true:
   by_anchor.get_or_add(bgm_plan.pins[s.id].anchor,[]).append(s);expected[s.id]=s.command
  elif s.get("verified_otv_se_cue")==true:
   by_anchor.get_or_add(se_plan.pins[s.id].anchor,[]).append(s);expected[s.id]=s.command
  else:marks[s.id]=s
 for row:Dictionary in stage_pilot._scenes[sn].rows:
  if sn=="M09_01" and admit.get("movie_boundary_preview")==true and int(row.site.offset)>=147019:continue
  var prior:Variant=row.previous_baseline_line;var next:Variant=row.following_baseline_line
  var anchor:String=next[1] if next is Array else doc.steps[-1].id
  var n:int=idx[anchor]-1
  while n>=0 and doc.steps[n].kind=="action" and doc.steps[n].get("priority")=="production_fallback":n-=1
  if prior is Array and (n<0 or doc.steps[n].id!=prior[1]):return {}
  if n+1<idx[anchor]:anchor=doc.steps[n+1].id
  var a={"id":row.id,"kind":"action","command":"otv.stage_pilot","args":{"row":row.duplicate(true)},"origin":{"system":"original_source","locator":sn,"site":row.site.duplicate(true)},"wait":"complete","verified_otv_stage_pilot":true}
  by_anchor.get_or_add(anchor,[]).append(a);expected[a.id]=a.command
 for id:String in marks:
  var step:Dictionary=marks[id]
  if step.get("priority")=="production_fallback" and step.get("origin",{}).get("system")=="legacy_production" and step.get("command","").begins_with("stage."):
   step=step.duplicate(true);step["omit_legacy_if_otv_stage_pilot"]=true;marks[id]=step
 var steps:Array=[];var leading:Dictionary={};var last:=-1
 for old:Dictionary in doc.steps:
  if by_anchor.has(old.id):
   var rows:Array=by_anchor[old.id];rows.sort_custom(func(x,y):return x.origin.site.offset<y.origin.site.offset)
   leading[old.id]=rows[0].id
   for cue:Dictionary in rows:
    if int(cue.origin.site.offset)<=last:return {}
    last=int(cue.origin.site.offset);steps.append(cue)
  steps.append(marks[old.id])
 var completed:Array=[]
 if not saved.is_empty():
  var reached:=false
  for step:Dictionary in steps:
   if step.id==saved.get("line"):
    reached=step.kind=="line"
    break
   if expected.has(step.id):completed.append(step.id)
  if saved.get("entry")==true:
   if saved.get("line")!=doc.entry or not saved.get("completed",[]).is_empty():return {}
   completed=[]
  elif not reached or completed!=saved.get("completed"):return {}
 var view:=doc.duplicate(false);view["steps"]=steps;view["cue_leading"]=leading
 return {"document":view,"expected":expected,"completed":completed,
  "bgm_source_admitted":bgm_ready,"se_source_admitted":se_ready}

func activate(plan:Dictionary,admit:Dictionary,restored:bool)->void:
 active={"scene":admit.scene,"epoch":admit.epoch,"visit_id":admit.visit_id,"expected":plan.expected,
  "bgm_source_admitted":plan.bgm_source_admitted,"se_source_admitted":plan.se_source_admitted,
  "admit":admit.duplicate(true)}
 actual={}
 for id:String in plan.completed:actual[id]=true
 if restored and host.has_method("_schedule_otv_song"):host._schedule_otv_song(bgm_plan,admit.scene,actual)
 carry={}

func apply(doc:Dictionary,admit:Dictionary,saved:Dictionary={})->Dictionary:
 var plan:=prepare_scene(doc,admit,saved)
 if plan.is_empty():return {}
 if not saved.is_empty():
  activate(plan,admit,true)
  return plan.document
 if not stage_pilot.begin_scene(admit,carry):last_error={"reason":"actual scene Stage admission failed"};return {}
 if admit.scene=="M01_01":
  if not SeRuntime.adopt_reference_donor(host,se_plan,admit):
   stage_pilot.clear();last_error={"reason":"actual donor SE600 owner carry absent"};return {}
 stage_pilot.show()
 activate(plan,admit,false)
 return plan.document

func note(location:Dictionary,action:Dictionary,receipt:Dictionary)->bool:
 if active.get("scene")!=location.get("scene") or active.get("epoch")!=location.get("epoch") or active.get("visit_id")!=location.get("visit_id") or not active.get("expected",{}).has(action.get("id")) or active.expected[action.id]!=action.command or actual.has(action.id) or receipt.get("ok")!=true:return false
 var s:String=str(receipt.get("status"))
 if action.command=="otv.stage_pilot" and s!="otv_stage_visual_preview_complete":return false
 if action.command=="audio.otv_source_bgm" and not s.begins_with("otv_bgm_"):return false
 if action.command=="audio.otv_source_se" and not s.begins_with("otv_se_"):return false
 actual[action.id]=true
 if action.command=="audio.otv_source_bgm" and host.has_method("_schedule_otv_song"):
  host._schedule_otv_song(bgm_plan,active.scene,actual)
 return true
func finish(location:Dictionary,next_scene:String)->Dictionary:
 if active.get("scene")!=location.get("scene") or active.get("epoch")!=location.get("epoch") or active.get("visit_id")!=location.get("visit_id") or actual.size()!=active.get("expected",{}).size():return {}
 var r:Dictionary=stage_pilot.finish_scene(location)
 if r.is_empty() or (r.next_scene!=next_scene and not (r.next_scene==null and next_scene=="" and r.scene=="M09_02")):return {}
 carry=r.duplicate(true);carry["source_audio_actual_completed"]=actual.size()-int(r.completed_visual_tasks)
 # Stage carries its own exact receipt; do not alter that receipt for stage.begin.
 carry.erase("source_audio_actual_completed")
 return r

func movie_tail_admit(location:Dictionary,action:Dictionary)->bool:
 if active.get("scene")!="M09_01" or active.get("epoch")!=location.get("epoch") or active.get("visit_id")!=location.get("visit_id") or actual.size()!=active.get("expected",{}).size():return false
 return stage_pilot.movie_tail_begin(location,action)
