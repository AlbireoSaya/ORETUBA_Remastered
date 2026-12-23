"""Check shipped guide results through terminal states of the source atlas."""
from paths import *
from maprelease import PIN_AFTER,PIN_BEFORE,ALLOWED,BASE,verify as verify_delta
from take_evidence import load,regular,can_continue
from statistics import median

WINDOWS=QA/'windows'
OUT=QA/'audit/chartedition'
def follow(atlas,root,choices):
    graph=atlas['main_reachability']
    ai=next(view for view in atlas['views']if view['id']=='ai')['sections'][0]
    goal=ai['route_entry_node']
    end=next(n['node_id'] for n in ai['nodes']if n.get('ending'))
    assert goal=='OTR:s03c_06a.tob' and end=='OT:s03_23a.sob'
    required=1<<graph['routes'].index('ai')
    index=root
    used={}
    scenes=[]
    while True:
        n,flag,arcs=graph['states'][index]
        scenes.append(graph['chapters'][n])
        if not arcs:
            # Three distinct state types can share the final scene. Test
            # the exact route bit and terminality, not just its filename.
            assert flag==required and scenes[-1]==end
            break
        viable=[]
        for dest,m,opt in arcs:
            if m<0 or choices.get(graph['menus'][m])=='row-'+str(opt):
                viable.append((dest,m,opt))
        assert len(viable)==1,(index,scenes[-1])
        dest,m,opt=viable[0]
        assert 0<=dest<index
        if m>=0:
            name=graph['menus'][m]
            assert name not in used
            used[name]='row-'+str(opt)
        index=dest
    assert used==choices and goal in scenes and len(choices)==18
    assert scenes.index('OT:s04_05i.sob')<scenes.index(goal)
    assert scenes[scenes.index(goal):]==[row['node_id']for row in ai['nodes'] if row['number']>=160]
    return {'root':root,'entry':goal,'to_entry':scenes.index(goal),'terminal':scenes[-1],'terminal_state':index,'mask':flag,'transitions':len(scenes)-1}
def windows(tag,kind='map'):
    folder=WINDOWS/tag/kind
    path=regular(folder/'result.json',folder)
    d=load(path)
    monitor=load(regular(folder/'monitor.json',folder))
    assert d['pin']==monitor['pck']==PIN_AFTER and d['ok'] and d['all_ages'] and not d.get('change')
    assert monitor['probe']==digest(regular(folder/'test.gd',folder))
    assert not monitor['errors'] and not d.get('errors') and d['checks'] and all(x is True for x in d['checks'].values())
    screen={}
    if kind=='map':
        for file,(w,h,pin) in d.get('screens',{}).items():
            assert file.replace('-','_').isidentifier() and w>=1280 and h>=960
            assert digest(regular(folder/(file+'.png'),folder))==pin
            screen[file]=pin
    return d,dict(folder=str(folder.relative_to(QA)),result=digest(path),checks=len(d['checks']),probe=monitor['probe'],screens=screen)
def recorded(binding):
    root=LAB/'并发录制/chartduo'
    assert load(root/'plan.json')['package']==binding
    batch=load(root/'batch.json')
    assert batch['ok'] and batch['overlapping_video']==2 and batch['lanes']==2
    result=[]
    for key in ['001','002']:
        item=root/key
        detail=load(item/'receipt.json')
        master=load(item/'master.json')
        assert detail['closed'] and detail['package']==binding and master==detail['media']
        assert master['native_pcm_exact'] and master['native_rgb_exact']
        assert digest(regular(item/'master.mkv',item))==master['sha256']
        video=regular(item/'view.mp4',item)
        assert master['mp4']['sha256']==digest(video)
        assert detail['terminal']['code']==0 and detail['terminal']['all_ages']
        result.append(dict(frames=master['frames'],master=master['sha256'],view=digest(video),pid=detail['pid']))
    assert result[0]['pid']!=result[1]['pid']
    prior=load(QA/'map/continuation.json')
    assert prior['actual_package']==binding and prior['original'][PCK]==PIN_BEFORE
    assert can_continue(prior['original'],binding) and not can_continue(binding,prior['original'])
    assert prior['job']=='common-004' and set(prior['prior'])=={'common-002','common-003'} and prior['seeds']
    return dict(lanes=2,seconds=batch['total_s'],overlap=batch['overlapping_video'],takes=result,continuation=digest(QA/'map/continuation.json'))
def check():
    verify_delta()
    delta=load(BASE/'delta.json')
    assert set(delta['updated'])==ALLOWED
    report=load(OUT/'report.json')
    assert report['pack']==PIN_AFTER and digest(OUT/'files.json')==report['manifest']
    prev=load(QA/'audit/a03/report.json')
    assert prev['pack']==PIN_BEFORE
    old=load(QA/'audit/a03/files.json')
    files=load(OUT/'files.json')
    assert set(files)==set(old) and {k for k in files if files[k]!=old[k]}=={PCK,'成品说明.md'}
    stand=load(WINDOWS/'chartstandalone/result.json')
    assert stand['ok'] and not stand['issues'] and stand['package']==delta['after']
    checks={}
    data={}
    for k in ['release','personal','reload','cg','dual','gate','switch','actor','pages','pagesp','path','pathp','open','layout2']:
        data[k],checks[k]=windows('chart'+k,{'switch':'switch','open':'enter'}.get(k,'map'))
    stress=data['layout2']
    assert stress['live']==[410,85,24] and len(stress['sizes'])==95
    assert all(0<lines<=visible and h<=row+0.1 and gap>0 for lines,visible,_,h,row,gap in stress['sizes'])
    assert stress['checks']['keyboard-down'] and stress['checks']['keyboard-up'] and stress['checks']['clean']
    assert stress['scroll'][0]+stress['scroll'][1]>=stress['scroll'][2]-1
    assert data['release']['routes']==[168,169,172,173,174]
    assert data['release']['selected']['common']['highlights']==[92,101,111,126,166]
    assert data['gate']['summary']['phase']==[0,1,2] and data['gate']['checks']['resume-original']
    assert data['actor']['final']['line']=='line-250' and data['switch']['checks']['released']
    for kind,pair in data['dual']['frames'].items():
        assert all(pair) and (pair[0]!=pair[1])==(kind in ('light','spark'))
    assert len(data['pages']['pages'])==7 and len(data['pagesp']['pages'])==6
    assert data['pagesp']['checks']['kobato-gate']
    for k in ('personal','release','reload'):
        assert data[k]['final']['scene']=="OTR:s03c_06a.tob" and data[k]['final']['step']=='line-2'
    samples=data['path']['measures']+data['pathp']['measures']
    assert len(samples)==26
    for k in ('release','personal','gate'):
        plan=(data[k]['after'] if k=='gate' else data[k]['summary']['last'])
        assert plan['hero']=='ai' and len(plan['choices'])==18 and plan['steps']==142
    source=SRC/'formal_data/流程图/route-atlas-r01.json'
    context=load(source.with_name('flow-guide-context-r01.json'))
    assert digest(source)==context['atlas_sha256']
    atlas=load(source)
    roots=atlas['main_reachability']['roots']
    assert set(roots)==set(context['root_states'].values()) and len(roots)==6
    sets=[data[k]['summary']['last']['choices']for k in ['personal','release']]+[data['gate']['after']['choices']]
    sets+=[row[-1]for row in samples if row[0].startswith('ai-')]
    routes=[{'selection':dict(sorted(used.items())),'runs':[follow(atlas,r,used) for r in roots]}for used in sets]
    def millis(i):
        series=[row[i]/1000 for row in samples]
        return {'min':round(min(series),3),'median':round(median(series),3),'max':round(max(series),3)}
    result={'pack':PIN_AFTER,'delta':digest(BASE/'delta.json'),'bytes':report['release_bytes'],'growth':report['release_bytes']-prev['release_bytes'],
            'manifest':report['manifest'],'windows':checks,'total_checks':sum(d['checks']for d in checks.values()),
            'standalone':stand,'recording':recorded(delta['after']),'samples':len(samples),'map_ms':millis(1),'native_ms':millis(2),
            'graph':digest(source),'ai':routes,'layout':{'actual':stress['live'],'tested_rows':len(stress['sizes']),'scroll':stress['scroll']}}
    save_json(OUT/'flow.json',result)
    print({k:result[k]for k in ('pack','bytes','growth','total_checks','samples','map_ms','native_ms')},'ai routes',sum(len(d['runs']) for d in routes))
if __name__=='__main__':check()
