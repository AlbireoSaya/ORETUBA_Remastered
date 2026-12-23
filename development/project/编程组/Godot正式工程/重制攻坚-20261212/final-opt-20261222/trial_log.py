"""Close only the named in-session QA jobs. Keep their reports, never touch user recordings."""
from paths import *
from take_evidence import regular,load
import re
OUT=LAB/'并发录制'
DEST=QA/'试录日志'
# Explicitly identify our early smoke tests, including two GUI stop tests
# that returned from the seat before the plan was written.
EARLY={
'direct01':'0944339d7d1a','direct02':'0944339d7d1a',
'J1-20261223-034701-00b4':'stopped','J1-20261223-034704-36c7':'871a2418edfd',
'J1-20261223-034717-6ba8':'871a2418edfd','J1-20261223-073642-0bf3':'stopped',
'J1-20261223-073754-9745':'64ee18d9ed85','J1-20261223-073824-37f2':'64ee18d9ed85',
'J1-20261223-073853-087c':'64ee18d9ed85',
'j1full01':'928c7075d16f','j1full02':'871a2418edfd','j1full03':'d52792aac86c',
'multitest01':'12788acb00cb','multitest02':'12788acb00cb','multitest03':'d0a0ee1f97c9',
'multitest04':'93b0f5b6fcd6','multitest05':'93b0f5b6fcd6',
'opening01':'8ac1cf317667','opening02':'8ac1cf317667','opening03':'606f77fada58','opening04':'2810c6993fbf',
'pipeline01':'64ee18d9ed85','pipeline02':'64ee18d9ed85',
'skin01':'718b14509ce0','skin02':'93f906f1b3eb','skin03':'0e58d58584e5','slot01':'d52792aac86c',
'wide01':'f8d6d61e9469','wide02':'e9c2536285d0','wide03':'e57a3422d677','wide04':'64ee18d9ed85'}
PACK='3a568769bef97c915180fd80615c9ee6ae8633fd75ff5680ba999e0ea458757a'

def folder(path,root):
    assert path.is_absolute() and path.parent==root and path.resolve(True)==path
    assert path.is_dir() and not path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return path

def inventory(suite):
    check_root()
    folder(OUT,LAB)
    assert digest(GAME/PCK)==PACK
    material={}
    records={}
    for label,prefix in suite.items():
        assert re.fullmatch('[A-Za-z0-9_-]+',label)
        release=folder(OUT/label,OUT)
        assert not (DEST/label).exists()
        # The first exploratory one-lane test predates the batch summary.
        anchor='001/receipt.json' if label=='multitest01' else 'batch.json'
        status=load(regular(release/anchor,release))
        expected={}
        absent=prefix=='stopped'
        if absent:
            assert {x.name for x in release.iterdir()}=={'batch.json','STOP'}
            assert all(x['status']=='stopped'for x in status['jobs'].values())
        else:
            plan=load(regular(release/'plan.json',release))
            assert plan['package'][PCK].startswith(prefix)
            assert plan['package'][PCK]!=PACK
            assert all(x.name in plan['folders'].values()for x in release.iterdir() if x.is_dir())
            for key,num in plan['folders'].items():
                assert re.fullmatch('[0-9]{3}',num)
                part=release/num
                if not part.exists():continue
                folder(part,release)
                if (part/'master.mkv').exists():
                    master=load(regular(part/'master.json',part))
                    receipt=load(regular(part/'receipt.json',part))
                    assert receipt['package']==plan['package'] and receipt['media']==master
                    expected[part/'master.mkv']=master['sha256']
                    if 'mp4'in master:expected[part/'view.mp4']=master['mp4']['sha256']
                    chapters=part/'chapters/chapters.json'
                    if chapters.exists():
                        doc=load(regular(chapters,part))
                        assert doc['master']==master['sha256']
                        for ch in doc['segments']:
                            assert Path(ch['file']).name==ch['file'] and ch['file'].endswith('.mp4')
                            expected[part/'chapters'/ch['file']]=ch['sha256']
                for filename in ('frames.mkv','mix.s32'):
                    if (part/filename).exists():
                        assert (part/'stopped.json').exists() or (part/'failure.json').exists()
                        expected[part/filename]=None
        def fail(err):raise err
        files=0
        for parent,dirs,names in os.walk(release,onerror=fail):
            for name in dirs:folder(Path(parent)/name,Path(parent))
            for name in names:
                file=regular(Path(parent)/name,release)
                files+=1
                if file.suffix not in ('.mp4','.mkv','.s32'):continue
                pin=expected.pop(file)
                h=digest(file)
                assert pin is None or pin==h,(file,h,pin)
                attr=file.stat()
                material[file.relative_to(OUT).as_posix()]={'bytes':attr.st_size,'sha':h,'mtime_ns':attr.st_mtime_ns,'ino':attr.st_ino}
        assert not expected,(label,list(expected)[:3])
        records[label]={'files':files,'anchor':anchor,'batch':digest(release/anchor)}
    return dict(records=records,trial_streams=material,bytes=sum(r['bytes']for r in material.values()))

def close():
    lower_priority()
    report=inventory(EARLY)
    print('Trial archive',len(report['records']),len(report['trial_streams']),report['bytes'],flush=True)
    if sys.argv[1:]==['--inspect']:return
    assert sys.argv[1:]==['--close-earlier-qa']
    assert load(QA/'repeat/posefinal.json')['passed'] and load(QA/'repeat/finaleight.json')['pass']
    assert load(OUT/'finalchain/batch.json')['ok']
    assert not DEST.exists()
    save_json(DEST/'试录回收清单.json',report)
    folder(DEST,QA)
    # Each decision is bound to a verified, exact file identity. There is
    # no recursive deletion and no wildcard fed to another shell.
    for key,entry in report['trial_streams'].items():
        file=regular(OUT/key,OUT)
        assert file.relative_to(OUT).parts[0]in EARLY and file.suffix in ('.mp4','.mkv','.s32')
        attr=file.stat()
        assert (attr.st_size,attr.st_mtime_ns,attr.st_ino)==(entry['bytes'],entry['mtime_ns'],entry['ino'])
        file.unlink()
    for label,info in report['records'].items():
        previous=folder(OUT/label,OUT)
        assert previous.is_relative_to(OUT) and digest(previous/info['anchor'])==info['batch']
        target=DEST/label
        assert target.parent==DEST and target.resolve()==target and not target.exists()
        previous.rename(target)
        assert digest(folder(target,DEST)/info['anchor'])==info['batch']
    assert not any((DEST/k).exists() for k in report['trial_streams'])
    save_json(DEST/'归档完成.json',dict(bytes=report['bytes'],folders=len(report['records'])))
if __name__=='__main__':close()
