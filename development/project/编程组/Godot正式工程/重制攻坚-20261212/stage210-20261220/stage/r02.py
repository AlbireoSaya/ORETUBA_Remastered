"""Visual migration for pre-correction bookmarks with the exact obsolete page."""
from build import *
def j(p):return json.loads(p.read_bytes())
def rows():
    scene='s01_14j1.sob'
    root=DATA/'执行稿/r07'
    meta,=[i for i in j(root/'manifest.json')['scenes']if i['source']=='OT'and i['scene']==scene]
    blob=(root/meta['file']).read_bytes()
    assert sha(blob)==meta['sha256']=='8bfeb1d9bbcfcf1c591d62727510cc8863931ed6ca9b0011a27c3613c09b6c6b'
    p=DATA/'presentation-ot-inherited-owner-program-v1.json'
    assert sha(p.read_bytes())=='60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6'
    program,=[i for i in j(p)['scenes']if i['scene']==scene]
    actor={}
    for act in program['actions']:
        site=act['origin_site']['offset']
        if not 1268<=site<=10340:continue
        for op in act['operations']:
            if op['method']!='actor':continue
            assert op['args']['slot']==0 and op['args']['group']==1
            assert act['args']['source_gate']=={'flag':905,'equals':0}
            assert act['anchor'] not in actor
            actor[act['anchor']]=site
    assert len(actor)==26
    lookup={};site=None
    for step in json.loads(blob)['steps']:
        if ':stage[' in step['id']:site=actor.get(step['id'])
        if site and step['kind']=='line':lookup[step['id']]=site
    assert lookup['line-145']==6652 and lookup['line-154']==6984 and lookup['line-162']==7404 and lookup['line-169']==7832
    return lookup
def r02(base):
    delta=changes(base)
    name='formal/presentation.gd'
    code=delta[name].decode()
    entry='return Kob02.prepare_bookmark(_catalog, runtime, SavedAyaStreet.prepare(_catalog, runtime, guarded.presentation))'
    redirect='''var selected := Kob02.prepare_bookmark(_catalog, runtime, SavedAyaStreet.prepare(_catalog, runtime, guarded.presentation))
	if not selected.has("failure") and selected.has("presentation"):
		selected = selected.merged({"presentation":_bridge_saved_view(runtime,selected.presentation)},true)
	return selected'''
    code=patch(code,entry,redirect)
    logic=(HERE/'bridge_restore.gd.inc').read_text(encoding='utf8')
    lookup=rows()
    code+='\n'+patch(logic,'@ROWS@',json.dumps(lookup,separators=(',',':')))+'\n'
    delta[name]=code.encode()
    return delta
def emit(delta,out):
    for name,b in delta.items():
        target=HERE/out/'project'/name
        if '--write' in sys.argv and not target.exists():
            target.parent.mkdir(exist_ok=True,parents=True)
            target.write_bytes(b)
        assert target.read_bytes()==b
        print(name,sha(b))
if __name__=='__main__':emit(r02(files()),'r02')
