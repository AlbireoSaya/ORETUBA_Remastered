"""Build read-only personal-route templates. No recording, deployment or legacy save import."""
from __future__ import annotations
from collections import Counter, defaultdict
import csv, hashlib, json, re, sys
from pathlib import Path
from uuid import uuid4

SRC=Path(__file__).resolve().parent
J=SRC.parent
sys.path.insert(0,str(J))
from catalog import DATA, GAME, PIN, read, digest
from supply import ref, key, require, make_jobs, load_take, seed_files, BASE
from test_supplement import unpack,zstd
from line_plan import OVERLAYS
import cleared, inherited_entry

ROLES='asuka kyo hiyoko naru ai kobato misaki'.split()
COUNTS=[6,14,29,59,32,45,28]
BATCH='ab24b7941c64'
DEST=BASE/'routes-dev'
MISSING=[
 ('common-218','kyo-002','京1 末句快档，或京1全通卡','G798=1，218 必须播完末补行 :11380，不用共通219的快档'),
 ('common-228','kyo-008','京7 全通卡，经226、227','G798=1。先在226取得续点，续经227、228。默认共通228卡 G798=0'),
 ('common-229','kyo-009','京8 末句快档，或京8全通卡','G798=1，后续正结局同时保留G799=2'),
 ('common-231','kyo-010','京9 末句快档，或京9全通卡','G798=1、G799=2。经231到京10，接京12至14'),
 ('common-231','kyo-011','共通223 已核快档 common-224-kyo-1，224 行0，经京5、226、227、228、京8、229、京9','G798=1、G799=1。京9全通卡为2。京11为另一终点，不能顺接京12'),
 ('common-113','naru-002','共通113全通卡','G801=0。与112入口分别核对，异画音保留两件'),
 ('common-120','naru-008','鸣7末句快档或鸣7全通卡，经119','G801=0。默认共通120卡 G801=1，进121而非鸣8')]
PROOF_JOBS=['common-232-alt-585','common-216-alt-551','common-221-kyo-choice-1',
 'common-221-kyo-choice-2','common-224-kyo-choice-1','common-224-kyo-choice-2',
 'common-173','common-092','common-112-alt-184','common-169-lead-1','common-169-lead-9',
 'common-126-alt-251','common-167-alt-343','common-op2-5','common-232']
def cn(i):return f'common-{i:03}'
def ids(role,*which):return [f'{role}-{i:03}'for i in which]
def refname(obj):return obj['source']+':'+obj['scene']
def norm(x):return cn(x)if isinstance(x,int)else x
def save(file,data):
    with file.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=1)
def tsv(file,rows):
    with file.open('x',encoding='utf-8-sig',newline='')as f:csv.writer(f,delimiter='\t').writerows(rows)

class Plan:
 def __init__(self):
    cat=self.cat=read(J/'catalog.json')
    require(cat['release_pck_sha256']==PIN==digest(GAME/'Wingless.pck') and all(digest(DATA/q)==h for q,h in cat['inputs'].items()),'Release drift')
    self.common=cleared.reduce_jobs(make_jobs(cat),cat)
    self.nodes=cat['nodes']
    self.by={v['id']:q for q,v in self.nodes.items()}
    self.owners={v['id']for v in self.nodes.values()if v['route']in ROLES}
    require([sum(i.startswith(x+'-')for i in self.owners)for x in ROLES]==COUNTS,'Wrong chapter denominator')
    self.ratings=read(DATA/'age-rating-r01.json')['scenes']
    self.cards=unpack((DATA/'chapter-entry/chapter-entry-r01.bin').read_bytes(),4)[0]['entries']
    self.atlas=read(DATA/'流程图/route-atlas-r01.json')['main_reachability']
    self.graph=self.atlas['states']
    self.tag=[self.nodes[self.atlas['chapters'][i]]['id']for i,_,_ in self.graph]
    self.edges={(self.tag[i],self.tag[t],r) for i,(_,_,arcs) in enumerate(self.graph) for t,_,r in arcs}
    self.terminal={self.tag[i]for i,(_,_,arcs)in enumerate(self.graph)if not arcs}
    self.ed={self.nodes[refname(v['trigger'])]['id']:v for v in cat['media']if v['kind']=='ed' and refname(v['trigger'])in self.nodes and self.nodes[refname(v['trigger'])]['id']in self.owners}
    self.over=defaultdict(list);self.lines={};self.extras={};self.jobs={};self.out={};self.material={}
    for name,sha in OVERLAYS.items():
        require(digest(DATA/name)==sha,'Source overlays changed')
        rows=read(DATA/name)['scenes']
        for block in (rows.values()if isinstance(rows,dict)else rows):
            self.over[refname(block)].append(block)
    self.tail=inherited_entry.contracts()
    self.states=read(cleared.PRODUCTION/'state.json')
    require(self.states['batch']==BATCH,'Wrong common batch')
    self.registry=self.states['jobs']
    self.bound={}
    for k in sorted(self.owners):self.sequence(k)
 def node(self,k):return self.by[norm(k)]
 def meta(self,k):return self.nodes[self.node(k)]
 def card(self,k):
    n=self.node(k);v=self.cards[n];raw=zstd.decompress(v['data'])
    require(len(raw)==v['size'],'Card size')
    data=unpack(raw,0)[0]['runtime']
    require(refname(data['reference'])==n,'Card node')
    return data
 def sequence(self,k):
    k=norm(k)
    if k in self.lines:return self.lines[k]
    n=self.node(k);meta=self.meta(k);path=GAME/meta['program']
    require(digest(path)==meta['sha256']and meta['age']in ('normal','partial'),k)
    doc=read(path)
    blocked={s for r in self.ratings.get(n,{}).get('ranges',[])for s in [r['start'],*r['steps']]}
    inserts=defaultdict(list);pure=[];extra=[];seq=[];base=''
    for block in self.over[n]:
        require(block['scene_sha256']==meta['sha256']and not blocked,k)
        for group in block['before']:
            for action in group['actions']:
                if action.get('kind')!='line':continue
                pin=action['source_dialogue']
                require(action['command']=='ot.source_dialogue'and pin['line_id']==action['id']
                 and pin['entry_step']==doc['entry']and pin['source_scene']==doc['scene']
                 and pin['line_id']==f"ot.source.line:{doc['scene']}:{pin['source_h462_pc']}",k)
                if pin['following_anchor']!=group['anchor']:
                    allowed={'ot.source.line:s01_14h.sob:2768':('g08:ot_s01_14h:stage[4]','line-60'),
                       'ot.source.line:s03_14d.sob:55696':('g08:ot_s03_14d:stage[167]','line-1375'),
                       'ot.source.line:s03_14d.sob:57916':('g08:ot_s03_14d:stage[173]','line-1400')}
                    require(allowed[pin['line_id']]==(group['anchor'],pin['following_anchor']),k)
                    ix=[s['id']for s in doc['steps']]
                    i,j=ix.index(group['anchor']),ix.index(pin['following_anchor'])
                    require(i<j and all(x['kind']=='action'for x in doc['steps'][i:j]),k)
                inserts[group['anchor']].append(pin)
    for step in doc['steps']:
        for pin in sorted(inserts.pop(step['id'],[]),key=lambda x:x['source_h462_pc']):
            require(pin['previous_line']==(seq[-1]if seq else '')and pin['base_previous_line']==base,k)
            seq.append(pin['line_id']);extra.append(pin['line_id'])
        if step['kind']=='line'and step['id']not in blocked:
            base=step['id'];seq.append(base);pure.append(base)
    require(not inserts and len(pure)==meta['static_safe_lines'] and len(seq)==len(set(seq)) and (pure[-1]if pure else None)==meta['last'],k)
    if n.startswith('OT:'):
        require({row['origin']['site']['source_address']+4 for row in doc.get('native_lines',[])}=={int(i.rsplit(':',1)[1])for i in extra},'Source pin drift '+k)
    if extra and k in self.owners:self.extras[k]=extra
    self.lines[k]=seq
    return seq
 def receipt(self,k):
    if k in self.bound:return self.bound[k]
    row=self.registry.get(k)
    if not row or not row.get('recorded')or row.get('invalidated_by')or row.get('phase')=='rejected' or row.get('seed_blocked'):
        return None
    p=Path(row.get('external')or cleared.PRODUCTION/'takes'/row['take'])
    require(digest(p/'receipt.json')==row['receipt_sha256'],'Common receipt drift '+k)
    ident,info=load_take(p,self.common,self.cat)
    require(ident==k and digest(p/'timeline.jsonl')==info[1]['timeline_sha256'],'Wrong witness '+k)
    cleared.validate_take(p,self.common[k],info,self.cat,cleared.dialogue(self.cat))
    rr=info[1];end=rr['terminal'].get('end_reference',{})
    self.bound[k]=dict(take=str(p),receipt_sha256=row['receipt_sha256'],terminal_sha256=rr['terminal_sha256'],
         timeline_sha256=rr['timeline_sha256'],end_reference=end,checkpoint_files=seed_files(info)if rr.get('checkpoint_files')else [])
    return self.bound[k]

 def work(self,ident,origin,scenes,stop,*,pre=(),save_at=None,watch=None,pick=(),extra=(),hold=(),repeat=False,leading=False):
    """origin = a real card, a legacy frontier witness, or an earlier template key."""
    require(ident not in self.jobs and ident not in self.common,ident)
    lead=list(map(norm,pre));body=list(map(norm,scenes));stop=norm(stop)
    need=list(hold);selections={};parents=[];first={};before={};panels={};local=None;seed=None
    witness=watch
    if origin in self.common:
        old=self.common[origin];seed=old.get('predecessor');entry=dict(old['entry'])
        if ident=='naru-050':
            require(origin=='common-169-lead-1' and key(old['checkpoint_at'])==['OT','s03_15h.sob','line-676'],ident)
            seed=origin;entry=dict(kind='slot',key='latest_quick',expected_reference=key(old['checkpoint_at']),replay_confirmed_log_page=False)
        if seed:
            require(key(self.common[seed]['checkpoint_at'])==entry['expected_reference'],ident)
            parents.append(seed)
        require([self.nodes[':'.join(x)]['id']for x in old['expected_scenes']]==(lead[1:]if entry['kind']=='chapter'else lead),ident)
        require(refname(old['stop'])==self.node(body[0]),ident)
        selections.update(old.get('choices',{}));witness=origin
    elif origin in self.jobs:
        local=origin;parent=self.jobs[origin]['task'];check=parent['checkpoint_at']
        entry=dict(kind='slot',key='latest_quick',expected_reference=key(check),replay_confirmed_log_page=False)
        parents.append(origin)
    else:
        require(origin=='card'and lead,ident)
        entry=dict(kind='chapter',chapter_id=self.node(lead[0]))
    if entry['kind']=='chapter':
        src=self.nodes[entry['chapter_id']]['id']
        require(src==lead[0] and self.meta(src)['age']=='normal',ident)
        mark=self.card(src);require(mark['event']['kind']=='line'and mark['reference']['step']==self.sequence(src)[0],ident)
        before[self.node(src)]=mark['reference']['step']
    for owner,step,row in pick:
        selections[step]=dict(**ref(self.node(owner)),row=row,option_id='row-'+str(row))
    if witness:
        w=self.common[witness];dest=self.node(body[0])
        require(refname(w['stop'])==dest,'Wrong witness '+ident)
        actual=self.receipt(witness)
        if actual:
            end=actual['end_reference']
            require(refname(end)==dest and end['step'],'Real entry mismatch '+ident)
            first[dest]=end['step']
        else:need.append('共通出口回执 '+witness)
    if seed:
        slot=self.receipt(seed)
        if slot:
            require(slot['checkpoint_files'],seed)
            entry['seed_files']=slot['checkpoint_files']
            end=slot['end_reference']
            if lead and refname(end)==self.node(lead[0]):before[self.node(lead[0])]=end['step']
            if ident=='naru-050':before[self.node('naru-049')]=entry['expected_reference'][2]
        else:need.append('共通前驱快档 '+seed)
    if local:need.append('本批快档与真实出口 '+local)
    if not first:need.append('核首动作及章头')
    if ident=='naru-050':
        fresh=self.receipt('common-169-lead-2')
        if fresh:
            folder=Path(fresh['take'])
            with (folder/'timeline.jsonl').open(encoding='utf-8-sig')as f:
                changes=[e for line in f if (e:=json.loads(line))['event']=='scene_boundary']
            for e in changes:
                dest=refname(e['reference'])
                if dest in (self.node(144),self.node('naru-049')):before[dest]=e['reference']['step']
                if dest in {self.node(x)for x in body}:
                    require(first.get(dest,e['reference']['step'])==e['reference']['step'],ident)
                    first[dest]=e['reference']['step']
    if entry['kind']=='slot':
        src=self.nodes[':'.join(entry['expected_reference'][:2])]['id']
        start=[src]+lead+body
    else:start=lead+body
    if stop:start.append(stop)
    else:require(body[-1]in self.terminal,'Not a title edge '+ident)
    # Require at least one coherent route state across all the declared visits.
    states={i for i,t in enumerate(self.tag)if t==start[0]}
    for left,right in zip(start,start[1:]):
        states={dest for i in states for dest,menu,row in self.graph[i][2]if self.tag[dest]==right and
            (menu<0 or selections.get(self.atlas['menus'][menu].rsplit('@',1)[1],{}).get('row')==row)}
        require(bool(states),f'No coherent route: {ident} {left} -> {right}')
        edge=(self.node(left).split(':',1)[1],self.node(right).split(':',1)[1])
        if edge in self.tail:
            pc,stage=self.tail[edge]
            if left==src and entry['kind']=='slot':
                require(left in ('naru-024','kobato-005') and entry['expected_reference'][2]==self.meta(left)['last'],ident)
                entry['replay_confirmed_log_page']=True
            else:require(left in lead+body,ident)
            need.append(f'前场演出 {left} 在 {pc} 前进入，核 {stage}')
    if not stop:require(any(not self.graph[i][2]for i in states),'Title path absent '+ident)
    lines={self.node(x):self.sequence(x)for x in body}
    counts={n:len(ids)for n,ids in lines.items()}
    last={n:ids[-1]for n,ids in lines.items()if ids}
    if any(self.meta(x)['age']=='partial'for x in lead+body):need.append('核对全年龄过渡幕及安全恢复')
    if any(x in ('naru-043','naru-049') for x in lead+body):need.append('核对注释时钟')
    for x in lead+body:
        if self.meta(x)['replacements']:panels[self.node(x)]=self.meta(x)['replacements']
    out=[];films=[]
    for x in body:
        if x not in self.owners or repeat:continue
        meta=self.meta(x)
        part=dict(id=x,kind='story',title=meta['title'],scene_key=self.node(x),capture_mbps=4)
        out.append(part)
        if x not in self.ed:continue
        v=self.ed[x];clip=dict(id=v['id'],title=v['title'],kind='ed',capture_mbps=6)
        if v['mode']=='native_credits':
            clip.update(native_identity=v['native_identity'],start=dict(event='native_credit_begin'),end=dict(event='native_credit_end'))
            need.append('原生ED独立画音审查及落点核验')
        else:
            file=Path(v['path']).name
            clip.update(start=dict(event='movie_begin',fields={'movie_id':file}),end=dict(event='movie_gone',fields={'movie_id':file}))
            need.append('MP4实际首尾及切回正文核验')
        part['end']=clip['start']
        out.append(clip);films.append(dict(id=x,identity=v['native_identity'],trigger=v['trigger'],after=clip['end'],
           rule='逐帧核ED结束到下一章起点，若有正文、转场或音尾必须另行分片并比对，不自动裁弃'))
    for part in out:
        require(part['id']not in self.out,'Duplicated chapter '+part['id'])
        self.out[part['id']]=(ident,part)
    count=sum(counts.values());length=count+sum(len(self.sequence(x))for x in lead)+int(entry['kind']=='slot')
    cap=1_500_000_000+length*17_000_000+len(films)*1_500_000_000
    duration=540+length*19+len(films)*540
    if duration>10800:need.append('按实测时长复核或拆分')
    timeout=min(duration,10800)
    task=dict(id=ident,job_id=ident,scope='personal',priority=1000+len(self.jobs),entry=entry,
          title=' + '.join(p['title']for p in out)or '前史比对 '+ident,release_pck_sha256=PIN,
          capture_start=self.node(body[0]).split(':',1),expected_scenes=[self.node(x).split(':',1)for x in body],
          stop=dict(kind='before_scene',**ref(self.node(stop))) if stop else dict(kind='title'),
          required_completed_lines=counts,required_last_lines=last,min_dialogue=count,
          required_line_steps={n:seq for n,seq in lines.items()if seq},output_segments=out,delivers=[p['id']for p in out],
          max_bytes=cap,scratch_cap_bytes=cap,max_raster_seconds=timeout,max_wall_seconds=timeout*12+300)
    require(task['required_line_steps'],ident)
    if first:task['expected_first_steps']=first
    if before:task['expected_preroll_first_steps']=before
    if panels:task['age_replacements']=panels
    if selections:task['choices']=selections
    if leading:
        one,=selections
        task['lead_choice']=one
    if parents:task['predecessor']=task['prerequisite']=parents[0]
    if save_at:
        target=norm(save_at)
        require(target==body[-1] and self.meta(target)['last'] and target not in self.ed,ident)
        task['checkpoint_at']=ref(self.node(target),self.meta(target)['last'])
        if self.sequence(target)[-1]!=self.meta(target)['last']:
            need.append('末补行须先完整播放再复核交接')
    if not stop:task['completion_return']=True
    for x in body:
        if x in self.ed and self.ed[x]['mode']=='movie':task['required_movie']=Path(self.ed[x]['path']).name
    if repeat:need.append('重复出口比对，母带留存，差异单独交付')
    if any(x.startswith('ai-')for x in body):need.append('OTR 原生游标和真快档恢复')
    if any(x.startswith('misaki-')for x in body):need.append('OTV 交接票、代际和真快档恢复')
    if len(body)>1:need.append('多场逐界核首动作和真实分片')
    self.jobs[ident]=dict(candidate_only=True,registered=False,task=task,witness=witness,
          path=start,preroll=lead,body=body,stop=stop,film_review=films,
          comparisons=[x for x in body if x not in self.owners or repeat]+list(extra),holds=need)
    return ident

 def compose(self):
    add=self.work
    def group(role,source,groups,exit,*,pre=(),watch=None,options=()):
        for i,index in enumerate(groups):
            ix=[index]if type(index)==int else index
            keys=ids(role,*ix)
            last=i==len(groups)-1
            nxt=groups[i+1]if not last else None
            dest=exit if last else ids(role,nxt if type(nxt)==int else nxt[0])[0]
            source=add(keys[0],source,keys,dest,save_at=None if last else keys[-1],
                 pre=pre if i==0 else (),watch=watch if i==0 else None,hold=options if i==0 else ())
        return source
    group('asuka','common-232-alt-585',[1,[2,3],[4,5,6]],233,pre=[231,232],
          options=['231章卡 G791=4，232从头重播；明日香2无正文快档'])
    add('kyo-001','common-216-alt-551',['kyo-001'],218,pre=[216],save_at='kyo-001',hold=['G800=1 且 G792 达2'])
    add('kyo-002','kyo-001',['kyo-002'],220,pre=[218],hold=['218 末尾补行及 G798=1'])
    add('kyo-003','common-221-kyo-choice-1',['kyo-003',223],224,pre=[221],save_at=223)
    add('kyo-004','common-221-kyo-choice-2',['kyo-004'],223,pre=[221])
    # Preserve both Kyo 5 exits. The ordinary 223 save comes from Kyo 4.
    # It cannot prove G799=2, which requires both choices on one actual path.
    add('kyo-005','kyo-003',['kyo-005','kyo-007'],226,pre=[224],save_at='kyo-007',
         pick=[(224,'native-choice-31744',0)],hold=['221与224连续行0，G799=2，需实核京7'])
    add('kyo-006','common-224-kyo-choice-2',['kyo-006'],226,pre=[224])
    add('kyo-006-variant','kyo-003',['kyo-006'],226,pre=[224],repeat=True,
        pick=[(224,'native-choice-31744',1)],hold=['前史221行0、224行1，对照京6'])
    add('kyo-005-other','common-224-kyo-choice-1',['kyo-005',226],227,pre=[224],save_at=226,
         repeat=True,hold=['221行1、224行0，G799=1，需直达226'])
    add('kyo-lead-good','kyo-005',[226],227,save_at=226,repeat=True)
    for variant,prev in [('good','kyo-lead-good'),('other','kyo-005-other')]:
        other=variant=='other'
        aux='-other'if other else ''
        add('kyo-008'+aux,prev,['kyo-008'],229,pre=[227,228],save_at='kyo-008',repeat=other)
        add('kyo-009'+aux,'kyo-008'+aux,['kyo-009'],231,pre=[229],save_at='kyo-009',repeat=other)
    group('kyo','kyo-009',[10,12,[13,14]],233,pre=[231],options=['G798=1 且 G799=2'])
    add('kyo-011','kyo-009-other',['kyo-011'],None,pre=[231],hold=['G798=1 且 G799=1，独立结尾'])
    add('hiyoko-001','card',['hiyoko-001'],'hiyoko-002',pre=[173],save_at='hiyoko-001',
        watch='common-173',hold=['共通173卡与日和子1同次连续访问'])
    hmenu=lambda row:[('hiyoko-002','native-choice-31632',row)]
    add('hiyoko-002','hiyoko-001',['hiyoko-002'],'hiyoko-003',save_at='hiyoko-002',pick=hmenu(0))
    for i in range(3):
        k=ids('hiyoko',i+3)[0]
        add(k,'hiyoko-002',[k],'hiyoko-006',save_at=k if i==0 else None,pick=hmenu(i),leading=i>0)
    group('hiyoko','hiyoko-003',[*range(6,22),[22,23],24,[25,26],[27,28],29],None,
          options=['三种入口的6章头需比较。如有音画差异保留另片'])
    self.jobs['hiyoko-029']['holds'].append('必须实核 G1/G3/G681 入场锁存，若续234则另立边界，不等标题')
    add('naru-001','common-092',['naru-001'],94,pre=[92])
    group('naru','card',[*range(2,7)],'naru-007',pre=[112],watch='common-112-alt-184')
    self.jobs['naru-006']['task']['checkpoint_at']=ref(self.node('naru-006'),self.meta('naru-006')['last'])
    add('naru-002-other','card',['naru-002'],'naru-003',pre=[113],repeat=True,hold=['113卡G801=0，单独核鸣2入口'])
    add('naru-007','naru-006',['naru-007'],119,save_at='naru-007')
    group('naru','naru-007',[*range(8,22),[22,23],*range(24,48),[48,49]],144,pre=[119,120],
          options=['鸣7保留 G801=0，自然重走119、120'])
    add('naru-050','common-169-lead-1',['naru-050','naru-051'],147,pre=[144],
        hold=['鸣49末页真实快档，核既有169-lead-2逐句及全部五张过渡卡'])
    group('naru','card',[*range(52,57),[57,58,59]],215,pre=[169],watch='common-169-lead-9',
          options=['169 卡 G801=0，注释仅属预卷'])
    group('ai','common-167-alt-343',[*range(1,30),[30,31]],215,pre=[167],
          options=['保留126行0及OTR 06j1接续与真实源帧，全通167章卡条件不符'])
    add('ai-032','common-126-alt-251',['ai-032'],127,pre=[126],
        hold=['126行1在第102页后转OTR；独有一页，原R具名转入127。小鸠视图下另挂同片'])
    group('kobato','common-op2-5',[*range(1,36),[36,37],*range(38,42),[42,43],44,45],None,pre=[166,168],
          options=['原生166行1及168的OP2必须完整前卷，核实原生媒体退出'])
    group('misaki','common-232',[[1,2],*range(3,27),[27,28]],None,pre=[232],
          options=['必须以 G791<4 自然过渡，OT继承票据在原epoch转OTV。Task950接M01_01，核过渡辅助场'])
    return self

 def verify(self):
    need=self.owners|{v['id']for v in self.ed.values()}
    require(len(need)==220 and self.out.keys()==need,'Coverage drift')
    require(len(self.jobs)==201 and len(self.extras)==18 and sum(map(len,self.extras.values()))==37,'Template drift')
    require(sum(self.meta(k)['age']=='partial'for k in self.owners)==12 and
         sum(len(self.meta(k)['replacements'])for k in self.owners)==15,'Age drift')
    active={(x,y)for x,y,r in self.edges if x.startswith('common-')and y in self.owners}
    reached={(x,y)for j in self.jobs.values()for x,y in zip(j['path'],j['path'][1:])}
    old={(self.nodes[':'.join(self.common[k]['expected_scenes'][-1])]['id'],self.nodes[refname(self.common[k]['stop'])]['id'])for k in PROOF_JOBS}
    require(len(active)==22 and len(old)==15 and active-old=={(x,y)for x,y,*_ in MISSING} and active<=reached,'Missing inbound')
    expected={(x,y)for x,y,r in self.edges if x in self.owners and y in self.owners}
    require(expected<=reached,'Personal edge drift')
    used={}
    for k,v in self.jobs.items():
        job=v['task'];par=job.get('predecessor')
        if par in self.jobs:
            require(par in used and key(used[par]['checkpoint_at'])==job['entry']['expected_reference'],k)
            require('seed_files'not in job['entry'],k)
        if par in self.common:
            if par in self.bound:require(job['entry']['seed_files']==self.bound[par]['checkpoint_files'],k)
            else:require('seed_files'not in job['entry'],k)
        if job['entry']['kind']=='chapter':
            require(job['entry']['chapter_id']!=':'.join(job['capture_start']),k)
        require(job['min_dialogue']==sum(job['required_completed_lines'].values()),k)
        require(job['max_raster_seconds']<=10800 and v['candidate_only'] and not v['registered'],k)
        require(all(job['required_line_steps'][scene]==self.sequence(self.nodes[scene]['id'])for scene in job['required_line_steps']),k)
        if not job['delivers']:require(v['comparisons'],'Unexplained prep')
        used[k]=job
    require({j['task']['choices']['native-choice-31632']['row'] for j in self.jobs.values()if 'native-choice-31632'in j['task'].get('choices',{})}=={0,1,2},'Hiyoko options')
    pins={'kyo-001':{798:1},'kyo-007':{798:1,799:2},'kyo-008':{798:1,799:2},'kyo-009':{798:1,799:2},
          'kyo-004':{798:1,799:0},'kyo-006':{798:1,799:0},'naru-007':{801:0},
          cn(112):{801:0},cn(113):{801:0},cn(120):{801:1},cn(169):{801:0},cn(173):{796:1,1:0,3:0},
          cn(231):{798:0,791:4},cn(232):{791:4},cn(218):{798:0},cn(228):{798:0},cn(229):{798:0}}
    for k,flags in pins.items():
        r=self.card(k)
        require(all(r['state']['ot']['flags'][str(ix)]==expect for ix,expect in flags.items()),k)
    for card,delta,target in [(173,1,'hiyoko-001'),(169,1,'naru-052'),(112,1,'naru-002'),
       ('kyo-001',2,'kyo-002'),('kyo-007',4,'kyo-008'),('kyo-008',2,'kyo-009'),('kyo-009',2,'kyo-010'),
       ('naru-007',3,'naru-008'),(231,2,'asuka-001')]:
        x,y=self.card(card),self.card(target)
        require(x['epoch']==y['epoch'] and int(x['visit_id'])+delta==int(y['visit_id']),target)
    for k,t,flag in [(218,'kyo-002',{798:1}),(228,'kyo-008',{798:1}),(229,'kyo-009',{798:1}),
         (231,'kyo-010',{798:1,799:2}),(231,'kyo-011',{798:1,799:1}),(113,'naru-002',{801:0}),(120,'naru-008',{801:0})]:
        args=read(GAME/self.meta(k)['program'])['steps'][-1]['args']
        require(any(c['target']==self.node(t)and c['input_globals']=={str(i):v for i,v in flag.items()}for c in args['witness_cases']),t)
    for k in (221,224):
        args=read(GAME/self.meta(k)['program'])['steps'][-1]['args']
        for c in args['cases']:
            z=c['condition'];writes=z['path_conditions'][0]['writes']
            values=[v['value']for v in writes if v['target']['kind']=='G'and v['target']['index']==799]
            require(values==([{'old_global':799,'add_mod_u32':1}]if z['accepted_row']==0 else []),'Kyo points')
    require(self.meta('ai-032')['cards']==['kobato/main/OTR:s03c_01d2.tob']and len(self.sequence('ai-032'))==1,'OTR alternate')
    actual={}
    if 'common-169-lead-2'in self.bound:
        with (Path(self.bound['common-169-lead-2']['take'])/'timeline.jsonl').open(encoding='utf-8-sig')as f:
            events=[json.loads(line)for line in f]
        for k in ('naru-050','naru-051'):
            ids1=[e['reference']['step']for e in events if e['event']=='line_complete'and e['kept']and refname(e['reference'])==self.node(k)]
            require(ids1==self.sequence(k),'Existing prep lines '+k)
            actual[k]=len(ids1)
    return dict(active=sorted(active),in_common=sorted(old),gaps=MISSING,flags=pins,checked_prior_lines=actual)
 def export(self):
    proof=self.verify()
    files=[('工单','前驱或章卡','前卷','本次场序','下一场','交付编号','保留比对','待核条件')]
    names=[('编号','片名候选','码率Mbps','正式节点或ED合同','全年龄','正文行数','工单','续接要求')]
    paths=[('来源','目标','已排共通出口','个人候选','最短入口或参考','须核')]
    specs={};aliases=set()
    for k,v in self.jobs.items():
        job=v['task'];ent=job['entry'];src=job.get('predecessor')or ent['chapter_id']
        files.append([k,src,','.join(v['preroll']),','.join(v['body']),v['stop'] or '标题',','.join(job['delivers']),','.join(v['comparisons']),' / '.join(v['holds'])])
        # No task file is placed in a production jobs list.
        specs[k]=v
    for role in ROLES:
        for x in sorted(t for t in self.owners if t.startswith(role+'-')):
            chapters=[x]+([self.ed[x]['id']]if x in self.ed else [])
            for eid in chapters:
                k,part=self.out[eid];title=part['title']
                if eid==x:
                    label,text=title.split(' ',1);name=f'[{label}] {text}.mp4'
                    age='全年龄正常'if self.meta(x)['age']=='normal'else '原位替代'
                    total=len(self.sequence(x));location=self.node(x)
                else:
                    name='[ED] '+title.removesuffix(' ED')+'.mp4'
                    age='独立片尾';total='';location=self.ed[x]['native_identity']
                require(name.casefold()not in aliases and not re.search(r'[<>:"/\\|?*]',name) and len(name.encode('utf-16-le'))<=510,'Unsafe name '+name)
                aliases.add(name.casefold())
                names.append([eid,name,part['capture_mbps'],location,age,total,k,' / '.join(self.jobs[k]['holds'])])
    for x,y in proof['active']:
        where=[k for k,v in self.jobs.items()if (x,y)in zip(v['path'],v['path'][1:])]
        seen=[k for k in PROOF_JOBS if self.nodes[refname(self.common[k]['stop'])]['id']==y and self.nodes[':'.join(self.common[k]['expected_scenes'][-1])]['id']==x]
        doc=next((v[2:]for v in MISSING if v[:2]==(x,y)),None)
        paths.append([x,y,','.join(seen),','.join(where),doc[0]if doc else files[1+list(self.jobs).index(where[0])][1],doc[1]if doc else '核实共通出口与续接首动作'])
    root=DEST/('personal-r01-'+uuid4().hex[:8])
    require(root.resolve()==root and root.parent==DEST and DEST.is_dir(),'Offline path only')
    root.mkdir()
    tsv(root/'工单与前置.tsv',files)
    tsv(root/'片名核对.tsv',names)
    tsv(root/'共通转入.tsv',paths)
    save(root/'evidence.json',dict(**proof,common_receipts=self.bound,supplement_ids=self.extras))
    save(root/'templates.json',dict(candidate_only=True,common_batch=BATCH,release_pck_sha256=PIN,templates=specs))
    info=dict(candidate_only=True,jobs=[],complete=False,blocked={'personal':'共通未完成且个人线准入未确认，禁止派单'},
      verified_files={p.name:digest(p)for p in sorted(root.iterdir())},generator_sha256=digest(Path(__file__)),catalog_sha256=digest(J/'catalog.json'),
      templates=len(specs),personal_chapters=len(self.owners),ed=len(self.ed),roles=dict(zip(ROLES,COUNTS)),
      ordered_line_count=sum(len(self.sequence(k))for k in self.owners),alternative_and_prep=sum(not bool(v['task']['delivers'])for v in specs.values()),
      common_receipts=len(self.bound),common_to_personal=22,gaps_in_common=7)
    save(root/'index.json',info)
    print(root,info)

if __name__=='__main__':Plan().compose().export()
