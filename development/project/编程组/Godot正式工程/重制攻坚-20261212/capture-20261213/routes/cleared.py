"""Batch-bound common route reduction. No direct loads of user save data."""
from pathlib import Path
import json
import argparse
from supply import BASE, DATA, HERE, PIN, read, digest, make_jobs, require, output, frontier, unavailable, load_take, key
from line_plan import dialogue

BATCH = 'ab24b7941c64'
ROOTS = {'production':BATCH,'refill-'+BATCH:'a4bbfc49d10e','surge-'+BATCH:'2b8bc9b4b1f0'}
PRODUCTION = BASE / 'production'
OPT = PRODUCTION / ('cleared-r01-' + BATCH + '.json')
# Scene seen at chapter selection, its displayed line, final ordinary page,
# complete pre-roll length, then first observer-visible target action.
CUTS = {
 'common-170-alt-472':('OT:s04_06j1.sob','line-13','line-123',33,'ot-approx:s04_06k.sob:616'),
 'common-189':('OT:s01_08b.sob','line-13','line-357',107,'native-bgm-692'),
 'common-232-alt-585':('OT:s01_14g.sob','line-13','line-107',39,'ot-approx:s01_14i.sob:808'),
 'common-028-alt-193':('OT:s01_04j.sob','line-9','line-120',43,'native-bgm-692'),
}
FORKS = {'common-021-alt-352':'common-020','common-029-alt-359':'common-028-alt-193',
         'common-198-alt-555':'common-195','common-204-alt-560':'common-203'}
CUE_BANK = 'a9d44b362487f3ae3152de4bcff57e824d2b7924ac93945c8246c8ba510ac482'


def dependencies(v):
    return tuple(dict.fromkeys(v[a] for a in ('predecessor','prerequisite') if a in v))


def pre_lines(cat, node, overlays):
    meta = cat['nodes'][node]
    path = DATA.parent / meta['program']
    require(meta['age']=='normal' and digest(path)==meta['sha256'], 'Pre-roll asset: '+node)
    if node in overlays:
        return overlays[node]['steps']
    return [s['id'] for s in read(path)['steps'] if s['kind']=='line']


def reduce_jobs(base, cat):
    require(len(base)==644, 'Unexpected original count')
    require(digest(DATA/'session-cue-catalog-r01.bin')==CUE_BANK, 'Cue bank drift')
    overlays = dialogue(cat)
    items = base.copy()
    for k, (node,first,last,count,start) in CUTS.items():
        row = dict(base[k])
        lead = pre_lines(cat, node, overlays)
        require((lead[0],lead[-1],len(lead))==(first,last,count), 'Lead pages: '+k)
        require(row.pop('predecessor')==row['prerequisite'] and
                row['entry']['expected_reference']==node.split(':')+[last], 'Lead source: '+k)
        target = ':'.join(row['capture_start'])
        lines = pre_lines(cat,target,overlays)
        require(len(lines)==row['required_completed_lines'][target] and lines[-1]==row['required_last_lines'][target],
                'Target dialogue: '+k)
        row.update(cleared_cut=BATCH+'-r01',required_line_steps={target:lines},entry=dict(kind='chapter',chapter_id=node),prerequisite='common-002',
                   natural_lead=node,expected_preroll_first_steps={node:first},
                   expected_first_steps={':'.join(row['capture_start']):start})
        row['max_raster_seconds'] += 21*count
        row['max_wall_seconds'] = 12*row['max_raster_seconds']+300
        row['max_bytes'] = row['scratch_cap_bytes'] = row['max_bytes']+17000000*count
        require(row['max_raster_seconds']<=10800, 'Lead budget: '+k)
        items[k] = row
    for k, parent in FORKS.items():
        p = items[parent]
        require(key(p['checkpoint_at'])==base[k]['entry']['expected_reference'] and
                p['stop']['kind']=='before_scene' and
                [p['stop']['source'],p['stop']['scene']]==base[k]['capture_start'], 'Fork source: '+k)
        items[k] = dict(base[k], predecessor=parent, prerequisite=parent)
    need = set()
    def retain(k):
        if k in need:
            return
        for parent in dependencies(items[k]):
            retain(parent)
        need.add(k)
    for k, v in items.items():
        if v['delivers']:
            retain(k)
    result = {}
    for k, v in items.items():
        if k not in need:
            require(not v['delivers'] and not v['output_segments'] and v.get('compare_with') in need,
                    'Not a redundant comparison: '+k)
            continue
        require(all(p in result and p not in FORKS for p in dependencies(v)), 'Order or fork descendants: '+k)
        if k in CUTS or k in FORKS or any('reference_route_arc' in result[p] for p in dependencies(v)):
            v = dict(v)
            for field in ('route_arc','route_state'):
                v['reference_'+field] = v.pop(field)
        result[k] = v
    require(len(result)==468 and sum(len(v['delivers']) for v in result.values())==269,'Coverage drift')
    return result


def validate_rows(base, jobs, states):
    require(set(states)==set(ROOTS), 'Registry mismatch')
    for root, batch in ROOTS.items():
        state = states[root]
        require(state['batch']==batch, 'Other production batch: '+root)
        for k,row in state['jobs'].items():
            require(k in jobs, 'Registered job would be retired: '+k)
            if jobs[k]==base[k]:
                continue
            # Only a task already issued by this exact candidate may be present.
            path = BASE / root / 'inputs' / (row['sha']+'.json')
            require(root=='production' and path.resolve()==path and path.is_relative_to(PRODUCTION/'inputs')
                    and path.is_file() and digest(path)==row['sha'], 'Missing frozen input: '+k)
            registered = read(path)
            if registered['entry']['kind']=='slot':
                require(registered['entry'].pop('seed_files',None), 'Missing frozen checkpoint: '+k)
                if 'expected_first_steps' not in jobs[k]:
                    starts = registered.pop('expected_first_steps',{})
                    if k in FORKS:
                        require(set(starts)=={':'.join(jobs[k]['capture_start'])} and all(starts.values()),
                                'Missing inherited start: '+k)
                if 'expected_preroll_first_steps' not in jobs[k]:
                    registered.pop('expected_preroll_first_steps',None)
            require(registered==jobs[k], 'Registered job conflicts with cleared plan: '+k)


def validate_take(path, row, info, cat, overlays):
    k = row['id']
    if k not in CUTS:
        return
    actual = read(path/'assignment.json')
    require(actual==row, 'Cleared assignment drift: '+k)
    node, first, last, count, start = CUTS[k]
    timeline = path/'timeline.jsonl'
    require(digest(timeline)==info[1]['timeline_sha256'], 'Cleared timeline drift: '+k)
    observed, lead, body, choices = [], [], [], []
    with timeline.open(encoding='utf-8-sig') as file:
        for line in file:
            event = json.loads(line)
            if event['event'] not in ('scene_boundary','line_complete','choice_confirm','boundary'):
                continue
            ref = event['reference']
            name = ref['source']+':'+ref['scene']
            if event['event']=='choice_confirm':
                require(len(observed)==2 and len(body)==row['min_dialogue'], 'Choice timing: '+k)
                choices.append((name,ref['step'],event['row'],event['option_id']))
            elif event['event']=='boundary':
                observed.append((name,'end',False))
            elif event['event']=='scene_boundary':
                observed.append((name,ref['step'],event['kept']))
            elif not event['kept']:
                require(len(observed)==1 and name==node, 'Unrelated lead scene: '+k)
                lead.append(ref['step'])
            else:
                require(len(observed)==2 and name==':'.join(row['capture_start']), 'Unexpected captured scene: '+k)
                body.append(ref['step'])
    required = [(v['source']+':'+v['scene'],step,v['row'],v['option_id']) for step,v in row.get('choices',{}).items()]
    target = ':'.join(row['capture_start'])
    stop = row['stop']['source']+':'+row['stop']['scene']
    require(choices==required and body==row['required_line_steps'][target], 'Choice or target lines: '+k)
    require(observed==[(node,first,False),(target,start,True),(stop,'end',False)]
            and lead==pre_lines(cat,node,overlays), 'Lead coverage or first action: '+k)


def validate_assignment(out, assignment, timeline_sha256):
    k = assignment['id']
    require(k in CUTS and assignment.get('cleared_cut')==BATCH+'-r01','Invalid cleared entry')
    cat = read(HERE/'catalog.json')
    row = reduce_jobs(make_jobs(cat), cat)[k]
    require(assignment==row, 'Different cleared assignment: '+k)
    validate_take(out,row,(None,dict(timeline_sha256=timeline_sha256)),cat,dialogue(cat))


def build(paths, out, states):
    cat = read(HERE/'catalog.json')
    require(digest(HERE/'catalog.json')=='2aa61fb3acdd11fc5a751a4d38945890e8ce22f5cd7dafc6b6090ad46e6f8a43'
            and cat['release_pck_sha256']==PIN and all(digest(DATA/k)==v for k,v in cat['inputs'].items()),
            'Release drift')
    base = make_jobs(cat)
    jobs = reduce_jobs(base,cat)
    validate_rows(base,jobs,states)
    overlays = dialogue(cat)
    takes, rejected = {}, {}
    for f in paths:
        try:
            k, info = load_take(Path(f), jobs, cat)
            require(k not in takes, 'Duplicate successful job')
            validate_take(Path(f),jobs[k],info,cat,overlays)
            takes[k] = info
        except (OSError,ValueError,KeyError,TypeError) as e:
            rejected[str(f)] = '回执不可用 '+str(e)
    retry = {}
    ready, waiting, valid, failed = frontier(jobs,takes,retry)
    for row in ready:
        k = row['id']
        if k in FORKS:
            require(row.get('expected_first_steps',{}).get(':'.join(row['capture_start'])),
                    'Missing observed first action: '+k)
    holds = unavailable(jobs)
    pending = {**holds,**rejected,**failed}
    out.mkdir(exist_ok=True,parents=True)
    files = [output(out,v) for v in ready if v['id'] not in holds]
    index = dict(jobs=files,blocked=pending,unavailable=holds,runtime_errors={**rejected,**failed},
                 retry_sources=retry,waiting=waiting,complete=not pending and len(valid)==len(jobs),
                 normal_root_complete=all(k in valid for k,v in jobs.items() if 'natural_lead' not in v),
                 received=len(valid),total=len(jobs),route_mode='cleared-r01',batch=BATCH)
    output(out,index,'index.json')
    return index


def run_if_enabled(args):
    if not OPT.exists():
        return False
    parser = argparse.ArgumentParser()
    parser.add_argument('--takes',required=True,type=Path)
    parser.add_argument('--out',required=True,type=Path)
    a = parser.parse_args(args)
    if a.out.absolute()!=PRODUCTION/'plans':
        return False
    require(a.takes.absolute()==PRODUCTION/'successful.json' and a.takes.resolve()==a.takes.absolute()
            and a.out.resolve()==a.out.absolute() and OPT.resolve()==OPT,'Opt-in paths mismatch')
    require(read(OPT)==dict(batch=BATCH,mode='cleared-r01',sha256=digest(Path(__file__))),
            'Unexpected explicit cleared mode or batch')
    states = {k:read(BASE/k/'state.json') for k in ROOTS}
    paths = read(a.takes)
    require(isinstance(paths,list) and all(isinstance(p,str) for p in paths),'Expected successful paths')
    result = build(paths,a.out.absolute(),states)
    print(result['received'],len(result['jobs']),len(result['waiting']),len(result['blocked']))
    return True
