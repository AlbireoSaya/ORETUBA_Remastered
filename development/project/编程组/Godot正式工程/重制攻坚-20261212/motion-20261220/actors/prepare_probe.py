"""Pin the seven ordinary formal pictures and embed the approved identity check in the external-only test."""
from assemble import *
ID_SHA = 'd08c98e7c4b36aabbf13f368e91d0e607bed68d23a69dcdcc55c75bb42892619'
LIB_SHA = '0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d'
PROBES = ('asu02','asu02a','asu02b','asu02f','asu02j','asu02c','asu02e')
def load(p,pin=None):
    b=p.read_bytes()
    if pin: assert digest(b)==pin, str(p)
    return json.loads(b)
def build():
    folder=F/'identity/project/motion/identity'
    root=ROOT/'成品/我们没有翅膀 重制版/formal_data/image-library'
    lib=load(root/'index.json',LIB_SHA)
    ot=load(folder/'source-OT.json')
    raw=(F/'identity/tests/probe.gd').read_bytes()
    assert digest(raw)==ID_SHA
    issued={}
    for label in PROBES:
        scene,call,view=next((scene,call,ot['views'][call[3]])for scene,ls in ot['scenes'].items()
                             for call in ls if ot['views'][call[3]][0]=='portrait:'+label)
        assert view[6]=='direct' and not view[11] and scene.startswith('s01_')
        entry=next(r for r in lib['scenes'] if r['source']=='OT' and r['scene']==scene)
        data=load(root/entry['file'],entry['sha256'])
        request=dict(source='OT',scene=scene,site=call[0],use_id=call[1],role=call[2],asset_key=view[1])
        picks=[row for row in data['selections'] if row['request']==request]
        assert len(picks)==1 and picks[0]['status']=='admitted_rendition'
        rendition=picks[0]['rendition']
        assert rendition['operation']=='file' and len(rendition['parts'])==1
        part=rendition['parts'][0]
        assert part['raster_size']==view[2] and part['role']=='main'
        sha=part['sha256']
        assert part['path']==f'objects/{sha[:2]}/{sha}.png'
        assert digest((root/part['path']).read_bytes())==sha
        issued[label]=dict(request=request,raster_size=view[2],sha256=sha)
    added=('const PROBE_SHA := "'+ID_SHA+'"\nconst ISSUED := '+json.dumps(issued,ensure_ascii=False,separators=(',',':'))+'\n')
    return (raw.decode()+'\n\n'+added+plug('runner.gdpart')).encode()
if __name__=='__main__':
    output=A/'tests/runner.gd'
    value=build()
    if '--resilience' in sys.argv:
        assert value == output.read_bytes()
        output=A/'tests/resilience.gd'
        text=value.decode()
        text=text.replace('var old := str(Art.stats().mode)','var failures := {}\n\tvar old := str(Art.stats().mode)')
        text=text.replace('var pair := _mount(host)','failures = _resilience()\n\t\tvar pair := _mount(host)')
        text=text.replace('"identity":identity,','"resilience":failures,"identity":identity,')
        value=(text+'\n\n'+plug('faults.gdpart')).encode()
    parse_all({'runner.gd':value})
    if '--apply' in sys.argv:
        output.parent.mkdir(exist_ok=True)
        output.write_bytes(value)
    assert output.read_bytes()==value
    print(digest(value))
