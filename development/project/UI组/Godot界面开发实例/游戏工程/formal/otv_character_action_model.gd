extends RefCounted
## Source keyframe values and duration are exact; target intermediate interpolation
## is explicit approximation. All normal M referenced definitions use scalar fields.
const AXES=["X","Y","Roll","Alpha","Scale","Priority"]
var definitions:Dictionary={}
var last_error:=""
func configure(path:String,sha:String)->bool:
 definitions={};last_error=""
 if not FileAccess.file_exists(path) or FileAccess.get_sha256(path)!=sha:return _fail("character_program_hash")
 var d:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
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
  definitions[k]=a.duplicate(true)
 return true
func sample(action:int,raw_frame:float)->Dictionary:
 var k:=str(action)
 if not definitions.has(k) or not is_finite(raw_frame) or raw_frame<0.0:return {}
 var a:Dictionary=definitions[k];var root:Dictionary=a.root_fields
 var length:=float(root.Frame);var loop:bool=root.Loop==1
 var frame:=fposmod(raw_frame,length) if loop else minf(raw_frame,length-1.0)
 var vals:Dictionary={}
 for axis:String in AXES:
  var points:Array=[]
  for node:Dictionary in a.frame_nodes_first:
   if node.fields.has(axis):points.append({"frame":float(node.frame),"v":float(node.fields[axis])})
  if points.is_empty():continue
  points.sort_custom(func(x,y):return x.frame<y.frame)
  var value:float=points[0].v
  for i:int in points.size():
   var p:Dictionary=points[i]
   if frame>=float(p.frame):
    value=p.v;continue
   if i>0 and axis!="Priority":
    var prev:Dictionary=points[i-1]
    value=lerpf(prev.v,p.v,(frame-float(prev.frame))/(float(p.frame)-float(prev.frame)))
   break
  vals[axis]=value
 return {"action":action,"source_declared_frames":int(root.Frame),"source_frame":frame,"loop":loop,"end_set":int(root.get("EndSet",0)),"completed":not loop and raw_frame>=length,"fields":vals,"grade":"source_keyframes_exact_target_linear_sampling_approximate"}
func endpoint(action:int)->Dictionary:
 var a:Dictionary=definitions.get(str(action),{})
 if a.is_empty():return {}
 return sample(action,float(a.root_fields.Frame)-1.0)
func _integer(v:Variant)->bool:return (v is int or (v is float and v==floorf(v))) and v>=0 and v<=2147483647
func _fail(reason:String)->bool:last_error=reason;definitions={};return false
