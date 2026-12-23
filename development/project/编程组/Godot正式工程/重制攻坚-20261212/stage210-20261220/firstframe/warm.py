"""Compare the two live visits and the static fallback on 04's preview06."""
import json,hashlib,sys
from pathlib import Path
root=next(x for x in Path(__file__).resolve().parents if(x/'Galgame.md').is_file())
T=root/'临时/Wingless-Stage210-20261220'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def js(f):return json.loads(f.read_bytes())
expected='d1f2112a2c0d52b2c2b1f03c1be5c79e794b21ebaa5b931a9d988fb0f8992265'
out={}
for mode in ('cold','hot','off'):
    path=T/'qa'/('portraitoff02/common' if mode=='off' else 'warm01/hot')/'result.json'
    z=js(path)
    assert z['all_ages']and z['ok']and not z['errors'] and z['pin']==expected
    for n,pc,a,b in [('66',9671,'portrait:asu_b10l','portrait:asu02m'),('70',10106,'portrait:asu02m','portrait:asu_b10l')]:
        group=mode+'-line-'+n
        points=[s for s in z['traces']if s['interval']==group and s['pass']=='post']
        hand=next(s for s in points if s.get('saved')==group+'-handover')['layers'][0]
        frames=[s for s in points if s.get('pc')==pc]
        assert frames and frames[0]['clock']-frames[0]['start']<150<=frames[-1]['clock']-frames[-1]['start']
        for s in frames:
            l,r=[q['layers'][0]for q in s['surfaces']]
            if mode=='off':
                assert l['alpha']==r['alpha']==hand['alpha']==1 and not(l['parts']or r['parts']or hand['parts'])
            else:
                live=l['parts'][0]
                assert live['uid']==hand['parts'][0]['uid'] and live['actor']['id']==(a if s['clock']-s['start']<150 else b)
                assert l['alpha']==r['alpha']==hand['alpha']==0 and live['actor']['ready'] and hand['parts'][0]['actor']['id']==b
                assert r['parts'][0]['echo']['donor']==l['uid'] and r['parts'][0]['echo']['base']==live['drawings'][0]['base']
        source=z['resources'][hand['texture']]
        if n=='70':
            assert source['script']=='res://formal/pc_native_portrait_texture.gd' and len(source['tiles'])==1
            assert source['tiles'][0]['sample']=='[P: (551.881, 107.4026), S: (844.1868, 965.5497)]'
        if mode!='off':assert z['resources'][hand['parts'][0]['drawings'][0]['base']]['size']==('(2365.0, 2705.0)'if n=='66'else '(1608.0, 1839.0)')
        out[group]={'pin':expected,'qa_result':sha(path),'post':len(frames),'source':source,'track':hand['parts'][0]['uid']if mode!='off' else None}
dest=T/'firstframe/warm-preview06.json'
payload=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
if '--save'in sys.argv:
    with dest.open('xb')as f:f.write(payload)
assert dest.read_bytes()==payload
print(sha(dest),[(k,x['post'])for k,x in out.items()])