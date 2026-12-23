"""Cross-check matching transition frames and the private-run receipts."""
from pathlib import Path
from run import v, HERE, BASE, old
import numpy as np
from PIL import Image
FIX="7492da1cce59e504a4e4fa16b60c4f0aec98f749b0186db62a5cb421306841e5"
root=v.RUNS
runs={}
out={'receipts':{},'frames':{},'hover_limit':'Private desktop native get_local_mouse_position() ignores synthetic mouse motion. Real hover transitions covered by the separate SubViewport review.'}
for case in ('base03','fix01','hover01','hover02'):
    folder=root/case
    launch,term,result=[old.read(folder/(k+'.json')) for k in ('launch','terminal','result')]
    assert result['ok'] and not result['errors'] and not result['signals']
    assert term['returncode']==0 and not term['errors'] and term['desktop_closed'] and term['desktop_mode']=='private' and term['cleanup_ok']
    assert launch['pck']==term['pck']==(BASE if case=='base03' else FIX)
    assert launch['profile']==str(folder/'roaming'/v.seat.PROFILE) and launch['probe']==v.digest(folder/'probe.gd')
    runs[case]=result
    obs=result['trace']
    seq=[r['scene']+'@'+r['step'] for r in obs if r['kind']=='line' and r['dialogue']]
    targets=['s01_01a.sob@line-'+str(k) for k in (109,111,113,115)]+['s01_02a.sob@line-'+str(k) for k in (10,14,79,81)]
    assert [seq.index(i) for i in targets]==sorted(seq.index(i) for i in targets)
    held=[r for r in obs if r['kind']=='action' and not r['dialogue'] and r['menu']]
    assert any(r['step'].endswith(':5868') for r in held) and any(r['step'].endswith(':1280') for r in held)
    assert all(r['prev']==r['next']==(case=='base03') for r in held)
    if case in ('base03','fix01'):
        assert all(r['menu'] and r['prev'] and r['next'] for r in obs if r['kind']=='line' and r['scene']+'@'+r['step'] in targets)
    if case=='hover02':
        for prefix in ['before3','after4']:
            for i in range(2):
                row=result['shots'][prefix+'-in-'+str(i)+'-clicked']
                assert row['kind']=='action' and not row['dialogue'] and not row['confirm'] and not row['prev'] and not row['next']
        assert sum(1 for r in result['clicks'] if '1047' in r[1])==4
    out['receipts'][case]={'pck':launch['pck'],'probe':launch['probe'],'held_steps':[s['step'] for s in held],
      'keys':{k:v.digest(folder/(k+'.json')) for k in ('launch','terminal','result')}}
assert out['receipts']['base03']['probe']==out['receipts']['fix01']['probe']
for tag,before,after in [
    ('after_54','base03/s01_01a-chapter01.visual-s01_01a.sob-5868-late.png','hover01/before3-left.png'),
    ('after_4','base03/s01_02a-ot-approx-s01_02a.sob-1280-first.png','fix01/s01_02a-ot-approx-s01_02a.sob-1280-first.png')]:
    a,b=[np.asarray(Image.open(root/f).convert("RGB")) for f in [before,after]]
    assert a.shape==b.shape==(1080,1920,3)
    y,x=np.where((a!=b).any(axis=2))
    assert len(y)==2054 and (x.min(),x.max(),y.min(),y.max())==(634,935,1036,1056)
    assert (b[1026:1070,620:950]==255).all() and (b[29:95,1574:1646]!=255).any()
    out['frames'][tag]={'before':before,'after':after,'changed_pixels':len(y),'bounds_1920':[634,1036,935,1056],'bounds_1440':[394,1036,695,1056],'sha256':[v.digest(root/f) for f in [before,after]]}
v.emit(root/'scene-verified.json',out)
print('OK',list(out['receipts']),list(out['frames']))

