"""Collect opaque image names used by legitimate, age-checked chapter entries.
No story text, decision, profile or computed result goes into the hint table."""
from meter import excluded,identity
from chapters import *

TRACE=r'''extends RefCounted
const Art:=preload("res://fast/art.gd")
static var seen:Dictionary={}
static var reads:Dictionary={}
static var active:=false

static func note(path:String, consume:bool=false)->void:
	if not Thread.is_main_thread() or not active or path.length()<80 or not path.ends_with(".png"):return
	var row:=Art.info(path)
	if row.is_empty() or (row[4]<24576 and row[6]=="") or int(row[1])*int(row[2])>12*1048576:return
	var key:=path.get_file().get_basename()
	if not key.is_valid_hex_number(false) or key.length()!=64:return
	seen[key]=seen.get(key,0)+1
	if consume:reads[key]=reads.get(key,0)+1

static func decode(path:String)->Image:
	note(path,true)
	return Art.decode(path)

static func begin()->void:
	seen.clear()
	reads.clear()
	active=true

static func mark()->Array:
	active=false
	return [reads.keys(),seen.keys()]
'''

def script_with_trace(label):
    pk,h,_=pck()
    current=pk.parse((GAME/PCK).read_bytes())
    banned=excluded(current)
    trace='fast/qa_interest.gd'
    diff={trace:TRACE.encode()}
    for k,v in current.items():
        if not k.endswith('.gd') or k in banned or k.startswith(('fast/','motion/','gallery/','flowchart/')):continue
        if b'FastArt.decode(' not in v:continue
        s=v.decode().replace('FastArt.decode(','preload("res://'+trace+'").decode(')
        if k=='formal/unified_picture_store.gd':
            L=next(x for x in s.splitlines()if x.startswith('func _verified(path: String,'))
            assert L.endswith(':')
            s=edit(s,L,L+'\n\tpreload("res://'+trace+'").note(path)')
        diff[k]=s.encode()
    assert {'formal/unified_picture_store.gd','formal/portrait_reuse.gd'}<diff.keys() and len(diff)<30
    path=QA/(label+'.interest.pck')
    safe_write(path,pk.encode(h,diff))
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    t=identity(t,False,path)
    for k in ['formal/unified_picture_store.gd','formal/portrait_reuse.gd']:
        t=edit(t,sha(current[k]),sha(diff[k]))
    t=edit(t,'\t\tvar begin:=Time.get_ticks_usec()','''		var request=load("res://fast/qa_interest.gd")
		request.begin()
		var begin:=Time.get_ticks_usec()''')
    t=edit(t,'\t\titem.entered=result.get("ok",false)','\t\titem.images=request.mark()\n\t\titem.entered=result.get("ok",false)')
    return t

def collect(label,select,first='0',limit='500'):
    assert re.fullmatch('[a-zA-Z0-9_-]+',label)
    raw=script_with_trace(label)
    env={'WFO_MOUNT':'1','STORY_FIRST':first,'STORY_OPTIONS':select,'STORY_LIMIT':limit,'STORY_SETTLE':'18000'}
    v=run_case(label,'entries',raw.encode(),921,extra=env)
    assert v['ok'] and v['all_ages'] and not v['baseline'] and not v['reject']
    for which in (0,1):
        counts=[len(q['images'][which]) for q in v['entries']]
        print(label,which,len(counts),'entries',sum(n>0 for n in counts),'hits',sum(counts),'jobs, max',max(counts))
    summary(v)

if __name__=='__main__':collect(*sys.argv[1:])
