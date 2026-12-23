extends RefCounted
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
## Source keyframe values and duration are exact; target intermediate interpolation
## is explicit approximation. All normal M referenced definitions use scalar fields.
const AXES=["X","Y","Roll","Alpha","Scale","Priority"]
var definitions:Dictionary={}
var last_error:=""
func configure(path:String,sha:String,ahead=null,rows=null)->bool:
 _tracks.clear()
 definitions={};last_error=""
 if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=sha:return _fail("character_program_hash")
 var d:Variant=ahead.take(path) if ahead!=null else FastLedger.document(path)
 if not d is Dictionary or d.get("schema")!="wingless-otv-character-program/1" or not d.get("action_definitions") is Dictionary or d.action_definitions.size()!=76:return _fail("character_program_schema")
 for k:String in d.action_definitions:
  var a:Variant=d.action_definitions[k]
  if not a is Dictionary or not k.is_valid_int() or int(k)!=a.get("action") or not a.get("root_fields") is Dictionary or not a.get("frame_nodes_first") is Array or a.frame_nodes_first.is_empty() or not a.get("raw_sha256") is String or a.raw_sha256.length()!=64:return _fail("character_action_def")
  var root:Dictionary=a.root_fields
  if not _integer(root.get("Frame")) or root.Frame<=0 or not _integer(root.get("Loop")) or int(root.Loop) not in [0,1] or (root.has("EndSet") and root.EndSet!=1):return _fail("character_action_fields")
  var seen:Dictionary={}
  for f:Variant in a.frame_nodes_first:
   if not f is Dictionary or not _integer(f.get("frame")) or f.frame<0 or f.frame>=root.Frame or seen.has(int(f.frame)) or not f.get("fields") is Dictionary:return _fail("character_action_frame")
   seen[int(f.frame)]=true
   for field:String in f.fields:
    var value:Variant=f.fields[field]
    if field not in AXES or not (value is int or value is float) or not is_finite(float(value)):return _fail("character_action_axis")
  if not seen.has(0):return _fail("character_action_first_frame")
  if not a.is_read_only():FastLedger.seal(a)
  definitions[k]=a
 if rows!=null:rows.append(d.get("scenes"))
 return true
func sample(action:int,raw_frame:float)->Dictionary:
 var k:=str(action)
 if not definitions.has(k) or not is_finite(raw_frame) or raw_frame<0.0:return {}
 var a:Dictionary=definitions[k];var root:Dictionary=a.root_fields
 var length:=float(root.Frame);var loop:bool=root.Loop==1
 var frame:=fposmod(raw_frame,length) if loop else minf(raw_frame,length-1.0)
 var vals:=_sample_axes(k,a,frame)
 return {"action":action,"source_declared_frames":int(root.Frame),"source_frame":frame,"loop":loop,"end_set":int(root.get("EndSet",0)),"completed":not loop and raw_frame>=length,"fields":vals,"grade":"source_keyframes_exact_target_linear_sampling_approximate"}
func endpoint(action:int)->Dictionary:
 var a:Dictionary=definitions.get(str(action),{})
 if a.is_empty():return {}
 return sample(action,float(a.root_fields.Frame)-1.0)
func _integer(v:Variant)->bool:return (v is int or (v is float and v==floorf(v))) and v>=0 and v<=2147483647
func _fail(reason:String)->bool:last_error=reason;definitions={};_tracks.clear();return false


# Cache only sorted numeric pairs. The action's current frame, loop phase,
# resulting axis values and completion flags remain private to the actor.
var _tracks:Dictionary={}

func _action_tracks(key:String,action:Dictionary)->Dictionary:
 var previous:Array=_tracks.get(key,[])
 if not previous.is_empty() and is_same(action,previous[0]):return previous[1]
 var axes:={}
 for axis:String in AXES:
  var nodes:=[]
  for item:Dictionary in action.frame_nodes_first:
   if item.fields.has(axis):nodes.append(item)
  if nodes.is_empty():continue
  nodes.sort_custom(func(x,y):return x.frame<y.frame)
  var points:=PackedFloat64Array()
  for item:Dictionary in nodes:
   points.append(float(item.frame))
   points.append(float(item.fields[axis]))
  axes[axis]=points
 if action.is_read_only():_tracks[key]=[action,axes]
 return axes

func _sample_axes(key:String,action:Dictionary,frame:float)->Dictionary:
 var vals:={}
 var axes:=_action_tracks(key,action)
 for axis:String in axes:
  var points:PackedFloat64Array=axes[axis]
  var value:=points[1]
  var i:=2
  while i<points.size():
   if frame>=points[i]:
    value=points[i+1]
    i+=2
    continue
   if frame>=points[i-2] and axis!="Priority":
    value=lerpf(points[i-1],points[i+1],(frame-points[i-2])/(points[i]-points[i-2]))
   break
  vals[axis]=value
 return vals
