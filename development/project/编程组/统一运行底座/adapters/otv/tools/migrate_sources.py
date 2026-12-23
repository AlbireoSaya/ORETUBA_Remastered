"""One-time provenance-preserving U2805 import; never launches a game.

Re-running refuses an existing destination. Future edits belong to U, not the
historical candidates. Assets and all463 scenes stay shared and read-only.
"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[7]
G = ROOT / '工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组'
U = G / '统一运行底座/adapters/otv'
B = ROOT / '子代理工作区/ISSUE-20261011-02/dispatch-20261113-two-layer/executor2703-misaki-entry'
C = B / 'candidate-m01-entry-consumer-r04/game'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    rows = []
    def put(src, dst, transform=None):
        if dst.exists():
            raise FileExistsError(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        raw = src.read_bytes()
        if transform:
            raw = transform(raw.decode('utf-8-sig')).encode('utf-8')
        dst.write_bytes(raw)
        rows.append(dict(source=str(src), source_sha256=sha(src), destination=str(dst.relative_to(U)), sha256=sha(dst), transformed=bool(transform)))

    def adapt(s):
        # Native storage boundaries resolve only declared OTV namespaces.
        s = s.replace('Scripts.execStorage(', 'OtvUExec(')
        s = s.replace('Storages.isExistentStorage(', 'OtvUExists(')
        s = s.replace('lay.loadImages(src);', 'lay.loadImages(OtvUPath(src));')
        s = s.replace('vo.open(e.rel);', 'vo.open(OtvUPath(e.rel));\n\t\tOtvUOwn(vo, "video");')
        return s

    for src in sorted((G/'原作忠实层/OTV').glob('*.tjs')):
        if src.name == 'otv_task_scene_frontend.tjs':
            continue
        # E2703 cursor+normal-entry+multi-capture extension is not yet in G.
        # Retain its exact lineage; runtime verification scope is catalogued.
        if src.name == 'otv_prefix_resume.tjs':
            src = C/src.name
        put(src, U/'runtime'/src.name, adapt)

    s = (G/'原作忠实层/OTV/otv_task_scene_frontend.tjs').read_text('utf-8-sig')
    s = adapt(s)
    start = s.index('class OtvWindow extends Window')
    end = s.index('\nfunction otvMakeBlack()', start)
    s = s[:start] + '// Window and input belong to the unified host.\n' + s[end:]
    s = s.replace('try { Window = OTV_MAIN; } catch(eW) { }', '// Keep native Window class intact; shared host owns it.')
    s = s.replace('function otvFail(code)\n{', 'function otvFail(code)\n{\n\tOTVU_LAST_REASON = "" + code;')
    start = s.index('\ntry\n{\n\tOTV_MAIN = new OtvWindow();')
    end = s.index('\n// 126 route-state hook candidate:', start)
    boot = s[start:end]
    boot = boot.replace('\ntry\n{\n\tOTV_MAIN = new OtvWindow();\n\tOTV_PRIM = OTV_MAIN.primLayer;\n\tOTV_STAGE = OTV_MAIN.stageLayer;\n\tOTV_SNAP = OTV_MAIN.snapLayer;', '\nfunction OtvUnifiedBoot()\n{\n\tOtvUAttach();')
    # This boot is now an explicit adapter.start call, after all declarations.
    boot = boot[:boot.index('\ncatch(eBoot)')]
    boot = boot.replace('\tOTV_TIMER.enabled = true;', '\tOtvUOwn(OTV_TIMER, "timer");\n\tOTV_TIMER.enabled = true;')
    # Resource service config uses an attempt-owned task root, shared inputs.
    c0 = boot.index('\t\t\t\tOtvResConfigure(')
    c1 = boot.index('\n\t\t\t\tOtvResEnabled = 1;', c0)
    boot = boot[:c0] + '\t\t\t\tOtvUConfigureResources();' + boot[c1:]
    s = s[:start] + boot + s[end:]
    # Keep the same normal input handlers; ownership of close/exit moves out.
    s = s.replace('OTV_MAIN.close();', 'OtvURequestStop("user_escape");')
    s = s.replace('System.exit(0);', 'OtvURequestStop("source_terminal");')
    # Auto is an explicit request option, never inherited from stale game flags.
    s = s.replace('try { OTV_AUTO = OtvUExists("otv_auto.txt"); } catch(eA) { OTV_AUTO = false; }', 'OTV_AUTO = (OTVU_REQUEST.auto == true);')
    put(G/'原作忠实层/OTV/otv_task_scene_frontend.tjs', U/'runtime/otv_task_scene_frontend.tjs', lambda unused:s)

    # Mature shared audio has 12 SE lanes and normal-state restore semantics.
    a = (G/'krkr/game/ui_audio.tjs').read_text('utf-8-sig')
    a = adapt(a)
    for v in ['p', 'resolved']:
        a = a.replace('.open('+v+');', '.open(OtvUPath('+v+'));')
    a = a.replace('new WaveSoundBuffer()', 'OtvUOwn(new WaveSoundBuffer(), "audio")')
    put(G/'krkr/game/ui_audio.tjs', U/'runtime/ui_audio.tjs', lambda unused:a)

    for n in ['otv_scene_bundle.tjs', 'otv_scene_on_demand.tjs']:
        put(C/n, U/'data'/n)
    for src in sorted((C/'otv_control_resource_map').rglob('*.tjs')):
        put(src, U/'data/otv_control_resource_map'/src.relative_to(C/'otv_control_resource_map'))
    for n in ['runtime_scene_index.json','otv_unique_route_profile.json']:
        put(G/'原作忠实层/OTV'/n, U/'data'/n)
    for n in ['misaki-target-batch-r01.json','misaki-target-batch-manifest-r01.json','g-resume-capture-manifest-r01.json']:
        put(B/n, U/'data'/n)
    (U/'source-import-r01.json').write_text(json.dumps(dict(schema='u2805-source-import/1', files=rows),ensure_ascii=False,indent=2)+'\n','utf-8')
    print(json.dumps(dict(files=len(rows), copied_bytes=sum((U/r['destination']).stat().st_size for r in rows))))

if __name__ == '__main__':
    main()
