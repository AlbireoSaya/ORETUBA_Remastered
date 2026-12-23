extends RefCounted
## Unified original BGM/SE source ordering. Optional fresh-visit view only.
var bgm
var se
func apply(doc:Dictionary,admit:Dictionary,bgm_enabled:bool,se_enabled:bool)->Dictionary:
 if not bgm_enabled and not se_enabled:return doc
 if admit.get("normal_source_entry")!=true or admit.get("source")!="OTV" or doc.get("source")!="OTV" or admit.get("scene")!=doc.get("scene") or admit.get("entry")!=doc.get("entry") or admit.get("epoch","").is_empty() or admit.get("visit_id","").is_empty():return doc
 var sn:String=doc.scene
 var rows:Array=[]
 if bgm_enabled:
  if bgm==null or not bgm.scenes.has(sn):return {}
  for r:Dictionary in bgm.scenes[sn].rows:rows.append({"domain":"bgm","row":r})
 if se_enabled:
  if se==null or not se.scenes.has(sn):return {}
  for r:Dictionary in se.scenes[sn].rows:rows.append({"domain":"se","row":r})
 var idx:Dictionary={}
 for i:int in doc.steps.size():idx[doc.steps[i].id]=i
 var retire:Dictionary={};var insertions:Dictionary={}
 for entry:Dictionary in rows:
  var r:Dictionary=entry.row;var domain:String=entry.domain
  if not idx.has(r.legacy_id) or not idx.has(r.anchor) or not idx.has(r.following_anchor) or idx[r.anchor]>idx[r.following_anchor] or retire.has(r.legacy_id):return {}
  if r.previous_line!="" and (not idx.has(r.previous_line) or idx[r.previous_line]>=idx[r.anchor] or doc.steps[idx[r.previous_line]].kind!="line"):return {}
  var old:Dictionary=doc.steps[idx[r.legacy_id]]
  if old.get("priority")!="production_fallback" or old.get("origin",{}).get("system")!="legacy_production":return {}
  var a:Dictionary=r.action.duplicate(true)
  if domain=="bgm":
   if old.get("command")!=("audio.bgm_play" if a.args.operation=="play" else "audio.bgm_stop"):return {}
   if a.args.operation=="play" and not old.get("media",{}).get("product_asset","").ends_with("bgm%03d.ogg"%int(a.args.cue)):return {}
   a["verified_otv_bgm_cue"]=true
  else:
   if old.get("command")!=r.legacy_command:return {}
   if old.command=="audio.se_play" and old.get("media",{}).get("product_asset")!=r.get("legacy_product_asset"):return {}
   a["verified_otv_se_cue"]=true
  retire[r.legacy_id]=domain
  insertions.get_or_add(r.anchor,[]).append(a)
 var steps:Array=[];var last:=-1;var leading:Dictionary=doc.get("cue_leading",{}).duplicate(true)
 for step:Dictionary in doc.steps:
  if insertions.has(step.id):
   var actions:Array=insertions[step.id]
   actions.sort_custom(func(a,b):return a.origin.site.offset<b.origin.site.offset)
   leading[step.id]=actions[0].id
   for a:Dictionary in actions:
    if int(a.origin.site.offset)<=last:return {}
    last=int(a.origin.site.offset);steps.append(a)
  if retire.has(step.id):
   var old:=step.duplicate(true)
   old["omit_legacy_if_otv_"+retire[step.id]]=true
   steps.append(old)
  else:steps.append(step)
 var view:=doc.duplicate(false);view["steps"]=steps;view["cue_leading"]=leading
 return view
