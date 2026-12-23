"""Build the confirmation probe from signed baseline runs, without storing another artwork library.
Each changed eye window is a lossless rectangle from the native test viewport.
A changed off-window area, or any changed comparison frame, gets a full capture instead.
"""
from __future__ import annotations
import json
from evidence import U,EXTRA_PINS,sha,pack,open_run,RUNS_N,checked

TAGS=('art','low','high','half','shut','first','second','repeat')


def complement(boxes):
    ys=sorted({0,1080}|{y for x,y,r,b in boxes}|{b for x,y,r,b in boxes})
    out=[]
    for top,base in zip(ys,ys[1:]):
        previous=0
        for left,right in sorted((x,r) for x,y,r,b in boxes if y<=top and b>=base):
            if left>previous: out.append([previous,top,left-previous,base-top])
            previous=max(previous,right)
        if previous<1440: out.append([previous,top,1440-previous,base-top])
    return out


def entries(numbers):
    rows,_,_=pack()
    accepted=set(numbers)
    lines={}
    for no,(start,length) in RUNS_N.items():
        if not accepted.intersection(range(start,start+length)): continue
        _,_,_,_,baseline=open_run(no)
        for r in baseline:
            n=r['n']
            if n not in accepted: continue
            assert rows[n-1]['id']==r['id'] and rows[n-1]['sha256']==r['sha256']
            windows=rows[n-1]['windows']
            boxes=[w['box'] for w in windows]
            clips=[[w['person'],x,y,a-x,b-y] for w,(x,y,a,b) in zip(windows,boxes)]
            lines[str(n)]=[r['id'],[r['frames'][k]['rgb'] for k in TAGS],clips,complement(boxes)]
    assert sorted(map(int,lines))==sorted(accepted)
    return lines


RECORD="""	var rec:Dictionary={"state":state,"original":now.original,"channels":now.channels}
	rec.rgb=rgb_stamp(image)
	var chart:Array=REFERENCE[str(line.n)]
	var expected:String=chart[1][PHASES.find(tag)]
	var label:String="ev-%03d-"%int(line.n)+tag
	rec.reuse=rec.rgb==expected
	if tag in ["high","half","shut"] and line.eyes>0:
		rec.outside=outside_stamp(image,chart[3])
	if not rec.reuse:
		if tag in ["half","shut"] and line.eyes>0 and rec.outside==line.frames.high.outside and line.frames.high.reuse:
			rec.windows=[]
			for clip:Array in chart[2]:
				var person:int=clip[0]
				var key:=label+"-p%d"%person
				var file:String=host.out+"/"+key+".png"
				var region:=image.get_region(Rect2i(clip[1],clip[2],clip[3],clip[4]))
				var saved:=region.save_png(file)
				expect(saved==OK,why+" eye capture")
				var evidence:Dictionary={"n":line.n,"id":line.id,"tag":tag,"person":person,
					"rect":clip.slice(1),"png":FileAccess.get_sha256(file),"rgb":rgb_stamp(region),"file":key+".png"}
				rec.windows.append(evidence)
				host.records[key]=evidence
				shots+=1
		else:
			host.snap(label,{"id":line.id,"n":line.n,"tag":tag,"whole":true},image)
			rec.png=host.records[label].png
			rec.file=label+".png"
			shots+=1
	line.frames[tag]=rec

func outside_stamp(image:Image,parts:Array) -> String:
	var digest:=HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	for p:Array in parts:
		var patch:=image.get_region(Rect2i(p[0],p[1],p[2],p[3]))
		digest.update(patch.get_data())
	return digest.finish().hex_encode()

func eye_stamp(host:SceneTree,clip:Array) -> String:
	var view:Image=host.root.get_texture().get_image()
	return rgb_stamp(view.get_region(Rect2i(clip[1],clip[2],clip[3],clip[4])))

"""

PEAKS="""				var clip:Array=[]
				for area:Array in REFERENCE[str(n)][2]:
					if int(area[0])==i: clip=area
				if clip.is_empty():
					failures.append(mid+" missing eye area")
					continue
				await host._frames(2)
				var closed:String=eye_stamp(host,clip)
				stage.tick(0.0,{"t":sec,"closure":0.0})
				await host._frames(2)
				var control:String=eye_stamp(host,clip)
				expect(closed!=control,mid+" natural blink is visible "+str(i))
				observation.peaks.append({"t":sec,"closure":v,"window":clip.slice(1),"peak_rgb":closed,"control_rgb":control})"""

SWITCH="""func switch_samples(host:SceneTree,stage:Control,listing:Array,empty:String) -> Dictionary:
	var observations:Dictionary={}
	if not REFERENCE.has("44") or not REFERENCE.has("45") or not REFERENCE.has("47"):
		return observations
	# A two-person shot, static photo and a multi-person drawing. After two
	# requests in the same tick, only the last is allowed to replace 44.
	stage.select(listing[43],true)
	stage.tick(0.,{"t":.81})
	await host._frames(2)
	var initial:String=host.stamp()
	expect(initial==REFERENCE["44"][1][5],"initial signed frame")
	stage.select(listing[44],false)
	stage.select(listing[46],false)
	var seen:Array=[]
	var limit:=Time.get_ticks_msec()+12000
	while Time.get_ticks_msec()<limit:
		stage.tick(0.,{"t":.81})
		var active:Dictionary=stage.snapshot()
		if not seen.has(active.id): seen.append(active.id)
		if active.ready and active.id==listing[46].id: break
		await host._frames(1)
	await host._frames(2)
	var view:Dictionary=stage.snapshot()
	var final_rgb:String=host.stamp()
	expect(view.ready and view.id==listing[46].id and not seen.has(listing[44].id),"stale request")
	expect(final_rgb==REFERENCE["47"][1][5],"new signed frame")
	stage.select(listing[44],false)
	stage.clear()
	await host._frames(2)
	var cleared:Dictionary=stage.snapshot()
	expect(not cleared.ready and not cleared.loading and host.stamp()==empty,"clear during pending read")
	observations={"seen":seen,"discarded":view.discarded,"initial":initial,"final":final_rgb,"exit":host.stamp()}
	return observations

"""


def compile_probe(numbers):
    src=U/'inspect.gd'
    assert sha(src)==EXTRA_PINS[src]
    text=src.read_text('utf8')
    payload=entries(numbers)
    reference=',\n'.join('\t"'+k+'":'+json.dumps(v,separators=(',',':')) for k,v in payload.items())
    text=text.replace('var total := 0','var total := 0\nconst PHASES := '+json.dumps(TAGS)+'\nconst REFERENCE := {\n'+reference+'\n}')
    text=text[:text.index('\tvar rec:Dictionary=')]+RECORD+text[text.index('func stamp('):]
    text=text.replace('state:Dictionary,keep:bool','state:Dictionary,_keep:bool')
    text=text.replace('\t\t\t\tobservation.peaks.append({"t":sec,"closure":v})',PEAKS)
    text=text.replace('func run(host:SceneTree)',SWITCH+'func run(host:SceneTree)')
    text=text.replace('\t\tvar row:Dictionary=listing[idx]','\t\tif not REFERENCE.has(str(idx+1)): continue\n\t\tvar row:Dictionary=listing[idx]\n\t\texpect(row.id==REFERENCE[str(idx+1)][0],"current evidence row")')
    text=text.replace('\tstream.close()\n\tstage.queue_free()','\tstream.close()\n\tvar switches:Dictionary=await switch_samples(host,stage,listing,empty)\n\tstage.queue_free()')
    text=text.replace('total==count','total==REFERENCE.size()').replace('"count":total','"count":total,"range":count,"switches":switches')
    text=text.replace('"switches":switches','"switches":switches,"accepted":'+json.dumps(sorted(map(int,payload)))+'')
    assert 'peak_rgb' in text and 'switch_samples(host,stage,listing,empty)' in text
    return text.encode('utf8')

