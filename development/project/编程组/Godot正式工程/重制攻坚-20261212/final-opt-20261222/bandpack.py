"""Prepare selected independent scanline packets for the single managed release.
Only the previous temporary WebP stream is retired, and only after final in-engine
pixel verification and successful, sealed installation of its replacement."""
from bands import *
from collections import Counter
from concurrent.futures import as_completed
import re
PROOF=BAND/'chosen.json'
LEDGER=BAND/'admission.jsonl'
RETIRED=BAND/'retired.json'
STAMP='independent-full-width-v1'

def candidate(k,row):
    w,h=row[1:3]
    if row[6]:
        slots=row[7]
        w=max(x+s for x,s in zip(slots[::6],slots[2::6]))
        h=max(y+s for y,s in zip(slots[1::6],slots[3::6]))
    if row[4]<85000 or w*h<360000 or h<160 or w*h>16000000:return None
    return w,h
def destination(k,ext):
    assert re.fullmatch(r'.*/[0-9a-f]{2}/[0-9a-f]{64}\.png',k) and '..' not in k
    assert ext in ('.webp','.wfi')
    target=(GAME/k).with_suffix(ext)
    assert target.is_relative_to(GAME) and target.resolve()==target
    if target.exists():assert target.stat().st_nlink==1 and target.is_file()
    return target

def encode_one(k,row,dims,n):
    old,source=read_packet(k,row)
    assert source.size==dims
    new=tiles(source,n)
    # Avoid trading bulk for a gain on tiny images. The aggregate should
    # stay below the previous size even after adding the table entries.
    if len(new)>min(len(old)+20480,len(old)*1.035):
        return [k,row[5],None]
    assert unpack(new).tobytes()==source.tobytes()
    path=destination(k,'.wfi')
    if not path.exists():safe_write(path,new)
    assert digest(path)==sha(new)
    return [k,row[5],[len(new),sha(new),*source.size,n]]

def plan(raw):
    for k,row in sorted(raw.items(),key=lambda r:-r[1][4]):
        dims=candidate(k,row)
        if dims:
            count=6 if dims[0]*dims[1]<1100000 else 8
            yield k,(k,row,dims,count)

def collect(raw):
    done={}
    if not LEDGER.exists():return done
    with LEDGER.open('rb')as fd:
        for line in fd:
            k,old,row=json.loads(line)
            assert raw[k][5]==old and k not in done
            if row is not None:
                s,h,x,y,n=row
                assert (x,y)==candidate(k,raw[k]) and 2<=n<=8 and s>0 and len(h)==64
                path=destination(k,'.wfi')
                assert path.stat().st_size==s and digest(path)==h
            done[k]=row
    return done

def make(pool):
    from deploy import idle
    idle()
    lower_priority()
    assert not PROOF.exists()
    raw=current()
    pending=dict(plan(raw))
    done=collect(raw)
    assert done.keys()<=pending.keys()
    assert shutil.disk_usage(LAB).free>9*2**30
    print('plans',len(pending),len(done),'active',flush=True)
    start=time.monotonic()
    with LEDGER.open('a',encoding='utf8')as fd,ProcessPoolExecutor(int(pool),initializer=lower_priority)as ex:
        tasks=[ex.submit(encode_one,*args)for k,args in pending.items() if k not in done]
        for task in as_completed(tasks):
            k,old,row=task.result()
            done[k]=row
            fd.write(json.dumps([k,old,row],ensure_ascii=False,separators=(',',':'))+'\n')
            fd.flush()
            if len(done)%75==0:
                print(len(done),len(pending),round(time.monotonic()-start,1),sum(raw[k][4]-v[0] for k,v in done.items()if v)//1000,flush=True)
    assert set(pending)==set(done)
    keep={k:done[k] for k in sorted(done) if done[k]}
    old=sum(raw[k][4] for k in keep)
    new=sum(x[0]for x in keep.values())
    assert old>new and collect(raw)==done
    save_json(PROOF,{'source':PIN,'format':STAMP,'input':digest(LEDGER),'before':old,'after':new,'files':keep})
    print('admitted',len(keep),Counter(i[4]for i in keep.values()),old,new,old-new,flush=True)
def approved():
    if not PROOF.is_file():return {}
    proof=json.loads(PROOF.read_bytes())
    assert proof['source']==PIN and proof['format']==STAMP and proof['input']==digest(LEDGER)
    return proof['files']

def live_test(out):
    """Sample only completed writes without staging or mounting another release."""
    from overlay import runtime_files
    _,_,src=pck()
    temp=runtime_files(src)
    install(temp)
    safe_write(out/'reader.gd',temp['fast/art.gd'])
    raw=current()
    known=approved()
    if not known:
        for line in LEDGER.read_bytes().splitlines():
            try:k,old,row=json.loads(line)
            except ValueError:break
            assert raw[k][5]==old
            if row:known[k]=row
    sample=sorted(known,key=lambda k:-known[k][0])
    assert len(sample)>35
    pick=sample[:5]+sample[-6:]+sample[::max(1,len(sample)//33)]
    for kind in ['gallery-catalog','portrait-reuse']:
        pick+=[k for k in sample if kind in k][:4]
    pick+=[k for k in sample if raw[k][6]][:9]
    available={Path(k).stem:row for k,row in known.items()}
    pick+=[k for k,row in raw.items() if row[6] in available and row[4]>=24576][:18]
    pick=list(dict.fromkeys(pick))
    for k in pick:
        if k not in known:continue
        row=known[k]
        assert digest(destination(k,'.wfi'))==row[1]
    before={Path(k).stem:raw[k][4:6] for k in known}
    save_json(out/'band-sample.json',{'files':pick,'index':available,'before':before})

def install(new):
    from overlay import edit,read
    k='fast/art.gd'
    script=new[k].decode()
    script=edit(script,'static var _stats :=', '''static var _packet_workers:=_packet_limit()


static func _packet_limit()->int:
	if not OS.has_environment("WINGLESS_CAPTURE_MANAGED"):return 8
	var lanes:=OS.get_environment("WINGLESS_CAPTURE_LANES").to_int()
	if lanes<1 or lanes>8:return 1
	# Offline captures also encode RGB video. Reserve worker capacity for
	# the other instances instead of asking each one for a full-image pool.
	return clampi(floori(float(OS.get_processor_count())/lanes)-1,1,6)


static var _stats :=''')
    script=edit(script,'static func _packed(path: String) -> String:\n\treturn path.get_basename() + ".webp"',
        '''static func _packed(path: String,entry:Array=[]) -> String:
	var row:Array=info(path) if entry.is_empty() else entry
	return path.get_basename() + (".wfi" if row.size()==10 else ".webp")''')
    script=edit(script,'Data.bounded(_packed(path), row[4]', 'Data.bounded(_packed(path,row), row[4]')
    script=edit(script,'FileAccess.file_exists(_packed(path))', 'FileAccess.file_exists(_packed(path,row))')
    script=edit(script,'static func _leaf(path: String, row: Array) -> Image:', '''static func _leaf(path: String, row: Array, demand:Demand=null) -> Image:
	if demand!=null and demand.leaf==path and not demand.pending.is_empty() and Thread.is_main_thread():
		return Scanlines.assemble(demand.pending,demand.first,_packet_workers)''')
    script=edit(script,'\tvar buf := _wire_bytes(path, row)\n\tvar im := Image.new()', '''	var buf := _wire_bytes(path, row)
	if row.size()==10:
		var layout:Array=row[9]
		if layout.size()!=3 or buf.size()<20 or int(layout[2])!=buf.decode_u16(10):return null
		var extent:=Vector2i(int(layout[0]),int(layout[1]))
		return Scanlines.decode(buf,extent,4 if row[3] else 3,true,_packet_workers,demand,path)
	var im := Image.new()''')
    script=edit(script,'prepared: Image = null) -> Image:\n\tvar patch := _leaf(path, row)', '''prepared: Image = null, demand:Demand=null) -> Image:
	var patch:Image=demand.patch if demand!=null and demand.patch!=null else _leaf(path,row,demand)''')
    script=edit(script,'\tvar original: Image = prepared if prepared!=null else (_resident[base][0] if reused else _leaf(base, prior))',
        '''	if demand!=null and not Thread.is_main_thread():demand.patch=patch
	var original:Image=prepared if prepared!=null else (_resident[base][0] if reused else _leaf(base,prior,demand))
	if demand!=null and demand.pending.is_empty():demand.patch=null''')
    script=edit(script,'class DecodeTask extends RefCounted:\n','class DecodeTask extends RefCounted:\n\tvar demand:=Demand.new()\n')
    script=edit(script,'task.image = _decode(task.path, task.row, task.prepared)\n\ttask.prepared = null', '''task.image = _decode(task.path,task.row,task.prepared,task.demand)
	if task.demand.pending.is_empty():task.prepared=null''')
    script=edit(script,'\tvar result := WorkerThreadPool.wait_for_task_completion(task.id)', '''	if use and _packet_workers>1:task.demand.request()
	var result := WorkerThreadPool.wait_for_task_completion(task.id)
	if use and result==OK and task.image==null and not task.demand.pending.is_empty():
		_stats["promoted"]=_stats.get("promoted",0)+1
		_stats["retained_bands"]=_stats.get("retained_bands",0)+task.demand.first
		task.image=_decode(task.path,task.row,task.prepared,task.demand)
	task.prepared=null''')
    new[k]=(script+'\n\n'+read('bands.gdpart')).encode()
if __name__=='__main__':make(sys.argv[1])
