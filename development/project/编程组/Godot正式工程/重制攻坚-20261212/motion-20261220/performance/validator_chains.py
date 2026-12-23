"""Recompute pinned raw-script dependency chains, never modify validators or sources."""
from __future__ import annotations
import hashlib, json, re, sys
from diagnose import I, HERE, BASE

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

OWNERS = {
    'ot_approx_scene_catalog': ('A1_RAW_SHA256','VALIDATORS','A1_EXTRA'),
    'presentation_optional_inputs': ('SOURCE_CODE_SHA256','CODE_SCRIPTS','CODE_RESOURCES'),
    'main_opening_stage_witness': ('SOURCE_VALIDATORS_SHA256','VALIDATORS','VALIDATOR_RESOURCES'),
    'session_cue_catalog': ('A1_RAW_SHA256','VALIDATORS','A1_EXTRA')
}


def read_array(raw, name):
    found=re.search(r'(?sm)^const '+re.escape(name)+r'\s*:?=\s*\[(.*?)\]',raw)
    return [p.removeprefix('res://') if p.startswith('res://') else 'formal/'+p
            for p in re.findall(r'"([^"]+)"',found.group(1))]


def audit(overlays):
    pins={r['path']:r['sha256'] for r in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    evidence={}
    for owner, (sig,*arrays) in OWNERS.items():
        path='formal/'+owner+'.gd'
        raw=(BASE/path).read_bytes()
        assert digest(raw)==pins[path]
        source=raw.decode('utf8')
        expected=re.search(r'(?m)^const '+sig+r'\s*:?=\s*"([0-9a-f]{64})"',source).group(1)
        group=sum((read_array(source,k) for k in arrays),[])
        def join(table):
            actual=[table.get(item,pins[item]) for item in group]
            return digest('\n'.join(actual).encode('utf8'))
        original=join({})
        assert original==expected, (owner,original,expected)
        evidence[path]={'expected_raw':expected,'code':group,'chain_size':len(group),'validator':pins[path],'experiments':{}}
        for label, table in overlays.items():
            actual=join(table)
            evidence[path]['experiments'][label]={'chain':actual,'match':actual==expected,'modified':[key for key in group if table.get(key,pins[key])!=pins[key]]}
    return evidence


def overlay(label):
    assert re.fullmatch(r'experiment[0-9]+',label)
    folder=HERE/label
    delta=json.loads((folder/'diagnostic/delta.json').read_bytes())
    assert delta['diagnostic'] and not delta['publishable']
    for key, expected in delta['overlay'].items():
        assert digest((folder/'project'/key).read_bytes())==expected
    return delta['overlay']


if __name__=='__main__':
    out,*labels=sys.argv[1:]
    assert re.fullmatch(r'chains[0-9]+',out)
    report=audit({key:overlay(key) for key in labels})
    data=(json.dumps(report,indent=2,ensure_ascii=False)+'\n').encode('utf8')
    with (HERE/(out+'.json')).open('xb') as handle:
        handle.write(data)
    for key, desc in report.items():
        print(key,desc['chain_size'],{k:row['modified'] for k,row in desc['experiments'].items()})
    print(out,digest(data))
