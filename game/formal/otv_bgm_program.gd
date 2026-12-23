extends RefCounted
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
## Immutable OTV source-position BGM program. Pure planner; not self-activating.
const SCHEMA="wingless-otv-bgm-program/1"
const FILE="presentation-otv-bgm-program-v1.json"
var program:Dictionary={}
var scenes:Dictionary={}
var pins:Dictionary={}
var tracks:Dictionary={}
var last_error:=""
func configure(root:String,manifest:Dictionary,expected_sha:String,ahead=null)->bool:
 program={};scenes={};pins={};tracks={};last_error=""
 var path:=root.path_join(FILE)
 if expected_sha.length()!=64 or not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=expected_sha:
  return _fail("otv_bgm_program_hash_mismatch")
 var value:Variant=ahead.take(path) if ahead!=null else FastLedger.document(path)
 if not value is Dictionary or value.get("schema")!=SCHEMA or not value.get("compatible_manifest_tree_sha256",[]).has(manifest.get("scene_tree_sha256")) or not value.get("tracks") is Dictionary or not value.get("scenes") is Array:return _fail("otv_bgm_program_schema")
 var known:Dictionary={}
 for item:Dictionary in manifest.get("scenes",[]):
  if item.get("source")=="OTV":known[item.scene]=item.sha256
 for key:String in value.tracks:
  var t:Variant=value.tracks[key]
  if not t is Dictionary or not key.is_valid_int() or int(key)!=t.get("cue") or t.get("asset_key")!="BGM.AWB::@id="+key or t.get("channels")!=2 or t.get("sample_rate")!=48000 or not _integer(t.get("frames")) or t.frames<=0 or not t.get("loop_enabled") is bool or not _integer(t.get("source_loop_start")) or not _integer(t.get("source_loop_end_inclusive")):return _fail("otv_bgm_track_invalid")
  if t.loop_enabled and (t.source_loop_start<0 or t.source_loop_end_inclusive<t.source_loop_start or t.source_loop_end_inclusive>=t.frames):return _fail("otv_bgm_loop_invalid")
  if not t.get("sha256") is String or t.sha256.length()!=64 or t.get("file")!="res://media/"+t.sha256.substr(0,2)+"/"+t.sha256+".wav" or not _integer(t.get("bytes")):return _fail("otv_bgm_track_path")
  tracks[key]=t if t.is_read_only() else t.duplicate(true)
 for s:Variant in value.scenes:
  if not s is Dictionary or s.get("source")!="OTV" or not s.get("scene") is String or not known.has(s.scene) or known[s.scene]!=s.get("scene_sha256") or scenes.has(s.scene) or not s.get("rows") is Array or not s.get("legacy_retire_ids") is Array:return _fail("otv_bgm_scene_invalid")
  var prev:=-1
  for r:Variant in s.rows:
   if not r is Dictionary or not r.get("action") is Dictionary:return _fail("otv_bgm_pin_invalid")
   var a:Dictionary=r.action
   var site:Variant=a.get("origin",{}).get("site")
   var args:Variant=a.get("args")
   if not site is Dictionary or not args is Dictionary or site.get("coordinate")!="PSV_BYTE" or not _integer(site.get("offset")) or site.offset<=prev or not _integer(site.get("end")) or site.end<=site.offset or site.get("site_sha256","").length()!=64:return _fail("otv_bgm_site_invalid")
   prev=int(site.offset)
   if a.get("id")!="otv-bgm:%s:%d"%[s.scene,prev] or pins.has(a.id) or a.get("kind")!="action" or a.get("command")!="audio.otv_source_bgm" or a.get("wait")!="none" or a.origin.get("system")!="original_source" or a.origin.get("locator")!=s.scene or r.get("source_sha256")!=s.source_sha256 or not _integer(args.get("div")) or args.get("fade_ms")!=int(float(args.div)*1000.0/60.0) or r.get("eligibility")!="normal_body":return _fail("otv_bgm_action_invalid")
   if not r.get("legacy_id") is String or not s.legacy_retire_ids.has(r.legacy_id) or not r.get("anchor") is String or not r.get("following_anchor") is String or not r.get("previous_line") is String:return _fail("otv_bgm_anchor_invalid")
   if args.get("operation")=="play":
    if not _integer(args.get("cue")) or not tracks.has(str(int(args.cue))) or a.get("media",{}).get("asset_key")!=tracks[str(int(args.cue))].asset_key or a.media.get("site")!=site.offset or a.media.get("scene")!=s.scene or a.media.get("source")!="OTV" or not _integer(a.media.get("use_id")):return _fail("otv_bgm_media_invalid")
   elif args.get("operation")!="stop" or args.has("cue") or a.has("media"):return _fail("otv_bgm_stop_invalid")
   pins[a.id]=r if r.is_read_only() else r.duplicate(true)
  scenes[s.scene]=s if s.is_read_only() else s.duplicate(true)
 if scenes.size()!=27 or pins.size()!=175 or tracks.size()!=28:return _fail("otv_bgm_counts")
 program=value
 return true
func resolve(location:Dictionary,action:Dictionary)->Dictionary:
 if location.get("source")!="OTV" or location.get("step")!=action.get("id") or not pins.has(action.id):return {}
 var r:Dictionary=pins[action.id]
 var a:Dictionary=r.action
 if location.get("scene")!=a.origin.locator:return {}
 for k:String in ["id","kind","command","args","wait","origin","media"]:
  if action.get(k)!=a.get(k):return {}
 if action.get("verified_otv_bgm_cue")!=true:return {}
 return {"site":int(a.origin.site.offset),"args":a.args.duplicate(true),"track":tracks[str(int(a.args.cue))].duplicate(true) if a.args.operation=="play" else {}}
func scene_preflight(scene:String,media_check:Callable)->bool:
 if not scenes.has(scene) or not media_check.is_valid():return false
 var seen:Dictionary={}
 for r:Dictionary in scenes[scene].rows:
  var a:Dictionary=r.action
  if a.args.operation!="play":continue
  var key:=str(int(a.args.cue))
  if seen.has(key):continue
  if media_check.call(tracks[key])!=true:return false
  seen[key]=true
 return true
func apply_scene(doc:Dictionary,mode:Dictionary)->Dictionary:
 # Only caller's ephemeral, verified fresh normal-entry admission enables new cues.
 # Old bookmarks must not synthesize this mode by loading saved state.
 if mode.get("normal_source_entry")!=true or mode.get("source")!="OTV" or mode.get("scene")!=doc.get("scene") or mode.get("entry")!=doc.get("entry") or mode.get("visit_id","").is_empty() or mode.get("epoch","").is_empty() or not scenes.has(doc.get("scene")):return doc
 var s:Dictionary=scenes[doc.scene]
 if doc.get("source")!="OTV" or s.entry!=doc.entry:return {}
 var idx:Dictionary={}
 for i:int in doc.steps.size():
  var step:Dictionary=doc.steps[i]
  if idx.has(step.id):return {}
  idx[step.id]=i
 var insertions:Dictionary={}
 var retire:Dictionary={}
 for r:Dictionary in s.rows:
  if not idx.has(r.anchor) or not idx.has(r.following_anchor) or not idx.has(r.legacy_id) or retire.has(r.legacy_id) or idx[r.anchor]>idx[r.following_anchor]:return {}
  if r.previous_line!="":
   if not idx.has(r.previous_line) or idx[r.previous_line]>=idx[r.anchor] or doc.steps[idx[r.previous_line]].kind!="line":return {}
  var old:Dictionary=doc.steps[idx[r.legacy_id]]
  if old.get("priority")!="production_fallback" or old.get("origin",{}).get("system")!="legacy_production" or old.get("command")!=("audio.bgm_play" if r.action.args.operation=="play" else "audio.bgm_stop"):return {}
  if r.action.args.operation=="play" and not str(old.get("media",{}).get("product_asset","")).ends_with("bgm%03d.ogg"%int(r.action.args.cue)):return {}
  var new:Dictionary=r.action.duplicate(true)
  new["verified_otv_bgm_cue"]=true
  insertions.get_or_add(r.anchor,[]).append(new)
  retire[r.legacy_id]=true
 var steps:Array=[]
 var last:=-1
 for base:Dictionary in doc.steps:
  if insertions.has(base.id):
   for a:Dictionary in insertions[base.id]:
    if int(a.origin.site.offset)<=last:return {}
    last=int(a.origin.site.offset);steps.append(a)
  if retire.has(base.id):
   var skipped:=base.duplicate(true)
   # Kept at original ID for old references; Session must consume this marker
   # only in the admitted same-visit execution stream.
   skipped["omit_legacy_if_otv_bgm"]=true
   steps.append(skipped)
  else:steps.append(base)
 var result:=doc.duplicate(false)
 var leading:Dictionary=doc.get("cue_leading",{}).duplicate(true)
 for k:String in insertions:leading[k]=insertions[k][0].id
 result["cue_leading"]=leading
 result.steps=steps
 return result
func _integer(v:Variant)->bool:return (v is int or (v is float and v==floorf(v))) and v>=0 and v<=2147483647
func _fail(reason:String)->bool:last_error=reason;program={};scenes={};pins={};tracks={};return false
