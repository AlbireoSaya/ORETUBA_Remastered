"""Instrument only the isolated before / after QA package. Nothing here goes into the final overlay."""
import sys, json, hashlib, re
from pathlib import Path
h=Path(__file__).resolve().parent
y=h.parents[1]; root=y.parents[4];p=y/'portrait-reuse-20261220/runtime/r02'
tmp=root/'临时/Wingless-Polish-20261221/perf'
pin='09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
def sha(b):return hashlib.sha256(b).hexdigest()
def put(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():assert path.read_bytes()==data,path
 else:path.write_bytes(data)
def base():
 pk=(root/'成品/我们没有翅膀 重制版/Wingless.pck').read_bytes()
 assert sha(pk)==pin
 sys.path.insert(0,str(y/'ui-r40/release'))
 from pck40 import parse
 data=parse(pk)
 for k,v in json.loads((p/'r02.json').read_bytes())['scripts'].items():assert sha(data[k])==v['result']
 return data
def modify(t,prior=None):
 suffix=r'''
static var _samples: Array[Dictionary] = []
static var _now := {}


static func profile() -> Dictionary:
	return {"events":_samples,"unit":"us"}


static func _perf_sum(label: String, stamp: int) -> void:
	_now[label] = int(_now.get(label,0)) + Time.get_ticks_usec() - stamp
	_now[label+"_calls"] = int(_now.get(label+"_calls",0)) + 1


static func display(store: Variant, request: Dictionary, original: Texture2D) -> Texture2D:
	if not SPECS.has(request.get("asset_key")) or _samples.size() >= 4096:
		return _perf_display(store,request,original)
	var previous := _now
	_now = {"key":request.asset_key,"scene":request.get("scene"),"id":request.get("use_id"),"role":request.get("role"),
		"at":Time.get_ticks_usec(),"frame":Engine.get_frames_drawn(),"prior":str(original.get_instance_id()) if original != null else ""}
	var result := _perf_display(store,request,original)
	_now["total"] = Time.get_ticks_usec()-int(_now.at)
	_now["used"] = result != null and result.has_meta("_reuse_key")
	_now["texture"] = str(result.get_instance_id()) if result != null else ""
	_samples.append(_now)
	_now = previous
	return result
'''
 t=t.replace('static func display(', 'static func _perf_display(')
 for fname in ('_compose','_read','_cut','_join'):
  sig=re.search('static func '+fname+r'\((.*?)\) -> \w+:',t)
  assert sig,fname
  args=','.join(p.strip().split(':')[0].strip() for p in sig[1].split(','))
  suffix+=('\n\n'+sig[0]+'\n\tvar stamp := Time.get_ticks_usec()\n\tvar result: Variant = _perf'+fname+'('+args+')\n\t_perf_sum("'+fname[1:]+'",stamp)\n\treturn result\n')
  t=t.replace('static func '+fname+'(', 'static func _perf'+fname+'(')
 def insert(tag,msg):
  nonlocal t
  assert t.count(tag)==1,(tag,t.count(tag))
  t=t.replace(tag,msg+tag)
 insert('\tvar top := _cut(' if prior is None else '\tvar top := tex.get_region(', '\tvar _split_stamp := Time.get_ticks_usec()\n')
 def split(tag,label):insert(tag,'\t_perf_sum("'+label+'",_split_stamp)\n\t_split_stamp = Time.get_ticks_usec()\n')
 split('\tvar dst := Rect2(logical.position/ratio','planes')
 if prior is None:
  split('\tif part.feather > 0 or part.has("bands"):', 'solid')
  split('\tvar holes: Array[Rect2i]','feather')
  split('\ttop.set_data(wh.x','protect')
  split('\tif keep:\n\t\tvar color', 'blend')
  split('\treturn ImageTexture.create_from_image(under)','restore')
 else:
  split('\tvar result := ImageTexture.create_from_image(under)','mix')
  old=prior[prior.index('static func _read('):]
  for fname in ('_read','_compose','_cut','_join','_portion','_rect'):
   old=re.sub(r'(?<!\w)'+fname+r'\(', '_ref'+fname+'(',old)
  suffix=suffix.replace('\treturn {"events":_samples,"unit":"us"}','\treturn {"events":_samples,"unit":"us","raster":_compare()}')
  suffix=suffix.replace('\t_samples.append(_now)','\tif _now.used and _now.has("compose") and _saved.size()<8:\n\t\t_saved.append([store,request.asset_key,original,result])\n\t_samples.append(_now)')
  suffix+='\n\n'+old+r'''

static var _saved: Array = []


static func _digest_pixels(t: Texture2D) -> String:
	var sample := t.get_image()
	if sample == null or sample.is_empty():
		return ""
	sample.convert(Image.FORMAT_RGBA8)
	var check := HashingContext.new()
	check.start(HashingContext.HASH_SHA256)
	check.update(sample.get_data())
	return check.finish().hex_encode()


static func _compare() -> Array:
	var log: Array = []
	for row: Array in _saved:
		var old: Texture2D = _ref_compose(row[0],row[2],SPECS[row[1]])
		var fresh: Texture2D = row[3]
		var ok: bool = old != null and fresh != null and old.get_size() == fresh.get_size() and old.shared_extent == fresh.shared_extent and old._pieces.size() == fresh._pieces.size()
		var samples := []
		if ok:
			for k in old._pieces.size():
				var a: Dictionary = old._pieces[k]
				var b: Dictionary = fresh._pieces[k]
				var da := _digest_pixels(a.sampler)
				var db := _digest_pixels(b.sampler)
				ok = ok and da != "" and da == db and a.logical == b.logical and a.sample == b.sample and a.sampler.get_size() == b.sampler.get_size()
				samples.append([da,db,str(a.logical),str(b.logical),str(a.sample),str(b.sample)])
		log.append({"key":row[1],"ok":ok,"samples":samples})
	_saved.clear()
	return log
'''
 return t+suffix
if __name__=='__main__':
 source=base();sub=sys.argv[1];target=tmp/'profile'/sub
 file='formal/portrait_reuse.gd';src=source[file] if sub=='before' else (h/sys.argv[2]/'project'/file).read_bytes()
 result=modify(src.decode(),None if sub=='before' else source[file].decode()).encode()
 put(target/'project'/file,result)
 print(target,sha(result),sha(src))
