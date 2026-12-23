"""Verify the source-side display and wait for every supplemental OT and Prelude row."""
from book import *
from collections import deque
from struct import unpack_from

DIRECT = WORK/'资源组/剧本/Godot正式剧本/逐场演出/OT/各场'
KINDS = {'停顿':'pause','观众':'crowd','门牌':'sign','喊声':'shout'}
EVIDENCE = ('来源','场景','操作数','显示PC','等待PC','正常后继PC','类型','前一常规步骤','后一常规步骤',
            '实际步骤','处理','条件','字串SHA256','原脚本SHA256','指令窗SHA256','原位控制和媒介调用')


def read_sob(source, scene):
    data = (BUNDLE/'04_原脚本与旧译索引'/source/'原脚本'/scene).read_bytes()
    ensure(data[:4]==b'SOB0','SOB',scene)
    return data[16+int.from_bytes(data[4:8],'little'):],sha(data)


def original(module, pc, pointer, expected, prelude=False):
    values = unpack_from('<23I',module,pc-16)
    base = values[4]-pointer
    dispatch = 456 if prelude else 463
    helper = 12268 if prelude else 11324
    wanted = (40,0,base+pc+12,8,base+pointer,5,dispatch,0,values[8],12,4,8,0,4,helper,12,4,3,
              base+pc+64,30,0,base+pc+76,1)
    ensure(values==wanted,'原显示指令、等待或条件退回有异',pc)
    header = module[pointer:pointer+3]
    payload = module[pointer+3:].split(b'\x00',1)[0]
    raw = payload.decode('cp932')
    ensure(raw.endswith('$') and raw==expected,'原字串',pc,raw,expected)
    return header.hex(),sha(payload),sha(module[pc-16:pc+76])


def reachable():
    # Existential graph reachability only. Never infer that the player's flags take every edge.
    flow = LEGACY/'流程图'
    graph = defaultdict(list)
    for row in jsonl(flow/'连接证据.jsonl'):
        graph[row['from']].append(row['to'])
    q = deque([next(r['node_id'] for r in load(flow/'产品入口.json')['entries'] if r['id']=='main')])
    seen=set()
    while q:
        x=q.popleft()
        if x not in seen:
            seen.add(x)
            q.extend(graph[x])
    return seen


def path_check(director, prev, end, pc):
    # Conditional jumps have both a fallthrough and a branch target. The interval only
    # admits a normal, zero-return path ending at this statement and its next anchor.
    bounds = {sid:off for off,sid in director['dialogue_anchors']}
    left = bounds[prev] if prev else 0
    right = bounds[end] if end else pc+76
    ensure(left<pc<right,'相邻行次序',prev,end,pc)
    sites = [x for x in director['local_branch_sites_pc_op_target'] if left<=x[0]<right]
    paths, seen = [left],set()
    admission = False
    while paths:
        cursor=paths.pop()
        if cursor in seen or cursor>=right or cursor<left:
            continue
        seen.add(cursor)
        edge=next((r for r in sites if r[0]>=cursor),None)
        if cursor<=pc and (edge is None or edge[0]>pc):
            admission=True
        if not edge:
            continue
        point,op,dest=edge
        ensure(op in (1,6,30),'需另审的分支',pc,edge)
        if op==1:
            continue
        paths.append(dest)
        if op==30:
            paths.append(point+12)
    ensure(admission,'局部控制图不可达',pc)
    calls = [[r['pc'],r['function']] for r in director['calls'] if left<r['pc']<right
             and r['function'] not in ('H462','FUNC_LIB+11324')]
    # Entry replay can jump directly to the tail. Non-entry guards must not skip this line.
    jumps = [x for x in sites if x[1]!=1 and (x[1]!=30 or x[2]!=x[0]+16)]
    bypass = [x for x in jumps if x[0] < pc < x[2]]
    ensure(not prev or not bypass,'正文章节有未处理绕过',pc,bypass)
    return json.dumps({'branches':jumps,'other_calls':calls},separators=(',',':'))


def add_ot(graph, extras):
    new = {}
    evidence = []
    admitted = reachable()
    native_index = {s['scene']:s for s in load(LEGACY/'执行稿/r07/manifest.json')['scenes'] if s['source']=='OT'}
    initial = {(sc,x['origin']['site']['offset']):x for sc,seq in graph.overlays.items() for x in seq}
    source_rows = defaultdict(list)
    for row in table(EXTRA/'OT补充显示95处.tsv'):
        source_rows[row[1]+'.sob'].append(row)
    covered=set()
    for scene,source in source_rows.items():
        sc=scene.removesuffix('.sob')
        doc=load(DIRECT/(sc+'.json'))
        r07_index=native_index[scene]
        r07=load(LEGACY/'执行稿/r07'/r07_index['file'])
        module,source_sha=read_sob('OT',scene)
        ensure('OT:'+scene in admitted and source_sha==doc['source_sha256'] and
               r07_index['sha256']==doc['execution_sha256'] and r07['entry']==doc['execution_entry'],'场景前提',scene)
        calls={c['pc']:c for c in doc['calls']}
        steps={s['id']:s for s in r07['native_lines']}
        line_ids=[s['id'] for s in r07['steps'] if s['kind']=='line']
        gaps=defaultdict(list)
        for a,b,site,native_id,seq,pr,nx,kind,jp,prefix,cn,digest in source:
            pc=digits(site)
            h462=calls[pc+4]
            ensure(h462['function']=='H462' and calls[pc+36]['function']=='FUNC_LIB+11324' and
                   calls[pc+36]['stack_top_first']==[0],'H462 与等待',scene,pc)
            pointer=h462['stack_top_first'][0]['value']
            header,text_sha,code_sha=original(module,pc,pointer,jp)
            old=steps[native_id]['line_ref']
            ensure(old['seq']==int(seq) and old['sha256']==digest and old['trim_trailing']=='$','原位补稿',scene,pc)
            ident=key('ot',sc,'+'+site)
            ensure(extras[ident][3]==native_id and extras[ident][4]==jp,'附表失配',ident)
            prev,end=pr.split(' ')[0],nx.split(' ')[0]
            previous_index=line_ids.index(prev) if prev else -1
            successor_index=line_ids.index(end) if end else len(line_ids)
            ensure(previous_index+1==successor_index,'中间已有普通步',scene,pc)
            details=path_check(doc,prev,end,pc)
            group=gaps[prev,end]
            sid=f'ot.source.line:{scene}:{pc+4}'
            prev_step=group[-1]['id'] if group else prev
            action=initial.get((scene,pc))
            if action:
                pin=action['source_dialogue']
                ensure(action['id']==sid and pin['source_record_header_hex']==header and pin['source_text_sha256']==text_sha
                       and pin['previous_line']==prev_step and pin['base_previous_line']==prev,
                       '现有补显与原件',scene,pc)
                status='原别名，保留'
            else:
                ensure(end,'新补显必须有后锚点',scene,pc)
                pin = dict(line_id=sid,source_scene=scene,previous_line=prev_step,base_previous_line=prev,
                           following_anchor=end,entry_step=r07['entry'],source_h462_pc=pc+4,
                           source_text_sha256=text_sha,source_record_header_hex=header,source_font_delta=0,
                           source_leading_ideographic_spaces=int(jp.startswith('　')),source_text_cp932=jp,
                           source_helper_pc=pc+36,normal_return_pc=pc+76,text_grade='reviewed_supplement',
                           display_kind=KINDS[kind],exclude_otr_coda=(scene=='s03_23a.sob'))
                ensure(not prefix,'新补显存在字号控制',scene,pc)
                action=dict(id=sid,kind='line',command='ot.source_dialogue',args={},status='selected',
                            origin=dict(system='original_source',locator=scene,source_sha256=source_sha,
                                        site=dict(coordinate='SOB_CODE',offset=pc)),
                            text=jp.removesuffix('$'),speaker='',source_dialogue=pin)
                graph.overlays[scene].append(action)
                status='补接'
            group.append(action)
            gate='同次正常访问，G892=G905=0，' + ('前句提交后' if prev else '场头正常进入，跳尾时不出字')
            if scene=='s03_23a.sob':
                gate+='，R 闭幕改走 2177 / 4798'
            evidence.append(['ot',scene,pc,pc+4,pc+36,pc+76,kind,prev,end,sid,status,gate,text_sha,source_sha,code_sha,details])
            covered.add((scene,pc))
        for (prev,end),actions in gaps.items():
            exists = [(scene,q['origin']['site']['offset']) in initial for q in actions]
            ensure(all(exists) or not any(exists),'与已有覆盖跨步交错',scene,prev,end)
            if not any(exists):
                obj=new.setdefault(scene,dict(source='OT',scene=scene,scene_sha256=r07_index['sha256'],before=[]))
                obj['before'].append(dict(anchor=end,actions=actions))
    ensure(len(covered)==len(evidence)==95 and len(initial)==23 and set(initial)<=covered,'OT 补显')
    return dict(schema='wingless-supplement/1',scenes=new),evidence


def check_prelude():
    evidence=[]
    rows=defaultdict(list)
    for q in table(EXTRA/'前奏诗补充显示32处.tsv'):
        rows[q[1]+'.sob'].append(q)
    for scene,items in rows.items():
        module,source_sha=read_sob('Prelude',scene)
        doc=load(LEGACY.parent/'prelude-source/integration/full-pack/scenes'/(scene+'.json'))
        lines=[s for s in doc['steps'] if s['kind']=='line']
        positions={s['id']:i for i,s in enumerate(lines)}
        ensure(len(positions)==len(lines),'原图重复推进',scene)
        for src,sc,site,num,jp,cn,sid,wait,old,proof,digest in items:
            n=positions[sid]
            s=lines[n]
            record=s['prelude_source']
            content=record.get('text',record)
            ptr=content['raw_pointer']
            pc=digits(site)
            ensure(source_sha==digest and content['source_sha256']==digest and
                   record['wait_policy']=='manual_source_wait' and content['wait']['pc']==int(wait)==pc+36 and
                   content['operand_pc']==pc and s['speaker']=='' and s['text']==old and
                   not s.get('voice_request'),'Prelude 补显',scene,site)
            condition=record.get('source_condition',record.get('guard',{}))
            ensure((condition.get('kind')=='normal_prior_wait_or_entry' and not condition.get('guards')) or
                   (condition.get('source_result_required')==0 and condition.get('normal_next_pc')==pc+76),'Prelude 分支',sid)
            original_bytes = bytes.fromhex(content['original_payload_hex'])
            ensure(module[ptr:ptr+len(original_bytes)]==original_bytes and
                   original_bytes[3:-2].decode('cp932').strip()==jp,'Prelude 显示载荷',sid)
            _,text_sha,code_sha=original(module,pc,ptr,original_bytes[3:-1].decode('cp932'),True)
            evidence.append(['otp',scene,pc,pc+4,pc+36,pc+76,'门牌' if 'ＳＴＡＦＦ' in jp else '停顿',
                             lines[n-1]['id'] if n else '',lines[n+1]['id'] if n+1<len(lines) else '',sid,
                             '原显示，保留','原入口或前等待，手动推进，返回值 0 续行',text_sha,source_sha,code_sha,
                             json.dumps(condition,ensure_ascii=False,separators=(',',':'))])
    ensure(len(evidence)==32,'Prelude 原位数')
    return evidence
