extends RefCounted
const FastBitmap:=preload("res://fast/filters.gd")
const Fit:=preload("res://fast/scale.gd")
## Source +88580 mutable image word and +103332 one-shot zoom projection.
## Original raw branches and registered task owner are preserved. RGB kernels,
## blur raster and zoom interpolation/pivot are explicitly approximate.
const KNOWN_WORDS=[0,1,2,3,4,5,6,131072,262144,524288]
const SOURCE_INPUTS=[1,2,3,131072,262144,524288]
const SOURCE_SCALES=["1.3","1.5","1.8","2.0","2"]
const STRIP_BYTES:=524288
static func valid_word(word:int)->bool:
 return word>=0 and (word&0xffff) in [0,1,2,3,4,5,6] and (word>>16) in [0,2,4,8]
static func next_effect(old:int,requested:int)->Dictionary:
 if not valid_word(old) or requested not in SOURCE_INPUTS:return {"ok":false,"reason":"source_effect_word_unbound"}
 var low:=old&65535
 var high:=old>>16
 var incoming:=requested&65535
 # G776 zero stores source word directly. Existing blur denies new tone/blur.
 # Existing color normally denies another color; inverse twice cancels.
 if old==0:return {"ok":true,"word":requested,"changed":true}
 if high!=0:return {"ok":true,"word":old,"changed":false}
 if incoming==3 and low==3:return {"ok":true,"word":requested&0xffff0000,"changed":true}
 if incoming!=0:return {"ok":true,"word":old,"changed":false}
 return {"ok":true,"word":old|requested,"changed":true}
static func color_sample(r:int,g:int,b:int,tone:int)->Vector3i:
 var l:=roundi(0.299*r+0.587*g+0.114*b)
 match tone:
  1:return Vector3i(l,l,l)
  2:return Vector3i(clampi(roundi(l*152.0/128.0+24),0,255),l,clampi(roundi(l*107.0/128.0-4),0,255))
  3:return Vector3i(255-r,255-g,255-b)
  4:return Vector3i(roundi(r*128.0/255.0),roundi(g*128.0/255.0),roundi(b*128.0/255.0))
  5:return Vector3i(clampi(roundi(r*129.0/128.0+15),0,255),g,clampi(roundi(b*120.0/128.0),0,255))
  6:return Vector3i(clampi(roundi(r*126.0/128.0-7),0,255),clampi(g-7,0,255),clampi(roundi(b*115.0/128.0+25),0,255))
 return Vector3i(r,g,b)
static func raster(source:Image,word:int,native_size:Vector2i)->Image:
 if source==null or source.is_empty() or not valid_word(word):return null
 var image:Image=source.duplicate()
 if image.is_compressed() and image.decompress()!=OK:return null
 image.convert(Image.FORMAT_RGBA8)
 if word==0:return image
 # Both kernels consume a single RGBA plane. Filtering the packed mip
 # chain as one canvas makes its length invalid and blurs across levels.
 var mipmaps:=image.has_mipmaps()
 if mipmaps:image.clear_mipmaps()
 var output:=_raster_plane(image,word,native_size)
 if output==null or output.is_empty():return null
 if mipmaps and output.generate_mipmaps()!=OK:return null
 return output
static func _raster_plane(image:Image,word:int,native_size:Vector2i)->Image:
 var original_raster:=image.get_size()
 var high:=word>>16
 # For blurred native output use the original native-size canvas, then
 # reconstruct HD target raster. Avoid expensive large-radius HD loops.
 if high!=0 and native_size.x>0 and native_size.y>0 and original_raster.x*original_raster.y>native_size.x*native_size.y:
  image.resize(native_size.x,native_size.y,Image.INTERPOLATE_LANCZOS)
 var tone:=word&65535
 var processed:=FastBitmap.portrait(image,tone,high,native_size)
 if processed!=null:
  return Fit.resize(processed,original_raster) if processed.get_size()!=original_raster else processed
 if tone!=0:
  var bytes:=_colored(image.get_data(),tone)
  image=Image.create_from_data(image.get_width(),image.get_height(),false,Image.FORMAT_RGBA8,bytes)
 if high!=0:
  # H389 receives source x/y radius 2,4 or8. Two-pass box kernel projected
  # to actual raster scale, premultiplied samples avoid dark transparent edges.
  var w:=image.get_width();var h:=image.get_height()
  var rx:=maxi(1,roundi(float(w)*high/maxi(1,native_size.x)))
  var ry:=maxi(1,roundi(float(h)*high/maxi(1,native_size.y)))
  var bytes:=image.get_data()
  for i in range(0,bytes.size(),4):
   var a:=int(bytes[i+3])
   for c in range(3):bytes[i+c]=roundi(float(bytes[i+c])*a/255.0)
  bytes=_box(bytes,w,h,rx,true)
  bytes=_box(bytes,w,h,ry,false)
  for i in range(0,bytes.size(),4):
   var a:=int(bytes[i+3])
   for c in range(3):bytes[i+c]=clampi(roundi(float(bytes[i+c])*255/maxi(1,a)),0,255) if a>0 else 0
  image=Image.create_from_data(w,h,false,Image.FORMAT_RGBA8,bytes)
 if image.get_size()!=original_raster:image.resize(original_raster.x,original_raster.y,Image.INTERPOLATE_BILINEAR)
 return image

static func _colored(bytes:PackedByteArray,tone:int)->PackedByteArray:
 # The native kernel already ran if available. Only split large fallback
 # rasters on the main thread. Each worker owns a disjoint RGBA slice.
 if bytes.size()>=2*STRIP_BYTES and Thread.is_main_thread() and not OS.has_feature("nothreads") and OS.get_processor_count()>=4:
  var free:=preload("res://fast/pressure.gd").headroom()
  if free<0 or free>=maxi(256*1048576,bytes.size()*6):
   var result:=_parallel_tone(bytes,tone)
   if result.size()==bytes.size():return result
 _apply_tone(bytes,tone)
 return bytes

# Keep only the output plane and the active strips. The buffer cursor is
# shared, so only the final seek/write pair runs under the lock.
class ToneOutput:
 var data:=StreamPeerBuffer.new()
 var lock:=Mutex.new()
 var written:=0
 func publish(begin:int,part:PackedByteArray)->void:
  lock.lock()
  data.seek(begin)
  if data.put_data(part)==OK:written+=part.size()
  lock.unlock()

static func _parallel_tone(bytes:PackedByteArray,tone:int)->PackedByteArray:
 var target:=ToneOutput.new()
 target.data.resize(bytes.size())
 var count:=(bytes.size()+STRIP_BYTES-1)/STRIP_BYTES
 var lanes:=mini(count,mini(6,OS.get_processor_count()))
 var group:=WorkerThreadPool.add_group_task(_color_strip.bind(target,bytes,tone),count,lanes,true,"Portrait color")
 if group<0:return PackedByteArray()
 WorkerThreadPool.wait_for_group_task_completion(group)
 return target.data.data_array if target.written==bytes.size() else PackedByteArray()

static func _color_strip(index:int,target:ToneOutput,bytes:PackedByteArray,tone:int)->void:
 var begin:=index*STRIP_BYTES
 var part:=bytes.slice(begin,mini(begin+STRIP_BYTES,bytes.size()))
 _apply_tone(part,tone)
 target.publish(begin,part)

static func _apply_tone(bytes:PackedByteArray,tone:int)->void:
 if bytes.size()<1024:
  for i:int in range(0,bytes.size(),4):
   var sample:=color_sample(bytes[i],bytes[i+1],bytes[i+2],tone)
   bytes[i]=sample.x
   bytes[i+1]=sample.y
   bytes[i+2]=sample.z
  return
 if tone==3:
  for i:int in range(0,bytes.size(),4):
   bytes.encode_u32(i,bytes.decode_u32(i)^0x00ffffff)
  return
 if tone==1:
  for i:int in range(0,bytes.size(),4):
   var l:=roundi(0.299*bytes[i]+0.587*bytes[i+1]+0.114*bytes[i+2])
   bytes[i]=l
   bytes[i+1]=l
   bytes[i+2]=l
  return
 # Sepia uses the rounded luminance as its key. Lighting uses the
 # individual channels. Both tables retain color_sample's rounding.
 var red:=PackedByteArray()
 var green:=PackedByteArray()
 var blue:=PackedByteArray()
 red.resize(256)
 green.resize(256)
 blue.resize(256)
 for value:int in range(256):
  var color:=color_sample(value,value,value,tone)
  red[value]=color.x
  green[value]=color.y
  blue[value]=color.z
 if tone==2:
  for i:int in range(0,bytes.size(),4):
   var l:=roundi(0.299*bytes[i]+0.587*bytes[i+1]+0.114*bytes[i+2])
   bytes[i]=red[l]
   bytes[i+1]=l
   bytes[i+2]=blue[l]
 elif tone==5:
  for i:int in range(0,bytes.size(),4):
   bytes[i]=red[bytes[i]]
   bytes[i+2]=blue[bytes[i+2]]
 else:
  for i:int in range(0,bytes.size(),4):
   bytes[i]=red[bytes[i]]
   bytes[i+1]=green[bytes[i+1]]
   bytes[i+2]=blue[bytes[i+2]]
static func _box(src:PackedByteArray,w:int,h:int,r:int,horizontal:bool)->PackedByteArray:
 var out:=src.duplicate()
 var major:=h if horizontal else w;var minor:=w if horizontal else h
 var step:=4 if horizontal else w*4;var count:=2*r+1
 for line in range(major):
  var start:=line*w*4 if horizontal else line*4
  var sums:Vector4i=Vector4i.ZERO
  for k in range(-r,r+1):
   var p:=start+clampi(k,0,minor-1)*step
   sums+=Vector4i(src[p],src[p+1],src[p+2],src[p+3])
  for x in range(minor):
   var at:=start+x*step
   for c in range(4):out[at+c]=roundi(float(sums[c])/count)
   var lo:=start+clampi(x-r,0,minor-1)*step;var hi:=start+clampi(x+r+1,0,minor-1)*step
   sums+=Vector4i(src[hi]-src[lo],src[hi+1]-src[lo+1],src[hi+2]-src[lo+2],src[hi+3]-src[lo+3])
 return out
static func zoom_spec(args:Dictionary)->bool:
 if args.get("group")!=0 or int(args.get("slot",-1)) not in range(6) or args.get("source_pivot")!="0" or args.get("duration_ms")!=300:return false
 if args.get("mode")==0:return args.get("source_scale") in SOURCE_SCALES
 # Only the independently observed H53 mode1 KYO01A case, not general modes.
 return args.get("mode")==1 and args.get("slot")==1 and args.get("source_scale")=="2.5"
static func zoom_rect(position:Vector2i,size:Vector2i,factor:float,elapsed:float,duration:float)->Rect2i:
 var phase:=clampf(elapsed/maxf(1,duration),0,1)
 # The native one-shot returns base geometry; source 350x589->525x883->base.
 # Apex time and native pivot not proven, approximate smooth symmetric pulse.
 var s:=1.0+(factor-1.0)*sin(PI*phase)
 var scaled:=Vector2i(int(size.x*s),int(size.y*s))
 return Rect2i(position+(size-scaled)/2,scaled)
