"""Independent checks over a frozen personal template folder. No writes or runtime calls."""
import csv, json, sys
from copy import deepcopy
from pathlib import Path
from collections import Counter
from prepare import J, DEST, PIN, ROLES, BATCH, read, digest, require, key, refname
from catalog import DATA
from test_supplement import worker

def check(folder):
    root=folder.resolve(strict=True)
    require(root.parent==DEST and root.name.startswith('personal-r01-'),'Unexpected folder')
    index=read(root/'index.json')
    require(index['jobs']==[] and index['complete']is False and index['blocked'] and index['candidate_only'],'Dispatchable data')
    require(index['generator_sha256']==digest(Path(__file__).with_name('prepare.py')) and index['catalog_sha256']==digest(J/'catalog.json'),'Source drift')
    for name,sha in index['verified_files'].items():
        require(Path(name).name==name and digest(root/name)==sha,'Artifact drift')
    all_jobs=read(root/'templates.json');evidence=read(root/'evidence.json')
    require(all_jobs['candidate_only']and all_jobs['release_pck_sha256']==PIN and all_jobs['common_batch']==BATCH,'Release drift')
    plans=all_jobs['templates'];bound=evidence['common_receipts'];c=read(J/'catalog.json')
    atlas=read(DATA/'流程图/route-atlas-r01.json')['main_reachability']
    tags=[c['nodes'][atlas['chapters'][n]]['id']for n,_,_ in atlas['states']]
    roles={v['id']:v for v in c['nodes'].values()if v['route']in ROLES}
    films={f['id']:f for f in c['media']if f['kind']=='ed'and c['nodes'].get(refname(f['trigger']),{}).get('route')in ROLES}
    require(len(roles)==213 and len(films)==7 and len(plans)==201,'Denominator')
    for k,row in bound.items():
        f=Path(row['take'])
        require(f.resolve()==f and f.is_relative_to(DEST.parent),'Outside capture workspace')
        require(digest(f/'receipt.json')==row['receipt_sha256']and digest(f/'timeline.jsonl')==row['timeline_sha256'],'Bad witness hash')
        real=read(f/'receipt.json')
        require(real['closed']and real['terminal']['all_ages']and real['terminal']['code']==0 and real['job_id']==k,'Bad witness')
        require(real.get('checkpoint_files',[])==row['checkpoint_files']and real['terminal']['end_reference']==row['end_reference'],'Witness payload drift')
        for item in row['checkpoint_files']:
            p=Path(item['path'])
            require(p.resolve()==p and p.is_relative_to(f/'roaming')and digest(p)==item['sha256'],'Stale checkpoint')
    with (root/'片名核对.tsv').open(encoding='utf-8-sig',newline='')as f:
        listing=list(csv.DictReader(f,delimiter='\t'))
    require(len(listing)==len(set(r['片名候选'].casefold()for r in listing))==220,'Names')
    book={r['编号']:r for r in listing};require(book.keys()==roles.keys()|films.keys(),'Wrong list IDs')
    phase={};seen=set();delivered=set();external=Counter();count=0;panel=set()
    for k,wrapper in plans.items():
        t=wrapper['task'];path=wrapper['path'];end=wrapper['stop'];body=wrapper['body'];parent=t.get('predecessor')
        require(k==t['id']==t['job_id'] and t['scope']=='personal'and wrapper['candidate_only']and not wrapper['registered'],k)
        require(t['release_pck_sha256']==PIN and not t.get('skip')and not t.get('fast_forward'),k)
        ent=t['entry'];origin=t.get('predecessor')
        if ent['kind']=='slot':
            require(ent['key']=='latest_quick' and origin==t['prerequisite'],k)
            if origin in plans:
                require(origin in phase and key(plans[origin]['task']['checkpoint_at'])==ent['expected_reference'] and not ent.get('seed_files'),k)
                src=phase[origin].copy()
            else:
                require(origin.startswith('common-'),k)
                if origin in bound:require(ent['seed_files']==bound[origin]['checkpoint_files']and ent['seed_files'],k)
                else:require(not ent.get('seed_files')and any('快档' in s for s in wrapper['holds']),k)
                src={i for i,name in enumerate(tags)if name==path[0]}
                external['bound_slot'if ent.get('seed_files')else 'waiting_slot']+=1
            require(c['nodes'][':'.join(ent['expected_reference'][:2])]['id']==path[0],k)
        else:
            require(ent['kind']=='chapter' and c['nodes'][ent['chapter_id']]['age']=='normal'and c['nodes'][ent['chapter_id']]['id']==path[0] and wrapper['preroll'],k)
            src={i for i,name in enumerate(tags)if name==path[0]}
            external['card']+=1
        # At a saved menu the next task may select another row. Propagate the
        # state immediately before the final edge, never the sibling's exit.
        for offset,(u,v)in enumerate(zip(path,path[1:])):
            if end and offset==len(path)-2:phase[k]=src.copy()
            src={dest for i in src for dest,m,row in atlas['states'][i][2] if tags[dest]==v and
                (m<0 or t.get('choices',{}).get(atlas['menus'][m].rsplit('@',1)[1],{}).get('row')==row)}
            require(src,f'Inconsistent history {k} {u} to {v}')
        if end:require(c['nodes'][refname(t['stop'])]['id']==end,k)
        else:require(t['completion_return']and any(not atlas['states'][i][2]for i in src),k)
        if ent['kind']!='slot'or ent.get('seed_files'):worker.validate_job(t)
        require(t['capture_start']==t['expected_scenes'][0]and [c['nodes'][':'.join(pair)]['id']for pair in t['expected_scenes']]==body,k)
        for pair in t['expected_scenes']:
            scene=':'.join(pair);v=c['nodes'][scene];seq=t['required_line_steps'].get(scene,[])
            require(v['age']not in ('excluded','replacement_only'),k)
            if v['age']=='partial':
                require(t['age_replacements'][scene]==v['replacements'],k);panel.add(v['id'])
            require(len(seq)==len(set(seq))==t['required_completed_lines'][scene],k)
            if seq:require(t['required_last_lines'][scene]==seq[-1],k)
        require(t['delivers']==[s['id']for s in t['output_segments']],k)
        for segment in t['output_segments']:
            sid=segment['id'];row=book[sid]
            require(sid not in delivered and row['工单']==k and int(row['码率Mbps'])==segment['capture_mbps'],k)
            if sid in roles:
                require(roles[sid]['node']==segment['scene_key']and segment['capture_mbps']==4 and segment['kind']=='story',k)
                count+=t['required_completed_lines'][segment['scene_key']]
            else:
                require(segment['kind']=='ed'and segment['capture_mbps']==6 and wrapper['film_review'],k)
                if films[sid]['mode']=='native_credits':
                    require(segment['native_identity']==films[sid]['native_identity']and segment['start']['event']=='native_credit_begin'and segment['end']['event']=='native_credit_end',k)
                else:require(t['required_movie']==Path(films[sid]['path']).name and segment['start']['event']=='movie_begin'and segment['end']['event']=='movie_gone',k)
            delivered.add(sid)
        seen.update(zip(path,path[1:]))
    require(delivered==set(book) and count==33651 and len(panel)==12,'Delivery denominator')
    require({tuple(edge)for edge in evidence['active']}<=seen and len(evidence['gaps'])==7,'Gate denominator')
    return dict(templates=len(plans),deliveries=len(delivered),external=dict(external),verified_receipts=len(bound),checked_edges=len(seen),ordered_lines=count,partial=len(panel),dispatchable=0)
if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])),ensure_ascii=False))
