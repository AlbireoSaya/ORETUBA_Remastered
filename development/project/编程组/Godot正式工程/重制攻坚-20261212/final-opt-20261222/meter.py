"""Private Windows timing overlay. Preserve gate checks and all validated source scripts."""
from chapters import *
from profile_motion import identity
from qualify import closure
from collections import defaultdict
import struct

GUARD='''extends RefCounted
static var enabled:=false
static var spans:=PackedInt64Array()
static var epoch:=0
var _id:=-1
var _start:=0

func _init(number:int)->void:
	if enabled and Thread.is_main_thread():
		_id=number
		_start=Time.get_ticks_usec()

func _notification(what:int)->void:
	if what==NOTIFICATION_PREDELETE and _id>=0 and _start>=epoch and spans.size()<3600000:
		var cost:=Time.get_ticks_usec()-_start
		if cost>40:
			spans.append((_id<<40)|_start)
			spans.append(cost)

static func arm()->void:
	spans.clear()
	epoch=Time.get_ticks_usec()
	enabled=true

static func flush(path:String)->void:
	enabled=false
	var f:=FileAccess.open(path,FileAccess.WRITE)
	f.store_buffer(spans.to_byte_array())
	f.close()
'''
def excluded(src):
    a=load(QA/'assembly.json')
    skip={n for row in a['witness'].values()for n in row['members']}
    skip.update(a['witness'])
    for name in a['catalogs']:
        k='formal/'+name+'.gd'
        s=src[k].decode()
        for typ in ('VALIDATORS','A1_EXTRA'):
            rows=re.findall(r'"([^"]+)"',s.split('const '+typ+' := [',1)[1].split(']',1)[0])
            skip.update(closure(src,[n[6:] if n.startswith('res://') else 'formal/'+n for n in rows]))
    return skip

def instrument(tag,include=r'^(formal|motion|system|flowchart|prelude|fast/)',base=None):
    pk,h,_=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    if base is not None:full.update(base)
    skip=excluded(full)
    if 'fast/paint.gd' in full:
        # The pixel-verification receipts are for these precise readers.
        # Leave them unmodified, time _image and its callers instead.
        skip.update(('fast/art.gd','fast/data.gd'))
    out={**(base or {}),'fast/qa_span.gd':GUARD.encode()}
    book=[]
    for k,s in full.items():
        if k in skip or not k.endswith('.gd') or not re.match(include,k):continue
        if k in ('fast/recording.gd','fast/clock.gd'):continue
        lines=s.decode().splitlines()
        keep=[]
        for idx,line in enumerate(lines):
            keep.append(line)
            m=re.match(r'^(?:static )?func (\w+)\(.*:\s*$',line)
            if not m or m[1] in ('_notification','_process','_input','_gui_input','_draw'):continue
            if idx+4>=len(lines):continue
            indent=re.match(r'^([\t ]+)\S',lines[idx+1])
            if not indent or not lines[idx+3].startswith(indent[1]):continue
            if lines[idx+1].lstrip().startswith('super(')or '->' in line.split('):')[0] and '\t' in line:continue
            keep.append(indent[1]+'var _qa_timer:=preload("res://fast/qa_span.gd").new('+str(len(book))+')')
            book.append([k[:-3],m[1],idx+1])
        if len(keep)>len(lines):out[k]=('\n'.join(keep)+'\n').encode()
    path=QA/(tag+'.meter.pck') if base is None else QA/'map'/(tag+'.pck')
    safe_write(path,pk.encode(h,out))
    save_json(QA/(tag+'.meter.json'),book)
    return path,out,full
def patch_script(t,tag,include=None):
    pack,out,full=instrument(tag,*([include] if include else []))
    t=identity(t,False,pack)
    for k in ['formal/presentation.gd','formal/unified_picture_store.gd','formal/vendor/execution_store.gd','formal/portrait_reuse.gd']:
        if k in out:t=edit(t,sha(full[k]),sha(out[k]))
    return t
def test(tag,select):
    opts=select.split(',')
    t=script_for('journey')
    t=t[:t.index('\tmatch scenario:')]+'\tawait _audit_entries()\n\tfinish()\n\n'+ROUTE
    t=edit(diagnose(t),'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    t=patch_script(t,tag)
    if 'paint' in load(QA/'assembly.json')['tables']:
        t=edit(t,'\t\titem.us=Time.get_ticks_usec()-begin','''		item.us=Time.get_ticks_usec()-begin
		item.approved=load("res://fast/paint.gd").uses.duplicate()
		item.art=load("res://fast/art.gd")._stats.duplicate()''')
    t=edit(t,'\t\tvar begin:=Time.get_ticks_usec()','''		var meter=load("res://fast/qa_span.gd")
		meter.arm()
		var begin:=Time.get_ticks_usec()
		item.mark=begin''')
    t=edit(t,'\t\titem.us=Time.get_ticks_usec()-begin','''		item.us=Time.get_ticks_usec()-begin
		meter.flush(folder.path_join(str(ordinal)+".spans"))''')
    r=run_case(tag,'entries',t.encode(),340,extra={'WFO_MOUNT':'1','STORY_FIRST':'0','STORY_OPTIONS':select,'STORY_LIMIT':str(len(opts))})
    summary(r)
    assert r['ok'] and len(r['entries'])==len(opts)
def spans(tag,f):
    book=load(QA/(tag+'.meter.json'))
    return sorted([(data&((1<<40)-1),us,*book[data>>40])for data,us in struct.iter_unpack('<QQ',f.read_bytes())],key=lambda l:(l[0],-l[1]))
def brief(tag,n,limit=8,leaf=False):
    folder=QA/'windows'/tag/'entries'
    entry=load(folder/'result.json')['entries'][n]
    items=spans(tag,folder/(str(n)+'.spans'))
    print(entry['id'],round(entry['us']/1e3,1),len(items))
    audit=defaultdict(lambda:[0,0,0,0])
    stack=[]
    for ts,us,name,fn,lineno in items:
        while stack and stack[-1][0]<=ts:stack.pop()
        key=(name.rsplit('/',1)[-1],str(lineno),fn)
        agg=audit[key]
        agg[0]+=us
        agg[1]+=us
        agg[2]+=1
        agg[3]=max(agg[3],us)
        if stack and stack[-1][0]>=ts+us:stack[-1][1][1]-=us
        stack.append((ts+us,agg))
    for k,(total,own,num,peak) in sorted(audit.items(),key=lambda x:-x[1][int(leaf)])[:limit]:
        print('%6.1f %5.1f x%-4d %s'%(total/1e3,own/1e3,num,':'.join(k)))
FOCUS=','.join(['OT:s01_01a.sob','OT:s01_02a.sob','OT:s01_04a.sob','OT:s01_10b.sob',
    'OT:s04_26b.sob','OT:s04_26c.sob','OTA:14_4c','OTA:14_6c1','OTV:M01_01','OTR:s03c_12c.tob',
    'NP:np-v101-bgi1539:data01100.arc:a01_a0','Prelude:02_03g4.sob','Prelude:03_03c1.sob'])
if __name__=='__main__':
    tag=sys.argv[1]
    select=sys.argv[2] if len(sys.argv)>2 else FOCUS
    if not (QA/'windows'/tag/'entries/result.json').is_file():test(tag,select)
    for i in range(len(load(QA/'windows'/tag/'entries/result.json')['entries'])):brief(tag,i,3,True)
