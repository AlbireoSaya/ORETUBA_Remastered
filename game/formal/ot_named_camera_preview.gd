extends RefCounted
const Pictures := preload("res://formal/ot_picture_calls.gd")
## Source +76184 H214 bg_blur temporary PIC or actual bound base layer.
## Final three ancillary nonzero rows use labeled turn-fraction projection.
## Native ancillary meaning/units, curve law and temporal raster are not exact.
const KEYS=["OT:PIC.LPK/yy_18.elg","OT:PIC.LPK/yy_12.elg","OT:PIC.LPK/kob19.elg","OT:PIC.LPK/ef08.elg","OT:PIC.LPK/ef09.elg"]
const PROJECTION="unverified_native_ancillary_turn_fraction_preview"
const ADVANCED_SHAPES=[
 [1,1,0,0,0,0,0,"PIC\\EF08.ELG","6",128,300,"0.8","3.0","1.0","1.0",500,60],
 [1,1,0,0,0,0,0,"PIC\\EF09.ELG","6",128,500,"0.5","5.0","1.0","1.0",400,250],
 [1,1,0,0,0,0,0,0,"0",128,300,"1","2","0","1",300,400]
]
const MEDIA_SHA={
 "OT:PIC.LPK/yy_18.elg":"148089ca2ef9fdcfbab20ef1b00369983a145243074d4cb6bff92bad292cfab5",
 "OT:PIC.LPK/yy_12.elg":"9c3caec19f4cab3277d9eb9d219a8dab264eb03c2b24db23bc239a05445c8fbb",
 "OT:PIC.LPK/kob19.elg":"cf5a0b7769dc619f5bce732a0c1858e8b0b4f85a045a7f0b3ea942ece9f6a240",
 "OT:PIC.LPK/ef08.elg":"6c9e1d130c3aa120943e987bb7d3d5253a161ac990c74ae01cb551846d9fe528",
 "OT:PIC.LPK/ef09.elg":"32468c33c4c0bfcfb9730aed446eaf50130e45a16f472748fc3815a07e510469"
}
static func valid_descriptor(d:Variant,key:Variant)->bool:
 if not d is Dictionary or not key is String or key not in KEYS or d.get("asset_key")!=key or d.get("operation")!="file":return false
 if not d.get("files") is Dictionary or d.files.size()!=1 or not d.files.get("main") is String:return false
 var digest:String=MEDIA_SHA[key]
 if d.files.main!="res://media/"+digest.substr(0,2)+"/"+digest+".png":return false
 var g:Variant=d.get("geometry",{})
 return g is Dictionary and _pair(g.get("native_origin"),0,0) and _pair(g.get("native_size"),800,600) and (_pair(g.get("raster_size"),1920,1440) if key in ["OT:PIC.LPK/ef08.elg","OT:PIC.LPK/ef09.elg"] else _pair(g.get("raster_size"),800,600))
static func _pair(a:Variant,x:int,y:int)->bool:return a is Array and a.size()==2 and a[0]==x and a[1]==y
static func file_verified(d:Dictionary,catalog)->bool:
 if not valid_descriptor(d,d.get("asset_key")) or catalog==null:return false
 if d.get(Pictures.MARKER)==true:return catalog.texture(d)!=null
 var path:String=catalog.physical_path(d.files.main)
 return not path.is_empty() and FileAccess.file_exists(path) and FileAccess.get_sha256(path)==MEDIA_SHA[d.asset_key]

static func _shape_match(raw:Array,wanted:Array)->bool:
 if raw.size()!=wanted.size():return false
 for i:int in range(raw.size()):
  if wanted[i] is String:
   if not raw[i] is String or raw[i]!=wanted[i]:return false
  elif wanted[i] is int or wanted[i] is float:
   if not (raw[i] is int or raw[i] is float) or raw[i]!=wanted[i]:return false
  else:return false
 return true
static func advanced_index(raw:Array)->int:
 for i:int in range(ADVANCED_SHAPES.size()):
  if _shape_match(raw,ADVANCED_SHAPES[i]):return i
 return -1
static func valid(args:Dictionary)->bool:
 var raw:Variant=args.get("source_raw")
 if not raw is Array or raw.size()!=17:return false
 for i in range(7):
  if not (raw[i] is int or raw[i] is float) or raw[i]!=([1,1,0,0,0,0,0][i]):return false
 var advanced:bool=args.get("op")=="background_ancillary_camera_path"
 var key:String=""
 if raw[7] is String:key="OT:PIC.LPK/"+str(raw[7]).replace("\\","/").get_file().to_lower()
 var kind:String="named" if not key.is_empty() else "bound_base"
 if advanced:
  if advanced_index(raw)<0 or args.get("render_projection")!=PROJECTION or args.get("source_kind")!=kind:return false
  if not args.get("source_ancillary_words") is Array or not _shape_match(args.source_ancillary_words,[raw[13],raw[11]]):return false
 else:
  if key not in KEYS or key in ["OT:PIC.LPK/ef08.elg","OT:PIC.LPK/ef09.elg"] or not raw[8] is String or raw[8] not in ["0","3"] or not str(raw[11])=="0" or not str(raw[13])=="0":return false
 if args.get("named_asset_key")!=key or args.get("group")!=0 or args.get("duration_ms")!=raw[10] or int(raw[10]) not in [300,500,800] or args.get("source_mix_word")!=128 or raw[9]!=128 or args.get("source_curve_literal")!=raw[8] or args.get("finish_mode")!="retain_endpoint" or args.get("wait_for_end")!=true:return false
 if not raw[12] is String or not raw[14] is String or not raw[12].is_valid_float() or not raw[14].is_valid_float():return false
 if not advanced and (float(raw[12])!=1.0 or float(raw[14])!=3.0):return false
 var pts:Variant=args.get("points")
 if not pts is Array or pts.size()!=2:return false
 for i in range(2):
  if not pts[i] is Array or pts[i].size()!=3 or pts[i][0]!=raw[16] or pts[i][1]!=raw[15] or float(pts[i][2])!=float(raw[14 if i==0 else 12]):return false
 return true
static func sample(points:Array,elapsed:float,duration:float,curve:String,ancillary:Array=[])->Array:
 var p:=clampf(elapsed/maxf(1.0,duration),0,1)
 # Original curve literal carried; native lookup unavailable. Explicitly
 # reference approximation for curve 0 and 3, no invented angle parameters.
 var q:=p*p*(3.0-2.0*p) if curve=="0" else (1.0-cos(p*PI))*0.5
 if curve=="6":q=1.0-pow(1.0-p,3.0)
 var a:Array=points[0];var b:Array=points[-1]
 var out:Array=[lerpf(float(a[0]),float(b[0]),q),lerpf(float(a[1]),float(b[1]),q),lerpf(float(a[2]),float(b[2]),q)]
 if ancillary.size()==2:out.append(lerpf(float(ancillary[0]),float(ancillary[1]),q))
 return out
static func state_at(task:Dictionary)->Dictionary:
 var elapsed:float=clampf(float(task.elapsed_ms),0,float(task.duration_ms))
 var samples:Array=[]
 # Approximate three temporal contributions rather than claiming the
 # native persistent framebuffer or exact update cadence.
 for shift:float in [32.0,16.0,0.0]:
  samples.append(sample(task.points,maxf(0.0,elapsed-shift),task.duration_ms,task.source_curve_literal,task.get("source_ancillary_words",[])))
 var out:Dictionary={"descriptor":task.get("descriptor",{}).duplicate(true),"named_asset_key":task.named_asset_key,"mix_word":task.source_mix_word,"samples":samples,"sample_count":mini(3,1+floori(elapsed/16.0)),"source_curve_literal":task.source_curve_literal,"source_raw":task.source_raw.duplicate(true),"fidelity":"named_H214_overlay_temporal_projection_approximate"}
 if task.has("source_ancillary_words"):
  out["source_kind"]=task.source_kind;out["source_ancillary_words"]=task.source_ancillary_words.duplicate(true);out["render_projection"]=PROJECTION;out["fidelity"]="ancillary_H214_turn_fraction_preview_not_native_angle_semantics"
 if task.has("prior_named_camera"):out["prior_named_camera"]=task.prior_named_camera.duplicate(true)
 return out
static func valid_state(state:Dictionary)->bool:
 var kind:String=state.get("source_kind","named")
 var advanced:bool=state.has("source_ancillary_words")
 if kind=="named":
  if not valid_descriptor(state.get("descriptor"),state.get("named_asset_key")):return false
 elif kind=="bound_base":
  if not advanced or state.get("named_asset_key")!="" or not state.get("descriptor",{}).is_empty():return false
 else:return false
 if not state.get("samples") is Array or state.samples.size()!=3 or int(state.get("mix_word",-1))!=128 or int(state.get("sample_count",0)) not in [1,2,3]:return false
 var raw:Variant=state.get("source_raw")
 if not raw is Array or raw.size()!=17 or not raw[12] is String or not raw[14] is String or not raw[12].is_valid_float() or not raw[14].is_valid_float():return false
 var args:Dictionary={"source_raw":raw,"named_asset_key":state.named_asset_key,"group":0,"duration_ms":raw[10],"source_mix_word":128,"source_curve_literal":state.get("source_curve_literal"),"finish_mode":"retain_endpoint","wait_for_end":true,"points":[[raw[16],raw[15],float(raw[14])],[raw[16],raw[15],float(raw[12])]]}
 if advanced:
  args["op"]="background_ancillary_camera_path";args["source_kind"]=kind;args["source_ancillary_words"]=state.source_ancillary_words;args["render_projection"]=state.get("render_projection")
 if not valid(args):return false
 var lo:float=minf(float(raw[14]),float(raw[12]));var hi:float=maxf(float(raw[14]),float(raw[12]))
 for point:Variant in state.samples:
  if not point is Array or point.size()!=(4 if advanced else 3) or point[0]!=raw[16] or point[1]!=raw[15] or not (point[2] is int or point[2] is float) or not is_finite(float(point[2])) or float(point[2])<lo or float(point[2])>hi:return false
  if advanced:
   var alo:float=minf(float(raw[13]),float(raw[11]));var ahi:float=maxf(float(raw[13]),float(raw[11]))
   if not (point[3] is int or point[3] is float) or not is_finite(float(point[3])) or float(point[3])<alo or float(point[3])>ahi:return false
 if state.has("prior_named_camera"):
  var prior:Variant=state.prior_named_camera
  if state.get("named_asset_key")!="OT:PIC.LPK/ef09.elg" or not prior is Dictionary or prior.get("named_asset_key")!="OT:PIC.LPK/ef08.elg" or prior.has("prior_named_camera") or not valid_state(prior):return false
 return true
static func state_file_verified(state:Dictionary,catalog)->bool:
 if not valid_state(state):return false
 if state.get("source_kind","named")!="bound_base" and not file_verified(state.descriptor,catalog):return false
 return not state.has("prior_named_camera") or state_file_verified(state.prior_named_camera,catalog)
static func raster_overlay(dst:Image,state:Dictionary,catalog)->bool:
 if dst==null or dst.is_empty() or not valid_state(state):return false
 if state.has("prior_named_camera") and not raster_overlay(dst,state.prior_named_camera,catalog):return false
 var img:Image
 if state.get("source_kind","named")=="bound_base":img=dst.duplicate()
 else:
  var tex:Texture2D=catalog.texture(state.descriptor)
  if tex==null:return false
  img=tex.get_image()
 if img==null or img.is_empty():return false
 if img.is_compressed() and img.decompress()!=OK:return false
 img.convert(Image.FORMAT_RGBA8);dst.convert(Image.FORMAT_RGBA8)
 var w:int=dst.get_width();var h:int=dst.get_height();var sw:int=img.get_width();var sh:int=img.get_height()
 var source:=img.get_data();var target:=dst.get_data()
 var mixf:float=float(state.mix_word)/255.0
 # Same clamp-edge normalized focus projection used by the live shader.
 # Native 800x600 composited image; CPU nearest vs live bilinear deliberately approximate.
 for i in range(3-clampi(int(state.get("sample_count",3)),1,3),3):
  var point:Array=state.samples[i]
  if point.size() not in [3,4] or float(point[2])<=0:return false
  var sx:float=float(point[0])/800.0;var sy:float=float(point[1])/600.0;var f:float=float(point[2])
  var angle:float=TAU*float(point[3]) if point.size()==4 else 0.0
  var cs:float=cos(angle);var sn:float=sin(angle)
  if is_zero_approx(sn) and is_equal_approx(cs,1.0):
   var xs:=PackedInt32Array();xs.resize(w)
   for x in range(w):xs[x]=clampi(int((float(x)/w-0.5)/f*sw+sx*sw),0,sw-1)*4
   for y in range(h):
    var row:int=clampi(int((float(y)/h-0.5)/f*sh+sy*sh),0,sh-1)*sw*4
    for x in range(w):
     var a:int=(y*w+x)*4;var b:int=row+xs[x];var alpha:float=mixf*float(source[b+3])/255.0
     for c in range(3):target[a+c]=clampi(roundi(lerpf(float(target[a+c]),float(source[b+c]),alpha)),0,255)
  else:
   # Only a labeled visual turn-fraction projection, not native angle units.
   for y in range(h):
    var dy:float=(float(y)/h-0.5)*600.0
    var uu:float=sx-sn*dy/(800.0*f);var vv:float=sy+cs*dy/(600.0*f)
    for x in range(w):
     var dx:float=(float(x)/w-0.5)*800.0
     var xx:int=clampi(int((uu+cs*dx/(800.0*f))*sw),0,sw-1)
     var yy:int=clampi(int((vv+sn*dx/(600.0*f))*sh),0,sh-1)
     var a:int=(y*w+x)*4;var b:int=(yy*sw+xx)*4;var alpha:float=mixf*float(source[b+3])/255.0
     for c in range(3):target[a+c]=clampi(roundi(lerpf(float(target[a+c]),float(source[b+c]),alpha)),0,255)
 dst.set_data(w,h,false,Image.FORMAT_RGBA8,target)
 return true
