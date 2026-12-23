"""Index only approved, scenery-only backgrounds actually requested by each scene.
Run from project root. No runtime dependency on the UI manuscript or developer media.
"""
from pathlib import Path
from collections import Counter
import json
import re
import hashlib

W = Path(__file__).resolve().parent
D = Path("成品/我们没有翅膀_Godot试玩/formal_data")
T = Path("临时/翼重制攻坚-20261212/flow")
lib = D / "image-library"
load = lambda p: json.loads(p.read_text('utf-8-sig'))
chapters = load(D/"流程图/chapter-directory-r01.json")["chapters"]
atlas = load(D/"流程图/route-atlas-r01.json")["views"]
nodes = {c['node_id'] for p in atlas for s in p['sections'] for c in s['nodes']}
index = load(lib / 'index.json')
roles = {'background', 'background_image', 'stage-background', 'bg_prepare'}
pictures, covers, requested = {}, {}, {}
for record in index['scenes']:
    node = record['source']+':'+record['scene']
    if node not in nodes:
        continue
    source = (lib/record['file']).read_bytes()
    assert hashlib.sha256(source).hexdigest() == record['sha256']
    for row in json.loads(source)['selections']:
        item = row.get('request') or {}
        found = re.search(r'(?i)(?:lpk[/\:]|cpk::)(bg[0-9]{2}[a-z0-9]*)\.(?:elg|png)$', item.get('asset_key') or '')
        if not found or item.get('role') not in roles:
            continue
        key = found[1].lower()
        requested.setdefault(node, []).append(key)
        render = row.get('rendition') or {}
        parts = render.get('parts', [])
        if row['status'] != 'admitted_rendition' or render.get('operation') != 'file' or len(parts) != 1:
            continue
        part = parts[0]
        file = part['path']
        if not re.fullmatch(r'objects/[a-f0-9]{2}/[a-f0-9]{64}\.(?:jpg|png|webp)',file) or not (lib/file).is_file():
            continue
        pictures.setdefault(key, file)
        covers.setdefault(node, file)
matched = len(covers)
for node, keys in requested.items():
    for key in keys:
        if key in pictures:
            covers.setdefault(node, pictures[key])
            break
for file in set(covers.values()):
    assert hashlib.sha256((lib/file).read_bytes()).hexdigest() == Path(file).stem
files = sorted(set(covers.values()))
ids = {k:files.index(v) for k,v in sorted(covers.items())}
text = 'extends RefCounted\n# build_covers.py · H12 chapter stationery. Files are addressed relative to the runtime image library.\n'
text += 'const OBJECTS := '+json.dumps(files,indent='\t')+'\nconst INDEX := '+json.dumps(ids,indent='\t')+'\n'
(W/'project/flowchart/flow_cover_index.gd').write_text(text,encoding='utf8',newline='\n')
info = dict(total=len(nodes), exact=matched, same_scenery_id=len(covers)-matched, fallback_source_emblem=len(nodes)-len(covers),
            covered=Counter(n.split(':')[0] for n in covers), requests=Counter(n.split(':')[0] for n in requested),
            images=len(files), image_index=hashlib.sha256((lib/'index.json').read_bytes()).hexdigest())
print(info)
(T/'covers.json').write_text(json.dumps(info,indent=2),encoding='utf8')

