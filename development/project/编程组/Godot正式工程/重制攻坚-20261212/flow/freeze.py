"""Produce a fixed manifest only after both isolated native and packaged checks agree."""
import argparse
import hashlib
import json
import re
from pathlib import Path

W = Path(__file__).resolve().parent
P = W.parents[3]
ROOT = P.parents[1]
T = ROOT / '临时/翼重制攻坚-20261212'
D = ROOT / '成品/我们没有翅膀_Godot试玩/formal_data'
U = P / 'UI组/六套界面体验稿-r01'
B = T / 'baseline/project'
R = W / 'project'
Q = T / 'flow'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
data = lambda p: json.loads(p.read_text('utf-8-sig'))
rel = lambda p: p.relative_to(ROOT).as_posix()

def signatures(paths):
    return {rel(p):sha(p) for p in sorted(set(paths))}

def run():
    ap=argparse.ArgumentParser()
    ap.add_argument("version")
    ap.add_argument("audit")
    ap.add_argument("player")
    ap.add_argument("--joint",default="joint-r07")
    ap.add_argument("--capture",action='append',nargs=3,default=[],metavar=('JOINT','BATCH','SIZE'))
    ap.add_argument("--finale",default='routes-r06')
    opt=ap.parse_args()
    assert re.fullmatch(r'r[0-9]+',opt.version)
    destination=W/('manifest-'+opt.version+'.json')
    assert not destination.exists()
    files=[p for p in R.rglob('*') if p.is_file()]
    project={p.relative_to(R).as_posix():sha(p) for p in sorted(files)}
    originals=[B/n for n in project if (B/n).is_file()]
    design=[U/name for name in ('终版-r12/接线交接说明-r12.md','十二月来信-r05/letter.css',
        '十二月来信-r05/route.css','十二月来信-r05/core.js','十二月来信-r06/marks.js','十二月来信-r06/route.js',
        '十二月来信-r06/cards.css','十二月来信-r07/jump.js','十二月来信-r07/jump.css','十二月来信-r08/touch.css')]
    art=B/'flowchart/art'
    reused={}
    for key in ('asuka','ai','naru','kyo','hiyoko','kobato','misaki','common','ot','otr','ota','otv','np','prelude'):
        emblem=key in ('ot','otr','ota','otv','np','prelude')
        source=U/('十二月来信-r08' if key in ['ot','otv'] else '十二月来信-r06/marks')/(key+'.png')
        actual=art/('source_logos' if emblem else 'chapter_stickers')/(key+'.png')
        assert sha(source)==sha(actual)
        reused[rel(actual)]=rel(source)
        originals.append(actual)
        design.append(source)
    avatars={'ai':'ai_03','asuka':'asu01','kyo':'miy01','naru':'nar01','hiyoko':'hiy03','misaki':'mis03','kobato':'kob08'}
    for key,face in avatars.items():
        source=P/'资源组/美术统一_交付/立绘'/(face+'.png')
        assert sha(source)==project['flowchart/art/guide_faces/'+key+'.png']
        design.append(source)
        originals.append(art/'routes'/(key+'.png'))
    originals += [B/'formal/controls_ot.gd',B/'formal/flow_guide_recommendation.gd']
    sources=[D/'流程图'/f for f in ('route-atlas-r01.json','chapter-directory-r01.json','flow-guide-context-r01.json')]
    sources += [D/'image-library/index.json',D/'执行稿/r07/manifest.json']
    source_deps=[W.parent/'工作单-A1.md',W.parent/'release/light.py']
    evidence=[]
    for folder,entry,tag in [(opt.audit,'audit.json','FLOW_A1'),(opt.player,'integration.json','FLOW_INTEGRATION')]:
        root=Q/'light'/folder
        inputs=data(root/'inputs.json')
        assert all(inputs['project'].get(n)==h for n,h in project.items())
        log=(root/'test-console.log').read_text('utf-8-sig',errors='replace')
        assert tag in log and 'ERROR:' not in log
        assert data(Q/entry)['ok']
        evidence.extend([root/'inputs.json',root/'test.log',root/'test-console.log',Q/entry])
    evidence.append(Q/'light'/opt.player/'executed.gd')
    ref=data(Q/'reference.json')
    assert ref['hashes']['marks.js']==sha(U/'十二月来信-r06/marks.js')
    evidence.extend([Q/'reference.json',Q/'covers.json'])
    finale=T/'finale'/opt.finale/'routes.json'
    assert data(finale)['kyo']['ok']
    evidence.append(finale)
    previous=T/'finale/routes-r07/routes.json'
    state=data(previous)['previous']
    assert state['ok'] and state['choice_button']=={'mode':'Branch','node':'OTA:24_4e','page':'prelude','rows':['row-0','row-1','row-2'],'section':'OTA:24_1a','visible':True}
    evidence.append(previous)
    joint=T/'release'/opt.joint
    assert all((joint/'project'/n).exists() and sha(joint/'project'/n)==h for n,h in project.items())
    packed=data(joint/'verified.json')
    for image in reused:
        assert Path(image).relative_to(B.relative_to(ROOT)).as_posix()+'.import' in packed['packed']
    evidence.extend([joint/'verified.json',Q/'validate-probes.gd',Q/'light/test-rhzfasc5/test.log'])
    prior=[]
    for stage,size in [('ui-r06b','1280x960'),('ui-r05c','1600x900')]:
        tested=T/'release'/stage/('flow-'+size)
        result=data(tested/'result.json')
        assert result['ok'] and result['size']==[int(x) for x in size.split('x')]
        prior.append(dict(capture=rel(tested),size=size,checks=len(result['checks']),scope="earlier modal layout and art paths"))
        evidence.extend([tested/'result.json',tested/'game.log',tested/'executed.gd',tested/'receipt.json',*tested.glob('*.png')])
    builds=[]
    for joint,batch,size in opt.capture:
        tested=T/'release'/batch/('flow-'+size)
        build=T/'release'/joint
        assert all((build/'project'/n).exists() and sha(build/'project'/n)==h for n,h in project.items())
        result=data(tested/'result.json')
        assert result['ok'] and all(result['checks'].values()) and result['size']==[int(i) for i in size.split('x')]
        assert sha(tested/'executed.gd')==sha(W/'window_probe.gd')
        assert 'ERROR:' not in (tested/'game.log').read_text('utf-8-sig',errors='replace')
        package=data(build/'verified.json')
        for image in reused:
            assert Path(image).relative_to(B.relative_to(ROOT)).as_posix()+'.import' in package['packed']
        builds.append(dict(pck_sha256=package['sha256'],joint=joint,capture=rel(tested),size=size,checks=len(result['checks'])))
        evidence.extend([build/'verified.json',tested/'result.json',tested/'game.log',tested/'executed.gd',tested/'receipt.json',*tested.glob('*.png')])
    output=dict(schema='wingless-flow-A1/1',version=opt.version,project=project,
        bytes=sum(p.stat().st_size for p in files),art_bytes=sum(p.stat().st_size for p in files if p.suffix=='.png'),
        work=signatures([p for p in W.iterdir() if p.suffix in ('.gd','.py')]),
        upstream=signatures(originals+design+sources+source_deps),original_asset_matches=reused,
        native=[opt.audit,opt.player],joint=opt.joint,pck_sha256=packed["sha256"],prior_windows=prior,windows=builds,evidence=signatures(evidence))
    with destination.open('x',encoding='utf8',newline='\n') as f:
        json.dump(output,f,ensure_ascii=False,indent=2)
        f.write('\n')
    print(destination.name,sha(destination),len(project),output['bytes'],output['art_bytes'])

if __name__=='__main__':
    run()
