"""Bind A1 flow r02 to its own tested code and the previously audited baseline."""
from pathlib import Path
import json
import hashlib
import sys

W=Path(__file__).resolve().parent
ROOT=W.parents[5]
T=ROOT/'临时/翼重制攻坚-20261212'
Q=T/'flow'
R=W/'project'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
data=lambda p:json.loads(p.read_text('utf-8-sig'))
sign=lambda paths:{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(set(paths))}
prev=W/'manifest-r01.json'
assert sha(prev)=='fcd4fcb84358f3213f64297733da60f01cca13e1b4bc123ee5c1e366f8d41b85'
prior=data(prev)
files=[p for p in R.rglob('*') if p.is_file()]
project={p.relative_to(R).as_posix():sha(p) for p in sorted(files)}
changes=[n for n,h in project.items() if h!=prior['project'].get(n)]
assert len(project)==22 and sorted(changes)==sorted(['flowchart/flow_screen.gd','flowchart/flow_library.gd','flowchart/flow_canvas.gd','formal/flow_route_atlas.gd'])
audit_id,player_id=sys.argv[1:]
evidence=[prev,T/'独审/A1-flow-r01.md',Q/'r02-qa/reference.json',Q/'covers.json']
for tag,entry,token in [(audit_id,Q/'r02-qa/audit.json','FLOW_A1'),(player_id,Q/'r02-final/integration.json','FLOW_INTEGRATION')]:
    folder=Q/'light'/tag
    inputs=data(folder/'inputs.json')
    assert all(inputs['project'][n]==h for n,h in project.items())
    log=(folder/'test-console.log').read_text('utf8')
    assert token in log and 'ERROR:' not in log and data(entry)['ok']
    evidence.extend([entry,folder/'inputs.json',folder/'test.log',folder/'test-console.log'])
windows=[]
for batch,size in [('ui-r07-menus','1280x960'),('ui-r07-wide','1600x900'),('ui-r07-cross','1280x960')]:
    folder=T/'release'/batch/('flow-'+size)
    result=data(folder/'result.json')
    probe='integration.gd' if batch.endswith('cross') else 'window_probe.gd'
    assert sha(folder/'executed.gd')==sha(W/probe) and result['ok'] and all(result['checks'].values())
    windows.append(dict(batch=batch,size=size,checks=len(result['checks'])))
    evidence.extend([folder/'result.json',folder/'executed.gd',folder/'game.log',folder/'receipt.json',*folder.glob('*.png')])
staged=Q/'r01-working-source'
for n in changes:
    assert sha(staged/'project'/n)==prior['project'][n]
for n,h in prior['work'].items():
    assert sha(staged/Path(n).name)==h
evidence.extend([x for x in staged.rglob('*') if x.is_file()])
doc=dict(schema=prior['schema'],version='r02',project=project,changed=changes,work=sign(p for p in W.iterdir() if p.suffix in ['.py','.gd']),
         bytes=sum(p.stat().st_size for p in files),art_bytes=prior['art_bytes'],upstream=prior['upstream'],
         original_asset_matches=prior['original_asset_matches'],native=[audit_id,player_id],r01_only_windows=windows,evidence=sign(evidence))
dest=W/'manifest-r02.json'
with dest.open('x',encoding='utf-8',newline='\n') as f:
    json.dump(doc,f,ensure_ascii=False,indent=2)
    f.write('\n')
print(sha(dest),doc['bytes'],len(evidence),len(data(Q/'r02-qa/audit.json')['counts']))
