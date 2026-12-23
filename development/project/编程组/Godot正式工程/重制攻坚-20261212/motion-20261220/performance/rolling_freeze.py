"""Read-only audit of experiment05b. Freeze only in performance/rolling05b.
No edits to the active project, seals, bridge, engine, player or test host.
"""
from __future__ import annotations
from pathlib import Path
import argparse, bisect, difflib, json, re, sys
from diagnose import BASE, F, HERE, I, sha
from validator_chains import audit
from rolling_speed import analyze
from proof04 import BASE_PIN
from check_rolling04 import MASK

TRIAL=HERE/'experiment05b'
DEST=F/'rolling05b'
BR='formal/presentation.gd'
PIC='formal/unified_picture_store.gd'
CAT='formal/presentation_catalog.gd'
MIX='formal/ot_approx_transition_adapter.gd'
PREV='c23c1defb90d38eae15775660d418a9003c2dbbe03a9f46bf1fec47f27f35613'
BRIDGE9='e8500a88a72ce9c528e4b8555c4d41dba8c5036c9d00383d5c226e37931d07dd'
REBASED='8f2a21715cdb2133b9464cf70288470d122638cbb69b14e417fb2abda85e67ca'
RECEIPTS={
    'speed02':'df396b1f882c64bc344f36398ddbfc1b82605e0bb2826c4d0adb2e4a23b59961',
    'cadence02':'86f5f67747208bf4ae86f42b667bb90069aa006c698a3d250c1db0844640d0d4',
    'cadence01':'9eb7e3326d7fea6fb703a53efaf24110fbb5e5e8db8f55bcc66d058387fe6a83',
    'raster05':'38e431f91dfb32b32f3565f6ef051c2259c8d1bb1b6893c38adc50e02124872d',
    'early02':'d35fde6963f86b5f8e6537e546b758501699e421f1e809bd69036ef6f829213d',
}

def fixed(file,digest):
    assert file.resolve().drive.upper()=='X:'
    raw=file.read_bytes()
    assert sha(raw)==digest,file
    return raw

def encode(doc):
    return (json.dumps(doc,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode('utf8')

def bridge(original,trial):
    raw=fixed(TRIAL/'bridge_trial.json','26eeea63f41b6981ccea7a5bbea704aa155479cd9305d8eebba4aad7f80a1a24')
    pairs=[(a.encode(),b.encode()) for a,b in json.loads(raw)]
    unique=dict(pairs)
    assert len(pairs)==4 and len(unique)==3 and all(unique[a]==b for a,b in pairs)
    def patched(source):
        found=list(re.finditer(b'|'.join(re.escape(w) for w in unique),source))
        assert [m.group() for m in found]==[a for a,b in pairs]
        assert [source[:m.start()].count(b'\n')+1 for m in found]==[602,628,2269,2322]
        for m in reversed(found):
            source=source[:m.start()]+unique[m.group()]+source[m.end():]
        return source
    assert patched(original)==trial
    folder=F.parent/'bridge'
    old=next(file for file in [folder/'archive/r09/project'/BR,folder/'project'/BR]
             if file.exists() and sha(file.read_bytes())==BRIDGE9)
    owner=fixed(old,BRIDGE9)
    merged=patched(owner)
    assert sha(merged)==REBASED
    for x,y in ((original,owner),(trial,merged)):
        left=x.splitlines(True);right=y.splitlines(True)
        assert len(left)==len(right)
        assert [i+1 for i,(a,b) in enumerate(zip(left,right)) if a!=b]==[1207,1222]
    return raw,{'owner':'bridge','base':sha(original),'trial':sha(trial),'r09':sha(owner),
                'r09_plus_trial_in_memory_only':sha(merged),'recipe_sha256':sha(raw),
                'lines':[602,628,2269,2322],'r09_other_lines':[1207,1222]}

def parts(original,candidate,key):
    # Identify independent code ranges, all on exact pinned inputs.
    left=original.splitlines(True);right=candidate.splitlines(True)
    names=['live_cache','rolling_route'] if key==CAT else [
        'site_index','site_index','site_index','rolling_window','rolling_claim','live_cache']
    changes=[x for x in difflib.SequenceMatcher(None,left,right,autojunk=False).get_opcodes() if x[0]!='equal']
    assert len(names)==len(changes)
    chunks=[]
    only=list(left)
    for name,(_,x,y,z,w) in reversed(list(zip(names,changes))):
        chunks.append({'purpose':name,'base_half_open_zero':[x,y],'trial_half_open_zero':[z,w],
                       'original_sha256':sha(b''.join(left[x:y])),'added_sha256':sha(b''.join(right[z:w]))})
        if name.startswith('rolling_'):
            only[x:y]=right[z:w]
    narrow=b''.join(only)
    assert b'_request_sites' not in narrow and b'peek_motion_texture' not in narrow and b'cached_motion_texture' not in narrow
    assert b'preflight_inherited(' in narrow if key==CAT else b'RasterWindow' in narrow
    return {'ranges':list(reversed(chunks)),'hypothetical_rolling_only_sha256_never_tested':sha(narrow)}

def counters():
    result={}
    for name in ['cross01-trip','cross02-trip']:
        raw=(I/'metrics'/name/'timing.json').read_bytes()
        frames=json.loads(raw)['events']
        table=[]
        for e in frames:
            if e[0]!='diagnostic':continue
            obs=e[3]; pic=obs['peek']['pictures']
            table.append({'tag':obs['tag'],**{k:pic.get(k,{}).get('count',0) for k in [
                'exact_requests_at','preflight_ot_selection','first_open_hash','preflight_hash']}})
        assert [r['tag'] for r in table[:3]]==['first','cross_before','cross_after']
        assert [r['preflight_ot_selection'] for r in table[:3]]==[0,0,107]
        assert [r['exact_requests_at'] for r in table[:2]]==[56,56]
        assert [r['preflight_hash'] for r in table[:3]]==[0,0,31]
        assert [r['preflight_ot_selection'] for r in table if r['tag'] in ['api_load','log','flow']]==[214,321,428,535]
        result[name]={'sha256':sha(raw),'prior_instrumented_profiles_not_roll05b':table}
    return result

def gaps():
    evidence={}
    for version,series in [('cadence01',['roll01-trip','roll02-trip','bab02-trip']),('cadence02',['roll03-trip','roll04-trip'])]:
        rows={v['label']:v for v in json.loads(fixed(HERE/(version+'.json'),RECEIPTS[version]))['records']}
        for label in series:
            rec=rows[label]
            t=json.loads(fixed(I/'metrics'/label/'timing.json',rec['evidence']['timing.json']))
            timings=[v['t'] for v in t['lines']]
            out=[]
            for l,r in zip(t['frames'],t['frames'][1:]):
                if not (l[1]==r[1]=='r10_advance' and r[0]-l[0]>100000):continue
                idx=bisect.bisect_right(timings,l[0])-1
                assert idx>=0
                out.append([t['lines'][idx]['at'],l[0],r[0]-l[0]])
            points=[[e[3]['at'],e[3]['history']] for e in t['events'] if e[0]=='point']
            assert all(('from' in v)==v['op'].startswith('api_') for v in t['runs'])
            ops=[[v['op'],v.get('from'),v['to'],v['verified']] for v in t['runs']]
            assert len(points)==9 and len(ops)==6 and all(a[-1] for a in ops)
            evidence[label]={'points':points,'operations':ops,'r10_over100ms_by_preceding_line_and_start_us_duration_us':out}
    assert len({sha(encode(x['points'])) for x in evidence.values()})==1
    assert len({sha(encode(x['operations'])) for x in evidence.values()})==1
    return evidence

def prepare():
    assert F.drive.upper()=='X:' and sys.dont_write_bytecode and __debug__
    pins={item['path']:item['sha256'] for item in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    disk={key:fixed(BASE/key,pins[key]) for key in (BR,CAT,PIC,MIX,'formal/ot_opening_background_decode.gd')}
    delta=fixed(TRIAL/'diagnostic/delta.json','6da96505962b068f57587486b708a70dfe69c2ac0dbe7b2ae64d122d81be9f6d')
    trial=json.loads(delta)
    assert trial['pck']==MASK and trial['base']==BASE_PIN and trial['diagnostic'] and not trial['publishable']
    assert set(trial['overlay'])=={BR,CAT,PIC}
    fixed(TRIAL/'diagnostic/Wingless.pck',MASK)
    versions={key:fixed(TRIAL/'project'/key,pin) for key,pin in trial['overlay'].items()}
    recipe,connection=bridge(disk[BR],versions[BR])
    mix=json.loads(fixed(F/'archive/mix07/seals/mix07.json',PREV))
    assert mix['base']==BASE_PIN and set(mix['files'])=={MIX} and mix['files'][MIX]['before']==pins[MIX]
    move=fixed(F/'archive/mix07/project'/MIX,mix['files'][MIX]['sha256'])
    proposed={MIX:move,CAT:versions[CAT],PIC:versions[PIC]}
    changes={k:{'before':pins[k],'sha256':sha(raw),'bytes':len(raw)} for k,raw in proposed.items()}
    variants={k:parts(disk[k],versions[k],k) for k in (CAT,PIC)}
    verifier='formal/ot_opening_background_decode.gd'
    assert b'hash.update(raw)' in disk[verifier] and b'hash.finish().hex_encode() != sha' in disk[verifier]
    assert versions[PIC].count(b'FileAccess.get_sha256(')==disk[PIC].count(b'FileAccess.get_sha256(')
    assert versions[PIC].count(b'WorkerThreadPool.add_task(job.decode')==1
    combo={k:sha(v) for k,v in proposed.items()}
    baseline=fixed(I/'release/combined07/delta.json','d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341')
    fixed_overlay={k:v['sha256'] for k,v in json.loads(baseline)['overlay'].items()}
    assert (set(combo)|{BR})&set(fixed_overlay)=={MIX}
    scenarios={'measured_trial':trial['overlay'],'mix07_original_bridge':{**combo,BR:sha(versions[BR])},
        'mix07_r09_preview':{**combo,BR:REBASED},
        'combined07_other_overlays_plus_replacements_for_chain_intersection_only':{**fixed_overlay,**combo,BR:REBASED}}
    chains=audit(scenarios)
    for owner,row in chains.items():
        assert not any(owner in paths for paths in scenarios.values())
        assert all(item['match'] and not item['modified'] for item in row['experiments'].values())
    assert [row['chain_size'] for row in chains.values()]==[12,19,34,11]
    docs={k:json.loads(fixed(HERE/(k+'.json'),v)) for k,v in RECEIPTS.items()}
    assert docs['speed02']==analyze('roll03-trip','roll04-trip')
    status={'scope':'isolated review only, not a release seal or an approval for a combined package',
        'settings02':BASE_PIN,'trial_pck_no_publish':MASK,'diagnostic_delta':sha(delta),'performance_inputs':changes,
        'mix07_archive':PREV,'companion_bridge_by_bridge_owner_only':connection,'blocks':variants,
        'worker_hash_on_already_read_bytes':pins[verifier],'combined07_reference_only':sha(baseline),
        'unchanged_fast_checks':chains,'engine_evidence':RECEIPTS,
        'prior_profile_counts':counters(),'timing_points':gaps(),'audit_tool':sha(Path(__file__).read_bytes())}
    files={'project/'+k:raw for k,raw in proposed.items() if k!=MIX}
    files['review-inputs.txt']=''.join(k+'\n' for k in sorted(proposed)).encode()
    files['bridge_trial.json']=recipe
    files['evidence.json']=encode(status)
    return files

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',action='store_true')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    assert not (args.freeze and args.verify)
    docs=prepare()
    assert DEST.resolve()==F.resolve()/'rolling05b'
    if args.freeze:
        assert not DEST.exists()
        for name,data in docs.items():
            path=DEST/name
            assert path.resolve().is_relative_to(DEST.resolve())
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as handle:handle.write(data)
    for name,data in docs.items():
        if args.freeze or args.verify:assert fixed(DEST/name,sha(data))==data
        print(name,len(data),sha(data))

if __name__=='__main__':
    main()
