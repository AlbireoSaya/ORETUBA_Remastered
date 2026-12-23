"""Post-run inventory only. Does not open a window, build a pack, sign or install."""
from evidence import *
from pathlib import Path

PLAN = {
    'keys03':'legacy,archive,smoke,controls,navigation,packed',
    'show02':'video,packed',
    'study01':'legacy,archive,movie,packed',
    'set08':'visible,all,packed',
    'blinkfinal':'landmarks,naturaleyes,target,packed',
    'blinkextra':'landmarks,naturaleyes,target,packed',
    **{f'blinkall{i:02d}':'landmarks,naturaleyes,target,packed' for i in range(1,8)},
    'parts04':'landmarks,alignment,packed',
    'panelblinkfinal':'panelblink,packed',
    'tracks05':'tracks,har,alllines,packed',
    'media01':'legacy,archive,packed,voices,boundary,poses,exercise',
    'classic01':'legacy,archive,packed,alias05,classic',
    'pending01':'legacy,archive,packed,pending',
    'stage04':'stagecheck,packed',
    'bridge03':'bridge,transit,loop,packed',
    'retire03':'menu,retire,cohort,families,packed',
    'cuts01':'cuts,packed',
    'faces01':'three,packed',
    'faces02':'remaining,packed',
    'oldgaze01':'eyes,three,packed',
    'natural04':'natural,three,packed',
    'small03':'tracks,target,reflect,packed',
    'expression04':'expression,turnback,packed',
    'latency01':'latency,packed',
    'daily01':'legacy,archive,packed,perf,daily',
    'archfinal':'arch,packed',
    'latency02':'legacy,archive,clock_test,packed',
    'latency03':'legacy,archive,clock_controls,packed',
    'labelspack':'menulabels,displaylabels,packed',
    'truepairs04':'truepairs,regions,packed',
    'rapidfinal':'rapid,packed',
}
SCREENS = {"faces":"faces01","song":"natural04","loop":"bridge03","classic":"stage04","arms":"rapidfinal"}
def readback(build='build01',alternatives=None):
    """Read final runs, allowing logged retries with names identifying exactly one matching case."""
    retries=alternatives or {}
    plan=PLAN.copy()
    lock=read(U/'selections/all-eyes.inputs.json')
    if lock.get('courses'):
        from lid_series import COURSES
        assert set(lock['courses'])==set(COURSES) and lock['includes_kur']
        for i in range(1,8):plan.pop(f'blinkall{i:02d}')
        for label in COURSES:plan[label]='landmarks,naturaleyes,target,packed'
    elif lock['includes_kur']:
        plan['blinkkur']='landmarks,naturaleyes,target,packed'
    pack=read(U/build/'staged.json')
    import cohort,eye_release
    mapping=cohort.connect(pack)
    plan.update(eye_release.extra_cases(mapping))
    if mapping and 'third_update' in mapping:
        from patch04 import BATCHES,pair_cases,approved
        spec=approved()
        plan.update(BATCHES)
        plan.update(pair_cases(spec))
        fixed=spec['retested']
        aliases={'labelspack':fixed.get('labelspack2','labelspack2')}
        aliases.update({k:v for k,v in fixed.items() if k!='labelspack2'})
        assert all(k in ('study01','show02') or aliases.get(k,k)==v for k,v in retries.items())
        retries={**aliases,**retries}
    assert retries.keys()<=plan.keys()
    labels=[retries.get(k,k) for k in plan]
    assert len(set(labels))==len(labels)
    verified={}
    for key,name in zip(plan,labels,strict=True):
        tested=cohort.origin(name,pack,mapping)
        row=run(name,set(plan[key].split(',')),tested)
        assert row['cases']==plan[key] and row['packed']
        verified[key]=dict(label=name,window=row['window'],probe=row['hashes']['probe.json'],pack=tested['pack'])
    from title_clock import inspect as title_inspect
    from measure import persist
    stage_summary=title_inspect(pack)
    persist(build+'-title-windows',stage_summary)
    return dict(pack=pack['pack'],runtime=build,verified=verified,
        inherited_title_windows=dict(reused=stage_summary['reused'],retaken=stage_summary['retaken'],
                                    log=sha(U/'reports'/(build+'-title-windows.json'))),
        screen_labels={k:retries.get(name,name) for k,name in SCREENS.items()})

if __name__=='__main__':
    from measure import persist
    version=sys.argv[1]
    persist(version+'-suite',readback(version,dict(k.split('=',1)for k in sys.argv[2:])))

