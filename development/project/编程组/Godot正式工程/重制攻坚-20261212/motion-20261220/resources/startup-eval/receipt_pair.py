"""Check signed R56 private-seat diagnostics without reading image or archive data."""
from pathlib import Path
from statistics import median
import argparse
import hashlib
import json
import re

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
TRIAL=ROOT/'临时/Wingless-FullMotion-20261219/formal/events/latency'
PCK='710a674a56c9b0ab6ee107bb7da185fc208010d670c2cd4d3c2017eebc9635b2'
HELPERS={
    'pressure.gdpart':'acb68a27a619c8ce482d987db66541d27b7851fd5989e2b3f6f0ae55b333c18b',
    'pressure.gdshaderpart':'63353d9670d4fa9ad364a930fee6692729916ef67fa1f9a15edffec2485ed89b',
}
POSES=[(0.,0.),(1.16,.28),(1.20,.64),(1.23,1.),(2.73,0.)]
POSES.extend((1.04+.02*i,c) for i,c in enumerate([.02,.09,.15,.21,.37,.57,.81,.95,.84,.62,.31,.03]))
BLANK=['minimal','plain','typical','custom','styles','legacy','reference']
FULL=['full','base_lut','taps_lut','pen_lut','pen_taps_lut','wide_pen_taps_lut']
hex64=re.compile('[0-9a-f]{64}').fullmatch

def check(ok,what):
    if not ok:
        raise ValueError(what)

def data(p):
    check(p.resolve(strict=True)==p and p.is_file(),'unexpected path '+p.name)
    return p.read_bytes()

def digest(p):
    return hashlib.sha256(data(p)).hexdigest()

def read(p):
    return json.loads(data(p))

def receipt(label,pin):
    check(re.fullmatch('lab[0-9]{2}[a-z]?',label) and hex64(pin),'bad trial or receipt')
    d=TRIAL/label
    case=d/'event'
    check(digest(case/'verified.json')==pin,'receipt pin')
    verified=read(case/'verified.json')
    complete=read(d/'complete.json')
    manifest=read(d/'run.json')
    launch=read(case/'launch.json')
    check(complete['case']=='event' and complete['verified']==pin and
          digest(d/'run.json')==verified['run']==complete['run']==launch['pin'],'run pin')
    check(manifest['label']==label and manifest['mode']=='live' and manifest['case']=='event'
          and manifest['version']=='combined01','trial scope')
    for name in ('inputs.json','seed.json','result.json','seat.json','launch.json','game.log'):
        check(verified['evidence'][name]==digest(case/name),label+' '+name)
    check(verified['evidence']['inputs.json']==manifest['seed']==launch['seed'],'trial input signature')
    check(digest(d/'probe.gd')==manifest['checks']['generated']==manifest['probe']
          ==manifest['files']['story_regression.gd'],'probe signature')
    result=read(case/'result.json')
    check(PCK==manifest['pck']==manifest['files']['Wingless.pck']==result['pin'],'combined01')
    seat=read(case/'seat.json')
    e=seat['terminal']
    check(e['desktop_mode']=='private' and e['cleanup_ok'] and e['desktop_closed'] and not e['timed_out']
          and e['returncode']==0 and not seat['faults'] and not e['errors'] and not e['observer_errors'],'seat')
    summary=verified['summary']
    req=summary['event']
    check((req['source'],req['scene'],req['site'],req['use_id'],req['asset_key'].lower())==
          ('OT','s04_13b.sob',4324,53467,'ot:pic.lpk/ai_07.elg'),'scope')
    check(result['ok'] and result['all_ages'] and not result['errors'] and
          all(result['checks'].values()) and result['experiment']['trial']=='cold','trial')
    return manifest,summary,result

def signed_r56(m,keys):
    audit=m['checks']
    check(set(audit['variants'])==set(keys) and all(hex64(x) for x in audit['variants'].values()),'variants')
    for name,pin in HELPERS.items():
        p=HERE/name
        check(pin==digest(p)==audit['r56'][p.relative_to(ROOT).as_posix()],name)

def blanks(summary,result):
    rows=result['blanks']
    check([(r['variant'],r['cycle'])for r in rows]==[(k,c)for c in range(2)for k in BLANK],'blank order')
    out={}
    for r in rows:
        check(r['start']<=r['ready']<=r['pre']<=r['post'] and r['start']<=r['canvas']<=r['post'],'2x2 clock')
        out.setdefault(r['variant'],[]).append((r['post']-r['pre'])/1000)
    check(summary['blank_ms']==out,'blank draw report')
    return {'draw_ms':out,'plain_minus_minimal_ms':[round(a-b,3)for a,b in zip(out['plain'],out['minimal'])]}

def mismatches(row,base):
    return [i for i,(a,b) in enumerate(zip(row,base,strict=True)) if a['sha']!=b['sha']]

def compare(summary,result):
    lab=result['lab']
    check(set(lab)==set(FULL)==set(summary['lab']),'variants')
    refs=lab['full']['samples']
    check(len(refs)==len(POSES)==len({r['sha']for r in refs}),'17 distinct poses')
    out={}
    for key in FULL:
        row=lab[key]
        shots=row['samples']
        check(len(shots)==len(POSES),'pose count')
        check(row['start']<=row['source']<=row['parsed']<=row['installed']<=row['bound'],'setup order')
        last=row['bound']
        for n,s in enumerate(shots):
            check(s['n']==n and abs(s['t']-POSES[n][0])<1e-6 and abs(s['close']-POSES[n][1])<1e-6,'pose')
            check(last<=s['start']<=s['pre']<=s['post']<=s['readback']<=row['done'],'draw order')
            check(hex64(s['sha']) and s['equal']==(s['sha']==refs[n]['sha']),'raster equivalence')
            last=s['readback']
        a=shots[0]
        first=(a['post']-row['start'])/1000
        draw=(a['post']-a['pre'])/1000
        changed=mismatches(shots,refs)
        verified=summary['lab'][key]
        check(first==verified['startup_ms'] and draw==verified['first_draw_ms'] and
              verified['first_five']==[s['sha']for s in shots[:5]] and changed==verified['different'] and
              verified['distinct']==len({s['sha']for s in shots}),'summary '+key)
        out[key]=dict(first_ms=first,first_draw_ms=draw,bind_ms=(row['bound']-row['installed'])/1000,
                      later_draw_median_ms=median((s['post']-s['pre'])/1000 for s in shots[1:]),changed_from_full=changed)
    pairs={}
    for a,b in [('base_lut','pen_lut'),('taps_lut','pen_taps_lut'),('base_lut','taps_lut'),
                ('pen_lut','pen_taps_lut'),('pen_taps_lut','wide_pen_taps_lut')]:
        diff={f:round(out[b][f]-out[a][f],4)for f in ('first_ms','first_draw_ms','bind_ms','later_draw_median_ms')}
        diff['changed_poses']=mismatches(lab[b]['samples'],lab[a]['samples'])
        pairs[b+' minus '+a]=diff
    return {'pose_count':len(POSES),'samples':out,'differences':pairs}

def pair(a,b):
    ma,sa,ra=receipt(*a)
    mb,sb,rb=receipt(*b)
    signed_r56(ma,BLANK)
    signed_r56(mb,FULL)
    check(ma['checks']['r56']==mb['checks']['r56'] and ma['seed']==mb['seed'],'R56 settings')
    for x,y in (('typical','pen_taps_lut'),('custom','wide_pen_taps_lut'),('reference','full')):
        check(ma['checks']['variants'][x]==mb['checks']['variants'][y],'program '+x)
    for field in ('adapter','renderer','fps_cap','vsync','window'):
        check(ra['experiment'][field]==rb['experiment'][field],field)
    return dict(verified=dict([a,b]),pck=PCK,hardware=rb['experiment'],
                empty_2x2=blanks(sa,ra),ai07_1600x1200=compare(sb,rb))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('empty',nargs=2,metavar=('LABEL','VERIFIED_SHA256'))
    p.add_argument('full',nargs=2,metavar=('LABEL','VERIFIED_SHA256'))
    args=p.parse_args()
    print(json.dumps(pair(args.empty,args.full),ensure_ascii=False,indent=2))
