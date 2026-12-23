"""Local return-site tracing for chapter admission. No asset/line contents logged."""
from routes import *
from profile_motion import identity
import re

METER=b'''extends RefCounted
static var on:=false
static var points:=PackedInt32Array()
static func hit(id:int)->void:
	if on and Thread.is_main_thread() and points.size()<75000:
		points.append(id)
'''
def trace(label,base=False,target='OTV:M01_03'):
    assert re.fullmatch('[a-zA-Z0-9_-]+',label) and target in ['OTV:M01_03','OT:s01_10b.sob','OTR:s03c_06a.tob','OTR:s03c_01d2.tob']
    pk,h,original=pck()
    full=original if base else pk.parse((GAME/PCK).read_bytes())
    w={k for group in load(QA/'assembly.json')['witness'].values() for k in group['members']}
    part={'fast/qa_return.gd':METER}
    log=[]
    for key,body in full.items():
        if not key.endswith('.gd') or key in w:continue
        if not key.startswith(('formal/otv','formal/otr','formal/presentation','formal/vendor/execution_store','formal/session.gd',
            'formal/player.gd','formal/cleared_chapter','formal/unified_picture','formal/chapter_av_restore','fast/')):continue
        t=body.decode('utf8')
        fn=''
        def hit(line):
            log.append([key,fn,j,line.strip()[:160]])
            return 'preload("res://fast/qa_return.gd").hit('+str(len(log)-1)+')'
        lines=[]
        literal=False
        for j,line in enumerate(t.splitlines(),1):
            if line.count('"""')%2:
                literal=not literal
                lines.append(line)
                continue
            if literal:lines.append(line);continue
            match=re.match(r'(?:static )?func (\w+)',line)
            if match:fn=match[1]
            if key=='formal/player.gd' and not any(s in fn for s in ('chapter','bookmark','restore','navigation')):lines.append(line);continue
            q=re.match(r'([ \t]+)(return(?:\s|$))',line)
            if q:
                lines.append(q[1]+hit(line))
            elif fn and re.search(r'[:;]\s*return(?:\s|$)',line) and not line.lstrip().startswith(('#','func ','static func ')):
                line=re.sub(r'([:;]\s*)return(\s|$)',lambda m:m[1]+hit(line)+';return'+m[2],line)
            lines.append(line)
        if any('qa_return' in line for line in lines):part[key]=('\n'.join(lines)+'\n').encode()
    out=QA/(label+'.returns.pck')
    safe_write(out,pk.encode(h,part))
    save_json(QA/(label+'.returns.json'),log)
    t=script_for('restores')
    t=t[:t.index('\tmatch scenario:')]+'''	var row:Dictionary=game._session.cleared_chapter_selection(_TARGET_,"cleared")
	data.kind=row.get("kind","-")
	var book:Dictionary=row.get("bookmark",{})
	var meter=load("res://fast/qa_return.gd")
	meter.on=true
	if not book.is_empty():
		data.preflight=[game._session.validate_snapshot(book.runtime),game._presentation.is_valid_snapshot(book.presentation),game._presentation.stage_entry_validate_snapshot(book.runtime,book.presentation),game._valid_bookmark(book)]
	data.preflight_steps=meter.points
	meter.points=PackedInt32Array()
	meter.on=true
	data.entered=await _to_chapter(_TARGET_)
	meter.on=false
	data.steps=meter.points
	data.where=_location()
	if data.entered:await home()
	check(data.all_ages and game.all_ages_enabled() and meter.points.size()>0,"traced")
	finish()

'''+t[t.index('func home('):t.index('func opening(')]+t[t.index('func _to_chapter('):t.index('func _advance_to(')]
    t=edit(t,'\tdeadline=Time.get_ticks_msec()+320000','\tdeadline=Time.get_ticks_msec()+770000')
    t=edit(t,'Time.get_ticks_msec()+29000','Time.get_ticks_msec()+4600')
    t=t.replace('_TARGET_',json.dumps(target))
    t=identity(t,base,out)
    for k in ['formal/presentation.gd','formal/portrait_reuse.gd','formal/unified_picture_store.gd','formal/vendor/execution_store.gd']:
        if k in part:t=edit(t,sha(full[k]),sha(part[k]))
    r=run_case(label,'trace',t.encode(),85,base=base,extra={'STORY_MODE':'live'})
    print(r['kind'],r.get('preflight'),r['entered'],r['where'],len(r['steps']))
    explain(label)
def explain(label,n=18):
    p=QA/'windows'/label/'trace/result.json'
    log=load(QA/(label+'.returns.json'))
    ids=load(p)['steps']
    for i in ids[-n:]:
        k,fn,l,t=log[i]
        print(k.rsplit('/',1)[-1],l,fn,t[:80])
if __name__=='__main__':trace(sys.argv[1],'--base' in sys.argv,'OTR:s03c_01d2.tob' if '--aya' in sys.argv else 'OTV:M01_03')
