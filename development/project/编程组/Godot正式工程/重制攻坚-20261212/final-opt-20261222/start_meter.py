"""Isolated main-thread samples and asynchronous handoff marks from the title."""
from meter import *
from landing import code_for as landing
from cold import warm_from
def test(tag,*options):
    pk,h,orig=pck()
    helper,out,full=instrument(tag)
    k='formal/main_opening_player.gd'
    assert k in out
    t=out[k].decode()
    for src in ['_pending[path] = true','_scripts[path] = script','_early_session = _session_worker.wait_to_finish()',
                '_visual_worker.wait_to_finish()','_early_catalog = _catalog_worker.wait_to_finish()']:
        indent=re.findall(r'^(\t+)'+re.escape(src),t,re.M)
        if len(indent)==1:
            t=edit(t,src,src+'\n'+indent[0]+'print("HEAD ",Time.get_ticks_usec()," '+src.split(' ')[0]+' ",'+('path'if '[path]' in src else '""')+')')
    out[k]=t.encode()
    k='formal/title_startup.gd'
    t=out[k].decode()
    for key in ['_request_player','_ready','_take_player','_install_player','_try_opening']:
        anchor=next(l for l in t.splitlines()if l.startswith('func '+key+'('))
        t=edit(t,anchor,anchor+'\n\tprint("HEAD ",Time.get_ticks_usec()," '+key+'")')
    out[k]=t.encode()
    overlay=QA/(tag+'.marks.pck')
    safe_write(overlay,pk.encode(h,out))
    t=landing(False,overlay)
    for k in ['formal/presentation.gd','formal/unified_picture_store.gd','formal/vendor/execution_store.gd','formal/portrait_reuse.gd']:
        if k in out:t=edit(t,sha(full[k]),sha(out[k]))
    t=edit(t,'\tdeadline=Time.get_ticks_msec()+770000','''	load("res://fast/qa_span.gd").arm()
	deadline=Time.get_ticks_msec()+770000''')
    t=edit(t,'\tdata.first=Time.get_ticks_usec()','''	data.first=Time.get_ticks_usec()
					load("res://fast/qa_span.gd").flush(folder.path_join("start.spans"))''')
    def seed(out):
        if options:warm_from(out,QA/'windows'/options[0]/'enter')
    r=run_case(tag,'enter',t.encode(),100,seed=seed,extra={'WFO_MOUNT':'1'})
    print(tag,{k:round(val/1000) for k,val in r.items() if type(val)==int},'stalls',[[int(a/1000),int(b/1000)] for a,b in r['stalls'] if b>120000])
def summary(tag):
    path=QA/'windows'/tag/'enter'
    seen=set()
    for line in (path/'engine.log').read_text('utf8').splitlines():
        if line.startswith('HEAD '):
            key=' '.join(line.split()[2:])
            if key not in seen:print(line)
            seen.add(key)
    items=spans(tag,path/'start.spans')
    for ts,us,name,fn,ln in items:
        if us>39000:
            print(round(ts/1e3),round(us/1e3),name.rsplit('/',1)[-1],fn)
if __name__=='__main__':
    tag=sys.argv[1]
    if not (QA/'windows'/tag/'enter/result.json').is_file():test(*sys.argv[1:])
    summary(tag)
