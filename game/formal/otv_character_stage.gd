extends Node
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
const FastArt := preload("res://fast/art.gd")
const PortraitHooks := preload("res://motion/actors/hooks.gd")
## Bounded OTV portrait visual adapter: exact native actor-instance keys, source
## asset/params/action endpoints/wait gates and source catalog anchors.
## Interpolation is approximate where source renderer easing remains unproved.
const Model=preload("res://formal/otv_character_action_model.gd")
const PortraitView=preload("res://formal/otv_shared_portrait_view.gd")
const AXIS_GRADE="source_position_center_and_known_catalog_offset_native_stage"
const SOURCE_TO_DEVICE := Vector2(960.0 / 1280.0, 544.0 / 720.0)
# Character/OffsetY size 0 from the route's bound SCRIPT.cpk members.
# The size 1–9 columns and all ten chr300 columns are zero.
const PRIMARY_OFFSET_Y := {
 "SCRIPT.cpk::chr000.txt": -68, "SCRIPT.cpk::chr001.txt": -68,
 "SCRIPT.cpk::chr003.txt": -68, "SCRIPT.cpk::chr004.txt": -68,
 "SCRIPT.cpk::chr010.txt": -68, "SCRIPT.cpk::chr012.txt": -68,
 "SCRIPT.cpk::chr014.txt": -68, "SCRIPT.cpk::chr100.txt": -68,
 "SCRIPT.cpk::chr101.txt": -68, "SCRIPT.cpk::chr201.txt": -68,
 "SCRIPT.cpk::chr211.txt": -68,
}
var _catalog
var _front_node:Node2D
var _spare_node:Node2D
var _actors:Dictionary={}
var _staged:Dictionary={}
var _pins:Dictionary={}
var _model:=Model.new()
var _admission:Dictionary={}
var _allowed:Array=[]
var _cursor:=0
var _epoch:=0
var _paused:=false
var saved_texture_fingerprint := ""
func configure(path:String,sha:String,catalog,front:Node2D,spare:Node2D,ahead=null)->bool:
 var rows:=[]
 if not _model.configure(path,sha,ahead,rows) or rows.size()!=1 or not rows[0] is Array:return false
 _pins={}
 for s:Dictionary in rows[0]:
  for r:Dictionary in s.rows:
   if _pins.has(r.id):return false
   _pins[r.id]={"scene":s.scene,"row":r}
 if _pins.size()!=1362 or front==null or spare==null:return false
 _catalog=catalog;_front_node=front;_spare_node=spare;return true
func begin(admit:Dictionary,ids:Array,preserve:=false)->bool:
 if admit.get("source")!="OTV" or admit.get("visual_preview_only")!=true or admit.get("epoch","").is_empty() or admit.get("visit_id","").is_empty():return false
 var last:=-1
 var checked_parts:Dictionary={}
 for id:String in ids:
  if not _pins.has(id) or _pins[id].scene!=admit.get("scene"):return false
  var row:Dictionary=_pins[id].row
  if int(row.source_site.offset)<=last:return false
  if row.source_fields.get("SpriteMax",row.children.size())!=row.children.size() and not (admit.get("allow_actor_count_projection")==true and ((admit.scene=="M01_04" and row.task=="Task170") or (admit.scene=="M07_01" and row.task=="Task1170"))):return false
  last=int(row.source_site.offset)
  for c:Dictionary in row.children:
   if c.has("pose_binding") and not _pose_available(c.pose_binding,row,admit.scene,checked_parts):return false
 if not preserve:clear()
 _admission=admit.duplicate(true);_allowed=ids.duplicate();_cursor=0
 return true
func run(location:Dictionary,row:Dictionary)->Dictionary:
 if _admission.is_empty() or _cursor>=_allowed.size() or location.get("source")!="OTV" or location.get("scene")!=_admission.scene or location.get("epoch")!=_admission.epoch or location.get("visit_id")!=_admission.visit_id or location.get("step")!=row.get("id") or row.id!=_allowed[_cursor] or _pins.get(row.id,{}).get("row")!=row:return _fail("otv_character_pin")
 var gen:=_epoch;var f:Dictionary=row.source_fields
 match row.kind:
  "CharacterOpen","CharacterOpenBS":
   var staged:bool=row.kind=="CharacterOpenBS"
   var table:=_staged if staged else _actors
   var parent:=_spare_node if staged else _front_node
   var prepared:Array=[]
   for c:Dictionary in row.children:
    var tex:=_texture(c.pose_binding, row, _admission.scene)
    if tex==null:return _fail("otv_character_exact_pose")
    prepared.append({"child":c,"texture":tex,"fingerprint":saved_texture_fingerprint})
   for item:Dictionary in prepared:
    var old_key:=str(int(item.child.actor_instance))
    var previous:=PortraitHooks.Pages.previous(table[old_key].node) if table.has(old_key) and not staged else {}
    if not _open(table,parent,item.child,item.texture,staged,f):return _fail("otv_character_open")
    var key:=str(int(item.child.actor_instance))
    table[key]["saved_origin"]={"scene":_admission.scene,"id":row.id,
     "use_id":item.child.pose_binding.use_id,"fingerprint":item.fingerprint}
    if not staged:_bind_story(table[key],row,_admission.scene,previous)
   if not staged and f.get("FadeWait",0)==1:
    if not await _wait_finite(gen):return _fail("superseded")
  "CharacterAction":
   for c:Dictionary in row.children:
    var key:=str(int(c.actor_instance))
    if not _actors.has(key):continue
    var actor:Dictionary=_actors[key];var a:Dictionary=c.action_binding
    var d:Dictionary=_model.definitions.get(str(int(a.action)),{})
    if d.is_empty() or d.raw_sha256!=a.definition_sha256:return _fail("otv_character_action_definition")
    actor["action"]={"id":int(a.action),"frame":0.0}
    _draw(actor)
   if f.get("EndWait",1)==1:
    if not await _wait_finite(gen):return _fail("superseded")
  "CharacterActionEnd":
   var keys:=_actors.keys()
   if f.has("Character"):keys=[str(int(f.Character[0]))]
   if f.get("EndWait",1)==1:
    if not await _wait_finite(gen,keys):return _fail("superseded")
   for key:String in keys:
    if _actors.has(key):_actors[key]["action"]={};_draw(_actors[key])
  "CharacterMove":
   for c:Dictionary in row.children:
    var key:=str(int(c.actor_instance))
    if not _actors.has(key):continue
    var a:Dictionary=_actors[key];var p:Array=c.fields.Position
    if p.size()<2 or p.size()>4:return _fail("otv_character_move_shape")
    if p.size()>2 and (p[2]!=0 or (p.size()>3 and p[3]!=0)):return _fail("otv_character_move_curve_held")
    # CharacterMove takes half the authored count in source updates.
    # The move factory does not consume Priority, even when the script includes it.
    var source_updates := floori(float(f.get("Time", 0)) / 2.0)
    var duration := maxf(0.0, source_updates / 60.0)
    var target := Vector2(p[0], p[1])
    var color: Color = _color(c.fields.Color) if c.fields.has("Color") else a.color
    if duration == 0.0:
     a.base = target
     a.color = color
     _draw(a)
    else:
     # Replacing a move starts from the currently displayed base, before any action offset.
     var device_from := _move_device_anchor(a)
     a.move = {"from":a.base,"to":target,"device_from":device_from,"elapsed":0.0,"duration":duration,
      "from_color":a.color,"to_color":color}
   if f.get("Wait",1)==1 and not await _wait_finite(gen):return _fail("superseded")
  "CharacterWait":
   if not await _wait_finite(gen):return _fail("superseded")
  "CharacterDelete":
   var keys:=_actors.keys() if f.get("SpriteMax",0)==0 else []
   if f.get("SpriteMax",0)!=0:
    for c:Dictionary in row.children:keys.append(str(int(c.actor_instance)))
   for key:String in keys:
    if not _actors.has(key):continue
    var a:Dictionary=_actors[key];a.action={};a.move={}
    var dur:=float(f.get("Fade",18))/60.0 if f.get("FadeOut",1)==1 else 0.0
    if dur<=0.0:_remove(_actors,key)
    else:a.fade={"from":float(a.fade_gain),"to":0.0,"elapsed":0.0,"duration":dur,"delete":true}
   if f.get("FadeWait",0)==1 and not await _wait_finite(gen):return _fail("superseded")
  _:return _fail("otv_character_unsupported")
 if gen!=_epoch:return _fail("superseded")
 _cursor+=1
 return {"ok":true,"status":"otv_character_visual_preview_complete","site":row.source_site.offset,"task":row.task,"grade":"approximate","snapshot":snapshot()}
func _open(table:Dictionary,parent:Node2D,c:Dictionary,tex:Texture2D,staged:bool,f:Dictionary)->bool:
 var key:=str(int(c.actor_instance));var fields:Dictionary=c.fields;var geom:Dictionary=c.pose_binding.geometry
 if not fields.get("Position") is Array or fields.Position.size()!=2:return false
 var old:Dictionary=table.get(key,{})
 var priority:int=int(fields.get("Priority",old.get("priority",0)))
 if not old.is_empty():_remove(table,key)
 var n:=Sprite2D.new();n.texture=tex;n.centered=true
 var center: Array = fields.get("Center", [0.0, -1.0])
 n.offset = -tex.get_size() * Vector2(center[0], center[1]) / 2.0
 var catalog_offset_y := 0
 if int(c.source_number[4]) == 0:
  var catalog_key: String = c.pose_binding.get("source_catalog_asset_key", "")
  catalog_offset_y = int(int(PRIMARY_OFFSET_Y.get(catalog_key, 0)) * SOURCE_TO_DEVICE.y)
 parent.add_child(n)
 if fields.has("Grayscale") or fields.has("Gamma"):
  var sh:=Shader.new();sh.code="""shader_type canvas_item;
uniform float grayscale=0.0;
uniform vec3 gamma_value=vec3(1.0);
// COLOR already contains the texture and actor modulation, including alpha.
void fragment(){vec4 c=COLOR;c.rgb=mix(c.rgb,vec3(dot(c.rgb,vec3(0.299,0.587,0.114))),grayscale);c.rgb=pow(max(c.rgb,vec3(0.00001)),gamma_value);COLOR=c;}"""
  var mat:=ShaderMaterial.new();mat.shader=sh;mat.set_shader_parameter("grayscale",float(fields.get("Grayscale",0)))
  var g:Array=fields.get("Gamma",[1.0,1.0,1.0]);mat.set_shader_parameter("gamma_value",Vector3(g[0],g[1],g[2]));n.material=mat
 var color:=_color(fields.get("Color",[255.0,255.0,255.0,255.0]))
 var a:Dictionary={"node":n,"actor_instance":int(c.actor_instance),"copy":int(c.copy),"number":c.source_number.duplicate(),"asset_key":c.pose_binding.asset_key,"binding":c.pose_binding.duplicate(true),"base":Vector2(fields.Position[0],fields.Position[1]),"catalog_offset_y":catalog_offset_y,"color":color,"priority":priority,"native_size":Vector2(geom.native_size[0],geom.native_size[1]),"fade_gain":1.0,"fade":{},"action":{},"move":{},"generation":int(old.get("generation",0))+1,"staged":staged,"raw_fields":fields.duplicate(true)}
 # Original ordinary default 9 component updates; raw Fade in 60Hz units.
 # Device update time is projected into target rendering seconds.
 var dur:=0.0 if staged else float(f.get("Fade",18))/60.0
 if dur>0.0:a.fade_gain=0.0;a.fade={"from":0.0,"to":1.0,"elapsed":0.0,"duration":dur,"delete":false}
 table[key]=a;_draw(a);return true
func _color(v:Array)->Color:return Color(float(v[0])/255.0,float(v[1])/255.0,float(v[2])/255.0,float(v[3])/255.0)
func _truncate_point(position: Vector2) -> Vector2:
 return Vector2(int(position.x), int(position.y))

func _move_device_anchor(a: Dictionary) -> Vector2:
 var move: Dictionary = a.move
 if move.is_empty():
  return _truncate_point(a.base * SOURCE_TO_DEVICE)
 # The native move stores integer device endpoints before interpolating. Old
 # bookmarks already hold the source endpoints and progress needed to restore them.
 var origin: Vector2 = move.get("device_from", _truncate_point(move.from * SOURCE_TO_DEVICE))
 var target := _truncate_point(move.to * SOURCE_TO_DEVICE)
 var progress := float(move.elapsed) / float(move.duration)
 return _truncate_point(origin.lerp(target, progress))

func _draw(a:Dictionary):
 var f:Dictionary={}
 if not a.action.is_empty():f=_model.sample(int(a.action.id),float(a.action.frame)).get("fields",{})
 var offset:=Vector2(float(f.get("X",0.0)),float(f.get("Y",0.0)))
 var native:Vector2=a.native_size
 var scalar:=float(f.get("Scale",1.0))
 var n:Sprite2D=a.node
 n.scale=Vector2(native.x/n.texture.get_width(),native.y/n.texture.get_height())*scalar
 # The native renderer quantizes the position and catalog offset separately.
 # Sprite.offset keeps the texture quad relative to the source anchor under rotation.
 var moving: bool = not a.move.is_empty()
 var anchor := _move_device_anchor(a) if moving else _truncate_point((a.base + offset) * SOURCE_TO_DEVICE)
 anchor.y += a.catalog_offset_y
 # The independent action offset is applied after the integer movement base.
 if moving:
  anchor += offset * SOURCE_TO_DEVICE
 n.position = anchor
 n.rotation=float(f.get("Roll",0.0));n.z_index=-int(f.get("Priority",a.priority))
 var c:Color=a.color
 if f.has("Alpha"):c.a=clampf(float(f.Alpha)/255.0,0.0,1.0)
 c.a*=float(a.fade_gain)
 n.modulate=c
 if not a.staged and a.has("saved_origin") and not n.has_meta(PortraitHooks.META) \
   and is_same(_actors.get(str(int(a.actor_instance))),a):
  var pin:Dictionary=_pins.get(a.saved_origin.id,{})
  if not pin.is_empty() and pin.scene==a.saved_origin.scene:
   _bind_story(a,pin.row,pin.scene)
func _bind_story(a:Dictionary,row:Dictionary,scene:String,previous:Dictionary={}):
 var request:=_story_request(a.binding,row,scene)
 var shade:Shader=a.node.material.shader if a.node.material is ShaderMaterial else null
 var key:=str(int(a.actor_instance))
 var pose:=not previous.is_empty() and PortraitHooks.classify(self,previous,a.node,request)=="pose"
 PortraitHooks.publish_rows(self,{key:{"node":a.node,"asset":request}},{key:previous},"otv",shade)
 if pose and not a.fade.is_empty() and not a.fade.get("delete",false):
  # Keep the native finite clock and persist the actual visible gain.
  # A subsequent departure starts at the same opacity, including after restore.
  a.fade_gain=1.0
  a.fade["from"]=1.0
  _draw(a)
func _process(delta:float):
 if _paused:return
 for table:Dictionary in [_actors,_staged]:
  for key:String in table.keys():
   if not table.has(key):continue
   var a:Dictionary=table[key];var dead:=false
   if not a.fade.is_empty():
    a.fade.elapsed=minf(float(a.fade.elapsed)+delta,float(a.fade.duration))
    var t:=float(a.fade.elapsed)/float(a.fade.duration)
    a.fade_gain=lerpf(a.fade.from,a.fade.to,t)
    if t>=1.0:
     dead=a.fade.delete;a.fade={}
   if dead:_remove(table,key);continue
   if not a.move.is_empty():
    a.move.elapsed=minf(float(a.move.elapsed)+delta,float(a.move.duration));var t:=float(a.move.elapsed)/float(a.move.duration)
    a.base=(a.move.from as Vector2).lerp(a.move.to,t);a.color=(a.move.from_color as Color).lerp(a.move.to_color,t)
    if t >= 1.0:
     a.move = {}
   if not a.action.is_empty():
    a.action.frame+=delta*60.0
    var sampled:=_model.sample(int(a.action.id),float(a.action.frame))
    if sampled.get("completed")==true:
     var f:Dictionary=sampled.fields
     if sampled.end_set==1:
      a.base+=Vector2(float(f.get("X",0.0)),float(f.get("Y",0.0)))
      if f.has("Alpha"):a.color.a=clampf(float(f.Alpha)/255.0,0.0,1.0)
      if f.has("Priority"):a.priority=int(f.Priority)
     a.action={}
   _draw(a)
func _wait_finite(gen:int,keys:Array=[])->bool:
 while gen==_epoch:
  var active:=false
  for key:String in (_actors.keys() if keys.is_empty() else keys):
   if not _actors.has(key):continue
   var a:Dictionary=_actors[key]
   if not a.fade.is_empty() or not a.move.is_empty():active=true;break
   if not a.action.is_empty():
    var d:Dictionary=_model.definitions[str(int(a.action.id))]
    if d.root_fields.Loop==0:active=true;break
  if not active:return true
  await get_tree().process_frame
 return false
func _remove(table:Dictionary,key:String):
 if not table.has(key):return
 var n:Sprite2D=table[key].node
 if is_instance_valid(n):
  PortraitHooks.drop(n)
  if n.get_parent()!=null:n.get_parent().remove_child(n)
  n.queue_free()
 table.erase(key)
func _story_request(b:Dictionary,row:Dictionary,scene:String)->Dictionary:
 var site:Dictionary=row.source_site
 if site.coordinate!="PSV_BYTE" or not site.has("line"):return {}
 var role:="character_staged_pose" if row.kind=="CharacterOpenBS" else "character_pose"
 var request:Dictionary={"source":"OTV","scene":scene,"site":"%s:L%d"%[row.task,int(site.line)],
  "use_id":b.use_id,"asset_key":b.asset_key,"role":role}
 return request
func _pose_selection(b:Dictionary,row:Dictionary,scene:String)->Dictionary:
 var request:=_story_request(b,row,scene)
 if request.is_empty():return {}
 return _catalog.picture_selection(request,_pose_context(b))

func _pose_context(b:Dictionary)->Dictionary:
 return {"original_site_admitted":true,"otv_original_png_sha256":b.get("sha256"),
  "otv_original_canvas":b.get("geometry",{}).get("native_size")}

func _pose_available(b:Dictionary,row:Dictionary,scene:String,checked:Dictionary)->bool:
 var pick:=_pose_selection(b,row,scene)
 if pick.is_empty():
  var original:Dictionary=_catalog.verified_picture_part(_catalog.physical_path(b.path),b.sha256,b.bytes,b.geometry.raster_size)
  return _verified_png_raster(original,checked)
 var rendition:Dictionary=pick.get("rendition",{})
 var parts:Variant=rendition.get("parts")
 if not parts is Array or parts.size() not in [1,2]:return false
 if pick.get("gate_policy",{}).get("kind")==PortraitView.GATE:
  if not PortraitView.allows(pick,_pose_context(b)):return false
  if PortraitView.has_local_parts(pick) and not _catalog.picture_selection_available(pick):
   return false
 var roles:Dictionary={}
 for part:Variant in parts:
  if not part is Dictionary or not part.get("role") is String or roles.has(part.role):return false
  var verified:Dictionary=_catalog.verified_source_picture_part(part.path,part.sha256,part.bytes,part.raster_size)
  if not _verified_png_raster(verified,checked):return false
  roles[part.role]=verified.raster_size
 var operation:Variant=rendition.get("operation")
 if operation=="file":return roles.size()==1 and roles.has("main")
 if operation not in ["replace_rgba","source_over"] or not roles.has_all(["base","patch"]):return false
 var composition:Variant=rendition.get("composition",pick.get("composition",{}))
 var rect:Variant=composition.get("patch_rect") if composition is Dictionary else null
 return _patch_fits(rect,roles.base,roles.patch)

static func _patch_fits(rect:Variant,base:Array,patch:Array)->bool:
 if not rect is Array or rect.size()!=4:return false
 for value:Variant in rect:
  if not (value is int or value is float) or not is_finite(float(value)) or value!=floorf(value):return false
 return rect[0]>=0 and rect[1]>=0 and rect[2]<=base[0] and rect[3]<=base[1] \
  and rect[2]-rect[0]==patch[0] and rect[3]-rect[1]==patch[1]

static func _verified_png_raster(part:Dictionary,checked:Dictionary)->bool:
 if part.is_empty():return false
 var expected:Variant=part.get("raster_size")
 if not expected is Array or expected.size()!=2:return false
 var key:=JSON.stringify([part.path,part.sha256,part.bytes,expected])
 if checked.has(key):return true
 # All actor inputs are content-addressed PNGs. The verified byte signature
 # ties this header to the approved file without decoding a future pose.
 var packed:=FastArt.info(part.path)
 if not packed.is_empty():
  if int(packed[1])!=int(expected[0]) or int(packed[2])!=int(expected[1]) or part.sha256!=FastArt.source_sha(part.path):return false
  checked[key]=true
  return true
 var f:=FileAccess.open(part.path,FileAccess.READ)
 if f==null or f.get_length()<33 or f.get_buffer(16).hex_encode()!="89504e470d0a1a0a0000000d49484452":
  return false
 f.big_endian=true
 if f.get_32()!=expected[0] or f.get_32()!=expected[1]:return false
 checked[key]=true
 return true

func _texture(b:Dictionary,row:Dictionary,scene:String)->Texture2D:
 var pick:=_pose_selection(b,row,scene)
 if not pick.is_empty():
  var selected:Texture2D=_catalog.picture_selection_texture(pick)
  if selected==null:return null
  var parts:Array=pick.rendition.parts
  saved_texture_fingerprint=parts[0].sha256 if parts.size()==1 else str(pick.rendition.target_id)
  if pick.get("gate_policy",{}).get("kind")==PortraitView.GATE:
   saved_texture_fingerprint=pick.otv_native_view.original_png_sha256
  return selected
 saved_texture_fingerprint=b.sha256
 return _catalog.verified_picture_texture(b.path,b.sha256,b.bytes,b.geometry.raster_size)
# Stage captures old/new physical pages separately. Commit staged logical
# owners at adoption but keep old capture nodes until transition concludes.
# When a staged page assumes ownership the former page has no voice.
# Native captures restored in a separate table are never candidates.
var _pose_elapsed_ms:=0
var _native_handoff:=false
var _outgoing_actors:Dictionary={}

func _portrait_rows(table:Dictionary)->Dictionary:
 var result:={}
 for key:String in table:
  var actor:Dictionary=table[key]
  var origin:Dictionary=actor.get("saved_origin",{})
  var pin:Dictionary=_pins.get(origin.get("id",""),{})
  if not pin.is_empty() and pin.scene==origin.get("scene"):
   result[key]={"node":actor.node,"asset":_story_request(actor.binding,pin.row,pin.scene)}
 return result

func begin_pose_pages()->void:
 # Only the native InOut_Act two-part transition defers logical adoption.
 # It changes the backdrop and cast together, so use its actual handoff.
 _native_handoff=true
 _pose_elapsed_ms=0
 PortraitHooks.mirror_rows(self,_portrait_rows(_staged),_portrait_rows(_actors))

func set_pose_elapsed(seconds:float)->void:
 _pose_elapsed_ms=maxi(0,floori(seconds*1000.0+0.0001))

func adopt_staged_logical()->Dictionary:
 var old:=_actors
 _outgoing_actors=old
 var prior:=_portrait_rows(old)
 var incoming:=_portrait_rows(_staged)
 var previous:=PortraitHooks.retire_rows(prior,true)
 var clock:={}
 for key:String in incoming:
  PortraitHooks.Pages.cancel(incoming[key].node)
  clock[key]=_pose_elapsed_ms
  if _native_handoff and previous.has(key) and PortraitHooks.classify(self,previous[key],incoming[key].node,incoming[key].asset)=="pose":
   # The original pages already synchronized the handoff. Consume the cut
   # immediately without altering the driver's adoption or completion time.
   clock[key]=maxi(150,_pose_elapsed_ms)
 _actors=_staged;_staged={}
 set_meta(&"_portrait_publish_ms",clock)
 for key:String in _actors:
  var a:Dictionary=_actors[key]
  a.staged=false
  if incoming.has(key):
   var n:Sprite2D=a.node
   var shader:Shader=n.material.shader if n.material is ShaderMaterial else null
   PortraitHooks.publish_rows(self,{key:incoming[key]},previous,"otv",shader,null,true)
  _draw(a)
 remove_meta(&"_portrait_publish_ms")
 _pose_elapsed_ms=0
 _native_handoff=false
 PortraitHooks.mirror_rows(self,prior,incoming)
 return old
func finish_adoption(old:Dictionary,front:Node2D,spare:Node2D):
 for k:String in old.keys():_remove(old,k)
 if is_same(old,_outgoing_actors):_outgoing_actors={}
 _front_node=front;_spare_node=spare
func set_paused(value:bool):_paused=value
func retire_display() -> void:
 _pose_elapsed_ms=0
 _native_handoff=false
 # A gen change can interrupt the native host after adoption and before
 # finish_adoption(). Its separate "actors" subtree is not a picture row.
 for table:Dictionary in [_actors,_staged,_outgoing_actors]:
  for k:String in table.keys():
   var child:Variant=table[k].node
   if is_instance_valid(child):PortraitHooks.drop(child,false)
   _remove(table,k)
 _outgoing_actors={}
func clear():
 _epoch+=1;_admission={};_allowed=[];_cursor=0
 retire_display()
func _dump(t:Dictionary)->Array:
 var out:Array=[]
 for a:Dictionary in t.values():
  var n:Sprite2D=a.node
  out.append({"actor_instance":a.actor_instance,"copy":a.copy,"number":a.number.duplicate(),"asset_key":a.asset_key,"base_source_position":[a.base.x,a.base.y],"device_anchor":[n.position.x,n.position.y],"native_size":[a.native_size.x,a.native_size.y],"base_color":[a.color.r,a.color.g,a.color.b,a.color.a],"actual_draw_color":[n.modulate.r,n.modulate.g,n.modulate.b,n.modulate.a],"priority":a.priority,"generation":a.generation,"action":a.action.duplicate(true),"move_active":not a.move.is_empty(),"fade_active":not a.fade.is_empty(),"staged":a.staged})
 return out
func snapshot()->Dictionary:return {"front":_dump(_actors),"staged":_dump(_staged),"cursor":_cursor,"position_grade":AXIS_GRADE,"source_visual_grade":"approximate"}
func _fail(reason:String)->Dictionary:return {"ok":false,"status":reason}
