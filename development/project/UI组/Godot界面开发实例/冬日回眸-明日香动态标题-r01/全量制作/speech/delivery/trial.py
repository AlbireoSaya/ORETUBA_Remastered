"""Temporary private overlay for title and actor inspections. The current project is never touched."""
from overlay import *
import contextlib
@contextlib.contextmanager
def replace(folder,items):
    assert guard.app_idle() and folder.resolve()==folder
    active=U/'overlay.json'
    pinned=active.read_bytes()
    data=read(active)
    assert not data.get('trial')
    saved={}
    changes={}
    for relative,(filename,expected) in items.items():
        assert relative in ALLOWED|EXTRA
        local=U/'history' if filename==expected+Path(relative).suffix else folder
        if relative.startswith('motion/faces/') and folder.parent==U.parent/'renderer/eyes' and not (folder/filename).exists():
            local=U/'history'
            filename=expected+Path(relative).suffix
        src=local/filename
        dest=COMBO/relative
        assert physical(src) and src.resolve().parent==local and sha(src)==expected
        assert dest.resolve()==dest and dest.is_relative_to(COMBO)
        if dest.exists():assert physical(dest) and dest.stat().st_nlink==1
        else:assert relative=='motion/faces/joins.json'
        saved[relative]=dest.read_bytes() if dest.exists() else None
        old=sha(dest) if dest.exists() else None
        for p in ([dest,src] if dest.exists() else [src]):
            cache=U/'history'/(sha(p)+p.suffix)
            if not cache.exists():put(cache,p.read_bytes())
            assert sha(cache)==sha(p)
        changes[relative]={'before':old,'after':expected,'source':str(src.relative_to(R))}
        data['overlay'][relative]=expected
    data['trial']=changes
    try:
        for k,(name,v) in items.items():
            put(COMBO/k,(R/changes[k]['source']).read_bytes())
            assert sha(COMBO/k)==v
        dump(active,data)
        yield
    finally:
        for k,b in saved.items():
            if b is None:
                f=COMBO/k
                if f.exists():
                    assert f.resolve().is_relative_to(COMBO) and sha(f)==changes[k]['after']
                    target=U/'history'/('temporary-'+changes[k]['after']+'-'+str(len(list((U/'history').glob('temporary-*'))))+'.json')
                    assert not target.exists() and target.resolve().parent==U/'history'
                    f.rename(target)
            else:
                put(COMBO/k,b)
                assert sha(COMBO/k)==changes[k]['before']
        put(active,pinned)
def fringe(label,filename,pin):
    base=SD/'inspection/stage'
    folder=(base/filename).parent
    assert folder.resolve()==folder and folder.is_relative_to(base)
    filename=Path(filename).name
    assert re.fullmatch('fringe(?:phase|title)?[0-9]+',label)
    flags='stagecheck' if label.startswith('fringetitle') else 'stagephase' if label.startswith('fringephase') else 'stagefringe'
    with replace(folder,{'routes/eyes/lid.gdshader':(filename,pin)}):dispatch(label,flags)
def eyes(label,sub,ids_sha,**files):
    assert re.fullmatch('[a-zA-Z0-9_-]+',sub)
    folder=U.parent/'renderer/eyes'/sub
    allowed={'face.gd','eyes.gdshaderinc','portrait.gdshader','lids.json','joins.json','companion.gd'}
    assert set(files)<=allowed and files
    if ids_sha=='panel':
        assert re.fullmatch('panelblink[0-9]+',label) and not (U/label).exists()
        assert sha(SD/'inspection/eyes/panel-lines/panel.gd')=='6d0f8a8d1af49ab2a604fcc4d1d8325d2a39fb09f87d919bca8e9e8d44677b54'
        with replace(folder,{'motion/faces/'+k:(k,h)for k,h in files.items()}):
            dispatch(label,'panelblink')
        return
    if ids_sha.startswith('sequence-'):
        assert re.fullmatch('blinkwide[0-9]+',label) and not (U/label).exists()
        selected=U/'selections'/(label+'.json')
        assert physical(selected) and sha(selected)==ids_sha[9:] and 0<len(read(selected))<=1667
        with replace(folder,{'motion/faces/'+k:(k,h)for k,h in files.items()}):
            dispatch(label,'landmarks,naturaleyes,target')
        return
    if ids_sha.startswith('sweep-'):
        assert re.fullmatch('blinksweep[0-9]+',label) and not (U/label).exists()
        selected=U/'selections'/(label+'.json')
        assert physical(selected) and sha(selected)==ids_sha[6:] and 0<len(read(selected))<=1667
        with replace(folder,{'motion/faces/'+k:(k,h)for k,h in files.items()}):
            dispatch(label,'landmarks,naturaleyes,target,critical')
        return
    if ids_sha=='blink':
        assert re.fullmatch('blink[0-9]+',label) and not (U/label).exists()
        seed=U/'selections/blink01.json'
        selected=U/'selections'/(label+'.json')
        assert physical(seed) and len(read(seed))==16
        if not selected.exists():put(selected,seed.read_bytes())
        assert sha(selected)==sha(seed)
        with replace(folder,{'motion/faces/'+k:(k,h)for k,h in files.items()}):
            dispatch(label,'landmarks,naturaleyes,target')
        return
    if ids_sha=='all':
        assert re.fullmatch(r'parts[0-9]+',label) and set(files)==allowed and not (U/label).exists()
        assert sha(SD/'inspection/body/coverage.gd')=='90510794c822c68bf4bdd2077ae53468c86466759c1144d21b28ac22bec4766a'
        assert sha(SD/'inspection/body/inspector.gd')=='e5c3c763ea4d669a8456b301d228b202ffa38e68fed5af4ffedff79adca52474'
        assert sha(SD/'inspection/eyes/inspector.gd')=='923d291111d4260453d3a9c8edd56aa24ab7fec0334959fdc231c30cca16d66a'
        with replace(folder,{'motion/faces/'+k:(k,h)for k,h in files.items()}):
            dispatch(label,'landmarks,coverage')
        return
    assert re.fullmatch(r'eyes[0-9]+',label)
    assert (folder/'target.json').resolve()==folder/'target.json' and sha(folder/'target.json')==ids_sha
    selected=U/'selections'/(label+'.json')
    if not selected.exists():put(selected,(folder/'target.json').read_bytes())
    assert selected.resolve()==selected and sha(selected)==ids_sha and not (U/label).exists()
    with replace(folder,{'motion/faces/'+k:(k,h)for k,h in files.items()}):dispatch(label,'landmarks,target')
def fit(label,sub,pin):
    if re.fullmatch(r'arch[0-9]+',label):
        assert re.fullmatch('arch[0-9]+',sub)
        folder=U.parent/'inspection/body'/sub
        with replace(folder,{'motion/actors/slot.gd':('slot.gd',pin)}):dispatch(label,'arch')
        return
    assert re.fullmatch(r'fit[0-9]+',label) and re.fullmatch('fit[0-9]+',sub)
    folder=U.parent/'inspection/body'/sub
    with replace(folder,{'motion/actors/slot.gd':('slot.gd',pin)}):dispatch(label,'fit2' if sub=='fit02' else 'fit')
def expression(label,sub,pin,slot=None,probe=None):
    assert re.fullmatch(r'(expression|symbols)[0-9]+',label) and re.fullmatch('face[0-9]+',sub)
    folder=U.parent/'inspection/body'/sub
    if pin=='existing':
        assert slot and label.startswith('symbols')
        assert sha(COMBO/'motion/actors/display.gdshader')==sha(SD/'project/motion/actors/display.gdshader')
        files={}
    else:files={'motion/actors/display.gdshader':('display.gdshader',pin)}
    if slot:files['motion/actors/slot.gd']=('slot.gd',slot)
    if label.startswith('symbols'):
        assert sha(SD/'inspection/body/symbols.gd')==probe
        with replace(folder,files):dispatch(label,'symbols')
        return
    if probe:assert sha(SD/'inspection/body/turnback.gd')==probe
    with replace(folder,files):dispatch(label,'expression,turnback' if probe else 'expression')
def teeth(label,sub,pin,selection):
    assert re.fullmatch('teeth[0-9]+',label) and re.fullmatch('(teeth|reflection)-r[0-9]+(/extended)?',sub)
    folder=U.parent/'profile'/sub
    picks=folder/'target.json'
    source=folder/'speech.json'
    assert physical(picks) and physical(source) and sha(picks)==selection and sha(source)==pin
    keys=read(picks)
    old=read(COMBO/'motion/faces/speech.json')
    if sub.startswith('reflection-r05'):
        src=U.parent/'profile/teeth-r04/speech.json'
        assert sha(src)==read(U/'teeth02/result.json')['after']['motion/faces/speech.json']=='319a763fff7efff4d05cbeb9953e274ea0f872c1e87cd22050a77b04e0a8f857'
        old=read(src)
    if sub=='reflection-r06':
        src=U.parent/'profile/reflection-r05/extended/speech.json'
        assert sha(src)==read(U/'teeth04/result.json')['after']['motion/faces/speech.json']=='31a7a08f96af7a4be06283b7e847b1c2f93451a2d89eedc48a34b5327eb487a0'
        old=read(src)
    if sub=='reflection-r07':
        src=U.parent/'profile/reflection-r06/speech.json'
        assert sha(src)==read(U/'teeth05/result.json')['after']['motion/faces/speech.json']=='6ae823a76f4e8e06279232f1e2c3d8f1bdfbecbe78d7bc684d621c6a52288eae'
        old=read(src)
    new=read(source)
    assert isinstance(keys,list) and len(set(keys))==len(keys) and old.keys()==new.keys()
    assert {k for k in old if old[k]!=new[k]}<=set(keys)<=new.keys()
    selected=U/'selections'/(label+'.json')
    if not selected.exists():put(selected,picks.read_bytes())
    assert sha(selected)==selection and not (U/label).exists()
    inputs={'motion/faces/speech.json':('speech.json',pin)}
    if sub.startswith('reflection-'):
        common=read(U/'set07/result.json')['after']
        for k,h in common.items():
            if k not in inputs and sha(COMBO/k)!=h:
                assert k in {'motion/actors/slot.gd','motion/actors/display.gdshader'}
                inputs[k]=(h+Path(k).suffix,h)
    with replace(folder,inputs):
        dispatch(label,'visible,target')
def event(label,revision,slice_,surface,shader,candidate):
    assert re.fullmatch('eventtrial[0-9]+',label) and re.fullmatch('[0-9]{2}',revision)
    assert re.fullmatch('range:[1-9][0-9]*:[1-9][0-9]*',slice_)
    folder=SD/'inspection/event/revisions'/revision
    assert sha(folder/'candidate.gd')==candidate
    base=read(U/'baseline.json')['inputs']
    files={'motion/cg/surface.gd':('surface.gd',surface),'motion/cg/paper.gdshader':('paper.gdshader',shader)}
    if int(revision)>9:
        rr=U/'eventtrial09/result.json'
        assert sha(rr)=='e3e79d4feefdbe0226b740b57af4c24a2ab933ade22164d176d64a5416c32d58'
        base=read(rr)['after']
        assert all(sha(SD/'project'/k)==base[k]for k in files)
    assert all(sha(COMBO/k)==base[k]for k in files)
    with replace(folder,files):dispatch(label,'event,filtered,revision-'+revision+','+slice_)
if __name__=='__main__':
    if sys.argv[1]=='event-menu':
        label,rev,surface=sys.argv[2:]
        assert re.fullmatch(r'eventmenu[0-9]+',label) and re.fullmatch(r'[0-9]{2}',rev)
        assert sha(COMBO/'motion/cg/surface.gd')=='4a71c060c24c462aa84027998b22a4ee98d8a7c7ea0da26cec0c5081308d6f35'
        assert sha(COMBO/'motion/cg/paper.gdshader')=='ccbcf8f26edaa86fa6b39a73e2db5d1afac9a849eb50d13638332b5fede5cd4b'
        approved=read(U/('eventtrial'+rev)/'result.json')
        assert not approved['errors'] and approved['terminal']['returncode']==0
        folder=U.parent/'inspection/eventcritical/revisions'/rev
        with replace(folder,{'motion/cg/surface.gd':('surface.gd',surface)}):
            assert project_source(COMBO)==approved['after']
            dispatch(label,'menulabels,displaylabels,cg-entry')
        sys.exit(0)
    if sys.argv[1]=='event-external':
        label,rev,surface,shader,code,pick=sys.argv[2:]
        assert re.fullmatch('eventtrial[0-9]+',label) and re.fullmatch('[0-9][0-9]',rev)
        baseline=('74d565617d5344d3a95e7d44092e0127011cd756952b64f3646a5a406b3fe315','435df1f9e602c52afb9041f672dd56427c4afcf63860afa5b794a79f615078d0')
        allowed={baseline}
        if rev=='62':
            allowed.add(('4a71c060c24c462aa84027998b22a4ee98d8a7c7ea0da26cec0c5081308d6f35','43fcd1790a69f03bd1f32c274b5f45f3cb5a49a9a74639de65fd81c34a4bc5b6'))
        if rev in ('64','65'):
            allowed.add(('4a71c060c24c462aa84027998b22a4ee98d8a7c7ea0da26cec0c5081308d6f35','ccbcf8f26edaa86fa6b39a73e2db5d1afac9a849eb50d13638332b5fede5cd4b'))
        assert (sha(COMBO/'motion/cg/surface.gd'),sha(COMBO/'motion/cg/paper.gdshader')) in allowed
        folder=U.parent/'inspection/eventcritical/revisions'/rev
        assert sha(folder/'candidate.gd')==code and sha(folder/'selection.json')==pick
        with replace(folder,{'motion/cg/surface.gd':('surface.gd',surface),'motion/cg/paper.gdshader':('paper.gdshader',shader)}):
            add='' if rev in ('49','59','61','62','64','65') else 'critical-event,'
            dispatch(label,'event,filtered,'+add+'event-external,revision-'+rev+',range:1:242')
        assert sha(U/label/'candidate.gd')==code and sha(U/label/'selection.json')==pick
        sys.exit(0)
    if sys.argv[1]=='extraevent':
        label,rev,pin=sys.argv[2:]
        assert re.fullmatch('eventtrial[0-9]+',label) and re.fullmatch('[0-9][0-9]',rev)
        assert sha(COMBO/'motion/cg/surface.gd')=='74d565617d5344d3a95e7d44092e0127011cd756952b64f3646a5a406b3fe315'
        assert sha(COMBO/'motion/cg/paper.gdshader')=='435df1f9e602c52afb9041f672dd56427c4afcf63860afa5b794a79f615078d0'
        assert sha(SD/'inspection/eventcritical/revisions'/rev/'candidate.gd')==pin
        dispatch(label,'event,filtered,critical-event,revision-'+rev+',range:1:242')
        sys.exit(0)
    if sys.argv[1]=='truepairs':
        label,pin,probe=sys.argv[2:]
        assert re.fullmatch('truepairs[0-9]+',label) and sha(SD/'inspection/body-02/truepairs.gd')==probe
        assert sha(COMBO/'motion/actors/slot.gd')=='62adbc74d57320bb551a6cf71952897ac8f1ea67e926c3f61fa1cbf128417b14'
        if pin=='baseline':dispatch(label,'truepairs')
        else:
            location=U.parent/'inspection/body-02'
            if pin=='8e4ce490c1826a1590b262e7b629509467d23ded9712f22a6ece742ac31f8ee9':location=location/'lip'
            with replace(location,{'motion/actors/slot.gd':('slot.gd',pin)}):dispatch(label,'truepairs')
        sys.exit(0)
    if sys.argv[1]=='statusid':
        label,pin,probe=sys.argv[2:]
        folder=U.parent/'inspection/status-id'
        if pin=='572dca4b4e7f92701cfce20ed2df3049c19a04500833aaa59f2c2c9d049bc4f2':folder=folder/'r02'
        assert re.fullmatch('statusid[0-9]+',label) and (probe=='captions' or sha(folder/'status_id.gd')==probe)
        actions='menulabels,displaylabels' if probe=='captions' else 'statusid'
        if folder.name=='r02':actions+=',r02'
        assert sha(COMBO/'motion/gateway/sheet.gd')=='36ac45ff1b3081188592a9add8b970b5725e08db989783d5d8a0a9813c70ce66'
        if pin=='baseline':dispatch(label,actions)
        else:
            with replace(folder,{'motion/gateway/sheet.gd':('sheet.gd',pin)}):dispatch(label,actions)
        sys.exit(0)
    if sys.argv[1]=='labels':
        label,pin,probe=sys.argv[2:]
        assert re.fullmatch('labels[0-9]+',label) and sha(SD/'inspection/menu/menu_labels_probe.gd')==probe
        with replace(U.parent/'inspection/menu'/label,{'motion/gateway/catalogue.gd':('catalogue.gd',pin)}):dispatch(label,'menulabels')
        sys.exit(0)
    if sys.argv[1]=='teeth':
        teeth(*sys.argv[2:])
        sys.exit(0)
    if sys.argv[1]=='expression':
        expression(*sys.argv[2:])
        sys.exit(0)
    if sys.argv[1]=='event':
        event(*sys.argv[2:])
        sys.exit(0)
    if sys.argv[1]=='fit':
        fit(*sys.argv[2:])
        sys.exit(0)
    if sys.argv[1]=='fringe':fringe(*sys.argv[2:])
    elif sys.argv[1]=='eyes':eyes(*sys.argv[2:5],**dict(q.split('=',1) for q in sys.argv[5:]))
    else:raise ValueError('Unsupported isolated probe')

