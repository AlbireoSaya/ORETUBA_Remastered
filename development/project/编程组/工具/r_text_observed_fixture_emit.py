#!/usr/bin/env python3
# a/r_text_observed_fixture_emit.py
import argparse, hashlib, json, sys
from pathlib import Path

H12=0x43FA40
H16=0x43FB30
IMAGE_BASE=0x400000
HANDLERS={12:H12,16:H16}
HANDLER_BY_VA={H12:12,H16:16}
HANDLER_HOOK={12:'handler12',16:'handler16'}
HELPER_NAMES=['query4AD690','clear435A40','set432690','consume43F7F0','advance4365D0','cleanup431970']
SNAP_KEYS=['field488','byte4F6','byte4F9','byte4BA','byte6459','d434','d6548','d7558','d755c']
SNAP_SIZE={'field488':4,'byte4F6':1,'byte4F9':1,'byte4BA':1,'byte6459':1,'d434':4,'d6548':4,'d7558':4,'d755c':4}
TOL_US=2000
NL=bytes([10])
BACKSLASH=chr(92)
SQ=chr(39)
MAIN_PRE_KINDS=frozenset(('record_high_commit_pre','high_pre'))
MAIN_POST_KINDS=frozenset(('record_high_commit_post','high_post'))
ENTER_KINDS=frozenset(('handler_enter','helper_enter'))
LEAVE_KINDS=frozenset(('handler_leave','helper_leave'))
ADDON_READY_SCHEMA='lucifen-rtext-live-addon-ready/1'
REQUIRED_HOOKS=('handler12','handler16','query4AD690','clear435A40','set432690','consume43F7F0','advance4365D0','cleanup431970')

def is_int(v):
    return isinstance(v,int) and not isinstance(v,bool)

def u32(v,what,errs):
    if isinstance(v,bool) or not isinstance(v,int):
        errs.append(what+':not_int')
        return None
    if v<0 or v>0xffffffff:
        errs.append(what+':range')
        return None
    return v

def u8(v,what,errs):
    x=u32(v,what,errs)
    if x is None:
        return None
    if x>0xff:
        errs.append(what+':range')
        return None
    return x

def u64(v,what,errs):
    if isinstance(v,bool) or not isinstance(v,int):
        errs.append(what+':not_int')
        return None
    if v<0:
        errs.append(what+':negative')
        return None
    return v

def opt_u32(v,what,errs):
    return None if v is None else u32(v,what,errs)

def parse_any_u32(v):
    if isinstance(v,bool):
        return None
    if is_int(v):
        return v&0xffffffff
    if isinstance(v,str):
        s=v.strip()
        try:
            if s.lower().startswith('0x'):
                return int(s,16)&0xffffffff
            return int(s,10)&0xffffffff
        except Exception:
            return None
    return None

def write_json(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,sort_keys=True)+chr(10),encoding='utf-8')

def ensure_fresh(out):
    out=Path(out)
    if out.exists():
        if not out.is_dir():
            raise SystemExit('out_not_directory')
        if any(out.iterdir()):
            raise SystemExit('out_must_be_fresh_or_empty')
    else:
        out.mkdir(parents=True,exist_ok=True)
    return out

def tjs_quote(s):
    x=str(s)
    x=x.replace(BACKSLASH,BACKSLASH+BACKSLASH)
    x=x.replace(SQ,BACKSLASH+SQ)
    x=x.replace(chr(10),BACKSLASH+'n')
    x=x.replace(chr(13),BACKSLASH+'r')
    x=x.replace(chr(9),BACKSLASH+'t')
    return SQ+x+SQ

def tjs_val(v):
    if v is None:
        return 'null'
    if v is True:
        return 'true'
    if v is False:
        return 'false'
    if is_int(v):
        return str(v)
    if isinstance(v,str):
        return tjs_quote(v)
    if isinstance(v,list):
        return '['+','.join(tjs_val(x) for x in v)+']'
    if isinstance(v,dict):
        return '%['+','.join(tjs_quote(k)+'=>'+tjs_val(v[k]) for k in sorted(v.keys()))+']'
    raise TypeError('tjs_value:'+type(v).__name__)

def read_json_snapshot(path,size_at_start=None):
    p=Path(path)
    if not p.exists():
        return {}, {'path':str(p),'exists':False,'snapshot_size':0,'prefix_bytes':0,'sha256_prefix':None,'grew_bytes':0}
    if size_at_start is None:
        size_at_start=p.stat().st_size
    try:
        with p.open('rb') as f:
            b=f.read(size_at_start)
    except Exception as ex:
        return {}, {'path':str(p),'exists':True,'snapshot_size':size_at_start,'prefix_bytes':0,'sha256_prefix':None,'grew_bytes':0,'read_error':str(ex)}
    try:
        grew=max(0,p.stat().st_size-size_at_start)
    except Exception:
        grew=0
    meta={'path':str(p),'exists':True,'snapshot_size':size_at_start,'prefix_bytes':len(b),'sha256_prefix':hashlib.sha256(b).hexdigest(),'grew_bytes':grew}
    try:
        return json.loads(b.decode('utf-8')), meta
    except Exception as ex:
        meta['parse_error']=str(ex)
        return {}, meta

def numeric_key(p):
    nums=[]
    cur=''
    for ch in p.name:
        if ch.isdigit():
            cur+=ch
        else:
            if cur:
                nums.append(int(cur))
                cur=''
    if cur:
        nums.append(int(cur))
    return (tuple(nums),p.name)

def discover_addon_files(base):
    base=Path(base)
    paths=sorted(base.glob('events-*.jsonl'),key=numeric_key)
    if not paths:
        p=base/'events.jsonl'
        if p.exists():
            paths=[p]
    return paths

def discover_main_files(base):
    base=Path(base)
    paths=sorted((base/'events').glob('events-*.jsonl'),key=numeric_key) if (base/'events').is_dir() else []
    if not paths:
        paths=sorted(base.glob('events-*.jsonl'),key=numeric_key)
    if not paths:
        for d in (base/'events',base):
            p=d/'events.jsonl'
            if p.exists():
                paths=[p]
                break
    return paths

def scan_jsonl(path,size_at_start,on_event,parse_errors_limit=50):
    p=Path(path)
    meta={'path':str(p),'snapshot_size':size_at_start,'prefix_bytes':0,'sha256_prefix':None,'grew_bytes':0,'shrank_bytes':0,'trailing_partial_bytes':0,'parse_error_count':0,'parse_errors':[]}
    if not p.exists():
        meta['exists']=False
        return meta
    meta['exists']=True
    h=hashlib.sha256()
    buf=b''
    read_total=0
    line_no=0
    try:
        with p.open('rb') as f:
            remaining=size_at_start
            while remaining>0:
                chunk=f.read(min(1048576,remaining))
                if not chunk:
                    break
                remaining-=len(chunk)
                read_total+=len(chunk)
                h.update(chunk)
                data=buf+chunk
                parts=data.split(NL)
                buf=parts.pop()
                for ln in parts:
                    line_no+=1
                    if not ln.strip():
                        continue
                    try:
                        ev=json.loads(ln.decode('utf-8'))
                    except Exception as ex:
                        meta['parse_error_count']+=1
                        if len(meta['parse_errors'])<parse_errors_limit:
                            meta['parse_errors'].append({'line':line_no,'error':str(ex)})
                        continue
                    on_event(ev)
    except Exception as ex:
        meta['read_error']=str(ex)
    meta['prefix_bytes']=read_total
    meta['sha256_prefix']=h.hexdigest()
    meta['trailing_partial_bytes']=len(buf) if buf else 0
    try:
        now=p.stat().st_size
        meta['grew_bytes']=max(0,now-size_at_start)
        meta['shrank_bytes']=max(0,size_at_start-now)
    except Exception:
        pass
    meta['parse_errors_truncated']=meta['parse_error_count']>len(meta['parse_errors'])
    return meta

def ready_get(ready,keys):
    for key in keys:
        cur=ready
        ok=True
        for part in key.split('.'):
            if not isinstance(cur,dict) or part not in cur:
                ok=False
                break
            cur=cur[part]
        if ok and cur is not None:
            return cur
    return None

def ready_run_id(r):
    return ready_get(r,('run_id',))

def ready_pid(r):
    return ready_get(r,('pid','pin.pid'))

def ready_creation(r):
    return ready_get(r,('creation_time','creation_time_utc','pin.creation_time','pin.creation_time_utc'))

def addon_sha(r):
    return ready_get(r,('image_sha256',))

def main_sha(r):
    return ready_get(r,('pin.exe_sha256',))

def ready_base(r):
    return ready_get(r,('base','image_base','pin.base'))

def norm_sha(v):
    if v is None:
        return None
    s=str(v).strip().lower()
    if s.startswith('0x'):
        s=s[2:]
    return s

def norm_scalar(v):
    if is_int(v):
        return ('int',v)
    if isinstance(v,str):
        return ('str',v.strip())
    return ('other',str(v))

def dig(d,*keys):
    cur=d
    for k in keys:
        if not isinstance(cur,dict) or k not in cur:
            return None
        cur=cur[k]
    return cur

def first_value(d,paths):
    for path in paths:
        v=dig(d,*path)
        if v is not None:
            return v
    return None

def as_count(v):
    if isinstance(v,bool):
        return None
    if isinstance(v,int):
        return v
    if isinstance(v,str):
        s=v.strip()
        try:
            return int(s,10)
        except Exception:
            return None
    return None

def extract_capture_summary(summary,meta):
    info={'present':bool(meta.get('exists')),'meta':meta,'schema':None,'stop_reason':None,'ready':None,'scene_complete':None,'record_integrity':None,'capture_end_clean':None,'counters':{},'pending':None,'incomplete_pending':None,'dropped':None,'event_limit_reached':None,'source_pin':None,'agent_source_pin':None,'failures':[],'incomplete':False,'incomplete_reasons':[]}
    if not isinstance(summary,dict) or not summary:
        return info
    info['schema']=summary.get('schema')
    info['stop_reason']=summary.get('stop_reason')
    info['ready']=summary.get('ready')
    info['scene_complete']=summary.get('scene_complete')
    ri=first_value(summary,(('record_integrity',),('integrity',),('sampling_summary','record_integrity'),('sampling','record_integrity'),('capture','record_integrity')))
    cec=first_value(summary,(('capture_end_clean',),('capture','end_clean'),('sampling_summary','capture_end_clean'),('sampling','capture_end_clean'),('capture','capture_end_clean')))
    counters=first_value(summary,(('counters',),('capture','counters'),('sampling_summary','counters'),('sampling','counters')))
    if not isinstance(counters,dict):
        counters={}
    info['record_integrity']=ri
    info['capture_end_clean']=cec
    info['counters']=counters
    info['pending']=as_count(counters.get('pending'))
    if info['pending'] is None:
        info['pending']=as_count(counters.get('incomplete_pending'))
    info['incomplete_pending']=as_count(counters.get('incomplete_pending'))
    info['dropped']=as_count(counters.get('dropped'))
    if info['dropped'] is None:
        info['dropped']=as_count(counters.get('host_dropped'))
    if info['dropped'] is None:
        info['dropped']=as_count(counters.get('agent_dropped'))
    info['event_limit_reached']=counters.get('event_limit_reached')
    info['source_pin']=summary.get('source_pin')
    info['agent_source_pin']=summary.get('agent_source_pin')
    failures=summary.get('failures')
    if isinstance(failures,list):
        info['failures']=failures
    reasons=[]
    if ri is not None:
        s=str(ri).strip().lower()
        if s not in ('complete','ok','clean','true','1'):
            reasons.append('record_integrity:'+str(ri))
    if cec is False:
        reasons.append('capture_end_clean:false')
    if info['pending'] is not None and info['pending']>0:
        reasons.append('pending:'+str(info['pending']))
    if info['incomplete_pending'] is not None and info['incomplete_pending']>0:
        reasons.append('incomplete_pending:'+str(info['incomplete_pending']))
    if info['dropped'] is not None and info['dropped']>0:
        reasons.append('dropped:'+str(info['dropped']))
    if info['event_limit_reached'] is True:
        reasons.append('event_limit_reached:true')
    if summary.get('ready') is False:
        reasons.append('summary_ready:false')
    sr=summary.get('stop_reason')
    if isinstance(sr,str) and sr in ('attach_failure','hook_startup_failure','script_error','ready_timeout','status_rpc_failure','session_detached'):
        reasons.append('stop_reason:'+sr)
    info['incomplete']=bool(reasons)
    info['incomplete_reasons']=reasons
    return info

def ready_schema(r):
    return ready_get(r,('schema',))

def ready_hooks_map(r):
    hooks=ready_get(r,('hooks',))
    out={}
    if isinstance(hooks,list):
        for h in hooks:
            if isinstance(h,dict) and isinstance(h.get('name'),str):
                out[h['name']]=h
    elif isinstance(hooks,dict):
        for k,v in hooks.items():
            if isinstance(v,dict):
                h=dict(v)
                h.setdefault('name',k)
                out[k]=h
    return out

def ready_guard_checks(r):
    return ready_get(r,('guard.checks',))

def validate_ready_pair(ar,mr):
    if not isinstance(ar,dict):
        ar={}
    if not isinstance(mr,dict):
        mr={}
    errs=[]
    arun=ready_run_id(ar)
    mrun=ready_run_id(mr)
    apid=ready_pid(ar)
    mpid=ready_pid(mr)
    act=ready_creation(ar)
    mct=ready_creation(mr)
    asha=norm_sha(addon_sha(ar))
    msha=norm_sha(main_sha(mr))
    abase=parse_any_u32(ready_base(ar))
    mbase=parse_any_u32(ready_base(mr))
    schema=ready_schema(ar)
    if schema!=ADDON_READY_SCHEMA:
        errs.append('addon_ready_schema')
    if 'ready' in ar and ar.get('ready') is not True:
        errs.append('addon_ready_flag')
    if mr.get('ready') is not True:
        errs.append('main_ready_flag')
    if not isinstance(arun,str) or not arun:
        errs.append('addon_run_id_missing')
    if not isinstance(mrun,str) or not mrun:
        errs.append('main_run_id_missing')
    if not is_int(apid):
        errs.append('addon_pid_missing')
    if not is_int(mpid):
        errs.append('main_pid_missing')
    if is_int(apid) and is_int(mpid) and apid!=mpid:
        errs.append('ready_pid_mismatch')
    if act is None:
        errs.append('addon_creation_time_missing')
    if mct is None:
        errs.append('main_creation_time_missing')
    if act is not None and mct is not None and norm_scalar(act)!=norm_scalar(mct):
        errs.append('ready_creation_time_mismatch')
    if asha is None:
        errs.append('addon_image_sha_missing')
    if msha is None:
        errs.append('main_pin_exe_sha_missing')
    if asha is not None and msha is not None and asha!=msha:
        errs.append('ready_image_sha_mismatch')
    if abase is None:
        errs.append('addon_base_missing')
    if mbase is not None and abase is not None and mbase!=abase:
        errs.append('ready_base_mismatch')
    hm=ready_hooks_map(ar)
    missing=[n for n in REQUIRED_HOOKS if n not in hm]
    notok=[n for n in REQUIRED_HOOKS if n in hm and hm[n].get('ok') is not True]
    if missing:
        errs.append('addon_hooks_missing:'+','.join(missing))
    if notok:
        errs.append('addon_hooks_not_ok:'+','.join(notok))
    gc=ready_guard_checks(ar)
    if not isinstance(gc,dict) or not gc:
        errs.append('addon_guard_checks_missing')
    else:
        bad=[str(k) for k,v in gc.items() if v is not True]
        if bad:
            errs.append('addon_guard_checks_not_all_true:'+','.join(sorted(bad)))
    return {'ok':not errs,'errors':errs,'addon_run_id':arun,'main_run_id':mrun,'addon_pid':apid,'main_pid':mpid,'addon_creation_time':act,'main_creation_time':mct,'addon_image_sha256':asha,'main_pin_exe_sha256':msha,'addon_base':abase,'main_base':mbase,'run_id_distinct':isinstance(arun,str) and isinstance(mrun,str) and arun!=mrun,'addon_schema':schema,'required_hooks':list(REQUIRED_HOOKS),'missing_hooks':missing,'hooks_not_ok':notok,'guard_checks':gc if isinstance(gc,dict) else None}

def load_addon_events(addon_paths,sizes,addon_ready,allow_live_prefix,summary_info=None):
    summary_info=summary_info or {}
    notes={'files':[],'grew':[],'trailing_partial':[],'parse_errors':[],'parse_error_count':0,'events_total':0,'events_relevant':0,'ignored_kind':0,'internal_pin_errors':0,'missing_agent_ms':0,'summary':summary_info,'source_incomplete':False,'bounded_closed_frames_only':False,'syntactically_complete_jsonl':False}
    events=[]
    arun=ready_run_id(addon_ready)
    apid=ready_pid(addon_ready)
    if not isinstance(arun,str) or not is_int(apid):
        notes['fatal_reason']='addon_ready_run_pid_missing'
    if not addon_paths:
        notes['fatal_reason']='addon_event_files_missing'
    def on_event(ev):
        notes['events_total']+=1
        kind=ev.get('kind')
        if kind not in ENTER_KINDS and kind not in LEAVE_KINDS:
            notes['ignored_kind']+=1
            return
        notes['events_relevant']+=1
        if ev.get('run_id')!=arun or ev.get('pid')!=apid:
            notes['internal_pin_errors']+=1
            return
        if not is_int(ev.get('agent_ms')):
            notes['missing_agent_ms']+=1
            return
        events.append(ev)
    for p in addon_paths:
        m=scan_jsonl(p,sizes.get(p,0),on_event)
        notes['files'].append(m)
        if m.get('grew_bytes',0)>0:
            notes['grew'].append(str(p))
        if m.get('trailing_partial_bytes',0)>0:
            notes['trailing_partial'].append(str(p))
        notes['parse_error_count']+=m.get('parse_error_count',0)
        notes['parse_errors'].extend([{'path':str(p),'error':x} for x in m.get('parse_errors',[])])
    prefix_only=bool(notes['grew'] or notes['trailing_partial'])
    notes['prefix_only']=prefix_only
    summary_incomplete=bool(summary_info.get('incomplete'))
    notes['source_incomplete']=summary_incomplete
    notes['syntactically_complete_jsonl']=not prefix_only and notes['parse_error_count']==0
    notes['bounded_closed_frames_only']=bool(prefix_only or summary_incomplete or notes['parse_error_count']>0)
    notes['allow_live_prefix']=bool(allow_live_prefix)
    fatal=False
    reasons=[]
    if notes['internal_pin_errors']>0:
        fatal=True
        reasons.append('addon_internal_pin_mismatch')
    if notes['missing_agent_ms']>0:
        fatal=True
        reasons.append('addon_agent_ms_missing')
    if not allow_live_prefix and (prefix_only or notes['parse_error_count']>0):
        fatal=True
        reasons.append('addon_capture_incomplete_without_flag')
    if summary_incomplete and not allow_live_prefix:
        fatal=True
        reasons.append('addon_summary_incomplete_without_flag')
    if notes.get('fatal_reason'):
        fatal=True
        reasons.append(notes['fatal_reason'])
    notes['fatal']=fatal
    notes['fatal_reasons']=reasons
    return events,notes

def main_time_us(ev):
    am=ev.get('agent_ms')
    if is_int(am):
        return am*1000
    ts=ev.get('ts_us')
    if is_int(ts):
        return ts
    return None

def resolve_handler_op(hva,bases):
    if hva is None:
        return None
    if hva in HANDLER_BY_VA:
        return HANDLER_BY_VA[hva]
    for base in bases:
        if base is None:
            continue
        canonical=(hva-base+IMAGE_BASE)&0xffffffff
        if canonical in HANDLER_BY_VA:
            return HANDLER_BY_VA[canonical]
    return None

def resolve_op_from_fields(f,bases):
    opraw=parse_any_u32(f.get('opcode'))
    hva=parse_any_u32(f.get('handler_address'))
    hop=resolve_handler_op(hva,bases) if hva is not None else None
    if opraw in (12,16):
        return opraw
    return hop

def cid_key(cid):
    if is_int(cid):
        return ('i',cid)
    if isinstance(cid,str):
        return ('s',cid)
    return ('x',str(cid))

def load_main_pairs(main_paths,sizes,main_ready,addon_range,bases,allow_live_prefix,summary_info=None):
    summary_info=summary_info or {}
    notes={'files':[],'grew':[],'trailing_partial':[],'parse_errors':[],'parse_error_count':0,'pre_seen':0,'post_seen':0,'relevant_pre':0,'relevant_post':0,'pairs':0,'duplicate_pre':0,'post_without_pre':0,'skipped_post_for_nontarget_pre':0,'unmatched_pre':0,'skipped_out_of_range':0,'skipped_non_target':0,'ignored_kind':0,'bad_fields':0,'bad_clock':0,'missing_time':0,'internal_pin_errors':0,'summary':summary_info,'source_incomplete':False,'bounded_closed_frames_only':False,'syntactically_complete_jsonl':False}
    main_run=ready_run_id(main_ready)
    main_pid=ready_pid(main_ready)
    if not isinstance(main_run,str) or not is_int(main_pid):
        notes['fatal_reason']='main_ready_run_pid_missing'
    if not main_paths:
        notes['fatal_reason']='main_event_files_missing'
    pending={}
    pairs=[]
    extra=[]
    skipped_nontarget_keys=set()
    def on_event(ev):
        kind=ev.get('kind')
        if kind in MAIN_PRE_KINDS:
            notes['pre_seen']+=1
            f=ev.get('fields')
            if not isinstance(f,dict):
                notes['bad_fields']+=1
                return
            if ev.get('run_id')!=main_run or ev.get('pid')!=main_pid:
                notes['internal_pin_errors']+=1
                return
            if ev.get('clock')!='Date.now_ms':
                notes['bad_clock']+=1
                return
            t=main_time_us(ev)
            if t is None:
                notes['missing_time']+=1
                return
            if addon_range is not None and (t<addon_range[0]-TOL_US or t>addon_range[1]+TOL_US):
                notes['skipped_out_of_range']+=1
                return
            tid=parse_any_u32(f.get('thread_id'))
            if tid is None:
                tid=parse_any_u32(ev.get('tid'))
            cid=f.get('call_id')
            if cid is None:
                cid=ev.get('seq')
            key=(main_pid,tid if tid is not None else -1,cid_key(cid))
            op=resolve_op_from_fields(f,bases)
            if op not in (12,16):
                notes['skipped_non_target']+=1
                skipped_nontarget_keys.add(key)
                return
            f2=dict(f)
            if tid is not None:
                f2['thread_id']=tid
            if cid is not None:
                f2['call_id']=cid
            if key in pending:
                notes['duplicate_pre']+=1
                extra.append({'call_id':cid,'reason':'duplicate_pre','pid':ev.get('pid'),'run_id':ev.get('run_id'),'time_us':t})
                return
            pending[key]={'run_id':ev.get('run_id'),'pid':ev.get('pid'),'clock':ev.get('clock'),'time_us':t,'tid':tid,'fields':f2,'kind':kind,'op_hint':op}
            notes['relevant_pre']+=1
        elif kind in MAIN_POST_KINDS:
            notes['post_seen']+=1
            f=ev.get('fields')
            if not isinstance(f,dict):
                notes['bad_fields']+=1
                return
            if ev.get('run_id')!=main_run or ev.get('pid')!=main_pid:
                notes['internal_pin_errors']+=1
                return
            if ev.get('clock')!='Date.now_ms':
                notes['bad_clock']+=1
                return
            t=main_time_us(ev)
            if t is None:
                notes['missing_time']+=1
                return
            if addon_range is not None and (t<addon_range[0]-TOL_US or t>addon_range[1]+TOL_US):
                notes['skipped_out_of_range']+=1
                return
            tid=parse_any_u32(f.get('thread_id'))
            if tid is None:
                tid=parse_any_u32(ev.get('tid'))
            cid=f.get('call_id')
            if cid is None:
                cid=ev.get('seq')
            key=(main_pid,tid if tid is not None else -1,cid_key(cid))
            if key in skipped_nontarget_keys:
                notes['skipped_post_for_nontarget_pre']+=1
                return
            f2=dict(f)
            if tid is not None:
                f2['thread_id']=tid
            if cid is not None:
                f2['call_id']=cid
            pre=pending.pop(key,None)
            if pre is None:
                notes['post_without_pre']+=1
                extra.append({'call_id':cid,'reason':'post_without_pre','pid':ev.get('pid'),'run_id':ev.get('run_id'),'time_us':t})
                return
            pairs.append((pre,{'run_id':ev.get('run_id'),'pid':ev.get('pid'),'clock':ev.get('clock'),'time_us':t,'tid':tid,'fields':f2,'kind':kind}))
            notes['relevant_post']+=1
        else:
            notes['ignored_kind']+=1
    for p in main_paths:
        m=scan_jsonl(p,sizes.get(p,0),on_event)
        notes['files'].append(m)
        if m.get('grew_bytes',0)>0:
            notes['grew'].append(str(p))
        if m.get('trailing_partial_bytes',0)>0:
            notes['trailing_partial'].append(str(p))
        notes['parse_error_count']+=m.get('parse_error_count',0)
        notes['parse_errors'].extend([{'path':str(p),'error':x} for x in m.get('parse_errors',[])])
    for pre in pending.values():
        f=pre.get('fields') or {}
        extra.append({'call_id':f.get('call_id'),'reason':'unmatched_pre','pid':pre.get('pid'),'run_id':pre.get('run_id'),'time_us':pre.get('time_us')})
    notes['unmatched_pre']=len(pending)
    notes['pairs']=len(pairs)
    prefix_only=bool(notes['grew'] or notes['trailing_partial'])
    notes['prefix_only']=prefix_only
    summary_incomplete=bool(summary_info.get('incomplete'))
    notes['source_incomplete']=summary_incomplete
    notes['syntactically_complete_jsonl']=not prefix_only and notes['parse_error_count']==0
    notes['bounded_closed_frames_only']=bool(prefix_only or summary_incomplete or notes['parse_error_count']>0)
    notes['allow_live_prefix']=bool(allow_live_prefix)
    fatal=False
    reasons=[]
    if notes['internal_pin_errors']>0:
        fatal=True
        reasons.append('main_internal_pin_mismatch')
    if not allow_live_prefix and (prefix_only or notes['parse_error_count']>0):
        fatal=True
        reasons.append('main_capture_incomplete_without_flag')
    if summary_incomplete and not allow_live_prefix:
        fatal=True
        reasons.append('main_summary_incomplete_without_flag')
    if notes.get('fatal_reason'):
        fatal=True
        reasons.append(notes['fatal_reason'])
    notes['fatal']=fatal
    notes['fatal_reasons']=reasons
    return pairs,notes,extra

def compute_addon_range(events):
    lo=None
    hi=None
    for e in events:
        ms=e.get('agent_ms')
        if not is_int(ms):
            continue
        u=ms*1000
        if lo is None or u<lo:
            lo=u
        if hi is None or u>hi:
            hi=u
    if lo is None or hi is None:
        return None
    return (lo,hi)

def frame_index(events):
    frames={}
    for e in events:
        fid=e.get('frame_id')
        if not is_int(fid):
            continue
        kind=e.get('kind')
        rec=frames.setdefault(fid,{'enter':None,'leave':None,'enter_count':0,'leave_count':0})
        if kind in ENTER_KINDS:
            rec['enter']=e
            rec['enter_count']+=1
        elif kind in LEAVE_KINDS:
            rec['leave']=e
            rec['leave_count']+=1
    return frames

def is_handler_frame(rec):
    e=rec.get('enter') or rec.get('leave')
    return bool(e and e.get('kind')=='handler_enter')

def chain_frames(frames,fid):
    out=[]
    seen=set()
    while is_int(fid) and fid not in seen:
        seen.add(fid)
        rec=frames.get(fid)
        if not rec:
            break
        out.append(fid)
        e=rec.get('enter') or rec.get('leave')
        if not e:
            break
        p=e.get('parent_id')
        fid=p if is_int(p) else None
    return out

def snap_values(ev):
    cs=ev.get('ctx_snapshot')
    if not isinstance(cs,dict):
        return None,['snapshot_missing']
    vals=cs.get('values')
    if not isinstance(vals,dict):
        return None,['snapshot_values_missing']
    warnings=cs.get('warnings')
    if not isinstance(warnings,list):
        warnings=[]
    out={}
    for k in SNAP_KEYS:
        v=vals.get(k)
        if v is None:
            out[k]=None
        elif isinstance(v,bool) or not isinstance(v,int):
            out[k]=None
            warnings=warnings+[k+'_not_int']
        else:
            out[k]=(v&0xff) if SNAP_SIZE[k]==1 else (v&0xffffffff)
    return out,warnings

def collect_helpers(frames,root_id,ctx,tid,addon_pid,addon_run_id,enter_us,leave_us):
    out=[]
    errs=[]
    nested=0
    orphan=0
    root_rec=frames.get(root_id) or {}
    root_enter=root_rec.get('enter') or {}
    root_leave=root_rec.get('leave') or {}
    root_enter_seq=root_enter.get('recv_seq') if is_int(root_enter.get('recv_seq')) else None
    root_leave_seq=root_leave.get('recv_seq') if is_int(root_leave.get('recv_seq')) else None
    root_seq_ok=is_int(root_enter_seq) and is_int(root_leave_seq) and root_enter_seq<root_leave_seq
    if root_enter_seq is not None and root_leave_seq is not None and root_enter_seq>=root_leave_seq:
        errs.append('handler_interval_unbalanced')
    candidates=[]
    for fid,rec in frames.items():
        e=rec.get('enter')
        if not e or e.get('kind')!='helper_enter':
            continue
        ems=e.get('agent_ms')
        if not is_int(ems):
            continue
        eus=ems*1000
        if eus<enter_us-TOL_US or eus>leave_us+TOL_US:
            continue
        if parse_any_u32(e.get('ctx'))!=ctx:
            continue
        if parse_any_u32(e.get('thread_id'))!=tid:
            continue
        if e.get('pid')!=addon_pid or e.get('run_id')!=addon_run_id:
            errs.append('helper_stream_pin')
            continue
        seq=e.get('recv_seq')
        l=rec.get('leave')
        lseq=l.get('recv_seq') if isinstance(l,dict) else None
        ch=chain_frames(frames,fid)
        if root_id not in ch:
            if is_int(seq) and is_int(root_enter_seq) and seq<root_enter_seq:
                continue
            if is_int(seq) and is_int(root_leave_seq) and seq>root_leave_seq:
                continue
            if is_int(lseq) and is_int(root_enter_seq) and lseq<root_enter_seq:
                continue
            if is_int(lseq) and is_int(root_leave_seq) and lseq>root_leave_seq:
                continue
            other_handler=False
            for x in ch[1:]:
                xr=frames.get(x)
                if xr and is_handler_frame(xr):
                    other_handler=True
                    break
            if other_handler:
                continue
            orphan+=1
            continue
        for x in ch[1:]:
            if x==root_id:
                break
            xr=frames.get(x)
            if xr and is_handler_frame(xr):
                nested+=1
        if not l:
            errs.append('unclosed_helper')
            continue
        if rec.get('enter_count',0)!=1 or rec.get('leave_count',0)!=1:
            errs.append('duplicate_helper_frame')
            continue
        if l.get('kind')!='helper_leave':
            errs.append('helper_leave_kind')
            continue
        if l.get('pid')!=addon_pid or l.get('run_id')!=addon_run_id:
            errs.append('helper_leave_stream_pin')
            continue
        hook=e.get('hook')
        if hook not in HELPER_NAMES:
            errs.append('unsupported_helper_hook')
            continue
        args=e.get('args')
        if not isinstance(args,list):
            errs.append('helper_args_missing')
            continue
        uargs=[]
        bad=False
        for a in args:
            u=u32(a,'helper_arg',[])
            if u is None:
                bad=True
                break
            uargs.append(u)
        if bad:
            errs.append('helper_arg_invalid')
            continue
        ret=u32(l.get('retval'),'helper_retval',[])
        if ret is None:
            errs.append('helper_retval_invalid')
            continue
        en,_=snap_values(e)
        lv,_=snap_values(l)
        if en is None or lv is None:
            errs.append('helper_snapshot_missing')
            continue
        lc=parse_any_u32(l.get('ctx'))
        if lc is not None and lc!=ctx:
            errs.append('helper_leave_ctx_mismatch')
            continue
        if not root_seq_ok or not is_int(seq) or not is_int(lseq):
            errs.append('helper_recv_seq_missing' if root_seq_ok else 'handler_recv_seq_missing')
            continue
        if seq<=root_enter_seq or lseq>=root_leave_seq:
            errs.append('helper_root_interval_crossing')
            continue
        if lseq<=seq:
            errs.append('helper_interval_unbalanced')
            continue
        candidates.append({'fid':fid,'seq':seq,'lseq':lseq,'name':hook,'args':uargs,'retval':ret,'enter_snap':en,'exit_snap':lv,'captured_parent_id':e.get('parent_id'),'parent_fid':None,'parent_hook':None,'obj':None})
    if candidates:
        seen_enter={}
        seen_leave={}
        uniq=[]
        for c in candidates:
            if c['seq'] in seen_enter or c['lseq'] in seen_leave:
                errs.append('duplicate_helper_interval')
                continue
            seen_enter[c['seq']]=c['fid']
            seen_leave[c['lseq']]=c['fid']
            uniq.append(c)
        candidates=uniq
    candidates.sort(key=lambda c:(c['seq'],c['lseq'],c['fid']))
    stack=[]
    for c in candidates:
        while stack and c['seq']>=stack[-1]['lseq']:
            stack.pop()
        if stack:
            p=stack[-1]
            if c['seq']==p['seq'] or c['lseq']==p['lseq']:
                errs.append('ambiguous_helper_interval')
            elif c['lseq']>p['lseq']:
                errs.append('crossing_helper_interval')
            else:
                c['parent_fid']=p['fid']
                c['parent_hook']=p['name']
        else:
            c['parent_fid']=root_id
            c['parent_hook']=root_enter.get('hook')
        stack.append(c)
    for c in candidates:
        for hid,hrec in frames.items():
            if hid==root_id:
                continue
            he=hrec.get('enter')
            if not he or he.get('kind')!='handler_enter':
                continue
            hseq=he.get('recv_seq')
            if is_int(hseq) and hseq>c['seq'] and hseq<c['lseq']:
                nested+=1
    rec_by_fid={c['fid']:c for c in candidates}
    def obj_for(c):
        dp=c.get('parent_fid')
        dph=c.get('parent_hook') if dp!=root_id else None
        return {'seq':c['seq'],'name':c['name'],'args':c['args'],'ctx':ctx,'retval':c['retval'],'enter':c['enter_snap'],'exit':c['exit_snap'],'captured_parent_id':c.get('captured_parent_id'),'derived_parent_id':dp,'derived_helper_parent':dph,'nested_helpers':[]}
    for c in candidates:
        c['obj']=obj_for(c)
    top=[]
    for c in candidates:
        if c['parent_fid']==root_id:
            top.append(c['obj'])
        else:
            p=rec_by_fid.get(c['parent_fid'])
            if p is None:
                errs.append('ambiguous_helper_hierarchy')
            else:
                p['obj']['nested_helpers'].append(c['obj'])
    if candidates and not top:
        errs.append('ambiguous_helper_hierarchy')
    out=top
    out.sort(key=lambda h: h['seq'] if is_int(h['seq']) else 0)
    return out,errs,nested,orphan

def validate_helpers(op,ctx,helpers,arg,hsnap,g_obs,g_byte5):
    n=[h['name'] for h in helpers]
    if op==12:
        if not n or n[0]!='query4AD690':
            return ['first_helper_not_query']
        if helpers[0]['args']!=[arg]:
            return ['query_arg_mismatch']
        qret=helpers[0]['retval']&0xff
        idx=1
        if qret==0:
            if not g_obs:
                return ['global_config_unobserved']
            cfg=0 if g_byte5 is None else (g_byte5&0xff)
            if cfg!=0:
                if idx>=len(n) or n[idx]!='clear435A40':
                    return ['missing_clear435A40']
                idx+=1
                if idx>=len(n) or n[idx]!='set432690':
                    return ['missing_set432690_0']
                if helpers[idx]['args']!=[5,0]:
                    return ['set432690_args_0']
                idx+=1
                if idx!=len(n):
                    return ['extra_helper12']
                return []
        eff=helpers[0]['exit'].get('byte6459')
        if eff is None:
            eff=hsnap.get('byte6459')
        if eff is None:
            return ['byte6459_unobserved']
        if (eff&0xff)==0:
            if idx>=len(n) or n[idx]!='set432690':
                return ['missing_set432690_1']
            if helpers[idx]['args']!=[5,1]:
                return ['set432690_args_1']
            idx+=1
        if idx!=len(n):
            return ['extra_helper12']
        return []
    b4f9=hsnap.get('byte4F9')
    if b4f9 is None:
        return ['byte4F9_unobserved']
    idx=0
    if (b4f9&0xff)==0:
        if idx>=len(n) or n[idx]!='consume43F7F0':
            return ['missing_consume43F7F0']
        if helpers[idx]['args']!=[]:
            return ['consume_args']
        low=1 if (helpers[idx]['retval']&0xffffffff)==0 else 0
        idx+=1
    else:
        b4ba=hsnap.get('byte4BA')
        if b4ba is None:
            return ['byte4BA_unobserved']
        low=b4ba&0xff
    if idx>=len(n) or n[idx]!='advance4365D0':
        return ['missing_advance4365D0']
    full=((ctx&0xffffff00)|(low&0xff))&0xffffffff
    if helpers[idx]['args']!=[2,full]:
        return ['advance_args']
    advret=helpers[idx]['retval']&0xffffffff
    idx+=1
    if advret==0:
        if idx>=len(n) or n[idx]!='cleanup431970':
            return ['missing_cleanup431970']
        if helpers[idx]['args']!=[]:
            return ['cleanup_args']
        idx+=1
    if idx!=len(n):
        return ['extra_helper16']
    return []

def correlate(pre,post,frames,addon_base,main_base,addon_run_id,addon_pid,main_run_id,main_pid):
    errs=[]
    f=pre.get('fields')
    pf=post.get('fields')
    if not isinstance(f,dict) or not isinstance(pf,dict):
        return None,['fields_missing']
    cid=f.get('call_id')
    ctx=u32(f.get('record_ctx'),'record_ctx',errs)
    tid=u32(f.get('thread_id'),'thread_id',errs)
    pbase=u32(f.get('param_base'),'param_base',errs)
    pcount=u32(f.get('param_count'),'param_count',errs)
    pre_us=pre.get('time_us')
    post_us=post.get('time_us')
    if not is_int(pre_us):
        errs.append('pre_time_missing')
    if not is_int(post_us):
        errs.append('post_time_missing')
    if pre.get('clock')!='Date.now_ms':
        errs.append('main_clock')
    if post.get('clock')!='Date.now_ms':
        errs.append('post_clock')
    if pre.get('pid')!=main_pid:
        errs.append('main_pre_pid_pin')
    if post.get('pid')!=main_pid:
        errs.append('main_post_pid_pin')
    if pre.get('run_id')!=main_run_id:
        errs.append('main_pre_run_pin')
    if post.get('run_id')!=main_run_id:
        errs.append('main_post_run_pin')
    if pre.get('pid')!=post.get('pid'):
        errs.append('pid_mismatch')
    if pre.get('run_id')!=post.get('run_id'):
        errs.append('run_mismatch')
    if pf.get('pair_ok') is not True:
        errs.append('pair_ok_not_true')
    actual=u32(pf.get('actual_eax'),'actual_eax',errs)
    pctx=opt_u32(pf.get('record_ctx'),'post_record_ctx',errs)
    ptid=opt_u32(pf.get('thread_id'),'post_thread_id',errs)
    if pctx is not None and ctx is not None and pctx!=ctx:
        errs.append('post_ctx_mismatch')
    if ptid is not None and tid is not None and ptid!=tid:
        errs.append('post_tid_mismatch')
    opraw=parse_any_u32(f.get('opcode'))
    hva=parse_any_u32(f.get('handler_address'))
    hop=resolve_handler_op(hva,(addon_base,main_base)) if hva is not None else None
    op=opraw if opraw in (12,16) else hop
    if op not in (12,16):
        return None,['not_high_12_16']
    if hop is not None and hop!=op:
        errs.append('handler_opcode_mismatch')
    arg=0
    if op==12:
        if pcount is None or pcount<1:
            errs.append('param_count12')
        rows=f.get('param_rows')
        if not isinstance(rows,list) or not rows:
            errs.append('param_rows12_missing')
        else:
            row=rows[0]
            if not isinstance(row,dict):
                errs.append('param_row0_not_dict')
            else:
                re=row.get('read_errors')
                if re is None:
                    re=[]
                if not isinstance(re,list):
                    errs.append('param_row0_read_errors')
                elif re:
                    errs.append('param_word1_read_error')
                arg=u32(row.get('word1'),'param_word1',errs)
    else:
        if pcount!=0:
            errs.append('param_count16_nonzero')
        arg=0
    if errs:
        return None,errs
    expected_hook=HANDLER_HOOK[op]
    unclosed=0
    cands=[]
    for fid,rec in frames.items():
        e=rec.get('enter')
        if not e or e.get('kind')!='handler_enter':
            continue
        if e.get('hook')!=expected_hook:
            continue
        if e.get('pid')!=addon_pid or e.get('run_id')!=addon_run_id:
            continue
        if parse_any_u32(e.get('thread_id'))!=tid:
            continue
        if parse_any_u32(e.get('ctx'))!=ctx:
            continue
        l=rec.get('leave')
        if rec.get('enter_count',0)!=1 or rec.get('leave_count',0)!=1 or not l:
            unclosed+=1
            continue
        if l.get('kind')!='handler_leave':
            continue
        if l.get('pid')!=addon_pid or l.get('run_id')!=addon_run_id:
            unclosed+=1
            continue
        ems=e.get('agent_ms')
        lms=l.get('agent_ms')
        if not is_int(ems) or not is_int(lms):
            continue
        eus=ems*1000
        lus=lms*1000
        if pre_us>eus+TOL_US:
            continue
        if lus>post_us+TOL_US:
            continue
        if eus>lus:
            continue
        cands.append((fid,rec,e,l,eus,lus))
    if not cands:
        return None,['unclosed_handler'] if unclosed else ['no_closed_handler_in_window']
    if len(cands)>1:
        return None,['ambiguous_handler_window']
    fid,rec,e,l,eus,lus=cands[0]
    hargs=e.get('args')
    if not isinstance(hargs,list) or not hargs:
        return None,['handler_args_missing']
    hpb=u32(hargs[0],'handler_arg0',[])
    if hpb!=pbase:
        return None,['handler_param_base_mismatch']
    hret=u32(l.get('retval'),'handler_retval',[])
    if hret is None:
        return None,['handler_retval_invalid']
    if hret!=actual:
        return None,['handler_retval_mismatch']
    hsnap,_=snap_values(e)
    lsnap,_=snap_values(l)
    if hsnap is None or lsnap is None:
        return None,['handler_snapshot_missing']
    if op==12:
        if lsnap.get('field488') is None or lsnap.get('byte4F6') is None:
            return None,['final_capture_unobserved']
    else:
        if lsnap.get('byte4F9') is None or lsnap.get('byte4BA') is None:
            return None,['final_capture_unobserved']
    gl=l.get('global_snapshot')
    ge=e.get('global_snapshot')
    g={}
    if isinstance(gl,dict) and gl.get('observed'):
        g=gl
    elif isinstance(ge,dict) and ge.get('observed'):
        g=ge
    elif isinstance(gl,dict):
        g=gl
    elif isinstance(ge,dict):
        g=ge
    g_obs=bool(g.get('observed')) if isinstance(g,dict) else False
    g_actual=bool(g.get('actual_read')) if isinstance(g,dict) else False
    if not g_obs:
        g_actual=False
    g_ptr=None
    g_byte5=None
    if g_obs:
        g_ptr=opt_u32(g.get('pointer'),'global_pointer',[])
        g_byte5=u8(g.get('byte5'),'global_byte5',[])
        if g_ptr is None or g_byte5 is None:
            return None,['global_snapshot_invalid']
    g_warning=g.get('warning') if isinstance(g,dict) else None
    helpers,herrs,nested,orphan=collect_helpers(frames,fid,ctx,tid,addon_pid,addon_run_id,eus,lus)
    if herrs:
        return None,herrs
    if nested:
        return None,['nested_handler_inside_helper']
    if orphan:
        return None,['orphan_helper_same_ctx']
    if not helpers:
        return None,['no_helpers']
    verrs=validate_helpers(op,ctx,helpers,arg,hsnap,g_obs,g_byte5)
    if verrs:
        return None,verrs
    final_check={}
    for k in SNAP_KEYS:
        v=lsnap.get(k)
        if v is not None:
            final_check[k]=v
    if op==12:
        sig=[op,hret,helpers[0]['retval']&0xff]+[h['name'] for h in helpers]
    else:
        sig=[op,hret,hsnap.get('byte4F9'),hsnap.get('byte4BA')]+[h['name'] for h in helpers]
    requires_global=bool(op==12 and helpers and ((helpers[0]['retval']&0xff)==0))
    case={'id':'pending','opcode':op,'handler':HANDLERS[op],'ctx':ctx,'param_base':pbase,'param_count':pcount,'arg':arg,'expected_handler_retval':hret,'handler_enter_snapshot':hsnap,'final_check':final_check,'requires_global_config':requires_global,'global':{'observed':g_obs,'actual_read':g_actual,'pointer':g_ptr,'byte5':g_byte5,'warning':g_warning,'assumption':None},'helpers':helpers,'signature':sig,'scope':'adapter_invoke_direct','source':{'pid':pre.get('pid'),'run_id':pre.get('run_id'),'call_id':cid,'thread_id':tid,'ts_us':pre_us,'post_ts_us':post_us,'cursor':f.get('cursor'),'pre_cursor':f.get('pre_cursor'),'param_base':pbase,'expected_base':addon_base if addon_base is not None else main_base,'clock':pre.get('clock')}}
    return case,[]

def select_cases(cases,max_cases):
    if max_cases<1:
        return []
    groups={}
    for c in cases:
        groups.setdefault(tuple(c['signature']),[]).append(c)
    keys=sorted(groups.keys(),key=lambda k:(k[0],str(k)))
    sel=[]
    i=0
    while len(sel)<max_cases:
        progressed=False
        for _ in range(len(keys)):
            k=keys[i%len(keys)]
            i+=1
            if groups[k]:
                sel.append(groups[k].pop(0))
                progressed=True
                if len(sel)>=max_cases:
                    break
        if not progressed:
            break
    ops=sorted({c['opcode'] for c in cases})
    if len(ops)>1 and len(sel)>=len(ops):
        for op in ops:
            if not any(c['opcode']==op for c in sel):
                for k in keys:
                    idx=next((j for j,c in enumerate(groups[k]) if c['opcode']==op),None)
                    if idx is not None:
                        sel[-1]=groups[k].pop(idx)
                        break
    sel.sort(key=lambda c:(c['source']['ts_us'] if is_int(c['source']['ts_us']) else 0,c['source']['call_id'] if is_int(c['source']['call_id']) else 0))
    return sel

def compute_unobserved(cases):
    fields={k:0 for k in SNAP_KEYS}
    final_missing={k:0 for k in SNAP_KEYS}
    global_false=0
    for c in cases:
        if not c['global']['observed']:
            global_false+=1
        for k in SNAP_KEYS:
            if c['handler_enter_snapshot'].get(k) is None:
                fields[k]+=1
            if c['final_check'].get(k) is None:
                final_missing[k]+=1
    return {'handler_enter_missing':fields,'final_check_missing':final_missing,'global_observed_false':global_false}

def run_pipeline(addon_dir,main_dir,out_dir,max_cases,allow_live_prefix):
    out=ensure_fresh(out_dir)
    addon_dir=Path(addon_dir)
    main_dir=Path(main_dir)
    addon_paths=discover_addon_files(addon_dir)
    main_paths=discover_main_files(main_dir)
    ready_addon_path=addon_dir/'ready.json'
    ready_main_path=main_dir/'ready.json'
    summary_addon_path=addon_dir/'summary.json'
    summary_main_path=main_dir/'summary.json'
    all_paths=list(addon_paths)+list(main_paths)
    sizes={}
    for p in all_paths:
        try:
            sizes[p]=p.stat().st_size
        except Exception:
            sizes[p]=0
    ready_sizes={}
    for p in (ready_addon_path,ready_main_path):
        try:
            ready_sizes[p]=p.stat().st_size if p.exists() else 0
        except Exception:
            ready_sizes[p]=0
    summary_sizes={}
    for p in (summary_addon_path,summary_main_path):
        try:
            summary_sizes[p]=p.stat().st_size if p.exists() else 0
        except Exception:
            summary_sizes[p]=0
    addon_ready,addon_ready_meta=read_json_snapshot(ready_addon_path,ready_sizes.get(ready_addon_path,0))
    main_ready,main_ready_meta=read_json_snapshot(ready_main_path,ready_sizes.get(ready_main_path,0))
    addon_summary,addon_summary_meta=read_json_snapshot(summary_addon_path,summary_sizes.get(summary_addon_path,0))
    main_summary,main_summary_meta=read_json_snapshot(summary_main_path,summary_sizes.get(summary_main_path,0))
    addon_summary_info=extract_capture_summary(addon_summary,addon_summary_meta)
    main_summary_info=extract_capture_summary(main_summary,main_summary_meta)
    ready_check=validate_ready_pair(addon_ready,main_ready)
    addon_events,addon_notes=load_addon_events(addon_paths,sizes,addon_ready,allow_live_prefix,addon_summary_info)
    addon_range=compute_addon_range(addon_events)
    frames=frame_index(addon_events)
    bases=(ready_check.get('addon_base'),ready_check.get('main_base'))
    pairs,main_notes,extra_unresolved=load_main_pairs(main_paths,sizes,main_ready,addon_range,bases,allow_live_prefix,main_summary_info)
    eligible=[]
    unresolved=list(extra_unresolved)
    capture_fatal=(not ready_check.get('ok')) or addon_notes.get('fatal') or main_notes.get('fatal')
    if not capture_fatal:
        for pre,post in pairs:
            c,errs=correlate(pre,post,frames,ready_check.get('addon_base'),ready_check.get('main_base'),ready_check.get('addon_run_id'),ready_check.get('addon_pid'),ready_check.get('main_run_id'),ready_check.get('main_pid'))
            if c is not None:
                eligible.append(c)
            else:
                f=pre.get('fields') or {}
                unresolved.append({'call_id':f.get('call_id'),'reason':';'.join(errs) if errs else 'unresolved','pid':pre.get('pid'),'run_id':pre.get('run_id'),'time_us':pre.get('time_us')})
    selected=[]
    status='failure'
    if not capture_fatal:
        selected=select_cases(eligible,max_cases)
        for i,c in enumerate(selected):
            c['id']='rt_obs_%04d' % (i+1)
        status='ok' if selected else 'failure'
    case_ids=[c['id'] for c in selected]
    reasons={}
    for u in unresolved:
        r=u.get('reason','unresolved')
        reasons[r]=reasons.get(r,0)+1
    unobserved=compute_unobserved(eligible)
    prefix_only=bool(addon_notes.get('prefix_only') or main_notes.get('prefix_only'))
    summary_incomplete=bool(addon_notes.get('source_incomplete') or main_notes.get('source_incomplete'))
    syntactically_complete_jsonl=bool(addon_notes.get('syntactically_complete_jsonl') and main_notes.get('syntactically_complete_jsonl'))
    bounded_closed_frames_only=bool(prefix_only or summary_incomplete or not syntactically_complete_jsonl)
    limitations=['adapter.invoke replayed directly; outer high-dispatch fields are not reconstructed','helper bodies are recorded numeric field-effect replays, not implementation proof','nested handler inside helper and recursive handler cases are retained unresolved','global config byte is used only when observed; unobserved global snapshots are never relabeled as actual reads','no route/render/audio/whole-route proof','fullscene is never claimed; at most syntactically_complete_jsonl is reported','summary-derived pending/dropped/integrity/source pins are exposed but are not completion proof']
    if summary_incomplete:
        limitations.append('source summary reports incomplete capture; only bounded closed frames are eligible when --allow-live-prefix is set')
    if prefix_only:
        limitations.append('capture is a live prefix, not fullscene evidence')
    summary={'tool':'r_text_observed_fixture_emit.py','mode':'observed-source-correlated','status':status,'eligible':len(eligible),'selected':len(selected),'unresolved':len(unresolved),'reasons':reasons,'case_ids':case_ids,'opcodes':sorted({c['opcode'] for c in selected}),'eligible_opcodes':sorted({c['opcode'] for c in eligible}),'addon_run_id':ready_check.get('addon_run_id'),'main_run_id':ready_check.get('main_run_id'),'run_id_policy':'stream-specific; never compared for equality','time_policy':{'chronology':'agent_ms','receipt_diagnostic':'host_ms','main_clock':'Date.now_ms','quantization_us':TOL_US},'capture':{'addon':addon_notes,'main':main_notes,'addon_ready':addon_ready_meta,'main_ready':main_ready_meta,'addon_summary':addon_summary_info,'main_summary':main_summary_info,'ready_check':ready_check,'prefix_only':prefix_only,'summary_incomplete':summary_incomplete,'syntactically_complete_jsonl':syntactically_complete_jsonl,'bounded_closed_frames_only':bounded_closed_frames_only,'allow_live_prefix':bool(allow_live_prefix),'capture_fatal':capture_fatal},'unobserved':unobserved,'limitations':limitations,'not_proof':['original helper implementation','glyph/render/audio/whole-route behavior','outer high dispatch','unobserved memory fields','actual game access when global snapshot observed is false']}
    meta={'version':1,'scope':'adapter_invoke_direct','case_count':len(selected),'source_correlation':'finite_observed','limitations':limitations}
    lines=['// r_text_observed_fixture data: source-correlated adapter replays','global.RTOCases = [']
    if selected:
        for i,c in enumerate(selected):
            lines.append(' '+tjs_val(c)+(',' if i<len(selected)-1 else ''))
        lines.append('];')
    else:
        lines[-1]='global.RTOCases = [];'
    lines.append('global.RTOMeta = '+tjs_val(meta)+';')
    (out/'observed-data.tjs').write_text(chr(10).join(lines)+chr(10),encoding='utf-8')
    write_json(out/'case_ids.json',case_ids)
    write_json(out/'summary.json',summary)
    return summary

ST_ADDON_RUN='11111111-1111-4111-8111-111111111111'
ST_MAIN_RUN='native-20261019-0001'
ST_PID=4242
ST_CREATION=134373315703766228
ST_SHA='a'*64
ST_AGENT_SHA='c'*64
ST_BASE=0x140000000
ST_IMAGE='E:/_game_ascii/oretubar.exe'

def ssnap(vals):
    d={k:None for k in SNAP_KEYS}
    d.update(vals)
    return {'values':d,'warnings':[]}

def aev(seq,kind,hook,fid,parent,args,retval,agent_ms,ctx,snap,host_ms=None,global_snap=None,run_id=ST_ADDON_RUN,pid=ST_PID):
    if host_ms is None:
        host_ms=agent_ms
    e={'recv_seq':seq,'pid':pid,'run_id':run_id,'host_ms':host_ms,'agent_ms':agent_ms,'kind':kind,'hook':hook,'hook_id':0,'frame_id':fid,'parent_id':parent,'thread_id':7,'ctx':ctx,'args':args,'ctx_snapshot':snap}
    if kind.endswith('_leave'):
        e['retval']=retval
    if global_snap is not None:
        e['global_snapshot']=global_snap
    return e

def mev(kind,seq,fields,time_us,run_id=ST_MAIN_RUN,pid=ST_PID,clock='Date.now_ms'):
    return {'kind':kind,'seq':seq,'pid':pid,'run_id':run_id,'tid':fields.get('thread_id'),'ts_us':time_us,'clock':clock,'fields':fields}

def actual_handler(op):
    va=HANDLERS[op]
    return (ST_BASE+(va-IMAGE_BASE))&0xffffffff

def make_valid12():
    ctx,pbase,arg=0x30002100,0x30002200,0x12345678
    base={'field488':0x11111111,'byte4F6':0x7e,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    q_enter=dict(base)
    q_enter['field488']=arg
    q_exit=dict(q_enter)
    set_enter=dict(q_exit)
    set_enter['byte4F6']=1
    set_exit=dict(set_enter)
    h_leave=dict(set_exit)
    addon=[aev(0,'handler_enter','handler12',1,None,[pbase],None,1001,ctx,ssnap(base)),aev(1,'helper_enter','query4AD690',2,1,[arg],None,1002,ctx,ssnap(q_enter)),aev(2,'helper_leave','query4AD690',2,1,[arg],1,1002,ctx,ssnap(q_exit)),aev(3,'helper_enter','set432690',3,1,[5,1],None,1003,ctx,ssnap(set_enter)),aev(4,'helper_leave','set432690',3,1,[5,1],0,1003,ctx,ssnap(set_exit)),aev(5,'handler_leave','handler12',1,None,[pbase],0,1004,ctx,ssnap(h_leave),global_snap={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'})]
    main=[mev('record_high_commit_pre',0,{'call_id':1,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(12),'opcode':12,'param_base':pbase,'param_count':1,'param_rows':[{'index':0,'word0':0,'word1':arg,'word2':0,'read_errors':[]}],'cursor':0x1000,'pre_cursor':0,'scope_provenance':'selftest'},1000000),mev('record_high_commit_post',1,{'call_id':1,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1004000)]
    return addon,main

def make_valid16():
    ctx,pbase=0x30002100,0x30002200
    base={'field488':0,'byte4F6':0,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    consume_enter=dict(base)
    consume_exit=dict(base)
    consume_exit['d755c']=0x33333333
    advance_enter=dict(consume_exit)
    advance_exit=dict(advance_enter)
    cleanup_enter=dict(advance_exit)
    cleanup_exit=dict(cleanup_enter)
    h_leave=dict(cleanup_exit)
    full=(ctx&0xffffff00)|1
    addon=[aev(0,'handler_enter','handler16',1,None,[pbase],None,1001,ctx,ssnap(base)),aev(1,'helper_enter','consume43F7F0',2,1,[],None,1002,ctx,ssnap(consume_enter)),aev(2,'helper_leave','consume43F7F0',2,1,[],0,1002,ctx,ssnap(consume_exit)),aev(3,'helper_enter','advance4365D0',3,1,[2,full],None,1003,ctx,ssnap(advance_enter)),aev(4,'helper_leave','advance4365D0',3,1,[2,full],0,1003,ctx,ssnap(advance_exit)),aev(5,'helper_enter','cleanup431970',4,1,[],None,1004,ctx,ssnap(cleanup_enter)),aev(6,'helper_leave','cleanup431970',4,1,[],0,1004,ctx,ssnap(cleanup_exit)),aev(7,'handler_leave','handler16',1,None,[pbase],0,1005,ctx,ssnap(h_leave),global_snap={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'})]
    main=[mev('record_high_commit_pre',0,{'call_id':2,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(16),'opcode':16,'param_base':pbase,'param_count':0,'param_rows':[],'cursor':0x1001,'pre_cursor':0,'scope_provenance':'selftest'},1000000),mev('record_high_commit_post',1,{'call_id':2,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1005000)]
    return addon,main

def make_nested_advance_set():
    ctx,pbase=0x30002100,0x30002200
    base={'field488':0,'byte4F6':0,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    consume_enter=dict(base)
    consume_exit=dict(base)
    consume_exit['d755c']=0x33333333
    advance_enter=dict(consume_exit)
    set_enter=dict(advance_enter)
    set_exit=dict(set_enter)
    set_exit['byte4F6']=1
    advance_exit=dict(set_exit)
    cleanup_enter=dict(advance_exit)
    cleanup_exit=dict(cleanup_enter)
    h_leave=dict(cleanup_exit)
    full=(ctx&0xffffff00)|1
    addon=[aev(0,'handler_enter','handler16',1,None,[pbase],None,1001,ctx,ssnap(base)),aev(1,'helper_enter','consume43F7F0',2,1,[],None,1001,ctx,ssnap(consume_enter)),aev(2,'helper_leave','consume43F7F0',2,1,[],0,1001,ctx,ssnap(consume_exit)),aev(3,'helper_enter','advance4365D0',3,1,[2,full],None,1001,ctx,ssnap(advance_enter)),aev(4,'helper_enter','set432690',4,1,[5,1],None,1001,ctx,ssnap(set_enter)),aev(5,'helper_leave','set432690',4,1,[5,1],0,1001,ctx,ssnap(set_exit)),aev(6,'helper_leave','advance4365D0',3,1,[2,full],0,1001,ctx,ssnap(advance_exit)),aev(7,'helper_enter','cleanup431970',5,1,[],None,1001,ctx,ssnap(cleanup_enter)),aev(8,'helper_leave','cleanup431970',5,1,[],0,1001,ctx,ssnap(cleanup_exit)),aev(9,'handler_leave','handler16',1,None,[pbase],0,1001,ctx,ssnap(h_leave),global_snap={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'})]
    main=[mev('record_high_commit_pre',0,{'call_id':3,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(16),'opcode':16,'param_base':pbase,'param_count':0,'param_rows':[],'cursor':0x1002,'pre_cursor':0,'scope_provenance':'selftest'},1001000),mev('record_high_commit_post',1,{'call_id':3,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1001000)]
    return addon,main

def make_nested_crossing():
    ctx,pbase=0x30002100,0x30002200
    base={'field488':0,'byte4F6':0,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    consume_enter=dict(base)
    consume_exit=dict(base)
    consume_exit['d755c']=0x33333333
    advance_enter=dict(consume_exit)
    set_enter=dict(advance_enter)
    set_exit=dict(set_enter)
    set_exit['byte4F6']=1
    advance_exit=dict(set_exit)
    cleanup_enter=dict(advance_exit)
    cleanup_exit=dict(cleanup_enter)
    h_leave=dict(cleanup_exit)
    full=(ctx&0xffffff00)|1
    addon=[aev(0,'handler_enter','handler16',1,None,[pbase],None,1001,ctx,ssnap(base)),aev(1,'helper_enter','consume43F7F0',2,1,[],None,1001,ctx,ssnap(consume_enter)),aev(2,'helper_leave','consume43F7F0',2,1,[],0,1001,ctx,ssnap(consume_exit)),aev(3,'helper_enter','advance4365D0',3,1,[2,full],None,1001,ctx,ssnap(advance_enter)),aev(4,'helper_enter','set432690',4,1,[5,1],None,1001,ctx,ssnap(set_enter)),aev(5,'helper_leave','advance4365D0',3,1,[2,full],0,1001,ctx,ssnap(advance_exit)),aev(6,'helper_leave','set432690',4,1,[5,1],0,1001,ctx,ssnap(set_exit)),aev(7,'helper_enter','cleanup431970',5,1,[],None,1001,ctx,ssnap(cleanup_enter)),aev(8,'helper_leave','cleanup431970',5,1,[],0,1001,ctx,ssnap(cleanup_exit)),aev(9,'handler_leave','handler16',1,None,[pbase],0,1001,ctx,ssnap(h_leave),global_snap={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'})]
    main=[mev('record_high_commit_pre',0,{'call_id':4,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(16),'opcode':16,'param_base':pbase,'param_count':0,'param_rows':[],'cursor':0x1003,'pre_cursor':0,'scope_provenance':'selftest'},1001000),mev('record_high_commit_post',1,{'call_id':4,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1001000)]
    return addon,main

def make_nested_unclosed():
    ctx,pbase=0x30002100,0x30002200
    base={'field488':0,'byte4F6':0,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    consume_enter=dict(base)
    consume_exit=dict(base)
    consume_exit['d755c']=0x33333333
    advance_enter=dict(consume_exit)
    set_enter=dict(advance_enter)
    set_exit=dict(set_enter)
    set_exit['byte4F6']=1
    advance_exit=dict(set_exit)
    cleanup_enter=dict(advance_exit)
    cleanup_exit=dict(cleanup_enter)
    h_leave=dict(cleanup_exit)
    full=(ctx&0xffffff00)|1
    addon=[aev(0,'handler_enter','handler16',1,None,[pbase],None,1001,ctx,ssnap(base)),aev(1,'helper_enter','consume43F7F0',2,1,[],None,1001,ctx,ssnap(consume_enter)),aev(2,'helper_leave','consume43F7F0',2,1,[],0,1001,ctx,ssnap(consume_exit)),aev(3,'helper_enter','advance4365D0',3,1,[2,full],None,1001,ctx,ssnap(advance_enter)),aev(4,'helper_enter','set432690',4,1,[5,1],None,1001,ctx,ssnap(set_enter)),aev(5,'helper_leave','advance4365D0',3,1,[2,full],0,1001,ctx,ssnap(advance_exit)),aev(6,'helper_enter','cleanup431970',5,1,[],None,1001,ctx,ssnap(cleanup_enter)),aev(7,'helper_leave','cleanup431970',5,1,[],0,1001,ctx,ssnap(cleanup_exit)),aev(8,'handler_leave','handler16',1,None,[pbase],0,1001,ctx,ssnap(h_leave),global_snap={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'})]
    main=[mev('record_high_commit_pre',0,{'call_id':5,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(16),'opcode':16,'param_base':pbase,'param_count':0,'param_rows':[],'cursor':0x1004,'pre_cursor':0,'scope_provenance':'selftest'},1001000),mev('record_high_commit_post',1,{'call_id':5,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1001000)]
    return addon,main

def make_adjacent_same_ms():
    ctx,pbase,arg=0x30002100,0x30002200,0x12345678
    base12={'field488':0x11111111,'byte4F6':0x7e,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    q_enter=dict(base12)
    q_enter['field488']=arg
    q_exit=dict(q_enter)
    set_enter=dict(q_exit)
    set_enter['byte4F6']=1
    set_exit=dict(set_enter)
    h12_leave=dict(set_exit)
    base16={'field488':0,'byte4F6':0,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    consume_enter=dict(base16)
    consume_exit=dict(base16)
    consume_exit['d755c']=0x33333333
    advance_enter=dict(consume_exit)
    advance_exit=dict(advance_enter)
    cleanup_enter=dict(advance_exit)
    cleanup_exit=dict(cleanup_enter)
    h16_leave=dict(cleanup_exit)
    full=(ctx&0xffffff00)|1
    glob={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'}
    addon=[aev(0,'handler_enter','handler12',1,None,[pbase],None,1001,ctx,ssnap(base12)),aev(1,'handler_enter','handler16',10,None,[pbase],None,1001,ctx,ssnap(base16)),aev(2,'helper_enter','query4AD690',2,1,[arg],None,1001,ctx,ssnap(q_enter)),aev(3,'helper_enter','consume43F7F0',11,10,[],None,1001,ctx,ssnap(consume_enter)),aev(4,'helper_leave','query4AD690',2,1,[arg],1,1001,ctx,ssnap(q_exit)),aev(5,'helper_leave','consume43F7F0',11,10,[],0,1001,ctx,ssnap(consume_exit)),aev(6,'helper_enter','set432690',3,1,[5,1],None,1001,ctx,ssnap(set_enter)),aev(7,'helper_enter','advance4365D0',12,10,[2,full],None,1001,ctx,ssnap(advance_enter)),aev(8,'helper_leave','set432690',3,1,[5,1],0,1001,ctx,ssnap(set_exit)),aev(9,'helper_leave','advance4365D0',12,10,[2,full],0,1001,ctx,ssnap(advance_exit)),aev(10,'helper_enter','cleanup431970',13,10,[],None,1001,ctx,ssnap(cleanup_enter)),aev(11,'handler_leave','handler12',1,None,[pbase],0,1001,ctx,ssnap(h12_leave),global_snap=glob),aev(12,'helper_leave','cleanup431970',13,10,[],0,1001,ctx,ssnap(cleanup_exit)),aev(13,'handler_leave','handler16',10,None,[pbase],0,1001,ctx,ssnap(h16_leave),global_snap=glob)]
    main=[mev('record_high_commit_pre',0,{'call_id':1,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(12),'opcode':12,'param_base':pbase,'param_count':1,'param_rows':[{'index':0,'word0':0,'word1':arg,'word2':0,'read_errors':[]}],'cursor':0x1000,'pre_cursor':0,'scope_provenance':'selftest'},1000000),mev('record_high_commit_pre',1,{'call_id':2,'thread_id':7,'record_ctx':ctx,'handler_address':actual_handler(16),'opcode':16,'param_base':pbase,'param_count':0,'param_rows':[],'cursor':0x1001,'pre_cursor':0,'scope_provenance':'selftest'},1000000),mev('record_high_commit_post',2,{'call_id':1,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1002000),mev('record_high_commit_post',3,{'call_id':2,'thread_id':7,'record_ctx':ctx,'actual_eax':0,'pair_ok':True},1002000)]
    return addon,main

def make_other_handler_pending():
    addon,main=make_adjacent_same_ms()
    addon=[e for e in addon if not (e.get('kind')=='handler_leave' and e.get('frame_id')==10)]
    return addon,main

def make_true_orphan():
    addon,main=make_valid12()
    ctx=0x30002100
    arg=0x12345678
    snap=ssnap({'field488':arg,'byte4F6':0x7e,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222})
    orphan=[aev(0,'helper_enter','query4AD690',99,999,[arg],None,1002,ctx,snap),aev(0,'helper_leave','query4AD690',99,999,[arg],1,1002,ctx,snap)]
    events=addon[:1]+orphan+addon[1:]
    for i,e in enumerate(events):
        e['recv_seq']=i
    return events,main

def make_mismatch():
    addon,main=make_valid12()
    main[1]['fields']['actual_eax']=1
    return addon,main

def make_ambiguous():
    addon,main=make_valid12()
    ctx,pbase=0x30002100,0x30002200
    base={'field488':0x11111111,'byte4F6':0x7e,'byte4F9':0,'byte4BA':0,'byte6459':0,'d434':0,'d6548':0,'d7558':0,'d755c':0x22222222}
    addon.extend([aev(10,'handler_enter','handler12',10,None,[pbase],None,1001,ctx,ssnap(base)),aev(11,'handler_leave','handler12',10,None,[pbase],0,1004,ctx,ssnap(base),global_snap={'snapshot':True,'observed':False,'actual_read':False,'pointer':None,'byte5':None,'warning':'selftest_unobserved'})])
    return addon,main

def make_pending():
    addon,main=make_valid12()
    addon=[e for e in addon if not (e.get('kind')=='handler_leave' and e.get('frame_id')==1)]
    return addon,main

def make_nullread():
    addon,main=make_valid12()
    main[0]['fields']['param_rows'][0]['word1']=None
    main[0]['fields']['param_rows'][0]['read_errors']=['word1_unreadable']
    return addon,main

def make_zero_eligible():
    addon,_=make_valid12()
    return addon,[]

def make_host_delay():
    addon,main=make_valid12()
    for e in addon:
        e['host_ms']=e['agent_ms']+5000
    return addon,main

def make_irrelevant_pre():
    addon,main=make_valid12()
    f=dict(main[0]['fields'])
    f['call_id']=99
    extra1=mev('record_high_commit_pre_extra',99,f,999000)
    extra2=mev('foo_pre',100,f,999000)
    extra3=mev('record_high_commit_post_extra',101,{'call_id':99,'thread_id':7,'record_ctx':f['record_ctx'],'actual_eax':0,'pair_ok':True},999500)
    return addon,[extra1,extra2,extra3]+main

def make_pid_mismatch():
    addon,main=make_valid12()
    return addon,main,None,main_ready_obj(pid=ST_PID+1)

def make_time_mismatch():
    addon,main=make_valid12()
    return addon,main,None,main_ready_obj(creation=ST_CREATION+1)

def make_sha_mismatch():
    addon,main=make_valid12()
    return addon,main,None,main_ready_obj(sha='b'*64)

def default_guard_checks():
    return {'pid_creation_time':True,'image_basename':True,'image_under_allowed_root':True,'image_sha256':True,'out_fresh_workspace':True,'no_temp_files':True}

def hook_records():
    out=[]
    for i,n in enumerate(REQUIRED_HOOKS):
        kind='handler' if n.startswith('handler') else 'helper'
        out.append({'name':n,'id':i,'kind':kind,'ok':True,'address':hex(ST_BASE+i*0x1000),'rva':hex(0x400000+i*0x1000),'va':hex(0x400000+i*0x1000)})
    return out

def addon_ready_obj(run_id=ST_ADDON_RUN,pid=ST_PID,creation=ST_CREATION,sha=ST_SHA,base=ST_BASE,ready=None,hooks=None,guard_checks=None):
    doc={'schema':ADDON_READY_SCHEMA,'run_id':run_id,'pid':pid,'creation_time':creation,'expected_creation_time':creation,'workspace_root':'E:/workspace','image_path':ST_IMAGE,'image_sha256':sha,'image_root':'E:/_game_ascii','agent_sha256':ST_AGENT_SHA,'frida_version':'16.0.0','frida_path':None,'required_hooks':list(REQUIRED_HOOKS),'hooks':hook_records() if hooks is None else hooks,'base':hex(base) if isinstance(base,int) else base,'guard':{'checks':default_guard_checks() if guard_checks is None else guard_checks},'audit':{'native_process_kill':False,'target_memory_write':False,'ui_or_input':False,'network_or_download':False,'pe_patch_by_host':False},'note':'numeric-only live values; memory read-only; no target writes'}
    if ready is not None:
        doc['ready']=ready
    return doc

def main_ready_obj(run_id=ST_MAIN_RUN,pid=ST_PID,creation=ST_CREATION,sha=ST_SHA,base=ST_BASE):
    return {'ready':True,'base':hex(base),'run_id':run_id,'pid':pid,'creation_time':creation,'pin':{'exe_sha256':sha,'creation_time':creation,'pid':pid}}

def make_addon_missing_hook():
    hs=hook_records()
    hs=[h for h in hs if h['name']!='cleanup431970']
    return addon_ready_obj(hooks=hs)

def make_addon_hook_not_ok():
    hs=hook_records()
    for h in hs:
        if h['name']=='handler16':
            h['ok']=False
    return addon_ready_obj(hooks=hs)

def make_addon_ready_false():
    return addon_ready_obj(ready=False)

def make_addon_guard_false():
    gc=default_guard_checks()
    gc['image_sha256']=False
    return addon_ready_obj(guard_checks=gc)

def write_addon(d,events,ready=None):
    d=Path(d)
    d.mkdir(parents=True,exist_ok=True)
    with (d/'events-0.jsonl').open('w',encoding='utf-8') as f:
        for e in events:
            f.write(json.dumps(e,separators=(',',':'))+chr(10))
    write_json(d/'ready.json',ready if ready is not None else addon_ready_obj())

def write_main(d,events,ready=None,trailing=None):
    d=Path(d)
    (d/'events').mkdir(parents=True,exist_ok=True)
    p=d/'events'/'events-0.jsonl'
    with p.open('wb') as f:
        for e in events:
            f.write(json.dumps(e,separators=(',',':')).encode('utf-8')+NL)
        if trailing:
            f.write(trailing)
    write_json(d/'ready.json',ready if ready is not None else main_ready_obj())

def self_test(out_dir,max_cases):
    out=ensure_fresh(out_dir)
    tests=[]
    def record(name,cond,summary=None,detail=''):
        tests.append({'name':name,'status':'PASS' if cond else 'FAIL','detail':detail,'summary_status':summary.get('status') if isinstance(summary,dict) else None})
        return cond
    def run_case(name,addon,main,addon_ready=None,main_ready=None,trailing=None,allow=False,addon_summary=None,main_summary=None):
        d=out/name
        write_addon(d/'addon',addon,addon_ready)
        write_main(d/'main',main,main_ready,trailing)
        if addon_summary is not None:
            write_json(d/'addon'/'summary.json',addon_summary)
        if main_summary is not None:
            write_json(d/'main'/'summary.json',main_summary)
        return run_pipeline(d/'addon',d/'main',d/'out',max_cases,allow)
    def incomplete_summary(stream):
        return {'schema':'lucifen-rtext-live-addon-summary/1' if stream=='addon' else 'lucifen-rtext-main-summary/1','run_id':ST_ADDON_RUN if stream=='addon' else ST_MAIN_RUN,'pid':ST_PID,'creation_time':ST_CREATION,'stop_reason':'duration_elapsed','ready':True,'scene_complete':False,'record_integrity':'incomplete','capture_end_clean':False,'counters':{'received':0,'dropped':0,'pending':2,'incomplete_pending':2},'source_pin':{'before':ST_SHA,'after':ST_SHA,'match':True},'agent_source_pin':{'before':ST_AGENT_SHA,'after':ST_AGENT_SHA,'match':True},'failures':[]}
    addon,main=make_valid12()
    s12=run_case('valid12',addon,main)
    record('valid12',s12['status']=='ok' and s12['selected']>=1,s12)
    record('addon_ready_schema_no_ready_flag',s12['status']=='ok' and s12['capture']['ready_check'].get('addon_schema')==ADDON_READY_SCHEMA,s12)
    record('distinct_run_ids',s12['status']=='ok' and s12['addon_run_id']!=s12['main_run_id'],s12)
    addon,main=make_valid16()
    s16=run_case('valid16',addon,main)
    record('valid16_production_replay',s16['status']=='ok' and 16 in s16.get('opcodes',[]),s16)
    addon,main=make_nested_advance_set()
    snest=run_case('nested_advance_set',addon,main)
    ntext=(out/'nested_advance_set'/'out'/'observed-data.tjs').read_text(encoding='utf-8') if (out/'nested_advance_set'/'out'/'observed-data.tjs').exists() else ''
    adv=ntext.find("'name'=>'advance4365D0'")
    nest=ntext.find("'nested_helpers'=>[%[",adv)
    setname=ntext.find("'name'=>'set432690'",nest if nest>=0 else 0)
    cleanup=ntext.find("'name'=>'cleanup431970'",adv)
    nested_ok=(snest['status']=='ok' and ntext.count("'name'=>'consume43F7F0'")==1 and ntext.count("'name'=>'advance4365D0'")==1 and ntext.count("'name'=>'set432690'")==1 and ntext.count("'name'=>'cleanup431970'")==1 and ntext.count("'nested_helpers'=>[%[")==1 and adv>=0 and nest>=0 and setname>=0 and cleanup>=0 and adv<nest<setname<cleanup and "derived_helper_parent'=>'advance4365D0'" in ntext)
    record('nested_advance_set_top_level_and_child',nested_ok,snest)
    addon,main=make_nested_crossing()
    scross=run_case('nested_crossing',addon,main)
    record('nested_crossing_rejected',scross['status']=='failure' and any('crossing_helper_interval' in r for r in scross['reasons']),scross)
    addon,main=make_nested_unclosed()
    sun=run_case('nested_unclosed',addon,main)
    record('nested_unclosed_rejected',sun['status']=='failure' and any('unclosed_helper' in r for r in sun['reasons']),sun)
    addon,main=make_adjacent_same_ms()
    sadj=run_case('adjacent_same_ms',addon,main)
    record('adjacent_same_ms_frames_separate',sadj['status']=='ok' and sadj['eligible']==2 and set(sadj['eligible_opcodes'])=={12,16},sadj)
    addon,main=make_other_handler_pending()
    sop=run_case('other_handler_pending',addon,main)
    record('other_handler_pending_skipped_not_orphan',sop['status']=='ok' and 12 in sop['eligible_opcodes'] and not any('orphan_helper_same_ctx' in r for r in sop['reasons']),sop)
    addon,main=make_true_orphan()
    sor=run_case('true_orphan',addon,main)
    record('true_orphan_still_unresolved',sor['status']=='failure' and any('orphan_helper_same_ctx' in r for r in sor['reasons']),sor)
    addon,main=make_host_delay()
    sh=run_case('host_delay',addon,main)
    record('host_delay_agent_clock',sh['status']=='ok' and sh['selected']>=1,sh)
    addon,main=make_irrelevant_pre()
    si=run_case('irrelevant_pre',addon,main)
    record('irrelevant_pre_ignored',si['status']=='ok' and si['capture']['main']['ignored_kind']>=1,si)
    addon,main,ar,mr=make_pid_mismatch()
    sp=run_case('pid_mismatch',addon,main,ar,mr)
    record('pid_mismatch_rejected',sp['status']=='failure' and not sp['capture']['ready_check']['ok'],sp)
    addon,main,ar,mr=make_time_mismatch()
    st=run_case('time_mismatch',addon,main,ar,mr)
    record('creation_time_mismatch_rejected',st['status']=='failure' and not st['capture']['ready_check']['ok'],st)
    addon,main,ar,mr=make_sha_mismatch()
    ss=run_case('sha_mismatch',addon,main,ar,mr)
    record('image_sha_mismatch_rejected',ss['status']=='failure' and not ss['capture']['ready_check']['ok'],ss)
    addon,main=make_mismatch()
    sm=run_case('retval_mismatch',addon,main)
    record('retval_mismatch_rejected',sm['status']=='failure',sm)
    addon,main=make_ambiguous()
    sa=run_case('ambiguous',addon,main)
    record('ambiguous_window_rejected',sa['status']=='failure' and any('ambiguous_handler_window' in r for r in sa['reasons']),sa)
    addon,main=make_pending()
    sb=run_case('pending',addon,main)
    record('balanced_invocation_unresolved',sb['status']=='failure' and any('unclosed_handler' in r for r in sb['reasons']),sb)
    addon,main=make_nullread()
    sn=run_case('nullread',addon,main)
    record('nullread_rejected',sn['status']=='failure',sn)
    addon,main=make_zero_eligible()
    sz=run_case('zero_eligible',addon,main)
    record('zero_eligible_failure',sz['status']=='failure' and sz['selected']==0,sz)
    DQ=chr(34).encode('utf-8')
    trailing=b'{'+DQ+b'kind'+DQ+b':'+DQ+b'high_pre'+DQ
    addon,main=make_valid12()
    str1=run_case('trailing_without_flag',addon,main,trailing=trailing,allow=False)
    record('trailing_without_flag_rejected',str1['status']=='failure',str1)
    addon,main=make_valid12()
    str2=run_case('trailing_with_flag',addon,main,trailing=trailing,allow=True)
    record('trailing_with_flag_bounded_closed',str2['status']=='ok' and str2['capture']['prefix_only'] and not str2['capture']['syntactically_complete_jsonl'] and str2['capture']['bounded_closed_frames_only'],str2)
    addon,main=make_valid12()
    ar=make_addon_missing_hook()
    smh=run_case('missing_hook',addon,main,addon_ready=ar)
    record('missing_hook_rejected',smh['status']=='failure' and not smh['capture']['ready_check']['ok'] and any(str(e).startswith('addon_hooks_missing') for e in smh['capture']['ready_check']['errors']),smh)
    addon,main=make_valid12()
    ar=make_addon_hook_not_ok()
    shn=run_case('hook_not_ok',addon,main,addon_ready=ar)
    record('hook_not_ok_rejected',shn['status']=='failure' and any(str(e).startswith('addon_hooks_not_ok') for e in shn['capture']['ready_check']['errors']),shn)
    addon,main=make_valid12()
    ar=make_addon_ready_false()
    srf=run_case('ready_false',addon,main,addon_ready=ar)
    record('addon_ready_false_rejected',srf['status']=='failure' and any(str(e)=='addon_ready_flag' for e in srf['capture']['ready_check']['errors']),srf)
    addon,main=make_valid12()
    ar=make_addon_guard_false()
    sgf=run_case('guard_false',addon,main,addon_ready=ar)
    record('guard_check_false_rejected',sgf['status']=='failure' and any(str(e).startswith('addon_guard_checks_not_all_true') for e in sgf['capture']['ready_check']['errors']),sgf)
    addon,main=make_valid12()
    ssi=run_case('summary_incomplete_no_flag',addon,main,addon_summary=incomplete_summary('addon'))
    record('summary_incomplete_without_flag_rejected',ssi['status']=='failure' and ssi['capture']['summary_incomplete'] and any('addon_summary_incomplete_without_flag' in r for r in ssi['capture']['addon']['fatal_reasons']),ssi)
    addon,main=make_valid12()
    ssf=run_case('summary_incomplete_with_flag',addon,main,addon_summary=incomplete_summary('addon'),allow=True)
    record('summary_incomplete_with_flag_bounded',ssf['status']=='ok' and ssf['capture']['summary_incomplete'] and ssf['capture']['bounded_closed_frames_only'] and ssf['capture']['syntactically_complete_jsonl'],ssf)
    addon,main=make_valid12()
    smi=run_case('main_summary_incomplete_no_flag',addon,main,main_summary=incomplete_summary('main'))
    record('main_summary_incomplete_without_flag_rejected',smi['status']=='failure' and smi['capture']['summary_incomplete'] and any('main_summary_incomplete_without_flag' in r for r in smi['capture']['main']['fatal_reasons']),smi)
    all_ok=all(t['status']=='PASS' for t in tests)
    receipt={'tool':'r_text_observed_fixture_emit.py','mode':'self-test','status':'PASS' if all_ok else 'FAIL','max_cases':max_cases,'tests':tests}
    write_json(out/'selftest-receipt.json',receipt)
    if all_ok:
        print('SELFTEST_PASS')
        return 0
    for t in tests:
        if t['status']!='PASS':
            print('SELFTEST_FAIL '+t['name']+' '+str(t.get('detail','')))
    print('SELFTEST_FAIL')
    return 1

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--addon-out')
    ap.add_argument('--main-run')
    ap.add_argument('--out',required=True)
    ap.add_argument('--max-cases',type=int,default=32)
    ap.add_argument('--allow-live-prefix',action='store_true')
    ap.add_argument('--self-test',action='store_true')
    a=ap.parse_args(argv)
    if a.max_cases<1 or a.max_cases>128:
        raise SystemExit('max_cases_out_of_range')
    if a.self_test:
        return self_test(a.out,a.max_cases)
    if not a.addon_out or not a.main_run:
        raise SystemExit('addon_out_and_main_run_required')
    s=run_pipeline(a.addon_out,a.main_run,a.out,a.max_cases,a.allow_live_prefix)
    return 0 if s['status']=='ok' else 1

if __name__=='__main__':
    sys.exit(main())
