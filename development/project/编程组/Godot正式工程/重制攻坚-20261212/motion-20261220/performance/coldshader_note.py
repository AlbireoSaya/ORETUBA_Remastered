"""Offline receipt supplement. No engine, rendering or cache mutation."""
import json,re,sys
from pathlib import Path
from coldface import I,HERE,REG,USR,SEED,FINAL,sha,digest,clock_from_save,UNIFORMS
def main(name):
    assert re.fullmatch('cachecold[0-9]+',name) and __debug__
    path=REG/'coldshader01';folder=path/'cold'
    def read(file,pin):
        buf=file.read_bytes()
        assert sha(buf)==pin,file
        return json.loads(buf)
    end=read(path/'complete.json','a55e844e26fc829274a18544422d52b04fc95f9a818ac8869c85e071b194f5f1')
    run=read(path/'run.json',end['run'])
    verified=read(folder/'verified.json',end['verified'])
    inputs={k:read(folder/k,h) for k,h in verified['evidence'].items() if k.endswith('.json')}
    assert all(digest(folder/k)==h for k,h in verified['evidence'].items())
    meta=read(I/'release/coldshader01/delta.json','7595ac8c037d677e9467a08abef1b9aad5d3e4516fd8cd00f6f1f905a51cb5ea')
    assert run['pck']==digest(path/'host/Wingless.pck')==meta['pck'] and meta['parent_pck']==FINAL
    assert list(meta['qa_patch'])==['motion/faces/portrait.gdshader']
    seat=inputs['seat.json'];data=inputs['result.json']
    assert data['ok'] and not data['errors'] and all(data['checks'].values()) and seat['terminal']['cleanup_ok']
    assert not any('shader_cache/' in k for k in inputs['inputs.json'])
    rows={}
    for op in ['anchor','readback','hot']:
        obs={q['label']:q for q in data['ticks'] if q['op']==op}
        a=obs['accepted'];pre=obs['pre-0'];post=obs['post-0']
        assert all(q['step']=='line-415' for q in [a,pre,post]) and post['mesh']==2 and post['live']==2
        assert pre['frame']==post['frame'] and pre['voice']['player']==post['voice']['player']
        rows[op]={'accepted_to_draw_us':post['time']-a['time'],'pre_to_post_us':post['time']-pre['time'],
            'request_to_draw_us': post['time']-obs['begin']['time'],'slot_read_us':obs['slot-read']['time']-obs['begin']['time'],
            'offset_seconds':post['voice']['offset'],'accepted_position':a['voice']['seconds'],
            'pre_position':pre['voice']['seconds'],'post_position':post['voice']['seconds'],
            'pre_post_wall_ms':[round(z['wall']*1000) for z in (pre,post)]}
    assert inputs['inputs.json']['formal-saves-cleared/slot-02.a.save']==SEED
    single=folder/USR/'formal-saves-cleared'
    original=clock_from_save(single/'slot-02.a.save',data['snap']['path'])
    snapshot=clock_from_save(single/'slot-31.a.save',data['snap']['path'])
    assert rows['anchor']['offset_seconds']==rows['hot']['offset_seconds']==original['offset_seconds']
    assert rows['readback']['offset_seconds']==snapshot['offset_seconds']==data['snap']['position']
    state=verified['summary']['cache']
    files={f.relative_to(folder).as_posix():f for f in (folder/USR/'shader_cache').rglob('*.cache')}
    assert set(files)==set(state['members']) and len(files)==state['count']==14
    assert sum(f.stat().st_size for f in files.values())==state['bytes']==2295826
    start,stop=rows['anchor']['pre_post_wall_ms']
    found={}
    for k,file in files.items():
        assert file.resolve()==file
        raw=file.read_bytes();st=file.stat()
        assert [len(raw),sha(raw),st.st_mtime_ns]==state['members'][k]
        for key,names in UNIFORMS.items():
            if not all(n.encode() in raw for n in names):continue
            assert key not in found
            created=round(st.st_birthtime_ns/1e6);written=round(st.st_mtime_ns/1e6)
            assert start<=created<=written<=stop
            found[key]={'file':file.name,'size':len(raw),'sha256':sha(raw),
                'created_after_pre_ms':created-start,'modified_after_pre_ms':written-start,
                'modified_before_post_ms':stop-written}
    assert set(found)=={'display','face'}
    older=I/'metrics/base05-opening';second=I/'metrics/base06-opening'
    trial=read(second/'launch.json','77eb9a3aefccb353fae3868efbc021152f20b066f3ded409a7b90663393cd7a8')
    assert trial['warm_from']==older.name and len(trial['warm'])==10
    before_ns=(json.loads((second/'seat.json').read_bytes())['terminal']['creation_time']-116444736000000000)*100
    for key,pin in trial['warm'].items():
        src=older/USR/'shader_cache'/key;dst=second/USR/'shader_cache'/key
        assert not src.samefile(dst) and dst.stat().st_mtime_ns<before_ns and digest(src)==digest(dst)==pin
        assert not any(all(t.encode() in dst.read_bytes() for t in symbols) for symbols in UNIFORMS.values())
    out={'tool':digest(Path(__file__)),'run':end,'inputs':verified['evidence'],'pck':run['pck'],'parent':FINAL,
         'shader':meta['qa_patch'],'cache_count':len(files),'cache_bytes':state['bytes'],'identified':found,'clock':rows,
         'first_snapshot':snapshot,'original_offset':original['offset_seconds'],
         'earlier_warm_seed_example':{'test':'base06-opening','identical_independent_files_before_launch':10,
         'actor_programs':False,'evidence':'Only the existing cache-copy mechanism is established.'}}
    raw=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/(name+'.json')).open('xb') as f:f.write(raw)
    print(name,sha(raw),out['tool'],found,rows)
if __name__=='__main__': main(sys.argv[1])
