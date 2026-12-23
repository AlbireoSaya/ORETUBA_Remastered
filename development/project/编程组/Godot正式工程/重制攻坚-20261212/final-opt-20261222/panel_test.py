"""Drive the real Tk panel on a dedicated desktop. Only its own window is sampled."""
from paths import *

def test_inside(folder,mode):
    from panel import Panel,tk,windll,messagebox,PROGRAM
    from PIL import ImageGrab
    import traceback,time
    try:windll.shcore.SetProcessDpiAwareness(1)
    except Exception:pass
    root=tk.Tk()
    root.report_callback_exception=lambda cls,error,tb:issues.append(''.join(traceback.format_exception(cls,error,tb))[-850:])
    issues=[]
    messagebox.showerror=lambda title,text,**opt:issues.append(text[-460:])
    panel=Panel(root)
    start=time.perf_counter()
    flags={}
    def snapshot(name,window=None):
        root.update_idletasks()
        widget=window or root
        handle=windll.user32.GetParent(widget.winfo_id()) or widget.winfo_id()
        im=ImageGrab.grab(window=handle)
        assert im.width>600 and im.height>400
        flags[name]={'size':im.size,'colors':im.getextrema(),'summary':panel.summary.get()}
        im.save(folder/(name+'.png'))
        panel.refresh()
    def wait(condition,limit=50):
        tick=time.monotonic()
        while not condition():
            if issues or time.monotonic()-tick>limit:raise RuntimeError(str(issues[:2]) or 'timeout')
            root.update()
            time.sleep(.035)
        root.update()
    try:
        wait(lambda:panel.plan and not panel.action)
        assert len(panel.list.get_children())==2 and panel.start.instate(('!disabled',))
        snapshot('demo')
        if mode=='preview':
            panel.source.current(1)
            panel.mode()
            panel.browse.invoke()
            root.update()
            panel.picker.query.set('3')
            root.update()
            assert 'common-003' in panel.picker.list.get_children()
            panel.picker.query.set('美空学院')
            root.update()
            assert 'common-003' in panel.picker.list.get_children()
            panel.picker.list.selection_set('common-003')
            snapshot('picker',panel.picker.win)
            panel.picker.accept(True)
            wait(lambda:panel.plan and not panel.action)
            assert len(panel.list.get_children())==3 and panel.plan['rows'][-1]['deps']==['common-002']
            snapshot('common')
            panel.source.current(2)
            panel.files=[QA/'six-takes.json']
            panel.mode()
            panel.inspect.invoke()
            wait(lambda:panel.plan and not panel.action)
            assert len(panel.list.get_children())==6
            snapshot('jobs')
        elif mode=='budget':
            from panel import progress,OUT,current
            # Read-only view of the current continuation. Do not own its
            # process, modify the plan on disk, or send it any signals.
            work=OUT/'finalnext'
            plan=current(work/'plan.json')
            assert list(plan['jobs'])==['common-002','common-003']
            panel.source.current(1)
            panel.mode()
            panel.selection.set('common-003')
            panel.previous.set('finalchain')
            panel.plan={'rows':[dict(id=k,folder=plan['folders'][k],title=j['title'],
                reused=k in plan['reused'],deps=[j['predecessor']]if j.get('predecessor')else [],
                lines=sum(j.get('required_completed_lines',{}).values()),limit=j['max_bytes'],
                prior_lines=plan['reused'].get(k,{}).get('lines',0),
                prior_frames=plan['reused'].get(k,{}).get('frames',0))for k,j in plan['jobs'].items()]}
            panel.work=work
            panel.summary.set('接续录制    已沿用 1 个任务')
            panel.refresh()
            row=panel.plan['rows'][-1]
            assert panel.list.item('001','values')[2]=='沿用已验母版'
            assert '上限' in progress(None,row,{})[3]
            flags['resume']=panel.list.item('002','values')
            root.update()
            wait_until=time.monotonic()+.24
            wait(lambda:time.monotonic()>wait_until,2)
            snapshot('resume')
            # Artificially small display threshold for the warning test.
            # It is intentionally applied to a new local dictionary.
            if not (work/'002/terminal.json').exists():
                assert ' / ' in progress(work/'002',row,{})[3]
                assert progress(work/'002',dict(row,limit=1000000),{})[0]=='接近上限'
            for sid in ('001','002'):
                p=OUT/'finalchain'/sid
                total=sum(f.stat().st_size for f in [p/'master.mkv',*(p/'chapters').glob('*.mp4')])
                assert progress(p,row,{'status':'recorded'})[3]==f'{total/1048576:,.1f}'
            panel.work=None
        elif mode in ('capture','guard','cancel','drain'):
            if mode=='drain':
                panel.source.current(2)
                panel.files=[QA/'six-takes.json']
                panel.mode()
                panel.inspect.invoke()
                wait(lambda:panel.plan and not panel.action)
                assert len(panel.list.get_children())==6
            panel.flags['--deep'].set(True)
            panel.flags['--mp4'].set(True)
            panel.start.invoke()
            assert panel.action=='capture' and panel.source.instate(('disabled',))
            flags['batch']=str(panel.work)
            wait(lambda:panel.work.is_dir())
            if mode=='guard':
                assert not (panel.work/'plan.json').exists()
                panel.stop.invoke()
            else:
                wait(lambda:all((panel.work/i/'mix.s32').is_file() and (panel.work/i/'mix.s32').stat().st_size>=64000 for i in ('001','002')),75)
                snapshot('recording')
                if mode=='cancel':panel.stop.invoke()
                if mode=='drain':
                    panel.drain.invoke()
                    assert panel.finish_active and panel.drain.instate(('disabled',)) and panel.stop.instate(('!disabled',))
                    assert (panel.work/'FINISH_ACTIVE').is_file() and not (panel.work/'STOP').exists()
                    snapshot('drain')
            wait(lambda:not panel.action,260)
            snapshot('finished')
            report=json.loads((panel.work/'batch.json').read_bytes())
            if mode in ('capture','drain'):
                assert report['ok']==(mode=='capture') and report['overlapping_video']==2
                assert sum(item['status']=='recorded' for item in report['jobs'].values())==2
                if mode=='drain':
                    assert sum(item['status']=='deferred' for item in report['jobs'].values())==4
                    assert '未启动 4 个' in panel.summary.get()
                for item in report['jobs'].values():
                    if item['status']=='deferred':continue
                    data=json.loads((panel.work/item['folder']/'master.json').read_bytes())
                    assert data['native_rgb_exact'] and data['native_pcm_exact'] and data['mp4']['frames']==data['frames']
            else:
                assert not report['ok'] and all(v['status']=='stopped' for v in report['jobs'].values())
                if mode=='guard':assert report['peak_tasks']==0
        else:raise ValueError(mode)
        assert not issues
    except Exception:
        issues.append(traceback.format_exc()[-1340:])
        if panel.action=='capture':
            panel.cancel()
            end=time.monotonic()+80
            while panel.action and time.monotonic()<end:
                root.update()
                time.sleep(.1)
    finally:
        root.destroy()
        save_json(folder/'result.json',{'mode':mode,'seconds':time.perf_counter()-start,'ok':not issues,'issues':issues,**flags})
        if issues:raise SystemExit(1)

def check(name,mode):
    from host import environment,private,seat,contextlib
    import re
    assert re.fullmatch('[a-z0-9_-]{1,50}',name)
    out=QA/'panel'/name
    env=environment(out)
    command=[sys.executable,'-B','-X','utf8',str(Path(__file__).resolve()),'_test',mode,str(out)]
    guard=seat() if mode=='guard' else contextlib.nullcontext()
    with guard:ok=private(command,out,env,timeout=380)
    if (out/'result.json').is_file():
        data=json.loads((out/'result.json').read_bytes())
        print({k:v for k,v in data.items() if k in ('ok','issues','seconds','mode','batch')})
        assert ok and data['ok']
    else:raise RuntimeError('Panel test did not close normally')

if __name__=='__main__':
    if sys.argv[1]=='_test':test_inside(Path(sys.argv[3]),sys.argv[2])
    else:check(*sys.argv[1:3])
