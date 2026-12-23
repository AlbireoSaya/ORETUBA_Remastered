"""Check only reviewed After Story slots, from the aligned Japanese original."""
from paths import *
from functools import lru_cache
REVIEWED='9a1f0a4e74e1438c2aff8457b5b7278e64e92584837ca55d79905e67c7238a06'

@lru_cache
def reviewed():
    root=SRC/'formal_data/manuscript-r01'
    original=next((SRC/'formal_data/ota-compiled-text-r01').rglob('scene_ota.jsonl'))
    scenes={r['script']:r for r in map(json.loads,original.read_text(encoding='utf-8-sig').splitlines())}
    assert [(s,l['kind'],l['jp']) for s,v in scenes.items() for l in v['lines']
        if '汰架' in l['speaker_jp']+l['jp']]==[('11_3b0','title','汰架示と咲夜')]
    changes,options,checks={}, {}, []
    for path in sorted((root/'scenes/ota').glob('*.json')):
        doc=json.loads(path.read_text(encoding='utf-8-sig'))
        s=doc['scene']
        assert doc['source']=='OTA'
        for step,r in doc['steps'].items():
            if '汰架' not in r['speaker']+r['text']:continue
            j=scenes[s]['lines'][r['seq']-1]
            assert j['seq']==r['seq'] and r['id']=='ota/'+s+'#'+str(j['seq'])
            assert r['voice_hint']==j['voice'] and r['id'] not in changes
            if r['speaker']=='汰架示':
                assert j['speaker_jp']=='タカシ' and j['speaker']=='鹰志'
                assert not j['voice'] or j['voice'].startswith('TAK')
                assert '汰架' not in r['text']
                changes[r['id']]=1
            else:
                assert r['text'].count('汰架示')==j['jp'].count('タカシ')==1
                changes[r['id']]=2
            checks.append([s,step,r['id'],r['speaker'],r['text'],j['speaker_jp'],j['jp'],j['voice']])
    groups=json.loads((root/'choices.json').read_text(encoding='utf-8-sig'))['groups']
    for key,group in sorted(groups.items()):
        if not key.startswith('OTA:'):continue
        choices=scenes[key[4:].split('@')[0]]['choices']
        for row,label in group['options'].items():
            if '汰架' not in label:continue
            original_row=choices[int(row.split('-')[-1])]
            assert original_row['text_jp']=='タカシ' and original_row['text_cn']=='鹰志'
            assert label=='汰架示' and key not in options
            options[key]=row
            checks.append([key,row,group['option_ids'][row],original_row['text_jp'],label])
    assert (list(changes.values()).count(1),list(changes.values()).count(2),len(options))==(111,35,8)
    identity=sha(json.dumps(checks,ensure_ascii=False,separators=(',',':')).encode())
    assert identity==REVIEWED,identity
    return changes,options,[(s,step,i)for s,step,i,*_ in checks[:len(changes)]]
