extends RefCounted
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
const FILE="presentation-otv-se-program-v1.json"
var scenes:Dictionary={}
var pins:Dictionary={}
var tracks:Dictionary={}
var last_error:=""
func configure(root:String,manifest:Dictionary,sha:String,ahead=null)->bool:
 scenes={};pins={};tracks={};last_error=""
 var path:=root.path_join(FILE)
 if sha.length()!=64 or not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=sha:return _fail("otv_se_program_hash")
 var d:Variant=ahead.take(path) if ahead!=null else FastLedger.document(path)
 if not d is Dictionary or d.get("schema")!="wingless-otv-se-program/1" or not d.get("compatible_manifest_tree_sha256",[]).has(manifest.get("scene_tree_sha256")) or not d.get("tracks") is Dictionary or not d.get("scenes") is Array:return _fail("otv_se_schema")
 var known:Dictionary={}
 for m:Dictionary in manifest.get("scenes",[]):
  if m.get("source")=="OTV":known[m.scene]=m.sha256
 for key:String in d.tracks:
  var t:Variant=d.tracks[key]
  if not t is Dictionary or not key.is_valid_int() or int(key)!=t.get("cue") or t.get("asset_key")!="SE.AWB::@id="+key or not _int(t.get("channels")) or int(t.channels) not in [1,2] or not _int(t.get("sample_rate")) or t.sample_rate<=0 or not _int(t.get("frames")) or not _int(t.get("trim_start")) or not _int(t.get("trim_end")) or not _int(t.get("effective_frames")) or t.frames-t.trim_start-t.trim_end!=t.effective_frames or t.effective_frames<=0 or not t.get("loop_enabled") is bool:return _fail("otv_se_track")
  if t.loop_enabled and (int(t.cue) not in [385,628] or t.source_loop_start!=0 or t.source_loop_end_inclusive+1!=t.effective_frames):return _fail("otv_se_loop")
  if not t.get("sha256") is String or t.sha256.length()!=64 or t.get("path")!="res://media/"+t.sha256.substr(0,2)+"/"+t.sha256+".wav" or not _int(t.get("bytes")):return _fail("otv_se_path")
  tracks[key]=t if t.is_read_only() else t.duplicate(true)
 for s:Variant in d.scenes:
  if not s is Dictionary or s.get("source")!="OTV" or not known.has(s.get("scene")) or known[s.scene]!=s.get("scene_sha256") or scenes.has(s.scene) or not s.get("rows") is Array:return _fail("otv_se_scene")
  var prev:=-1;var old_ids:Dictionary={}
  for r:Variant in s.rows:
   if not r is Dictionary or r.get("source_sha256")!=s.source_sha256 or r.get("eligibility")!="normal_body" or not r.get("action") is Dictionary or not r.get("legacy_id") is String or old_ids.has(r.legacy_id):return _fail("otv_se_pin")
   var a:Dictionary=r.action;var site:Variant=a.get("origin",{}).get("site");var args:Variant=a.get("args")
   if not site is Dictionary or site.get("coordinate")!="PSV_BYTE" or not _int(site.get("offset")) or site.offset<=prev or site.get("site_sha256","").length()!=64 or not args is Dictionary or not _int(args.get("div")) or args.fade_ms!=int(float(args.div)*1000.0/60.0) or not _int(args.get("wait")) or int(args.wait) not in [0,1] or not _int(args.get("cue"),true):return _fail("otv_se_site")
   prev=int(site.offset)
   if a.id!="otv-se:%s:%d"%[s.scene,prev] or pins.has(a.id) or a.get("kind")!="action" or a.get("command")!="audio.otv_source_se" or a.get("wait")!=("complete" if args.wait==1 else "none") or a.origin.get("system")!="original_source" or a.origin.get("locator")!=s.scene:return _fail("otv_se_action")
   if args.operation=="play":
    var tr:String=str(int(args.cue))
    if not tracks.has(tr) or a.get("media",{}).get("asset_key")!=tracks[tr].asset_key or a.media.get("site")!=site.offset or a.media.get("source")!="OTV" or a.media.get("scene")!=s.scene or not _int(a.media.get("use_id")) or r.legacy_command!="audio.se_play" or r.legacy_named_stop_mislabeled:return _fail("otv_se_play")
   elif args.operation=="stop":
    if args.wait!=0 or a.has("media") or not r.legacy_command in ["audio.se_play","audio.se_stop"] or (r.legacy_command=="audio.se_play" and (args.cue<0 or r.legacy_named_stop_mislabeled!=true)):return _fail("otv_se_stop")
   else:return _fail("otv_se_op")
   pins[a.id]=r if r.is_read_only() else r.duplicate(true);old_ids[r.legacy_id]=true
  scenes[s.scene]=s if s.is_read_only() else s.duplicate(true)
 if scenes.size()!=27 or pins.size()!=270 or tracks.size()!=45:return _fail("otv_se_count")
 return true
func resolve(location:Dictionary,a:Dictionary)->Dictionary:
 if location.get("source")!="OTV" or location.get("step")!=a.get("id") or not pins.has(a.id) or a.get("verified_otv_se_cue")!=true:return {}
 var p:Dictionary=pins[a.id].action
 if location.get("scene")!=p.origin.locator:return {}
 for k:String in ["id","kind","command","origin","args","wait","media"]:
  if a.get(k)!=p.get(k):return {}
 return {"site":int(p.origin.site.offset),"args":p.args.duplicate(true),"track":tracks[str(int(p.args.cue))].duplicate(true) if p.args.operation=="play" else {}}
func scene_preflight(scene:String,check:Callable)->bool:
 if not scenes.has(scene) or not check.is_valid():return false
 var seen:Dictionary={}
 for r:Dictionary in scenes[scene].rows:
  var a:Dictionary=r.action
  if a.args.operation!="play":continue
  var k:=str(int(a.args.cue))
  if seen.has(k):continue
  if check.call(tracks[k])!=true:return false
  seen[k]=true
 return true
func _int(v:Variant,negative:=false)->bool:return (v is int or (v is float and v==floorf(v))) and v>=(-1 if negative else 0) and v<=2147483647
func _fail(reason:String)->bool:last_error=reason;scenes={};pins={};tracks={};return false
