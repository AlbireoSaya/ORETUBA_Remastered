"""Inject local timestamps for selected high-level operations. Never deployed."""
from paths import *
from build import overwrite_scratch
import re
POINTS={
    'formal/main_opening_preparation.gd':'_admit',
    'formal/session.gd':'_prepare _prepare_shared_data _prepare_full_scripts _prepare_data _load_target_scene _prepare_cleared_chapters',
    'formal/title_startup.gd':'_ready _request_player _install_player',
    'formal/player.gd':'_initialize _ready chapter_requested _restore_slot _advance_regular _quick_save',
    'formal/presentation_catalog.gd':'prepare_private _load_audio_aliases _load_index',
    'formal/unified_picture_store.gd':'configure _scene_rows _composed _single',
    'formal/presentation.gd':'_ready install_title_data configure',
    'formal/player_storage.gd':'read_slot',
    'formal/presentation_prepared_data.gd':'build',
    'formal/trial_ota_store.gd':'load_scene open_manifest',
    'formal/vendor/execution_store.gd':'open_manifest load_scene _validate_scene',
    'formal/portrait_reuse.gd':'_compose',
    'formal/title_startup_preparation.gd':'_prepare_navigation',
    'formal/navigation.gd':'configure',
    'formal/navigation_history.gd':'configure',
    'formal/player_progress_mode.gd':'request',
}
def trace_pack():
    pk,header,original=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    traced={}
    book={}
    for path,labels in POINTS.items():
        lines=src[path].decode().splitlines()
        alter=[]
        func=''
        for n,line in enumerate(lines,1):
            match=re.match(r'^(?:static )?func (\w+)\(',line)
            if match:func=match[1]
            if line and not line[0].isspace() and not match:func=''
            if func and func in labels.split() and re.match(r'^\t(?:if |var |for |return |await |while |[A-Za-z_]\w*(?:\.|\(| =))',line):
                k=str(len(book))
                book[k]=[path,func,n,line.strip()[:140]]
                alter.append('\tprint("WFO ",OS.get_thread_caller_id()," ",Time.get_ticks_usec()," '+k+'")')
            alter.append(line)
        if len(alter)>len(lines):traced[path]=('\n'.join(alter)+'\n').encode()
    path=QA/'trace.pck'
    overwrite_scratch(path,pk.encode(header,traced))
    overwrite_scratch(QA/'trace.key.json',json.dumps(book,ensure_ascii=False).encode())
    return path
def summary(label,minimum=20000):
    book=json.loads((QA/'trace.key.json').read_bytes())
    prev={}
    seen=[]
    for line in (QA/'windows'/label/'engine.log').read_text('utf8',errors='replace').splitlines():
        if not line.startswith('WFO '):continue
        _,thread,t,key=line.split()
        t=int(t)
        if thread in prev:
            at,last=prev[thread]
            if t-at>=minimum:
                tag=book[last]
                seen.append((at,thread,t-at,tag[0].rsplit('/',1)[-1],tag[1],tag[2],tag[3],book[key][1]))
        prev[thread]=(t,key)
    for at,tid,elapsed,file,func,line,stmt,nextfunc in sorted(seen):
        print('%5d +%4d %s %s:%s %s %s'%(at//1000,elapsed//1000,tid,file,line,stmt[:59],('->'+nextfunc) if func!=nextfunc else ''))
if __name__=='__main__':
    import runtime
    label=sys.argv[1]
    if not (QA/'windows'/label).exists():
        runtime.run(label,mode='chapter',extra={'probes':trace_pack().as_posix()},timeout=52)
    summary(label)
