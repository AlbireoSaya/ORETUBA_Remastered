"""Read original source geometry only. No image is generated or decoded here."""
from assemble import *
import build_turns as base, measure04b as q, math, struct
def f32(n):
    return struct.unpack('<f',struct.pack('<f',n))[0]
def samples():
    table=F/'identity/project/motion/identity/source-OTV.json'
    index=json.loads(table.read_bytes())
    images=base.lib/'image-library'
    by_scene={row['scene']:row for row in json.loads((images/'index.json').read_bytes())['scenes'] if row['source']=='OTV'}
    seen={}
    for name,items in index['scenes'].items():
        rec=by_scene[name]
        data=(images/rec['file']).read_bytes()
        assert digest(data)==rec['sha256']
        by_use={int(row['request']['use_id']):row for row in json.loads(data)['selections'] if row['request']['use_id'] is not None}
        for site,use,role,i in items:
            view=index['views'][i]
            if view[6]!='vita_atlas':continue
            row=by_use[use]
            assert row['request']=={'asset_key':view[1],'role':role,'site':site,'scene':name,'source':'OTV','use_id':use}
            recipe=row['otv_native_view']
            region=list(map(f32,recipe['raster_region_xywh']))
            margin=list(map(f32,recipe['raster_margin_xywh']))
            direct=[int(f32(u+v))for u,v in zip(region[2:],margin[2:])]
            separate=[int(u)+int(v) for u,v in zip(region[2:],margin[2:])]
            r=[i,region,margin,view[7],view[2],direct,separate]
            if i in seen:
                assert seen[i][4:]==r[4:]
            seen[i]=r
    atlas=[seen[k]for k in sorted(seen)]
    print('original',len(atlas),'different',sum(x[5]!=x[6]for x in atlas))
    assert len(atlas)==182
    return atlas
def entry():
    sampled=samples()
    s=q.generate()
    assert digest(s)=='05c53419b1d39ef81a242cdd6b555f4e5fc678aac84cd7da7c5e09857b6dc75f'
    text=s.decode()
    text=sub(text,'var result := {"adoption":[]}', 'var result := {"adoption":[],"sizes":_measure_atlases()}')
    text=sub(text,'\tif live:\n\t\tvar snap: Dictionary=live.snapshot()','''\tfor item: Dictionary in [left,right]:
\t\tvar script_tex: Texture2D=item.node.texture
\t\tvar shown := {"kind":script_tex.get_class(),"wh":[script_tex.get_width(),script_tex.get_height()]}
\t\tif script_tex is AtlasTexture:
\t\t\tshown["area"]=str(script_tex.region)
\t\t\tshown["margin"]=str(script_tex.margin)
\t\tresult["texture-"+str(item.asset.use_id)]=shown
\tif live:
\t\tvar snap: Dictionary=live.snapshot()''')
    text+='\nconst VIEWS_07 := '+json.dumps(sampled,separators=(',',':'))+'\n'+plug('views04c.gdpart')
    return text.encode()
if __name__=='__main__':
    q.sign('turns04c.gd',entry())
