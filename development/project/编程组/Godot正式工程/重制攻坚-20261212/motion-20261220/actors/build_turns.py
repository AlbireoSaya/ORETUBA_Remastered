"""Attach only evidence for registered probes to the existing optional test."""
from assemble import *
lib=ROOT/'成品/我们没有翅膀 重制版/formal_data'
def entry():
    p=lib/'prelude-image-admission/scenes/718506e88428e6e658fddd77.json'
    root=json.loads(p.read_bytes())
    assert root['scene']=='02_02a.sob' and root['stage_sha256']=='b268282fa6b76a73f4cf47bc9cc2ba6a3bbf1e20ce5158c4744892ef0a618121'
    fixtures={}
    for pc in ('5400','5744'):
        row=root['calls'][pc]['rows'][0]
        part=row['parts']['main'];assert digest((lib/'image-library'/part['path']).read_bytes())==part['sha256']
        fixtures[pc]=dict(request=row['request'],geometry=row['geometry'],sha256=part['sha256'],size=part['raster_size'])
    prog=json.loads((lib/'character-program.candidate.json').read_bytes())
    pin=next(i for j in prog['scenes'] if j['scene']=='M01_02' for i in j['rows'] if i['source_site']['offset']==15217)
    child=next(c for c in pin['children'] if c['pose_binding']['use_id']==100542)
    pin={k:pin[k] for k in ('source_site','source_fields','id','kind','task')};pin['children']=[{k:v for k,v in child.items() if k!='raw_fields'}]
    requests={}
    for src in ('NP','OT'):
        t=json.loads((F/f'identity/project/motion/identity/source-{src}.json').read_bytes())
        for scene,values in t['scenes'].items():
            for site,use,role,num in values:
                view=t['views'][num]
                if src=='NP' and use in [717804,717823,717827] or src=='OT' and view[6]=='pc_r16' and 'pc' not in requests:
                    requests['pc' if src=='OT' else str(use)]={'q':dict(source=src,scene=scene,site=site,use_id=use,role=role,asset_key=view[1]),'size':view[2]}
    assert len(requests)==4
    base=(A/'tests/resilience.gd').read_bytes()
    assert digest(base)=='b432ddd2c5f903998825346e6275aa8b64c6236b925685a29778e7803f4229a0'
    txt=base.decode().replace('var failures := {}','var checks02 := {}\n\tvar failures := {}').replace('failures = _resilience()','failures = _resilience()\n\t\tchecks02 = await _turns(host,player)').replace('"resilience":failures,','"turns":checks02,"resilience":failures,')
    for name,obj in [('TEN',fixtures),('VITA',pin),('SITES',requests)]:
        txt+='\nconst '+name+' := '+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n'
    return (txt+plug('turns.gdpart')).encode('utf8')
if __name__=='__main__':
    data=entry()
    parse_all({'turns.gd':data})
    path=A/'tests/turns.gd'
    if not path.exists():path.write_bytes(data)
    assert path.read_bytes()==data
    print(digest(data),len(data))
