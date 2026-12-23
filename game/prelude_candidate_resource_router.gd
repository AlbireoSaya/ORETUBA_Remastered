extends RefCounted
const First=preload("res://candidate_first_resolver.gd")
const Other=preload("res://candidate_other_resolver.gd")
var first:=First.new()
var other:=Other.new()
var enabled:=false
func configure(first_manifest:String,other_manifest:String,zip_or_extracted:String,explicit_candidate:bool)->bool:
 enabled=false
 if not explicit_candidate:return false
 var directory_mode:=DirAccess.dir_exists_absolute(zip_or_extracted)
 var ok_first:bool=first.configure_extracted(first_manifest,zip_or_extracted) if directory_mode else first.configure(first_manifest,zip_or_extracted)
 var ok_other:bool=other.configure(other_manifest,zip_or_extracted)
 enabled=ok_first and ok_other
 return enabled
func resolve_scene_asset(key:String,scene:String,pc:int,raw_sha:String,source_sha:String,explicit_candidate:bool,stage_program_sha:String)->Dictionary:
 if not enabled or not explicit_candidate or stage_program_sha.length()!=64:return {}
 if scene=="buru01.sob":
  if stage_program_sha!="4bd7507ecf0b4d0ac61d75e757b8177d3d0414ee749990e65e0da58003d99065":return {}
  return first.resolve_scene_asset(key,scene,pc,raw_sha,source_sha,true)
 return other.resolve_scene_asset(key,scene,pc,raw_sha,source_sha,true,stage_program_sha)
