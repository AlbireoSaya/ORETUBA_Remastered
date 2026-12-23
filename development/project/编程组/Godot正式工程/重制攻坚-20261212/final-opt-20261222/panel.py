"""A small, optional Windows front end to record.py. No game process lives on this desktop."""
from paths import HERE,LAB,Path,json,sys,os,shutil
import subprocess as sp
import datetime, threading, queue, time, uuid, re
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from collections import deque
from ctypes import windll

OUT=LAB/'并发录制'
PROGRAM=HERE/'record.py'
PYTHON=Path(sys.executable).with_name('python.exe')
STYLES=['两段短试录','共通章节编号','J1 任务清单']
QUALITIES=['自动选择','全程无损','高质量 RGB']
PROFILES=['auto','lossless','rgb']
STATUS={'recorded':'已校验','stopped':'已停止','failed':'失败','blocked':'前置未完成','insufficient_resources':'余量不足','deferred':'未启动'}
TOKENS=re.compile(r'[\s,，、]+')

def length(frames):
    sec=max(0,int(frames)//60)
    return f'{sec//3600:02d}:{sec//60%60:02d}:{sec%60:02d}'

def read_last(path,n=65536):
    try:
        with path.open('rb') as f:
            f.seek(max(0,f.seek(0,2)-n))
            latest={}
            for row in reversed(f.read().splitlines()):
                try:
                    event=json.loads(row)
                    if not isinstance(event,dict) or 'frame' not in event:continue
                    if not latest:latest=dict(event)
                    if event.get('event')=='heartbeat' and 'lines' in event:
                        latest.setdefault('lines',event['lines'])
                        latest.setdefault('scope_active',event.get('scope_active'))
                        break
                    if event.get('event')=='dialogue' and 'ordinal' in event:
                        latest.setdefault('lines',event['ordinal'])
                    if event.get('event')=='movie_armed':
                        latest.setdefault('scope_active',True)
                        break
                except (UnicodeError,ValueError):pass
            return latest
    except OSError:pass
    return {}

def current(path):
    try:return json.loads(path.read_bytes())
    except (OSError,ValueError):return {}

def progress(path,item,final,known=None):
    expected=item.get('lines',0)
    waiting='0 / '+str(expected) if expected else '—'
    cap=item.get('limit',0)
    ceiling=f'{cap/1048576:,.0f}' if cap else ''
    budget='上限 '+ceiling if ceiling else '—'
    if item['reused']:
        frames=item.get('prior_frames')
        return ('沿用已验母版',length(frames) if frames else '—',str(item.get('prior_lines') or '—'),'—')
    if not path:return ('等待前置' if item['deps'] else '就绪','—',waiting,budget)
    if (path.name not in known if known is not None else not path.is_dir()):
        return (STATUS.get(final.get('status'),'等待前置' if item['deps'] else '排队中'),'—',waiting,budget)
    size=0
    captured=0
    # The original byte limit applies only to the two in-flight streams.
    # After export also show the optional chapter files, once each.
    for where in (path,path/'chapters'):
        try:
            with os.scandir(where) as listing:
                for entry in listing:
                    if entry.name.lower().endswith(('.s32','.mkv','.mp4')):
                        n=entry.stat(follow_symlinks=False).st_size
                        size+=n
                        if where==path and entry.name in ('frames.mkv','mix.s32'):captured+=n
        except OSError:pass
    state=STATUS.get(final.get('status'))
    done=current(path/'terminal.json')
    event=done or read_last(path/'timeline.jsonl')
    if not state:
        if (path/'failure.json').exists():state='失败'
        elif (path/'stopped.json').exists() or (path/'STOP').exists():state='停止中'
        elif (path/'receipt.json').exists():state='导出分章'
        elif (path/'view.part.mp4').exists():state='转 MP4'
        elif done:state='合成与校验'
        elif (path/'frames.mkv').exists():state='录制中'
        elif event:state='剧情预演' if event.get('scope_active') is False else '准备剧情'
        else:state='启动中'
    count=done.get('captured_lines',event.get('lines',None))
    lines=waiting if count is None else (f'{count} / {expected}' if expected else str(count))
    frames=final.get('frames')
    if not frames and done:frames=done.get('end',0)-done.get('start',0)
    if not frames:
        try:frames=(path/'mix.s32').stat().st_size//6400
        except OSError:frames=0
    value=f'{size/1048576:,.1f}'
    if state=='录制中' and cap:
        value=f'{captured/1048576:,.0f} / {ceiling}'
        if captured*5>=cap*4:state='接近上限'
    return (state,length(frames) if frames else '—',lines,value)

def child(command,pipe):
    try:
        process=sp.Popen([str(PYTHON),'-B','-X','utf8',str(PROGRAM),*command],cwd=HERE,
             stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW,
             encoding='utf-8',errors='replace')
        with process.stdout:
            for line in process.stdout:pipe.put(('log',line.rstrip()))
        code=process.wait()
    except Exception as ex:
        pipe.put(('log',str(ex)))
        code=1
    pipe.put(('exit',code))

class Picker:
    def __init__(self,owner):
        from common_jobs import load_common,closure
        self.owner=owner
        # The picker is a search aid only. The actual preview and capture
        # each read the planner afresh and compare the full assignment.
        if owner.choices is None:
            catalog=load_common()
            owner.choices=(catalog,{key:len(closure(catalog,[key]))-1 for key in catalog})
        self.catalog,self.depth=owner.choices
        self.targets=owner.selection.get()
        root=owner.root
        win=self.win=tk.Toplevel(root)
        win.title('选择共通录制任务')
        win.transient(root)
        w=min(root.winfo_width()-24,1100)
        h=min(root.winfo_height()-25,750)
        win.geometry(f'{w}x{h}+{root.winfo_x()+12}+{root.winfo_y()+12}')
        win.minsize(min(720,w),min(460,h))
        area=ttk.Frame(win,padding=18)
        area.pack(fill='both',expand=True)
        head=ttk.Frame(area);head.pack(fill='x')
        ttk.Label(head,text='查找章节',font=('Microsoft YaHei UI',11,'bold')).pack(side='left',padx=(0,12))
        self.query=tk.StringVar()
        search=ttk.Entry(head,textvariable=self.query)
        search.pack(side='left',fill='x',expand=True)
        self.include=tk.BooleanVar()
        ttk.Checkbutton(head,text='显示仅作前置的任务',variable=self.include,command=self.filter).pack(side='right',padx=(10,0))
        ttk.Label(area,text='输入中文标题或编号，例如 3。按住 Ctrl 或 Shift 可多选。前置数包含整条依赖链。',foreground='#516987').pack(anchor='w',pady=(8,11))
        group=ttk.Frame(area);group.pack(fill='both',expand=True)
        self.list=ttk.Treeview(group,columns=('id','title','chain'),show='headings',selectmode='extended')
        for k,title,width in [('id','任务编号',202),('title','章节或片段',465),('chain','前置数',80)]:
            self.list.column(k,width=width,minwidth=65,stretch=k=='title',anchor='w' if k!='chain' else 'center')
            self.list.heading(k,text=title,anchor='w' if k!='chain' else 'center')
        scroll=ttk.Scrollbar(group,orient='vertical',command=self.list.yview)
        self.list.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        self.list.pack(side='left',fill='both',expand=True)
        foot=ttk.Frame(area);foot.pack(fill='x',pady=(12,0))
        self.notice=tk.StringVar()
        ttk.Label(foot,textvariable=self.notice).pack(side='left')
        ttk.Button(foot,text='使用所选',style='Start.TButton',command=self.accept).pack(side='right')
        ttk.Button(foot,text='追加到当前任务',command=lambda:self.accept(True)).pack(side='right',padx=8)
        ttk.Button(foot,text='取消',command=win.destroy).pack(side='right')
        self.query.trace_add('write',self.filter)
        self.list.bind('<<TreeviewSelect>>',self.count)
        self.list.bind('<Double-1>',lambda e:self.accept() if self.list.identify_row(e.y) else None)
        win.bind('<Escape>',lambda e:win.destroy())
        win.bind('<Return>',lambda e:self.accept())
        self.filter()
        search.focus_set()
        win.grab_set()
    def count(self,event=None):
        self.notice.set(f'显示 {len(self.list.get_children())} 项     已选 {len(self.list.selection())} 项')
    def filter(self,*unused):
        self.list.delete(*self.list.get_children())
        term=self.query.get().strip().casefold()
        selected=set(TOKENS.split(self.targets))
        for key,job in self.catalog.items():
            title=job.get('title') or key
            if not self.include.get() and not job.get('output_segments') and term!=key:continue
            if term.isdecimal() and len(term)<=3:
                if not re.search(r'(?<![0-9])0*'+str(int(term))+r'(?![0-9])',title+' '+key):continue
            elif term not in (key+' '+title).casefold():continue
            self.list.insert('','end',iid=key,values=(key,title,self.depth[key]))
            if not term and key in selected:self.list.selection_add(key)
        if len(self.list.get_children())==1:self.list.selection_set(self.list.get_children())
        self.count()
    def accept(self,append=False):
        chosen=list(self.list.selection())
        if not chosen:return
        keys=([v for v in TOKENS.split(self.targets) if v] if append else [])+chosen
        self.win.destroy()
        self.owner.selection.set(', '.join(dict.fromkeys(keys)))
        self.owner.describe()

class Panel:
    def __init__(self,root,files=None):
        self.root=root
        self.files=[Path(v).absolute() for v in (files or [])]
        self.pipeline=queue.Queue()
        self.trace=deque(maxlen=8)
        self.action=None
        self.work=None
        self.plan=None
        self.recent={}
        self.user_stop=False
        self.finish_active=False
        self.last_common=None
        self.speed={}
        self.choices=None
        self._visible={}
        self._finished={}
        self._report_pos=0
        self.begin_time=0
        root.title('我们没有翅膀 重制版   ·   并发录制')
        root.configure(bg='#f4f6fa')
        root.option_add('*Font',('Microsoft YaHei UI',10))
        scale=max(1,root.winfo_fpixels('1i')/96)
        w=min(round(scale*940),root.winfo_screenwidth()-28)
        h=min(round(scale*647),root.winfo_screenheight()-72)
        root.geometry(f'{w}x{h}')
        root.minsize(min(800,w),min(555,h))
        root.protocol('WM_DELETE_WINDOW',self.close)
        style=ttk.Style(root)
        style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10),background='#f4f6fa',foreground='#24324a')
        style.configure('TButton',padding=(11,6),borderwidth=0,background='#e3e9f4',focuscolor='')
        style.map('TButton',background=[('active','#d5deef')])
        style.configure('Start.TButton',background='#204f89',foreground='white',padding=(19,8))
        style.map('Start.TButton',background=[('disabled','#ced6e2'),('active','#143b6b')],foreground=[('disabled','#52617a')])
        style.configure('Stop.TButton',foreground='#953f2c')
        style.configure('TCombobox',padding=(5,5))
        style.map('TCombobox',fieldbackground=[('readonly','white')])
        style.configure('TEntry',padding=6,fieldbackground='white')
        style.configure('Treeview',rowheight=int(29*scale),background='white',fieldbackground='white',borderwidth=0)
        style.configure('Treeview.Heading',background='#e4ebf6',padding=(3,6),font=('Microsoft YaHei UI',9,'bold'))
        style.map('Treeview',background=[('selected','#d6e6fa')],foreground=[('selected','#183c68')])
        top=tk.Frame(root,bg='#193558')
        top.pack(fill='x')
        tk.Label(top,text='并发录制',bg='#193558',foreground='white',font=('Microsoft YaHei UI',17,'bold')).pack(side='left',padx=(23,12),pady=13)
        tk.Label(top,text='我们没有翅膀 重制版',bg='#193558',fg='#c4d4ee').pack(side='left')
        tk.Label(top,text='1440 × 1080    /    60 fps    /    48 kHz',bg='#193558',fg='#e7c991',font=('Segoe UI',11,'bold')).pack(side='right',padx=23)
        layout=ttk.Frame(root,padding=(21,14,21,13));layout.pack(fill='both',expand=True)
        layout.columnconfigure(0,weight=1)
        layout.rowconfigure(5,weight=1)
        def line(index,pad=5):
            bar=ttk.Frame(layout)
            bar.grid(row=index,column=0,sticky='ew',pady=pad)
            return bar
        bar=line(0)
        self.source=ttk.Combobox(bar,values=STYLES,width=15,state='readonly')
        self.source.current(2 if files else 0)
        self.source.pack(side='left')
        self.selection=tk.StringVar()
        self.box=ttk.Entry(bar,textvariable=self.selection)
        self.box.pack(side='left',padx=9,fill='x',expand=True)
        self.browse=ttk.Button(bar,text='选择清单…',command=self.choose)
        self.browse.pack(side='right')
        self.prevbar=line(1)
        ttk.Label(self.prevbar,text='沿用批次').pack(side='left',padx=(1,14))
        self.previous=tk.StringVar()
        self.past=ttk.Entry(self.prevbar,textvariable=self.previous)
        self.past.pack(side='left',fill='x',expand=True,padx=(0,9))
        self.prior=ttk.Button(self.prevbar,text='选择批次…',command=self.pick_batch)
        self.prior.pack(side='right')
        self.previous_button=ttk.Button(self.prevbar,text='接上批',command=self.continue_batch,state='disabled')
        self.previous_button.pack(side='right',padx=(0,8))
        bar=line(2,8)
        ttk.Label(bar,text='并发上限').pack(side='left')
        self.lanes=ttk.Combobox(bar,values=[str(i) for i in range(1,9)],width=3,state='readonly')
        self.lanes.current(1)
        self.lanes.pack(side='left',padx=(8,15))
        self.quality=ttk.Combobox(bar,values=QUALITIES,state='readonly',width=13)
        self.quality.current(0)
        self.quality.pack(side='left',padx=(0,12))
        self.flags={}
        self.buttons=[]
        for key,title in [('--mp4','整段 MP4'),('--segments','分章 MP4'),('--deep','逐帧校验')]:
            self.flags[key]=tk.BooleanVar()
            bt=ttk.Checkbutton(bar,text=title,variable=self.flags[key])
            bt.pack(side='left',padx=6)
            self.buttons.append(bt)
        self.inspect=ttk.Button(bar,text='读取任务',command=self.describe)
        self.inspect.pack(side='right')
        self.note=tk.StringVar()
        ttk.Label(layout,textvariable=self.note,foreground='#4c6483',anchor='w').grid(row=3,column=0,sticky='ew',pady=(0,10))
        self.summary=tk.StringVar(value='正在读取任务…')
        ttk.Label(layout,textvariable=self.summary,font=('Microsoft YaHei UI',10,'bold')).grid(row=4,column=0,sticky='ew',pady=(4,6))
        frame=line(5,0)
        frame.grid_configure(sticky='nsew')
        columns=['idx','title','state','time','lines','size']
        self.list=ttk.Treeview(frame,columns=columns,show='headings',selectmode='browse',height=6)
        for k,title,width in zip(columns,['序号','任务','状态','录制时长','台词','体积（MiB）'],[52,248,128,103,95,132]):
            self.list.heading(k,text=title,anchor='w' if k=='title' else 'center')
            self.list.column(k,width=width,anchor='w' if k=='title' else 'center',stretch=k=='title',minwidth=38)
        self.list.tag_configure('ok',foreground='#1f7151')
        self.list.tag_configure('error',foreground='#a33526')
        self.list.tag_configure('active',foreground='#1e5796',background='#eff6ff')
        self.list.tag_configure('warning',foreground='#8b430b',background='#fff0d7')
        sc=ttk.Scrollbar(frame,orient='vertical',command=self.list.yview)
        sc.pack(side='right',fill='y')
        self.list.configure(yscrollcommand=sc.set)
        self.list.pack(side='left',fill='both',expand=True)
        self.list.bind('<Double-1>',self.open_item)
        bar=line(6,11)
        self.info=tk.StringVar()
        ttk.Label(bar,textvariable=self.info,foreground='#546680').pack(side='left')
        ttk.Button(bar,text='打开输出目录',command=self.open).pack(side='right')
        self.stop=ttk.Button(bar,text='立即停止',style='Stop.TButton',command=self.cancel,state='disabled')
        self.stop.pack(side='right',padx=8)
        self.drain=ttk.Button(bar,text='录完当前再停',command=self.drain_queue,state='disabled')
        self.drain.pack(side='right',padx=(8,0))
        self.start=ttk.Button(bar,text='开始录制',style='Start.TButton',command=self.capture,state='disabled')
        self.start.pack(side='right')
        ttk.Label(layout,text='各路使用独立桌面、存档和音轨。校验通过的 MKV 母版保留在批次目录，成片仍需看听确认。',foreground='#718198').grid(row=7,column=0,sticky='w')
        self.source.bind('<<ComboboxSelected>>',self.mode)
        self.selection.trace_add('write',self.invalidate)
        self.previous.trace_add('write',self.invalidate)
        self.mode()
        self.refresh()
        root.after(140,self.describe)
        root.after(200,self.poll)

    def mode(self,event=None):
        mode=self.source.current()
        self.box.configure(state='normal' if mode==1 else 'readonly')
        self.browse.configure(state='disabled' if mode==0 else 'normal',text='选择章节…' if mode==1 else '选择清单…')
        if mode==1:self.prevbar.grid()
        else:self.prevbar.grid_remove()
        if mode==0:
            self.selection.set('本篇两处短段，各三句，自动模式生成无损母版')
            self.note.set('适合先检查多路录制。自动模式对 90 秒以内的任务使用无损，长任务使用 RGB CRF 10。')
        elif mode==1:
            self.selection.set('opening, common-002')
            self.note.set('自动补齐前置。选择最近一次接续的批次即可追溯更早的母版。独立录制的批次可分别选择。')
        else:
            self.selection.set('  /  '.join(f.name for f in self.files) or '请加载一个或多个 JSON 文件')
            self.note.set('支持单件、列表和 index.json。可将清单拖到启动脚本上。')
        if event and (mode!=2 or self.files):self.describe()
    def invalidate(self,*unused):
        if self.action:return
        self.start.configure(state='disabled')
        self.plan=None
        self.work=None
        self._visible.clear()
        self._finished.clear()
        self._report_pos=0
        self.summary.set('点击“读取任务”确认范围')
        self.list.delete(*self.list.get_children())
    def choose(self):
        if self.source.current()==1:
            try:self.picker=Picker(self)
            except Exception as exc:
                messagebox.showerror('读取共通章节失败',str(exc)[:220] or '原项目路线索引或所需资源不匹配。',parent=self.root)
            return
        picked=filedialog.askopenfilenames(parent=self.root,title='选择 J1 任务或索引',filetypes=[('J1 任务','*.json')])
        if picked:
            self.files=[Path(k) for k in picked]
            self.mode()
            self.describe()
    def pick_batch(self):
        selected=filedialog.askdirectory(parent=self.root,initialdir=str(OUT),title='选择一个同版录制批次')
        if selected:
            p=Path(selected)
            if p.resolve()!=p or p.parent!=OUT or not (p/'plan.json').is_file():
                messagebox.showwarning('无效批次','请选择并发录制目录下的批次文件夹。',parent=self.root)
                return
            names=[v for v in TOKENS.split(self.previous.get()) if v]
            if p.name not in names:names.append(p.name)
            self.previous.set(', '.join(names))
            self.describe()
    def continue_batch(self):
        if self.action or not self.last_common or self.source.current()!=1:return
        self.previous.set(self.last_common)
        self.describe()
    def command(self):
        mode=self.source.current()
        if mode==0:return ['--demo']
        if mode==2:return [x for file in self.files for x in ['--job',str(file)]]
        cmd=['--target='+v for v in TOKENS.split(self.selection.get()) if v]
        if cmd:cmd+=['--resume-from='+v for v in TOKENS.split(self.previous.get()) if v]
        return cmd
    def lock(self,on):
        for obj in (self.source,self.lanes,self.quality):obj.configure(state='disabled' if on else 'readonly')
        for obj in self.buttons+[self.inspect,self.prior,self.past]:obj.configure(state='disabled' if on else 'normal')
        self.browse.configure(state='disabled' if on or self.source.current()==0 else 'normal')
        self.box.configure(state='disabled' if on else ('normal' if self.source.current()==1 else 'readonly'))
        self.start.configure(state='disabled' if on or not self.plan or not any(not i['reused'] for i in self.plan['rows']) else 'normal')
        self.stop.configure(state='normal' if on and self.action=='capture' else 'disabled')
        self.drain.configure(state='normal' if on and self.action=='capture' else 'disabled')
        self.previous_button.configure(state='disabled' if on or not self.last_common else 'normal')
    def launch(self,action,cmd):
        self.action=action
        self.trace.clear()
        self.lock(True)
        threading.Thread(target=child,args=(cmd,self.pipeline),daemon=True).start()
    def describe(self):
        if self.action:return
        self.invalidate()
        cmd=self.command()
        if not cmd:
            self.summary.set('请选择任务')
            return
        self.recent={}
        self.summary.set('正在核对版本、任务和前置…')
        self.launch('check',cmd+['--describe'])
    def capture(self):
        if self.action or not self.plan:return
        name='J1-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:4]
        self.work=OUT/name
        self.user_stop=False
        self.finish_active=False
        self.speed={}
        self._finished.clear()
        self._report_pos=0
        self.recent={}
        self.begin_time=time.monotonic()
        cmd=self.command()+['--expect-plan',self.plan['fingerprint'],'--name',name,'--lanes',self.lanes.get(),'--quality',PROFILES[self.quality.current()]]
        cmd+=[k for k,v in self.flags.items() if v.get()]
        self.summary.set('正在等待录制资源…')
        self.launch('capture',cmd)
    def signal_stop(self,immediate=True):
        if self.work and self.work.is_dir() and self.work.parent==OUT and self.work.resolve()==self.work:
            p=self.work/('STOP' if immediate else 'FINISH_ACTIVE')
            try:p.touch(exist_ok=False)
            except FileExistsError:pass
    def drain_queue(self):
        if self.action!='capture' or self.user_stop:return
        self.finish_active=True
        self.drain.configure(state='disabled')
        self.summary.set('正在收尾，当前录制和导出继续，后续任务不再启动。')
        self.signal_stop(False)
    def cancel(self):
        if self.action!='capture':return
        self.user_stop=True
        self.stop.configure(state='disabled')
        self.drain.configure(state='disabled')
        self.summary.set('正等待各路关闭，保留已完成的母版…')
        self.signal_stop()
    def open(self):
        path=self.work if self.work and self.work.is_dir() else OUT
        if path.is_dir():os.startfile(path)
    def open_item(self,event):
        item=self.list.identify_row(event.y)
        if not self.plan or not re.fullmatch('[0-9]{3,6}',item):return
        row=next((r for r in self.plan['rows'] if r['folder']==item),None)
        if not row:return
        if row.get('reused') and row.get('prior'):path=Path(row['prior'])
        elif self.work:path=self.work/item
        else:return
        if path.parent.parent==OUT and path.is_dir() and path.resolve()==path:os.startfile(path)
    def close(self):
        if self.action=='capture':
            if messagebox.askyesno('正在录制','要安全停止本批录制吗？停止后可关闭窗口。',parent=self.root):self.cancel()
            return
        self.root.destroy()
    def refresh(self):
        space=shutil.disk_usage(LAB).free/2**30
        elapsed='    已用 '+length((time.monotonic()-self.begin_time)*60) if self.action=='capture' else ''
        self.info.set(f'E 盘可用 {space:.1f} GiB'+elapsed)
        if not self.plan:return
        if self.work:
            if self.user_stop and self.action=='capture':self.signal_stop()
            elif self.finish_active and self.action=='capture':self.signal_stop(False)
            status=current(self.work/'batch.json')
            if status:self.recent=status['jobs']
            elif (self.work/'results.jsonl').is_file():
                try:
                    with (self.work/'results.jsonl').open('rb') as log:
                        log.seek(self._report_pos)
                        for line in log:
                            if not line.endswith(b'\n'):break
                            row=json.loads(line)
                            self.recent[row['job_id']]=row
                            self._report_pos+=len(line)
                except (OSError,ValueError):pass
        complete=failed=running=deferred=rendering=0
        known=None
        if self.work:
            # Avoid querying every pending J1 path on each UI refresh.
            try:
                with os.scandir(self.work) as listing:
                    known={e.name for e in listing if e.name.isdigit() and e.is_dir(follow_symlinks=False)}
            except OSError:pass
        for row in self.plan['rows']:
            k=row['id']
            n=row['folder']
            path=self.work/n if self.work else None
            final=self.recent.get(k,{})
            signature=(k,final.get('status'))
            result=self._finished.get(signature)
            if result is None:
                result=progress(path,row,final,known)
                if final.get('status') or row['reused']:self._finished[signature]=result
            state=result[0]
            if state in ('录制中','接近上限'):
                rendering+=1
                try:
                    frames=(path/'mix.s32').stat().st_size//6400
                    now=time.monotonic()
                    prior=self.speed.get(k)
                    self.speed[k]=(now,frames)
                    if prior and now-prior[0]>.5 and frames>=prior[1]:
                        rate=(frames-prior[1])/(60*(now-prior[0]))
                        result=(f'{state} {rate:.1f}×',*result[1:])
                except OSError:pass
            tag=''
            if state in ('已校验','沿用已验母版'):complete+=1;tag='ok'
            elif state=='未启动':deferred+=1
            elif state in ('失败','余量不足','前置未完成','已停止'):failed+=1;tag='error'
            elif state=='接近上限':running+=1;tag='warning'
            elif state not in ('排队中','就绪','等待前置'):running+=1;tag='active'
            values=(n,row['title'],*result)
            if self._visible.get(n)!=(values,tag):
                if self.list.exists(n):self.list.item(n,values=values,tags=(tag,))
                else:self.list.insert('','end',iid=n,values=values,tags=(tag,))
                self._visible[n]=(values,tag)
        if self.action=='capture' and not self.user_stop:
            if not (self.work/'plan.json').exists():
                self.summary.set('正在核对版本并等待录制资源…')
            else:
                prefix='录完当前再停' if self.finish_active else self.work.name
                self.summary.set(f'{prefix}    完成 {complete} / {len(self.plan["rows"])}    录制 {rendering}    其他处理 {running-rendering}    异常 {failed}')
    def finish(self,code):
        mode=self.action
        self.action=None
        self.refresh()
        if mode=='capture' and self.source.current()==1 and self.work and (self.work/'plan.json').is_file() and any(j.get('status')=='recorded' for j in self.recent.values()):
            self.last_common=self.work.name
        if code==0 and mode=='check' and self.plan:
            n=len(self.plan['rows'])
            old=sum(v['reused'] for v in self.plan['rows'])
            held={v['id'] for v in self.plan['rows'] if v['reused']}
            ready=sum(not v['reused'] and all(dep in held for dep in v['deps']) for v in self.plan['rows'])
            self.summary.set(f'共 {n} 个任务，沿用 {old} 个，预计新录 {n-old} 个，已满足前置 {ready} 个')
        elif mode=='capture' and self.user_stop:self.summary.set('本批已停止，已完成的母版保留在输出目录。')
        elif mode=='capture' and self.finish_active and self.recent and all(j.get('status') in ('recorded','deferred') for j in self.recent.values()) and (self.work/'batch.json').is_file():
            saved=sum(v.get('status')=='recorded' for v in self.recent.values())
            self.summary.set(f'本批已收尾。已校验或沿用 {saved} 个，未启动 {len(self.recent)-saved} 个。')
        elif code==0 and mode=='capture':
            result=current(self.work/'batch.json')
            self.summary.set(f'已完成 {len(result.get("jobs",{}))} 个任务，画面实际并发峰值 {result.get("overlapping_video",0)} 路。双击任务可打开目录。')
        else:
            self.summary.set('读取失败，请检查清单或前置批次。' if mode=='check' else '部分任务未完成，请检查对应目录中的日志。')
            reason='\n'.join(line[:180] for line in list(self.trace)[-4:])
            messagebox.showerror('录制工具',self.summary.get()+'\n\n'+reason,parent=self.root)
        self.lock(False)
    def poll(self):
        while not self.pipeline.empty():
            what,value=self.pipeline.get()
            if what=='exit':self.finish(value)
            elif value.startswith('PLAN '):self.plan=json.loads(value[5:])
            else:self.trace.append(value)
        if self.action=='capture' and time.monotonic()-getattr(self,'updated',0)>1.0:
            self.updated=time.monotonic()
            self.refresh()
        self.root.after(180,self.poll)

def main():
    try:windll.shcore.SetProcessDpiAwareness(1)
    except Exception:pass
    root=tk.Tk()
    Panel(root,sys.argv[1:])
    root.mainloop()

if __name__=='__main__':main()
