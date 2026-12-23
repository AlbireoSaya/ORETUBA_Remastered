"""Short real successor and closed-failure tests using a validated J1 parent."""
from record import *
from common_jobs import Targets

def exercise(batch,output):
    pin=release()
    planner=Targets(['common-003'],pin,[batch])
    assert set(planner.reuse)=={'common-002'}
    full=planner.bind('common-003')
    files=seeds_for(full,{},pin)
    assert full['entry']['kind']=='slot' and full['entry']['seed_files']==files
    def rejected(fn):
        try:fn()
        except (ValueError,AssertionError):return True
        raise AssertionError('expected rejection')
    altered=copy.deepcopy(full)
    altered['entry']['seed_files'][0]['sha256']='0'*64
    rejected(lambda:seeds_for(altered,{},pin))
    rejected(lambda:seeds_for(full,{},pin|{PCK:'0'*64}))
    wrong=copy.deepcopy(full)
    wrong['entry']['key']='quick-11' if load(Path(files[0]['path']).parents[4]/'terminal.json')['checkpoint_key']!='quick-11' else 'quick-10'
    rejected(lambda:seeds_for(wrong,{},pin))
    wrong=copy.deepcopy(full)
    del wrong['entry']['seed_files']
    wrong['entry']['from_job']='common-003'
    rejected(lambda:prepare([wrong],pin))
    wrong['entry']['from_job']='absent'
    rejected(lambda:prepare([wrong],pin))
    rejected(lambda:prepare([full,full],pin))
    name='OT:s01_02a.sob'
    assert full['capture_start']==name.split(':') and full['expected_scenes']==[name.split(':')]
    reference=json.loads((QA/'windows/waitref01/entries/result.json').read_bytes())
    first,=[r for r in reference['entries'] if r['id']==name]
    step=next(k[-1]for k in first['procedures'] if k[1]=='line')[2]
    short={k:full[k]for k in ['entry','capture_start','expected_scenes','expected_first_steps']}
    short.update(job_id='checkpoint-successor-smoke',stop={'kind':'line','source':'OT','scene':'s01_02a.sob','step':step},
                 max_raster_seconds=70,max_bytes=1100*1024**2,max_wall_seconds=280,min_dialogue=1,
                 required_completed_lines={name:1},required_line_steps={name:[step]},required_last_lines={name:step})
    validated=prepare([short],pin)
    save_json(QA/(output+'.json'),short)
    save_json(QA/(output+'-check.json'),dict(negative=6,first=step,package=pin,reused=planner.reuse,planned=validated))
    print('slot',full['entry']['expected_reference'],'=>',step,'negative checks 6')
if __name__=='__main__':exercise(*sys.argv[1:])
