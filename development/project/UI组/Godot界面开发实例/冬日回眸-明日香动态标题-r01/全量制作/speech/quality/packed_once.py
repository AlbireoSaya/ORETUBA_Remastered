"""One bounded offline pass against the frozen build01 receipts.

Default command 'plan' reads build01, signed prior trials and prior scripts
only. Name a sampling stage only after its private runner has sealed it.
This never starts a game or writes an image. The historical validators remain
immutable. Output lives in the existing quality folder on X.
"""
from pathlib import Path
from collections import Counter
import argparse, difflib, hashlib, json, math, re, subprocess, sys
import numpy as np
import audit as A
import changes as V
import controls as K
import packed_regions as P
import packed_tracks as T
import continuous as C
import lag_check as L
import highlights as H
import frames as F
import signals as S
from frames import HERE,TMP,RELEASE,PHASE,CAT,HELD,ident,load,sha,evidence,VOICE_SHA
from audit import serial,jsonl,persist
assert __debug__ and TMP.resolve().drive.upper()=='X:' and HERE.resolve().drive.upper()=='X:'
BUNDLE='build01'
BUILD=RELEASE/BUNDLE
LABEL='set08'
FULL='tracks05'
SHORT='small03'
OLD='set07'
TRIALS=P.TRIALS
RUN='r01'
PACK='ddd6963293bdcf8175a59e4c5f228180835c3d272798fc1bf2b5451e54c32685'
STAGED='51fe4abb8a99ff6d97a4825f24404cbe6e2332e5ba47bc95ea4dc2c70d662b54'
INVENTORY='fc2fb5bd558ba534a224377ab4247269e06b5327a90628cff9369785718b007c'
TRIAL='744fff7d31e5b75c1c4c1759bacb6530ab2c9c6c01371502279338b4f2cd1af8'
FIRST='99a3ecc9e78d2f164d2eff909a2c6ed60ca6df63d3e6b968badc9daef124fd53'
BINDER='motion/faces/speech.gd'
BIND0='52e92c62c9e129e3e5cb176032d4475182a05b410207972a764b8f49e990f433'
BIND1='b6cbf62c3bb4ef60943c6ccdfb1f137eeb145bb6b6c221d219e78486f94c1427'
FIXED={'packed_regions.py':'ca167f6c4128c8a22e355860825cc920e7b5da7e0008f134375e6d739ed8f2e6',
       'packed_tracks.py':'f25a352d55c735ad9a0c35040bb5a78c297d835f4d4aa15331e2e746429f224a',
       'continuous.py':'aa4ccea21207c2354d92cebc525ee7ea3b7ff09c6b18a472e36cd7dbeda2a03c',
       'lag_check.py':'38e5107184592afbb86fe9a05076adb448929ef3f658ad9cca69f25ba9085991'}
OTHER=('motion/faces/speech.gdshaderinc','motion/faces/speech.json','motion/gateway/gallery.gd','motion/actors/stage.gd')
def digest(blob):return hashlib.sha256(blob).hexdigest()
def certificates():
    assert sha(BUILD/'staged.json')==STAGED and sha(BUILD/'inventory.json')==INVENTORY
    stage=load(BUILD/'staged.json');store=load(BUILD/'inventory.json')
    built=RELEASE/'Windows/AsukaMotion.pck'
    assert stage['tag']==BUNDLE and len(store)==stage['entries']==322
    assert built.stat().st_size==stage['bytes'] and sha(built)==stage['pack']==PACK
    assert stage['assets']==load(RELEASE/'baseline.json')['assets']==load(BUILD/'actual.json')['assets']
    src=stage['source']
    assert src['motion/faces/speech.json']==P.V7 and src['motion/voices/index.json']==VOICE_SHA
    for path in ('motion/faces/speech.json','motion/voices/index.json','motion/portraits/index.json'):
        assert store[path]['sha256']==src[path]
    for path in (BINDER,'motion/faces/face.gd','motion/gateway/gallery.gd','motion/actors/slot.gd'):
        assert store[path+'c']['sha256']==stage['scripts'][path]
    for name,h in FIXED.items():assert sha(HERE/name)==h
    assert sha(TMP/TRIALS/RUN/'manifest.json')==TRIAL and sha(TMP/OLD/RUN/'manifest.json')==FIRST
    doc,old=V.read(TMP/TRIALS/RUN);initial,original=V.read(TMP/OLD/RUN)
    assert set(old)==set(original)=={o['id']for o in CAT.values()}and len(old)==1667
    assert doc['tools']==initial['tools']=={p.name:sha(p)for p in
          [HERE/'frames.py',HERE/'signals.py',HERE/'periphery.py',HERE/'audit.py',HERE.parent/'profile/sources.py',A.CIG]}
    plans=C.planned(RUN)
    assert len(plans['ids'])==35 and plans['frames']==12546 and plans['fps']==60
    assert src['motion/gateway/gallery.gd']==C.GALLERY
    assert F.sha(F.BASE/'portraits/index.json')==F.DATA
    assert sha(F.SP/'project/motion/portraits/index.json')==src['motion/portraits/index.json']
    return stage,doc,old,original,plans

def RUN_DIR(name):return TMP/name/RUN
def binding(src):
    before,old=P.overlay('teeth06')
    assert old[BINDER]==BIND0 and src[BINDER]==BIND1 and all(old[f]==src[f]for f in OTHER)
    assert before==sha(RELEASE/'baseline.json')
    files=[RELEASE/'history'/(token+'.gd') for token in (BIND0,BIND1)]
    assert [sha(f)for f in files]==[BIND0,BIND1]
    x,y=[f.read_text('utf8').splitlines()for f in files]
    # Only the exact approved local-pigment list and the missing-donor check
    # may be new. All remaining lines are pinned to the sampled earlier code.
    changes=[(tag,i,j,k,t)for tag,i,j,k,t in difflib.SequenceMatcher(None,x,y,autojunk=False).get_opcodes()if tag!='equal']
    assert all(tag=='insert'or (tag=='delete'and all(not q.strip()for q in x[i:j]))for tag,i,j,k,t in changes)
    added='\n'.join(s for tag,i,j,k,t in changes if tag=='insert'for s in y[k:t])
    local=set(re.findall(r'"(portrait:[a-z0-9_]+)"',added))
    assert len(local)==15 and 'const LOCAL_LIPS := [' in added
    assert 'if not native and donor.is_empty() and (not str(row.get("donor","")).is_empty() or not LOCAL_LIPS.has(id)):'in added
    data=F.cache_profiles(P.V7)
    assert set(data)=={o['id']for k,o in CAT.items()if k not in HELD}and len(data)==1663
    native={uid for uid,z in data.items()if z['kind']=='cavity'}
    lookup={uid:z['donor']for uid,z in data.items()if z.get('donor')}
    assert set(data)-native-set(lookup)==local
    assert len(native)==595 and len(lookup)==1053 and len(set(lookup.values()))==100
    donor_assets=set()
    for uid,other in lookup.items():
        p=data[uid];d=data[other];card=CAT[ident(other)]
        assert card['eligible']and card['actor_id']==CAT[ident(uid)]['actor_id']and card['actor_id']
        assert d['kind']=='cavity'and 'turn' not in d and not card.get('recipe_id')
        assert re.fullmatch('[0-9a-f]{64}',card['sha256']) and card['bytes']>0
        assert card['file']=='res://motion/assets/'+card['sha256']+'.blob'
        donor_assets.add(card['sha256'])
        a,b,c,z=p.get('donor_band',[.115,.885,.15,.85])
        assert 0<=a<b<=1 and 0<=c<z<=1
        w,h=card['size']
        assert max(0,math.floor(d['x'][0])-2)<min(w,math.ceil(d['x'][1])+3)
        assert max(0,math.floor(min(d['upper']))-2)<min(h,math.ceil(max(d['lower']))+3)
    return dict(earlier=BIND0,current=BIND1,blocks=changes,local=sorted(local),native=len(native),users=len(lookup),
            references=len(set(lookup.values())),asset_keys=len(donor_assets),kind=Counter(v['kind']for v in data.values()),
            profile=P.V7,guard='The live per-state donor binding is checked separately when set08 is signed.')


def portrait_geometry(stage):
    src=stage['source']
    path='motion/portraits/index.json'
    original=load(F.BASE/'portraits/index.json')
    current=load(F.SP/'project'/path)
    assert original.keys()==current.keys() and original['version']==current['version']
    occ=[];eye=[];final={}
    for a,b in zip(original['portraits'],current['portraits'],strict=True):
        uid=b['id'];key=ident(uid)
        assert key not in final and F.ROWS[key]==a
        assert all(a[k]==b[k]for k in a.keys()|b.keys()if k!='facial')
        f,g=a['facial'],b['facial']
        assert all(f[k]==g[k]for k in f.keys()|g.keys()if k not in ('occlusion','eyes'))
        if f.get('occlusion')!=g.get('occlusion'):occ.append(uid)
        if f['eyes']!=g['eyes']:eye.append(uid)
        final[key]=b
    assert len(occ)==25 and len(eye)==9 and len(final)==1667 and set(eye)<=set(occ)
    return final,dict(old=F.DATA,current=src[path],occlusion=occ,eyes=eye)

def plan():
    stage,doc,old,original,plans=certificates()
    binder=binding(stage['source'])
    final,geometry=portrait_geometry(stage)
    changed=[];effect=Counter()
    for uid in old:
        a,b=original[uid],old[uid]
        if a['profile_sha']!=b['profile_sha']:changed.append(uid)
    assert len(changed)==50
    prior_checks={uid for uid,v in old.items()if uid not in changed and v['batch']!=OLD}
    assert len(prior_checks)==44 and all(old[k]['rgb_sha']==original[k]['rgb_sha']for k in prior_checks)
    previous=F.cache_profiles(doc['inputs']['parts'][0]['geometry'])
    latest=F.cache_profiles(P.V7)
    for uid in changed:
        a,b=previous[uid],latest[uid]
        diff=[k for k in set(a)|set(b)if a.get(k)!=b.get(k)]
        assert len(diff)==1
        effect[diff[0]]+=1
    assert effect=={'lower':23,'carry':27}
    ref=P.overlay('teeth06')[1]
    delta={k:[v,stage['source'].get(k)]for k,v in ref.items()if stage['source'].get(k)!=v}
    proof=dict(build=BUNDLE,pack=PACK,staged=STAGED,inventory=INVENTORY,asset_receipt=stage['assets'],
           previous=TRIAL,original=FIRST,binding=binder,region=geometry,prior_delta=delta,
           affected=effect,prior_checks=sorted(prior_checks),actors=len(F.VOICES),ids=plans['ids'],lines=len(plans['ids']),
           ticks=plans['frames'],fps=plans['fps'],plan=C.PIN,unchanged_tools=FIXED,program=sha(Path(__file__)))
    return proof,final

def snapshot(row,entry,p):
    assert row['capture']==entry['batch'] and row['roi']==entry['roi'] and row['center']==entry['center']
    assert entry['rgb_sha']=={t:row['states'][t]['rgb_sha'] for t in PHASE}
    assert entry['profile_sha']==(digest(serial(p))if p else None)

def reusable(ref,row,p,h,inputs):
    # A changed binding, pose, witness stage, voice level or native screen
    # must not inherit the previous mouth measurements.
    if row['id'] in inputs['eyes'] or row['id'] in inputs['occlusion']:return False
    if h['control']!=S.check_states(row,p):return False
    static=('id','actor','voice','mode','available','rect','roi','center','actual_center',
            'source_size','scale','recipe_id','parts','speech_kind','expression_mix','t','sha256')
    if any(row.get(k)!=ref.get(k)for k in static):return False
    states=('mouth','q','speech','center','orig','voice','bytes','rgb_sha')
    for t in PHASE:
        left=ref['states'][t];right=row['states'][t]
        if any(left.get(k)!=right.get(k)for k in states):return False
        a,b=left.get('face',{}),right.get('face',{})
        if any(a.get(k)!=b.get(k)for k in ('eyes','blink','blink_eyes','expression','gaze','gaze_eyes','cut',
             'closed_source','fringe_source','fringe_status','speech','mouth','can_speak','speech_source','speech_kind','speech_gap')):return False
    return True

def measurement(row,p,data,frozen=None):
    ans=dict(frozen)if frozen is not None else S.inspect(row,p,data)
    ans.update(batch=row['capture'],profile_sha=digest(serial(p))if p else None,
        roi=row['roi'],center=row['center'],actual_center=row.get('actual_center'),
        rgb_sha={t:s['rgb_sha']for t,s in row['states'].items()},
        donor=p.get('donor') if p else None)
    assert ans['control']==S.check_states(row,p)
    return ans

def check_visibility(info,out):
    assert info['format']=='native_rgb8'and len(out)==len(CAT)==len({z['id']for z in out})==1667
    assert {ident(z['id'])for z in out}==set(CAT)
    assert {ident(z['id'])for z in out if z['group']=='held'}==HELD
    v=info['visibility']
    assert v['count']==len(out)
    assert sorted(v['mute_different'])==sorted(z['id']for z in out if z['mute_exact'])
    assert sorted(v['peak_equal'])==sorted(z['id']for z in out if z['end_peak']==0)
    if 'rest_equal'in v:assert sorted(v['rest_equal'])==sorted(z['id']for z in out if z['changed_exact']==0)

def control(lhs,rhs):
    a,_,one=lhs;b,_,two=rhs
    assert a['id']==b['id']
    if a['roi']==b['roi']and all(a['states'][k]['rgb_sha']==b['states'][k]['rgb_sha']for k in K.PHASES):return None
    info=dict(id=b['id'],old_window=a['roi'],new_window=b['roi'],states={})
    for tag in K.PHASES:
        changed,strong,area=K.crop_same(one[tag],a['roi'],two[tag],b['roi'])
        info['states'][tag]=dict(count=area,changed=changed,changed10=strong,
            anchor_drift=max(abs(x-y)for x,y in zip(a['states'][tag]['center'],b['states'][tag]['center'])))
    return info

def record_controls(label,probes,check):
    probes.sort(key=lambda t:t['id'])
    common=len(CAT)
    where=RUN_DIR(LABEL)/('vs_'+label)
    changes,stats=V.compare(label,LABEL,RUN)
    assert stats['same_ids']==common and not stats['only_old']and not stats['only_new']
    summary=dict(old=label,new=LABEL,common=common,new_only=0,removed=0,same_window_identical=common-len(probes),
        overlap_compared=len(probes),different_pixels={t:sum(v['states'][t]['changed']for v in probes)for t in K.PHASES},
        issue_ids=[z['id']for z in probes if any(z['states'][t]['changed']for t in K.PHASES)],
        inputs=[sha(RUN_DIR(k)/'manifest.json')for k in (label,LABEL)],
        tools={s:sha(HERE/s)for s in ('frames.py','controls.py','changes.py','tracks.py')})
    persist(where,{'changes.jsonl':jsonl(changes),'summary.json':serial(stats),
                   'control_details.jsonl':jsonl(probes),'control_summary.json':serial(summary)},check)
    return where,summary

def probes_for_prior():
    parts,ledger=V.read(RUN_DIR(TRIALS));initial,old=V.read(RUN_DIR(OLD))
    amendments={};start=None
    for i,(name,expected)in enumerate(zip(TRIALS.split('+'),parts['inputs']['parts'],strict=True)):
        desc,stream=evidence(name)
        assert expected==desc
        if i==0:
            assert name==OLD and desc==initial['inputs']
            start=stream
        else:
            for entry in stream:amendments[entry[0]['id']]=entry
    assert parts['inputs']['parts'][-1]['geometry']==P.V7
    for bare in start:
        key=bare[0]['id'];src=amendments.pop(key,bare)
        snapshot(bare[0],old[key],bare[1])
        snapshot(src[0],ledger[key],src[1])
        yield bare,src,ledger[key]
    assert not amendments


def admission(label):
    # A stage is called only after explicit runner confirmation. Validate the
    # terminal record independently before opening any probe or RGB stream.
    folder=RELEASE/label
    result=load(folder/'result.json')
    t=result['terminal']
    assert result['source_unchanged']and not result['errors']and not t['errors']and not t['observer_errors']
    assert t['returncode']==0 and t['desktop_mode']=='private'and t['desktop_closed']and t['cleanup_ok']and not t['timed_out']
    cert=P.signed_pack(label,BUNDLE)
    assert cert['staged']==STAGED and cert['pack']==PACK and cert['inventory']==INVENTORY
    baseline,renderer=P.overlay(label)
    stage=load(BUILD/'staged.json')
    assert baseline==sha(RELEASE/'baseline.json')
    assert renderer.items()<=stage['source'].items() and result['after']==stage['source']
    assert renderer[BINDER]==BIND1 and renderer['motion/faces/speech.json']==P.V7
    assert all(renderer[s]==P.overlay('teeth06')[1][s] for s in OTHER)
    return cert

def same_pose_regions(a,b,p,origin,latest,final,altered):
    import regions as R
    if b['id']not in altered:return R.compare(a,b,p,origin,latest),None
    former=R.compare(a,b,p,origin,latest)
    # Keep the old geometry as a separate witness. Evaluate the same documented
    # mask function with the packed eye rectangles in this process only.
    prior=R.ROWS
    try:
        R.ROWS=final
        changed=R.compare(a,b,p,origin,latest)
    finally:
        R.ROWS=prior
    assert former['stable']==changed['stable']
    if former['stable']:
        for tag in PHASE:
            f=former['states'][tag];g=changed['states'][tag]
            for field in ('changed','large','intersection','maximum_inside'):assert f[field]==g[field]
    return changed,former

def summary_highlights(rows,base,check):
    table=jsonl(rows)
    stats=dict(batch=LABEL,manifest=sha(base/'manifest.json'),count=len(rows),phases=H.PHASES,
               categories=Counter(z['status']for z in rows),check=[z['id']for z in rows if z['status']=='highlight'],
               light_skin=[z['id']for z in rows if z['status']=='pale'],rows=digest(table),
               tools={k:sha(HERE/k)for k in ('highlights.py','audit.py','changes.py','frames.py','signals.py')})
    persist(base/'highlights',{'measure.jsonl':table,'summary.json':serial(stats)},check)
    return stats

def sweep(proof,final,check):
    from regions import summarize
    receipt=admission(LABEL)
    info,new=evidence(LABEL)
    assert info['geometry']==P.V7 and all(receipt[k]==info[k] for k in ('probe','actual','result'))
    source,ledger=V.read(RUN_DIR(TRIALS));out=RUN_DIR(LABEL)
    results=[];marks=[];legacy=[];high=[];usage=[]
    controls={OLD:[],TRIALS:[]}
    for (bare,earlier,baseline),incoming in zip(probes_for_prior(),new,strict=True):
        a,p0,old=earlier
        b,p,current=incoming
        uid=b['id']
        assert a['id']==bare[0]['id']==uid and p==p0
        assert b['capture']==LABEL and uid in ledger
        exact=all(a['states'][k]['rgb_sha']==b['states'][k]['rgb_sha'] for k in PHASE)
        assert exact==all(np.array_equal(old[k],current[k])for k in PHASE)
        use=reusable(a,b,p,baseline,proof['region'])
        if use:assert exact
        measured=measurement(b,p,current,baseline if use else None)
        snapshot(b,measured,p)
        results.append(measured)
        usage.append(dict(id=uid,source=a['capture'],same_pixels=exact,reused=use,controlled=not measured['control']))
        high.append(H.measure(b,p,current))
        for key,prior in ((OLD,bare),(TRIALS,earlier)):
            piece=control(prior,incoming)
            if piece is not None:controls[key].append(piece)
        report,extra=same_pose_regions(a,b,p,old,current,final,proof['region']['eyes'])
        marks.append(report)
        if extra is not None:legacy.append(extra)
    check_visibility(info,results)
    assert len(marks)==len(high)==1667 and len(legacy)==9
    stats,files=A.materialize(info,results)
    assert json.loads(files['manifest.json'])['tools']==source['tools']
    persist(out,files,check)
    alerts=summary_highlights(high,out,check)
    for key,q in controls.items():where,last=record_controls(key,q,check)
    assert where==out/('vs_'+TRIALS)
    data=summarize(marks)
    changed={z['id']for z in marks if z['stable']and any(z['states'][t]['changed']for t in ('art','end','mute'))}
    assert changed==set(last['issue_ids'])-set(data['framing'])
    assert len(marks)==data['same_view']+len(data['framing'])
    former=summarize(legacy)
    raw=jsonl(marks);other=jsonl(legacy);record=jsonl(usage)
    flag=[z['id']for z in usage if not z['controlled']]
    meta=dict(receipt=receipt,inputs=last['inputs'],controls=sha(where/'control_summary.json'),changes=sha(where/'summary.json'),
            split=Counter(z['source']for z in marks),old=TRIALS,new=LABEL,runtime_delta=proof['prior_delta'],results=data,
            detail=digest(raw),legacy_geometry=former,legacy_sha=digest(other),usage=digest(record),
            admitted=digest(serial(proof)),static=proof['binding'],exceptions=flag,tools={f:sha(HERE/f)for f in
                  ('packed_once.py','packed_regions.py','regions.py','campaign.py','audit.py','signals.py','changes.py','frames.py','controls.py')})
    persist(where,{'regions.jsonl':raw,'region_summary.json':serial(meta),'old-geometry.jsonl':other,'reuse.jsonl':record},check)
    summary=dict(source=digest(serial(meta)),count=len(results),same_pixels=sum(z['same_pixels']for z in usage),
        reused=sum(z['reused']for z in usage),remeasured=sum(not z['reused']for z in usage),critical=stats['critical'],
        inactive=flag,highlights=alerts['check'],pale=alerts['light_skin'],framing=data['framing'],review=data['review'],
        old_review=former['review'],held=sorted(HELD),test='native RGB and indexed states only')
    persist(out,{'package.json':serial(summary)},check)
    print('set08',digest(serial(summary)),summary['reused'],summary['remeasured'],len(flag),len(data['framing']),len(data['review']))
    return summary

def tracks(label,proof,check):
    cert=admission(label);master=admission(LABEL)
    prior=load(RUN_DIR(LABEL)/'package.json')
    assert prior['source']==sha(RUN_DIR(LABEL)/('vs_'+TRIALS)/'region_summary.json')
    assert P.overlay(label)==P.overlay(LABEL) and cert['pack']==master['pack']==proof['pack']
    short=label==SHORT
    pipeline=[['packed_tracks.py',label,LABEL,BUNDLE]+(['--reflection'] if short else [])]
    if not short:pipeline.append(['continuous.py',label,LABEL,'--all'])
    pipeline.append(['lag_check.py',label]+(['--reflection'] if short else []))
    for name,*params in pipeline:
        cmd=[sys.executable,'-B','-X','utf8',str(HERE/name),*params,'--run',RUN]+(['--check'] if check else [])
        task=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',errors='replace')
        if task.returncode:
            raise RuntimeError(name+' '+(task.stderr or task.stdout)[-450:])
    base=RUN_DIR(label);path=base/('reflection'if short else 'lines')/'timing02.json'
    receipt=load(base/'manifest.json');phase=load(path)
    assert receipt['pack_read']==cert
    assert phase['frames']==(415 if short else proof['ticks']) and phase['lines']==(1 if short else proof['lines'])
    if not short:
        assert receipt['paired']==34 and len(receipt['no_meter'])==1 and phase['voices']==34
    else:assert receipt['paired']==11
    summary=dict(pack=PACK,base=sha(RUN_DIR(LABEL)/'package.json'),main=sha(base/'manifest.json'),timing=sha(path),
          prior=digest(serial(proof)),frames=phase['frames'],voices=phase['voices'],utterances=phase['lines'],
          direction=phase['direction'],best=phase['zero_best'],flags=receipt['flags'])
    persist(base,{'package.json':serial(summary)},check)
    print(label,digest(serial(summary)),phase['frames'],phase['direction'],phase['zero_best'])
    return summary


def smoke(proof,final):
    # Historical controls only. Never use this test as a live package receipt.
    wanted={proof['binding']['local'][0],proof['region']['eyes'][0], 'portrait:asu09',
            'portrait:hiy07c','portrait:ban01','portrait:bok01','portrait:kaz04i','portrait:ai_03k'}
    head,ref=V.read(RUN_DIR(OLD));inputs,stream=evidence(OLD)
    assert head['inputs']==inputs and wanted<=set(ref)
    tests=[]
    for data in stream:
        row,p,images=data;uid=row['id']
        if uid not in wanted:continue
        left=ref[uid]
        snapshot(row,left,p)
        current=measurement(row,p,images)
        assert serial(current)==serial(left)
        assert control(data,data)is None
        assert H.measure(row,p,images)['id']==uid
        exact=reusable(row,row,p,left,proof['region'])
        if exact:assert serial(measurement(row,p,images,left))==serial(current)
        report,alt=same_pose_regions(row,row,p,images,images,final,proof['region']['eyes'])
        assert report['stable']and not any(q['changed']for q in report['states'].values())
        assert (alt is not None)==(uid in proof['region']['eyes'])
        tests.append(dict(id=uid,reused=exact,dual_geometry=alt is not None,prior_row=digest(serial(left))))
        if len(tests)==len(wanted):break
    assert len(tests)==len(wanted)
    counts=Counter();checks=[]
    for original,updated,entry in probes_for_prior():
        counts[updated[0]['capture']]+=1
        difference=control(original,updated)
        if difference is not None:checks.append(difference)
    checks.sort(key=lambda z:z['id'])
    stamp=sha(RUN_DIR(TRIALS)/'vs_set07/control_details.jsonl')
    assert sum(counts.values())==1667 and len(checks)==6
    assert digest(jsonl(checks))==stamp=='2b0f9c086f7678807c3bdd04e628b1945297f59c26e297d17243a4e40e279127'
    return dict(reference=FIRST,stage='prior controls only',cases=tests,labels=counts,replay=stamp)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('stage',nargs='?',default='plan',choices=('plan',LABEL,FULL,SHORT,'all'))
    cli.add_argument('--check',action='store_true')
    cli.add_argument('--strict',action='store_true',help='flag exceptions after writing all requested measurements')
    a=cli.parse_args()
    proof,final=plan()
    plan_dir=TMP/'package-build01'
    if a.stage=='plan':
        old=smoke(proof,final)
        persist(plan_dir,{'plan.json':serial(proof),'calibration.json':serial(old)},a.check)
        print('plan',digest(serial(proof)),len(old['cases']),proof['affected'],proof['ticks'])
        return
    assert sha(plan_dir/'plan.json')==digest(serial(proof))
    outcomes={}
    if a.stage in (LABEL,'all'):
        outcomes[LABEL]=sweep(proof,final,a.check)
    for name in (FULL,SHORT):
        if a.stage in (name,'all'):outcomes[name]=tracks(name,proof,a.check)
    if a.strict:
        sets=outcomes.get(LABEL,{})
        if any(sets.get(field)for field in ('critical','inactive','framing','review','old_review')):
            raise SystemExit('Recorded region, binding, or movement exceptions need review.')
        if any(o.get('flags')for k,o in outcomes.items()if k!=LABEL):
            raise SystemExit('Recorded phased or full-line outliers need review.')
if __name__=='__main__':main()

