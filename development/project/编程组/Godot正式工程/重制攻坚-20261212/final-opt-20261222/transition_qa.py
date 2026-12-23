"""Compare production CPU readbacks and blend calls with unmodified Godot on the same frames."""
from profile_motion import *
PREFIX="""extends RefCounted
static var calls:=0
static var hits:=0
static var uploads:=0
static var downloaded:=0
static var offered:=0
static var failed:=[]
static var pixels:=0
static var samples:=[]
static var backdrop:=0
static var checks:=0
static var legacy_us:=0
static var restored_us:=0
static var mask:=0

static func pixels_for(t: Texture2D) -> Image:
	var fast: Image=preload("res://fast/art.gd").pixels(t)
	var standard:=t.get_image()
	offered+=1
	if not preload("res://fast/art.gd")._published.has(t.get_instance_id()):
		downloaded+=1
	else:
		uploads+=1
	if fast==null or standard==null or fast.get_format()!=standard.get_format() or fast.get_size()!=standard.get_size() or fast.get_data()!=standard.get_data():
		failed.append(["texture",str(t.get_class()),str(t.get_size())])
	return fast
"""
def exercise(label):
    pk,header,original=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    path='formal/ot_approx_transition_adapter.gd'
    base=original[path].decode()
    ref=base[base.index('func _paint('):base.index('func _compose(')]
    wrapper=ref.splitlines()[0]+'''
	var before:=dst.duplicate() as Image
	var input:=img.duplicate() as Image
	var original:=img.get_size()
	var start:=Time.get_ticks_usec()
	var expected:=_stock(before,input,rect,opacity)
	var middle:=Time.get_ticks_usec()
	var got:=_optimized(dst,img,rect,opacity)
	PageCheck.samples.append([str(original),str(input.get_size()),middle-start,Time.get_ticks_usec()-middle])
	PageCheck.calls+=1
	PageCheck.pixels+=dst.get_size().x*dst.get_size().y
	if got!=expected or before.get_data()!=dst.get_data():
		PageCheck.failed.append(["page",PageCheck.calls,str(rect),opacity])
	return got
'''
    t=edit(src[path].decode(),'func _paint(',ref.replace('func _paint(','func _stock(')+'\n'+wrapper+'\nfunc _optimized(')
    t=edit(t,'\tif FastMask.composite(dst,img,rect,clip,opacity):','\tif FastMask.composite(dst,img,rect,clip,opacity):\n\t\tPageCheck.hits+=1')
    t=edit(t,'FastArt.pixels(texture)','PageCheck.pixels_for(texture)')
    if 'fast/backdrop.gd' in src:
        t=edit(t,'\t\tout=_backdrop.restore(base,raster,placement)','''		var time:=Time.get_ticks_usec()
		out=_backdrop.restore(base,raster,placement)
		if out!=null:
			PageCheck.restored_us+=Time.get_ticks_usec()-time
			time=Time.get_ticks_usec()
			var truth:=Image.create_empty(raster.x,raster.y,false,Image.FORMAT_RGBA8)
			truth.fill(Color.BLACK)
			var image:=base.get_image()
			image.convert(Image.FORMAT_RGBA8)
			var ok:=_stock(truth,image,placement,1.0)
			PageCheck.legacy_us+=Time.get_ticks_usec()-time
			if not ok or truth.get_data()!=out.get_data():PageCheck.failed.append(["backdrop",str(placement)])
			PageCheck.backdrop+=1
			PageCheck.pixels+=raster.x*raster.y''')
        t=edit(t,'\tvar img:Image=FastArt.pixels(selected) if selected!=null else catalog._image(path)','''	var img:Image=PageCheck.pixels_for(selected) if selected!=null else catalog._image(path)
	if selected!=null:PageCheck.mask+=1''')
    t=edit(t,'const FastMask :=','const PageCheck:=preload("res://fast/page_check.gd")\nconst FastMask :=')
    data={path:t.encode(),'fast/page_check.gd':PREFIX.encode()}
    overlay=QA/(label+'.qa.pck')
    safe_write(overlay,pk.encode(header,data))
    t=story_source(False,False)
    t=edit(t,'\tdata.baseline=false','\tif not ProjectSettings.load_resource_pack("'+overlay.as_posix()+'"):\n\t\tget_tree().quit(83)\n\t\treturn\n\tdata.baseline=false')
    t=edit(t,'\tdata.motion_cache=','''	var stats=load("res://fast/page_check.gd")
	data.pages={"n":stats.calls,"hits":stats.hits,"textures":stats.offered,"uploads":stats.uploads,"ordinary":stats.downloaded,"failed":stats.failed,"pixels":stats.pixels}
	data.pages.timeline=stats.samples
	data.pages.scaling=load("res://fast/art.gd").resizes
	data.pages.background=[stats.backdrop,stats.legacy_us,stats.restored_us,stats.mask]
	check(stats.failed.is_empty() and stats.calls>=8 and stats.hits>0,"match-stock")
	check(stats.backdrop>0 and stats.mask>0,"reused-background-and-mask")
	_test_backdrops()
	data.motion_cache=''')
    t+='\n\n'+(HERE/'backdrop_trials.gdpart').read_text('utf8')
    if 'fast/upcoming.gd'in src:
        t=edit(t,'\t_test_backdrops()\n','\t_test_backdrops()\n\t_test_transfers()\n')
        t+='\n\n'+(HERE/'upcoming_trials.gdpart').read_text('utf8')
    t=edit(t,'\tdata.visits={}','\tDisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)\n\tEngine.max_fps=120\n\tdata.visits={}')
    result=run_case(label,'ot',t.encode(),220)
    print(result['pages'])
if __name__=='__main__':exercise(sys.argv[1])
