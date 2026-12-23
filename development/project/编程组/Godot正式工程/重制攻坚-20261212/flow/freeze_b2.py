"""Bind the B2 chart, its actual dependencies, r12 references and independent test runs."""
from pathlib import Path
import json, hashlib, sys
W=Path(__file__).resolve().parent
P=W.parents[3]
ROOT=P.parents[1]
T=ROOT/'临时/翼重制攻坚-20261212/B2/flow'
BASE=T.parents[1]/'baseline/project'
U=P/'UI组/六套界面体验稿-r01'
TST=T/'r01'
PRE=T.parent/'release/pre04'
WIN=T.parent/'release/tests/flow-c/flow-1280x960'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sign(files,base=ROOT):return {p.relative_to(base).as_posix():sha(p) for p in sorted(set(files))}
def files(p):return [x for x in p.rglob('*') if x.is_file()]
def result(log,marker):
    text=log.read_text('utf8')
    assert not any(key in text for key in ['SCRIPT ERROR','ERROR:','SHADER ERROR'])
    doc=json.loads(next(x[len(marker):] for x in text.splitlines() if x.startswith(marker)))
    assert doc['ok']
    return doc
prev=W/'manifest-r02.json'
a1=read(prev)
project=sign(files(W/'project'),W/'project')
delta=[k for k in project if a1['project'].get(k)!=project[k]]
assert len(project)==24 and len(delta)==7
for k in delta:
    if k in a1['project']:assert sha(T/'previous'/Path(k).name)==a1['project'][k]
assert sha(T/'previous/audit-r02.gd')==a1['work'][(W/'audit.gd').relative_to(ROOT).as_posix()]
evidence=[prev,TST/'audit.json',TST/'reference.json',T.parents[1]/'flow/covers.json',BASE/'formal/navigation_preview.gd',BASE/'flowchart/flow_preview_title.gd',*files(T/'previous')]
assert sha(TST/'reference.json')==sha(T.parents[1]/'flow/r02-qa/reference.json')
checks={}
for tag, marker in zip(sys.argv[1:3],['FLOW_A1 ','FLOW_INTEGRATION '],strict=True):
    folder=T/'light'/tag
    inputs=read(folder/'inputs.json')
    assert all(inputs['project'][k]==h for k,h in project.items())
    doc=result(folder/'test-console.log',marker)
    if marker.startswith('FLOW_A1'):
        assert read(TST/'audit.json')['ok'] and doc['counts']==read(TST/'audit.json')['counts']
        checks[tag]=dict(types=len(doc['counts']),assertions=sum(doc['counts'].values()),summary={k:v for k,v in doc['details'].items() if k in ['cards','sections','chapter_ids','parallel','option_height_range','ota_highlights','menu_display_count']})
    else:
        assert all(doc['checks'].values()) and len(doc['checks'])==28 and len(doc['targets'])==6
        assert doc==read(TST/'integration-inz8y4xe.json')
        evidence.append(TST/'integration-inz8y4xe.json')
        checks[tag]=dict(checks=len(doc['checks']),sources=list(doc['targets']))
    evidence.extend([folder/name for name in ['inputs.json','test.log','test-console.log']])
matches={ROOT/k:ROOT/v for k,v in a1['original_asset_matches'].items()}
routes=P/'UI组/Godot界面开发实例/标题界面试玩/flowchart/art/routes'
matches.update({BASE/'flowchart/art/routes'/p.name:p for p in routes.glob('*.png')})
assert len(matches)==21
for k,v in matches.items():
    assert sha(k)==sha(v)
    evidence.extend([k,v])
ref=[U/'H-全界面终审-r12.html',U/'终版-r12/接线交接说明-r12.md']
for tag, names in [('十二月来信-r05','letter.css route.css'),('十二月来信-r06','route.js cards.css marks.js'),('十二月来信-r07','jump.css jump.js'),('十二月来信-r08','touch.css'),('终版-r12','core.js story.js feedback.js audio.js review.css')]:
    ref.extend(U/tag/n for n in names.split())
ref.extend(U/f'终版-r12/thumbs/{i:03}.jpg' for i in [*range(14,21),78,108,109,118])
actual=read(PRE/'actual-sources.json')
win_sources=[n for n in project if project[n]!=actual.get(n)]
assert sorted(win_sources)==['flowchart/flow_cards.gd','flowchart/flow_sheets.gd','flowchart/flow_ui.gd']
win=read(WIN/'result.json')
assert win['ok'] and all(win['checks'].values()) and sha(WIN/'executed.gd')==sha(W/'window_b2.gd')
evidence.extend([PRE/'actual-sources.json',WIN/'result.json',WIN/'receipt.json',WIN/'game.log',WIN/'executed.gd',*WIN.glob('*.png')])
doc=dict(version='flow-b2-r01',project=project,changed=delta,source_bytes=sum(x.stat().st_size for x in files(W/'project')),work=sign([W/k for k in ['audit.gd','window_b2.gd','integration.gd','freeze_b2.py']]),reference=sign(ref),headless=checks,pre04=dict(checks=len(win['checks']),screens=len(list(WIN.glob('*.png'))),changed_later=win_sources),evidence=sign(evidence))
dest=T/'flow-b2-r01.json'
with dest.open('x',encoding='utf-8',newline='\n') as f:
    json.dump(doc,f,ensure_ascii=False,indent=2)
    f.write('\n')
print(sha(dest),doc['headless'],doc['pre04'])
