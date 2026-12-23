"""Resolve inherited checkpoint resources through the frozen source binding index.

Only missing relative resources are copied to this invocation's small demand cache.
The checkpoint bytes, stage slots and source identities are never rewritten.
"""
from pathlib import Path
import hashlib
import json
import re
import shutil

INDEX = Path(r'D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node5-otv-resource-demand-production\index\resource_binding_index.json')
INDEX_SHA256 = '4db4a88a37ca96d1d4eb6f8e92d49055b79dd9182899aa13bc90d77529505687'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def prepare_checkpoint_resources(blob, roots):
    raw = INDEX.read_bytes()
    if hashlib.sha256(raw).hexdigest() != INDEX_SHA256:
        raise ValueError('OTV checkpoint resource index changed')
    index = json.loads(raw.decode('utf-8-sig'))
    by_consumer = {}
    for entry in index['entries'].values():
        consumer = entry.get('consumer', '')
        if consumer:
            by_consumer.setdefault(consumer, []).append(entry)
    text = blob.decode('utf-16') if blob[:2] in (b'\xff\xfe', b'\xfe\xff') else blob.decode('utf-8-sig')
    paths = sorted(set(re.findall(r'"(assets/otv/[^"\r\n]+)"', text)))
    items = []
    for consumer in paths:
        if '..' in Path(consumer).parts:
            raise ValueError('OTV checkpoint resource parent path forbidden')
        existing = [Path(roots[k])/consumer for k in ('demandCache', 'priorCache', 'assetBase')]
        found = next((p for p in existing if p.is_file()), None)
        if found is not None:
            items.append({'consumer':consumer, 'action':'shared', 'path':str(found), 'sha256':sha(found)})
            continue
        candidates = by_consumer.get(consumer, [])
        identities = {(e.get('sha256'), e.get('bytes')) for e in candidates}
        if len(identities) != 1:
            raise ValueError('OTV checkpoint resource missing/ambiguous binding: '+consumer)
        entry = candidates[0]
        if entry.get('mode') != 'local' or entry.get('verify') != 'ok':
            raise ValueError('OTV checkpoint resource not verified local: '+consumer)
        source_root = Path(index['roots'][entry['root']]).resolve()
        source = (source_root/entry['local']).resolve()
        if not source.is_relative_to(source_root) or not source.is_file():
            raise ValueError('OTV checkpoint resource source unavailable: '+consumer)
        if source.stat().st_size != entry['bytes'] or sha(source) != entry['sha256']:
            raise ValueError('OTV checkpoint resource source mismatch: '+consumer)
        dest = Path(roots['demandCache'])/consumer
        dest.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as src, dest.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        if sha(dest) != entry['sha256']:
            raise ValueError('OTV checkpoint resource copy mismatch: '+consumer)
        items.append({'consumer':consumer, 'action':'copied_verified', 'path':str(dest),
                      'source':str(source), 'source_key':entry['key'], 'sha256':entry['sha256'], 'bytes':entry['bytes']})
    return {'schema':'otv-checkpoint-resource-preflight/1', 'index':str(INDEX),
            'index_sha256':INDEX_SHA256, 'items':items,
            'copied_bytes':sum(x.get('bytes',0) for x in items if x['action']=='copied_verified')}
