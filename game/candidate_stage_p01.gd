extends "res://prelude_stage_p01.gd"
## Explicit candidate source resources; no original fallback. All keys were
## verified by the source-aware candidate router before stage mutation.
var _candidate_resources:Dictionary={}
var _candidate_dispatching:=false
var _checkpoint_mapping := PackedByteArray()

# Original mapping identified by the approved Prelude registry.
const CHECKPOINT_MAPPING_SHA := "aa6333e7313dfcf6363638a3ad3dadb3f4b50c2ad0d3e9a06752f43ef2f57f1b"
const CHECKPOINT_MAPPING_BYTES := 4289217

func _matches_sha(data: PackedByteArray, expected: String) -> bool:
 var digest := HashingContext.new()
 return digest.start(HashingContext.HASH_SHA256) == OK and digest.update(data) == OK and digest.finish().hex_encode() == expected

## Build the target with the two original inputs, without indexing unused artwork.
func configure_checkpoint(scene: String, program: String, mapping: String, mapping_sha: String,
  source_sha: String, registered_rows: Dictionary) -> bool:
 var pin: Dictionary = ProgramPins.get(scene, {})
 if pin.is_empty() or pin.source_sha256 != source_sha or mapping_sha != CHECKPOINT_MAPPING_SHA:
  return false
 var program_bytes := FileAccess.get_file_as_bytes(program)
 if program_bytes.is_empty() or not _matches_sha(program_bytes, pin.sha256):
  return false
 var data: Variant = JSON.parse_string(program_bytes.get_string_from_utf8())
 if not data is Dictionary or data.get("schema") != "prelude-source-stage-program/1" or data.get("scene") != scene or data.get("source_sha256") != source_sha:
  return false
 var verified_rows := {}
 for row: Dictionary in data.rows:
  verified_rows[int(row.pc)] = row
 if verified_rows.size() != pin.row_count or verified_rows != registered_rows:
  return false
 var file := FileAccess.open(mapping, FileAccess.READ)
 if file == null or file.get_length() != CHECKPOINT_MAPPING_BYTES:
  return false
 var mapping_bytes := file.get_buffer(CHECKPOINT_MAPPING_BYTES)
 if not _matches_sha(mapping_bytes, CHECKPOINT_MAPPING_SHA):
  return false
 program_path = program
 source_zip_root = mapping.get_base_dir().get_base_dir().path_join("input")
 SourceSha = source_sha
 rows = verified_rows
 _checkpoint_mapping = mapping_bytes
 bound = true
 return true

func _materialize_checkpoint_mapping() -> void:
 # Candidate dispatch receives approved textures from its resolver. Ordinary
 # loading also supports the original mapping and must see these same bytes.
 if _checkpoint_mapping.is_empty():
  return
 var start := 0
 while start < _checkpoint_mapping.size():
  var end := _checkpoint_mapping.find(10, start)
  if end < 0:
   end = _checkpoint_mapping.size()
  var line := _checkpoint_mapping.slice(start, end).get_string_from_utf8().trim_suffix("\r")
  start = end + 1
  if line.strip_edges().is_empty():
   continue
  var row: Variant = JSON.parse_string(line)
  if row is Dictionary and row.get("source_asset_key") is String:
   assets[row.source_asset_key] = row
 _checkpoint_mapping = PackedByteArray()


func execute_candidate_plan(plan:Dictionary,ctx:Dictionary)->Dictionary:
 if _candidate_dispatching or plan.get("status")!="candidate_stage_dispatch_plan" or plan.get("ok")!=true or ctx.get("candidate_mode")!=true:
  return {"ok":false,"status":"candidate_stage_hold","reason":"candidate_plan_required"}
 var row:Variant=plan.get("row")
 var reach:Variant=plan.get("source_reach")
 if not row is Dictionary or not reach is Dictionary or not rows.has(int(row.get("pc",-1))) or rows[int(row.pc)]!=row or reach!=ctx or ctx.get("source_sha256")!=SourceSha:
  return {"ok":false,"status":"candidate_stage_hold","reason":"candidate_source_plan_mismatch"}
 _candidate_resources=plan.get("resources",{})
 _candidate_dispatching=true
 var local:Dictionary=ctx.duplicate(true)
 local["reference_mode"]=false
 local["allow_source_original"]=false
 var result:Dictionary=await super.execute_pc(int(row.pc),local)
 _candidate_dispatching=false
 _candidate_resources={}
 return result
func _load_asset(key:String,context:Dictionary)->Dictionary:
 if _candidate_dispatching:
  var v:Variant=_candidate_resources.get(key,{})
  if v is Dictionary and v.get("asset_key")==key and v.get("texture") is Texture2D:return v
  return {}
 _materialize_checkpoint_mapping()
 # Explicit ordinary approved path permitted, but never original QA fallback.
 var local:Dictionary=context.duplicate(true)
 local["reference_mode"]=false;local["allow_source_original"]=false
 return super._load_asset(key,local)


const PreludePictures := preload("res://formal/prelude_original_pictures.gd")


func _rect_node(texture: Texture2D, at: Vector2, native_size: Vector2) -> TextureRect:
 return PreludePictures.native_rect(texture, at, native_size)


# The ten pinned source adapters remain unchanged. Only the concrete,
# registered candidate can bind a texture that super.rerender actually drew.
const EventHooks := preload("res://motion/events/hooks.gd")
const PortraitHooks := preload("res://motion/actors/hooks.gd")
const PortraitPages := preload("res://motion/actors/pages.gd")


func _portrait_rows(index: int) -> Dictionary:
 if index < 0 or index >= page_nodes.size() or index >= pages.size():
  return {}
 return PortraitPages.prelude(page_nodes[index],pages[index].actors,0)


func rerender(index: int) -> void:
 var before := PortraitHooks.close_page(page_nodes[index],index==front)
 super.rerender(index)
 EventHooks.prelude(self,index)
 if displays.size()!=2:
  return
 if index == front:
  PortraitHooks.publish_rows(self,_portrait_rows(index),before,"prelude",null,displays[index])
 if not transition.is_empty():
  _portrait_layers()


func _portrait_layers() -> void:
 PortraitHooks.mirror_rows(self,_portrait_rows(1-front),_portrait_rows(front))


func _start_transition(ms:int,kind:String,mask:Dictionary={},rule_width:int=32,direction:int=2,from_center:bool=false) -> void:
 var previous := front
 super._start_transition(ms,kind,mask,rule_width,direction,from_center)
 if previous == front or displays.size()!=2:
  return
 var old := _portrait_rows(previous)
 var current := _portrait_rows(front)
 var before := PortraitHooks.retire_rows(old,true)
 PortraitHooks.publish_rows(self,current,before,"prelude",null,displays[front],true)
 if not transition.is_empty():
  PortraitHooks.mirror_rows(self,old,current)


func _finish_transition() -> void:
 if not transition.is_empty():
  for row: Dictionary in _portrait_rows(1-front).values():
   PortraitPages.cancel(row.node)
 super._finish_transition()
