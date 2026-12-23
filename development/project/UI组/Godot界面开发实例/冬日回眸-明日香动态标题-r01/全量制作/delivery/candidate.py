"""Freeze a candidate without building another runnable installation."""
from compose import *
from checks import control,original,boundary,receipt
from regression import compare_live, ORIGINAL, search_only
from phases import compare as compare_phases
from daily import analyze
from retain import verify
from seat import guard
from staging import PACK,RAW
from movie import check as movie_check
from history import inputs as history

def manifest(files):
    return ''.join(f'{h}  {name}\n' for name,h in sorted(files.items())).encode('utf8')

def mirrors(root):
    return {p.relative_to(S).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}

def stage(tag,run,perf,film,export,groups,validate_only=False):
    for key in [tag,run,perf,film,export]+groups:assert re.fullmatch(r'[a-z0-9_-]+',key)
    verify()
    verify_base()
    assert guard.app_idle()
    assert groups and all((T/s/'probe.json').is_file() for s in [run,perf,film]+groups)
    root=E/('候选-'+tag)
    assert root.resolve()==root and not root.exists()
    stats=control()
    content=read(T/export/'candidate.json')
    assert content['reference']=='verify03' and content['source']==guard.source()
    prior=history()
    assert content['archive']['sha256']==sha(RAW) and content['pack']==sha(PACK)
    search=search_only([run,perf,film,'daily06','cgproof02'])
    alias_receipt=receipt('verify03')
    assert alias_receipt['details']['alias05']['ok']
    actual=receipt(run,False)
    data=actual['details']
    assert data['exercise']['ok'] and data['unlocks']['ok'] and data['controls']['ok'] and data['unlocks']['masks']==128
    assert data['controls']['checks']>=58 and len(data['voices'])==34
    assert len(data['cuts']['pairs'])==20 and all(len(q['steps'])==10 and all(s[-1] for s in q['steps']) for q in data['cuts']['pairs'])
    for key,count in [('portraits',stats['portraits']),('cg',stats['cg'])]:
        nav=data['unlocks']['navigation'][key]
        assert nav['ids']==nav['clickable']==count
    if stats['layers']:
        assert data['exercise']['components']['available']==stats['layers'] and data['exercise']['components']['samples']
        assert all(item['all_bytes'] for item in data['exercise']['components']['samples'].values())
    for item in [run,perf,film]:
        assert 'archive' in read(T/item/'actual.json')['case'].split(',')
    control_receipt=receipt(perf,False)['details']['perf']
    assert len(control_receipt['sections'])>=4 and len(control_receipt['cycles'])==3
    assert all(c['gallery_freed'] and c['stage_freed'] and c['state_cleared'] for c in control_receipt['cycles'])
    edges=boundary('verify03')
    anchors=original()
    assert groups==ORIGINAL
    summary,retest=compare_live('actorproof01','cgproof02')
    phases=compare_phases()
    clock={k:analyze(k,False) for k in ['daily01','daily03','daily04','daily05','daily06']}
    assert clock['daily06']['complete_timing'] and not clock['daily05']['complete_timing']
    movie_check(T/film)
    preview=read(T/film/'movie-check.json')
    assert preview['frames']==2340
    runs={k:receipt(k,k==export) for k in [run,perf,film,export]+groups}
    for k in ['subset01','glass01','titles01','scale04','daily01','daily03','daily04','predict01','predict02',
              'event01','event02','event03','event04','actorproof01','cgproof01','cgproof02','perf02','perf03','perf04','roster01']:
        if k in runs:continue
        runs[k]=receipt(k,False)
    runs['daily06']=receipt('daily06',False)
    runs['verify03']=alias_receipt
    for label in ['verify02','export01','packed02','packed03','mix01']:runs[label]=receipt(label,False)
    for label,field in [('clock01','clock_test'),('clock02','clock_controls')]:
        runs[label]=receipt(label)
        q=runs[label]['details'][field]
        assert q['live'] and q['driver']=='Dummy' and q['latency']==0.02 and q['mix_rate']==44100 and q['dropped']==0
        assert q['sha256']==sha(T/label/'master.f32')
        assert all(abs(x['mouth']-x['audio']['mouth'])<1e-6 for x in q['trace'])
    for mark in ['normal','half','shut']:
        image='mis72-'+mark
        assert sha(T/'event04'/(image+'.png'))==sha(T/'cgproof02'/(image+'.png'))
    for packed in ['packed04','packed05','packed06','packed07']:
        assert read(T/packed/'pack-read.json')['sha256']==content['pack']
        runs[packed]=receipt(packed)
        loaded=runs[packed]['details']['pack']
        assert loaded['project_binary'] and loaded['bytecode'] and not loaded['source']
    result=runs['packed04']['details']
    assert result['controls']['ok'] and result['controls']['checks']>=222 and result['unlocks']['masks']==128 and result['unlocks']['ok']
    assert result['cuts']['pairs']==data['cuts']['pairs']
    parts=result['exercise']['components']
    assert result['exercise']['ok'] and parts['available']==135 and len(parts['samples'])==25
    assert all(q['all_bytes'] for q in parts['samples'].values())
    assert runs['packed05']['details']['alias05']==alias_receipt['details']['alias05']
    assert runs['packed05']['details']['classic']==anchors['selected']
    assert len(result['voices'])==34 and result['silent']['available'] is False
    assert boundary('packed04')==edges
    assert runs['packed06']['details']['movie']==runs[film]['details']['movie']
    comparison=read(T/'packed06/comparison.json')
    assert comparison['actual']==2340 and comparison['clock_identical'] and not comparison['different']
    assert comparison['packed']==sha(T/'packed06/frames.sha256')==sha(T/film/'frames.sha256')==comparison['source']
    pending=runs['packed07']['details']['pending']
    assert pending[7]['name']=='restart' and pending[7]['wait']==pending[6]['wait'] and pending[7]['pending']
    assert pending[-1]['name']=='re-entry' and not pending[-1]['pending']
    files={'project/'+k:v for k,v in content['source'].items()}|{'Windows/'+p.name:sha(p) for p in WIN.iterdir()}
    files['Windows/AsukaMotion.pck']=content['pack']
    files['Windows/AsukaMotion.assets']=content['archive']['sha256']
    pins=manifest(files)
    pin=hashlib.sha256(pins).hexdigest()
    assert sha(P/'delivery/asset_io.gd')==files['project/motion/asset_io.gd']
    for p in (P/'project').rglob('*'):
        if not p.is_file():continue
        key=p.relative_to(P).as_posix()
        assert key in files
        if files[key]!=sha(p):assert key in ['project/motion/cg/index.json','project/motion/portraits/index.json'],key
    record=dict(tag=tag,run=run,perf=perf,film=film,export=export,groups=groups,manifest=pin,version=sha(BASE),
        package=content['pack'],raw=content['archive']['sha256'],movie=preview['sha256'],sample_keys=len(files))
    if validate_only:return record
    put(root/'运行清单.sha256',pins)
    for k,v in prior.items():put(root/'前序'/k,v)
    for name,v in [('交付',record),('编目',stats),('总表',summary),('边界',edges),('旧版同相位',anchors),
                   ('预读与增量复验',retest),('准入版本对照',phases),('连续换姿与总线',clock),('检索与原速输入',search),
                   ('实际播放',control_receipt),('原速预览',preview),('包内核对',content)]:
        dump(root/(name+'.json'),v)
    for label,item in runs.items():
        dump(root/'运行'/(label+'.json'),item)
        for name,info in summary['groups'].get(label,{}).get('source_comparison',{}).items():
            segment=T/'segments'/(info['before']+Path(name).suffix)
            snapshot=root/'运行'/'配置'/(segment.name+'.txt')
            if not snapshot.exists():put(snapshot,segment.read_bytes())
        for extra in ['helpers.json','recheck.json','portrait-lock.json','screen.jsonl','frames.sha256','inventory.json','encoding.json',
                      'regression.json','exercise.gd.txt','eye-trial.json','comparison.json','combined.json',
                      'pack-read.json','glasses.json','reference.gd.txt','speed.gd.txt','godot.log']:
            f=T/label/extra
            if f.is_file():put(root/'运行'/label/extra,f.read_bytes())
    for name in ['gallery','gallery-numbered','gallery-pending','gallery-pair-04','gallery-pair-20','events','all','kobato','duo','asu02-hold','asu02b-cut','asu02j-cut']:
        f=T/run/(name+'.png')
        if f.exists():
            assert sha(f)==actual['records'][name]['png']
            put(root/'画面'/f.name,f.read_bytes())
    for name in ['glasses-closed','glasses-half']:
        shot=T/film/(name+'.png')
        assert sha(shot)==runs[film]['records'][name]['png']
        put(root/'画面'/shot.name,shot.read_bytes())
    assert sha(T/'direct-r1h.json')==sha(root/'总表.json')
    proof=mirrors(root)
    put(root/'立绘段摘要.json',obj(read(T/'portraits-artifact.json')))
    for name in ['phase01-approved.json','phase02-approved.json','phase03-approved.json','encoder-temp.json','encoder-replay.json']:
        assert (T/name).is_file()
        put(root/'准入'/name,(T/name).read_bytes())
    for name in ['daily05','daily06','daily01','clock01','clock02']:
        audio=T/name/'master.f32'
        if name in clock:assert sha(audio)==clock[name]['mix']
        put(root/'运行'/name/'master.f32',audio.read_bytes())
    proof.update(mirrors(root))
    proof.update(mirrors(P/'tests'))
    proof.update(mirrors(P/'delivery'))
    proof.update(mirrors(P/'project'))
    proof.update({'全量制作/'+k:sha(P/k) for k in ['catalog/phase03/index.json','catalog/phase03-search/index.json',
        'catalog/pack.jsonl','faces/history/r1k/voice.gd','faces/faces-r1l.sha256','gateway/freeze-ui05.json',
        'gateway/freeze-ui05-search.json','faces/faces-r1k.sha256']})
    proof.update({'全量制作/'+k:sha(P/k) for k in ['actors/exercise.gd','actors/geometry.gd','actors/verify_prefetch.py','gateway/controls.gd','gateway/self_test.gd','gateway/alias05.gd']})
    put(root/'验证清单.sha256',manifest(proof))
    print(record,'audit',sha(root/'验证清单.sha256'),flush=True)

if __name__=='__main__':
    tag,run,perf,film,export,*groups=sys.argv[1:]
    stage(tag,run,perf,film,export,groups)

