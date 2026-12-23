"""Only accelerate the identical, alpha-aware loops in the two approved PC readers."""
from paths import *

FILES={
    'formal/ota_ban_native_policy.gd':'830db4fda6bfe21e45603717a321847b3cdaded89d4114d3ae29648e97b363d7',
    'formal/miy_native_policy.gd':'42cc2f9c52c78f7aaed4c2016aa226fb457d7b7146e81d09ff43e0493cae759d',
}
def loop(src):
    for name, pin in FILES.items():
        assert sha(src[name])==pin
    sampler={src[name].decode().split('static func synthesize(')[1] for name in FILES}
    assert len(sampler)==1
    body=sampler.pop()
    return body[body.index('\tvar dest :='):body.index('\tvar native_image :=')]

def install(src,new):
    body=loop(src)
    assert body.splitlines()[0]=='\tvar dest := PackedByteArray()'
    fallback='\n'.join('\t'+row for row in body.splitlines()[1:])+'\n'
    for name in FILES:
        assert name not in new
        t=src[name].decode()
        assert t.count(body)==1
        t=t.replace(body,'\tvar dest:=preload("res://fast/scale.gd").grid(rgba,raster,native,view.position,ratio)\n\tif dest.is_empty():\n'+fallback)
        for old,tex in [('master.get_image()', 'master'),('patch.texture.get_image()', 'patch.texture')]:
            assert t.count(old)==1
            t=t.replace(old,'preload("res://fast/art.gd").pixels('+tex+')')
        new[name]=t.encode()

def setup(out):
    _,_,src=pck()
    script='extends RefCounted\nstatic func grid(rgba:PackedByteArray,raster:Vector2i,native:Vector2i,view:Rect2)->PackedByteArray:\n\tvar ratio:=view.size/Vector2(native)\n'
    safe_write(out/'legacy_grid.gd',(script+loop(src)+'\treturn dest\n').encode())
    safe_write(out/'legacy_policy.gd',src[next(iter(FILES))])
    path=SRC/'formal_data/image-library/pc-native-portraits-r16.json'
    data=json.loads(path.read_bytes())
    cases=[]
    for recipe,v in sorted(data['views'].items()):
        sizes={tuple(r['native_size']) for r in data['rows'] if r['recipe']==recipe}
        assert len(sizes)==1
        for key,patches in (v['fragments'] or {'':[]}).items():
            for part in v['parts']+patches:
                assert digest(path.parent/part['path'])==part['sha256']
            cases.append(dict(v,patches=patches,name=recipe,native=next(iter(sizes))))
    save_json(out/'grids.json',cases)
