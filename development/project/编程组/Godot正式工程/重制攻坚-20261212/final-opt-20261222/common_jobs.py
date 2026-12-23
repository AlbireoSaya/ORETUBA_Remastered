"""Project J1 graph adapter. Reuse the installed route planner and its ordered witnesses.
The old production queue and the user's save directory are never read as inputs.
"""
from paths import *
from take_evidence import load,regular,verify,can_continue
import copy,re
ROUTES=ATTACK/'capture-20261213/routes'
EXPORTS=LAB/'并发录制'

def routes():
    if str(ROUTES) not in sys.path:sys.path.insert(0,str(ROUTES))
    import supply
    assert Path(supply.__file__).resolve()==ROUTES/'supply.py'
    return supply

def requirements(job):
    return tuple(dict.fromkeys(x for x in (job.get('predecessor'),job.get('prerequisite')) if x))

def load_common():
    s=routes()
    cat=s.read(ROUTES/'catalog.json')
    assert cat['release_pck_sha256']==s.PIN and digest(SRC/PCK)==PIN
    assert all(s.digest(s.DATA/k)==value for k,value in cat['inputs'].items()),'Chapter planner data changed'
    jobs=s.make_jobs(cat)
    assert not s.unavailable(jobs)
    seen=set()
    for key,job in jobs.items():
        assert key==job['id']==job['job_id'] and job['release_pck_sha256']==s.PIN
        assert all(k in seen for k in requirements(job)),('Plan is not topological',key)
        if job['entry']['kind']=='slot':
            assert jobs[job['predecessor']].get('checkpoint_at')
        seen.add(key)
    return jobs

def closure(catalog,targets):
    todo=list(targets)
    required=set()
    while todo:
        k=todo.pop()
        if k in required:continue
        if k not in catalog:raise ValueError('Unknown common task '+str(k))
        required.add(k)
        todo.extend(requirements(catalog[k]))
    return {k:v for k,v in catalog.items() if k in required}

def receipt(folder,identity,actual,rehash):
    assert folder.resolve(True)==folder and folder.is_relative_to(EXPORTS)
    row=load(regular(folder/'receipt.json',folder))
    assert row['status']=='recorded_review_pending' and row['package']==identity and row['closed']
    assert row['job_sha256']==digest(regular(folder/'job.json',folder))
    assert row['timeline_sha256']==digest(regular(folder/'timeline.jsonl',folder))
    assert row['terminal']==load(regular(folder/'terminal.json',folder))
    assert row['terminal']['all_ages'] and row['terminal']['code']==0
    assert row['media']==load(regular(folder/'master.json',folder))
    master=regular(folder/'master.mkv',folder)
    assert row['media']['bytes']==master.stat().st_size
    if rehash:
        assert digest(master)==row['media']['sha256']==row['capture_sha256']
        fresh=verify(folder,actual,identity)
        assert all(row.get(k)==v for k,v in fresh.items())
    if actual.get('preroll_witness'):
        assert load(regular(folder/'assignment.json',folder))==actual
    return folder,row,actual['entry'].get('seed_files')

def previous_results(existing,catalog,identity,root=EXPORTS):
    """Collect exact issuing folders, even if the user chose a continuation.

    plan.reused always names the real, numbered recording folder. Follow
    only that task, never import unrelated tasks from a parent batch.
    Treat this as discovery. Targets still reconstructs each assignment and
    rechecks its receipt, checkpoint ancestry, timeline and complete master.
    """
    files={}
    plans={}
    def read_batch(token):
        if not isinstance(token,str) or not re.fullmatch('[A-Za-z0-9_-]{1,64}',token) or os.path.isreserved(token):
            raise ValueError('批次名称无效')
        folder=root/token
        if folder not in plans:
            if folder.resolve(strict=True)!=folder:raise ValueError('批次目录不能指向其他位置')
            plan=load(regular(folder/'plan.json',folder))
            if not can_continue(plan['package'],identity):raise ValueError('游戏版本不符，无法沿用批次 '+token)
            assert isinstance(plan['folders'],dict) and isinstance(plan.get('reused',{}),dict)
            plans[folder]=plan
        return folder,plans[folder]
    for token in existing:
        batch,plan=read_batch(token)
        for key,rel in plan['folders'].items():
            if key not in catalog:continue
            assert re.fullmatch('[0-9]{3,6}',rel)
            link=plan.get('reused',{}).get(key)
            if link is not None:
                if not isinstance(link,dict) or link.get('status')!='recorded' or not isinstance(link.get('reused'),str):
                    raise ValueError('沿用任务缺少有效来源 '+key)
                out=Path(link['reused'])
                if not out.is_absolute() or out.parent.parent!=root or '..' in out.parts or not re.fullmatch('[0-9]{3,6}',out.name):
                    raise ValueError('沿用任务位置无效 '+key)
                owner,index=read_batch(out.parent.name)
                # A chain is flattened at the time the plan is written. Only
                # a real take is allowed here (no manifest cycles or aliases).
                if out!=owner/out.name or index['folders'].get(key)!=out.name or key in index.get('reused',{}):
                    raise ValueError('沿用任务未指向原始录制 '+key)
                if not re.fullmatch('[a-f0-9]{64}',str(link.get('master',''))):raise ValueError('母版记录无效 '+key)
                assert out.resolve(True)==out
                meta=load(regular(out/'master.json',out))
                if meta.get('sha256')!=link['master'] or meta.get('frames')!=link.get('frames'):
                    raise ValueError('沿用母版信息改变 '+key)
            else:
                out=batch/rel
                if not out.is_dir():continue
                assert out.resolve(True)==out
            if not (out/'receipt.json').is_file() or (out/'failure.json').exists() or (out/'stopped.json').exists():
                if link is not None:raise ValueError('沿用任务尚未校验通过 '+key)
                continue
            if key in files and files[key]!=out:
                raise ValueError('任务 '+key+' 有两份录制，请只保留一个来源批次。')
            files[key]=out
    return files

class Targets:
    def __init__(self,requested,identity,existing=()):
        self.identity=identity
        self.catalog=closure(load_common(),requested)
        self.takes={}
        self.issued={}
        self.reuse={}
        self.files=previous_results(existing,self.catalog,identity)
        for key in self.catalog:
            if key not in self.files:continue
            folder=self.files[key]
            actual=load(regular(folder/'job.json',folder))
            expected=self.bind(key)
            assert expected==actual,('Job changed since recording',key)
            # Verify each take under its own exact release, even when an
            # intervening UI-only revision has been approved for continuation.
            origin=load(regular(folder.parent/'plan.json',folder.parent))['package']
            assert can_continue(origin,identity)
            self.takes[key]=receipt(folder,origin,actual,True)
            old=self.takes[key][1]
            self.reuse[key]={'status':'recorded','reused':str(folder),'master':old['capture_sha256'],
                             'frames':old['media']['frames'],'lines':old['lines'],'checkpoint':old['terminal']['checkpoint_written']}
    def planned(self):
        out=[]
        for task in self.catalog.values():
            job=copy.deepcopy(task)
            if job.get('predecessor'):
                job['entry']['from_job']=job['predecessor']
            out.append(job)
        return out
    def bind(self,key):
        # Attach fresh step witnesses and real checkpoint digests only after
        # both the save parent and the route prerequisite have been verified.
        from record import valid_job
        chain=closure(self.catalog,[key])
        ready,waiting,valid,failed=routes().frontier(chain,self.takes)
        assert not waiting and not failed and len(valid)+1==len(chain) and len(ready)==1,(key,waiting,failed)
        assert ready[0]['job_id']==key
        self.issued[key]=valid_job(ready[0],self.identity[PCK])
        return self.issued[key]
    def accept(self,key,folder):
        self.takes[key]=receipt(folder,self.identity,self.issued[key],False)

def confirm_order(out,job,info):
    if not job.get('scope') and not job.get('required_line_steps'):return
    if job.get('checkpoint_at'):assert info['terminal']['checkpoint_written'] and info['checkpoint_files']
    stop=job['stop']
    if stop['kind']=='before_scene':
        end=info['terminal']['end_reference']
        assert [end['source'],end['scene']]==[stop['source'],stop['scene']]
    if job.get('required_line_steps'):
        t=info['terminal']
        assert t.get('line_order_verified') and t['matched_line_counts']=={k:len(v) for k,v in job['required_line_steps'].items()}
        routes()
        from line_plan import check_tail
        check_tail(out,job,info)
