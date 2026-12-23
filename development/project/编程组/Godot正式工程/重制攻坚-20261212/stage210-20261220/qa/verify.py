"""Reconcile frozen isolated runs and exact PCK bytes. No game process or writes apart from --freeze (new receipt)."""
from pathlib import Path
import sys, json, hashlib, collections
import numpy as np
from PIL import Image
Q=Path(__file__).resolve().parent
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and Q.drive.upper()=='X:'):
    raise SystemExit('use python -B -I -X utf8 on X')
sys.path.insert(0,str(Q.parent/'release'))
import stage_release as g
from stage_release import OUT,PACK,sha,digest,canonical,pinned,pk
T=OUT.parent/'qa'
W=T.parents[1]/'Wingless-CGBreath-20261220/qa'
END='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
ROOTPIN='cfa6c83d123e9aaf74dc41e5fbf72e6a8d16828a5902fff443d4e5fadb385618'
DELTA='7a3bb0f3a56e4944c7658c6ebfa24302d371449b7be3adf31b1a909338d2d8a0'
REPORT=T/'stage01-qa.json'
def read(p):
    return json.loads(p.read_bytes())
def ready(loc):
    meta=read(OUT/loc/'delta.json')
    assert meta['base']==g.PIN and meta['label']==loc
    return meta['pck'],pk.parse(pinned(OUT/loc/PACK,meta['pck'],shared=True))
pack,current=ready('stage01')
assert pack==END and digest(OUT/'stage01.plan.json')==ROOTPIN and digest(OUT/'stage01/delta.json')==DELTA
report={'version':'stage01/S4-1','builder':g.BUILDER,'qa':digest(Path(__file__).resolve()),'package':END,
        'plan':ROOTPIN,'delta':DELTA,'runs':{},'versions':{},'stars':{},'actors':{},'motion':{}}
versions={'breath01':g.PIN,'gallery02':g.OLDER['pck'],'stage01':END}
for version in ['preview01','preview03','preview06','preview08']:
    versions[version],parts=ready(version)
    assert all(current[k]==parts[k] for k in g.FILES)
    diffs=sorted(k for k in set(current)|set(parts) if current.get(k)!=parts.get(k))
    if version=='preview08':assert not diffs and versions[version]==END
    if version=='preview06':assert diffs==['formal/presentation_stage.gd']
    if version=='preview03':assert set(diffs)=={'formal/presentation.gd','formal/presentation_stage.gd','formal/presentation_catalog.gd','motion/actors/slot.gd'}
    report['versions'][version]={'pck':versions[version],'delta':digest(OUT/version/'delta.json'),'differences_to_stage01':diffs}
def run(label,version):
    root=(W if version=='gallery02' else T)/label
    receipt=read(root/'complete.json')
    info=read(root/'run.json')
    assert receipt['run']==digest(root/'run.json') and receipt['exit']==0 and info['pack']==versions[version], label
    job=root/info['case']
    for n,pin in receipt['receipt'].items():
        assert Path(n).name==n and digest(job/n)==pin,(label,n)
    assert digest(root/'probe.gd')==info['probe']
    d=read(job/'result.json')
    assert d['pin']==info['pack'] and d['ok'] and d['all_ages'] and d['profile']=='cleared' and not d['errors'] and all(d['checks'].values())
    for key,item in d['screens'].items():
        assert receipt['receipt'][key+'.png']==item['sha256']
    report['runs'][label]={'case':info['case'],'version':version,'pin':info['pack'],'complete':digest(root/'complete.json'),'result':receipt['receipt']['result.json'],'checks':len(d['checks']),'screens':len(d['screens'])}
    return d,job
def rgb(path):
    with Image.open(path) as a:
        assert a.size==(1920,1080)
        return np.array(a.convert('RGB'))
def tones(p):
    img=rgb(p)
    return [int(np.ptp(img[y:b,x:a],axis=2).max()) for x,y,a,b in [(310,195,510,562),(840,285,1081,361),(1400,182,1582,475)]]
def eyelid(item):
    s=item['stages']
    assert item['live'] and item['shader_word']==1 and item['pc_word']==0 and item['camera_word']==0 and item['source_tag']==1
    assert [v['blink'] for v in s]==[0,1,0,1] and len(set(v['eye_sha'] for v in s))>=2
    assert all(v['colored']==v['max_chroma']==0 for v in s)
def scene(states):
    for k,rec in states.items():
        special=rec['location'][2]=='line-154'
        assert len(rec['layers'])==1 and rec['layers'][0]['id']=='0' and abs(rec['layers'][0]['bottom']-1080)<.02,(k,rec['layers'])
        if special:
            assert rec['background']['asset']['asset_key']=='OT:PIC.LPK/bg30a.elg'
            assert rec['background']['args']['ot_approx_bg_effects']['processing_word']==1
            assert rec['sprites']['0']['asset']['asset_key']=='OT:CHR.LPK/asu04f.elg' and rec['sprites']['0']['asset']['ot_portrait_effect_word']==1
        if rec['location'][2]=='line-162':
            assert rec['background']['asset']['asset_key']=='OT:PIC.LPK/bg05a.elg' and rec['sprites']['0']['asset']['asset_key']=='OT:CHR.LPK/kur01b.elg'
old,job=run('before01','breath01')
assert all(abs(old['records'][n]['layers'][0]['bottom']-945)<.01 for n in ['auto-target','auto-hidden','off-target','load'])
assert min(tones(job/'auto-target.png'))>5
new,job=run('tone02','stage01')
scene(new['records'])
for key in ['live','reload']:eyelid(new['colors'][key])
assert not new['colors']['static']['live'] and new['colors']['static']['stages'][0]['colored']==0
assert all(new['colors']['return-'+k]['stages'][0]['field']>20000 for k in ('auto','off'))
for k in ['auto-target','auto-hidden','off-target','off-hidden','load','live-95','live-554','reload-95','reload-554']:
    assert max(tones(job/(k+'.png')))==0,k
assert min(tones(job/'auto-line-162.png'))>10
prior,seed=run('old04','breath01')
fixed,job=run('legacy05','stage01')
assert len(prior['records'])==4 and len(fixed['records'])==13
cross=read(job/'cross.json')
assert len(cross)==1 and list(cross.values())[0]==[digest(seed/'roaming/Wingless/Candidate-20261212-RC02/formal-saves-cleared'/f'slot-{n:02d}.a.save') for n in range(1,5)]
report['slots']=cross
scene(fixed['records'])
for key in ['prev-slot1-line-154','slot2']:eyelid(fixed['colors'][key])
for k in ['slot1-line-154','slot2','slot2-95','slot2-554']:assert max(tones(job/(k+'.png')))==0
assert min(tones(job/'slot2-line-162.png'))>10
other,job=run('fallback01','stage01')
for k,r in other['records'].items():
    if k.startswith('g08:'):
        assert r['output']==[320,104,799,976] and r['clip'] and r['canvas']==[1440,1080] and abs(r['bottom']-1080)<.01
    else:assert r['output']==r['input']['rect'] and not r['clip'] and r['canvas']==[1920,1080]
assert len(other['records'])==7
other,job=run('s04sample01','stage01')
for k,r in other['records'].items():
    assert r['host_active'] and all(r['owner'][n] for n in ['approx_match','whole_match','known','live'])
    if k=='line-26':
        assert r['host_transition']['active']['new_frame']['background']['args']['ot_approx_bg_effects']['processing_word']==1
        assert r['host_model']['physical'][1]['slots'][0]['asset_key']=='AI_01G'
    if k in ('line-37','line-57'):
        assert r['background']['args']['ot_approx_bg_effects']['processing_word']==1
        assert all(v['asset']['ot_portrait_effect_word']==1 for v in r['sprites'].values())
        assert r['sprites']['0']['asset']['asset_key']=='OT:CHR.LPK/ai_01m.elg' and r['layers'][0]['actor_word']==1
        assert set(r['sprites'])==({'0','3','4'} if k=='line-57' else {'0','3'})

for label,version in [('portrait01','breath01'),('portraitoff01','breath01'),('portraitoff02','preview06'),('warm01','preview06')]:
    output,job=run(label,version)
    stats=report['actors'][label]={}
    for tag in (['cold','hot'] if label=='warm01' else ['off'] if 'off' in label else ['auto']):
        for line,pc,target in [(66,9671,'portrait:asu02m'),(70,10106,'portrait:asu_b10l')]:
            interval=tag+'-line-'+str(line)
            obs=[t for t in output['traces'] if t['interval']==interval]
            shown=[t for t in obs if t.get('pc')==pc]
            stamps=[t['clock']-t['start'] for t in shown if t['pass']=='post']
            assert min(stamps)<150<=max(stamps)<300 and len(stamps)>=3 and len(shown)==2*len(stamps)
            stats[interval]=[round(x,1) for x in stamps]
            for t in shown:
                left,right=[v for group in t['surfaces'] for v in group['layers']]
                if label=='warm01':
                    assert left['alpha']==right['alpha']==0
                    a,echo=left['parts'][0],right['parts'][0]
                    assert a['live'] and a['visible'] and a['name']=='MotionPortrait' and a['actor']['mode']=='dynamic' and a['word']==0
                    assert echo['visible'] and echo['name']=='_PortraitLayer' and not echo['echo']['frozen']
                    expected=target if t['clock']-t['start']>=150 else ('portrait:asu_b10l' if line==66 else 'portrait:asu02m')
                    assert a['actor']['id']==expected
                else:
                    assert left['alpha']==right['alpha']==1 and not left['parts'] and not right['parts']
            live=obs[-1]['layers'][0]
            tex=output['resources'][live['texture']]
            assert tex['size']==('(2365.0, 2705.0)' if line==66 else '(473.0, 541.0)')
            if line==70:
                assert bool(tex.get('tiles'))==(version=='preview06')
            if tag=='off':
                assert live['alpha']==1 and not live['parts']
            else:
                part=live['parts'][0]
                base=part['drawings'][0]
                assert part['live'] and part['actor']['id']==target and part['word']==0
                assert output['resources'][base['base']]['size']==('(1608.0, 1839.0)' if label=='warm01' and line==70 else tex['size'])
                assert bool(base['composed'])==(label=='warm01' and line==70)
for label,version in [('starbase01','breath01'),('starnew01','preview03'),('otstarbase01','breath01'),('otstarnew01','preview03')]:
    output,job=run(label,version)
    rows=[t for t in output['samples'] if t.get('marks')]
    z=np.array([t['marks'] for t in rows])[:,:,:2]
    x=np.array([t['since'] for t in rows])
    assert len(rows)>90 and x[-1]-x[0]>=6000
    corr=[float(np.corrcoef(p.T)[0,1]) for p in z.swapaxes(0,1)]
    extent=np.ptp(z,axis=0)
    ix=[(i,int(np.argmin(abs(x-u-3000)))) for i,u in enumerate(x) if u<=x.max()-3000]
    a,b=zip(*ix)
    mean=np.abs(z[list(a)]-z[list(b)]).mean(axis=0)
    report['stars'][label]={'frames':len(rows),'ms':int(x[-1]-x[0]),'xy_correlation':corr,'xy_extent':extent.tolist(),'mean_at_3s':mean.tolist()}
    if version=='preview03':
        assert min(corr)>.998 and mean.max()<.5 and extent.min()>33 and extent.max()<36
        assert all(t['bg']['shifts']=='(21.0, 600.0)' and max(map(abs,t['bg']['displacements']))<=10 for t in rows)
        if label.startswith('ot'):assert all(t['bg']['star_rows'] for t in rows)
prior,origin=run('base01','gallery02')
output,job=run('s2motion01','preview01')
for k,row in output['series'].items():
    ref=prior['series'][k]
    assert all(ref[x]==row[x] for x in ('id','image','card','rect','bounds','quality','hz','zoom','still','eyes'))
    assert row['zoom']==1.25 and row['eyes']==2 and row['hz']=={'low':12,'standard':24,'high':30}[k.split('-')[0]]
    for p,item in row['phase'].items():
        assert item['t']==ref['phase'][p]['t'] and item['channels']==ref['phase'][p]['channels']
    assert row['phase']['open']['raw']!=row['phase']['shut']['raw']
for card,(x,y,a,b) in [('AI_07',(751,265,1092,552)),('AI_02',(680,498,977,790))]:
    stats=[]
    for folder in (origin,job):
        frames=np.stack([rgb(folder/f'{card}-{n}.png')[y:b+1,x:a+1] for n in ['early','rise','open','peak','fall','late']])
        stats.append(int(np.count_nonzero(np.ptp(frames,0).max(-1)>=8)))
    assert 0<stats[1]<stats[0]
    report['motion'][card]=stats
sweep,job=run('sweep01','preview03')
assert (sweep['dynamic_groups'],sweep['dynamic_count'],sweep['breath'],sweep['blink'])==(138,229,101,128)
assert len({t['id'] for t in sweep['entries']})==229 and not sweep['faults']
for e in sweep['entries']:
    a,b,c=e['pair']['raw']
    assert a==c and a!=b and e['retired'] and e['match'] and e['pair']['ok']
report['sweep']={k:sweep[k] for k in ['dynamic_groups','dynamic_count','breath','blink','elapsed_ms']}
story,job=run('story01','preview08')
assert story['checks']['natural-blink'] and story['checks']['released'] and story['event']['elapsed_ms']>6000
report['story']={'scene':story['event']['chapter'],'elapsed_ms':story['event']['elapsed_ms']}
assert sys.argv[1:] in ([],['--freeze'])
if sys.argv[1:]:g.emit(REPORT,canonical(report))
assert REPORT.read_bytes()==canonical(report)
print('verified',len(report['runs']),'receipts',digest(REPORT))
