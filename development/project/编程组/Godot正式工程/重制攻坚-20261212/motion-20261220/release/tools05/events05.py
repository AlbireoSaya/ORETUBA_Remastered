"""Only complete, ordinary events seals. No side tree, fallback merge, helper or patch API."""
import re
from context05 import (f,require,policy,RULE,EVENT,DIR,SURFACE,CONTRACT,PAPER,CUSTOM)
PAPER_PIN="ccbcf8f26edaa86fa6b39a73e2db5d1afac9a849eb50d13638332b5fede5cd4b"
CUSTOM_PIN="4621f86b9a5e572a745a03cc7cb613a5e41ed76e282113667ed73efd9c7bfc24"
MANDATORY={k for k,v in RULE["owners"].items() if v=="events"}
OPTIONAL={DIR+"basic.gdshader",DIR+"plain.gdshader",CUSTOM}
VARIABLE={EVENT,CONTRACT,SURFACE,PAPER}|OPTIONAL
require(len(MANDATORY)==11 and set(RULE["owners"])-RULE["fixed"].keys()==VARIABLE-{CUSTOM},"event scope mismatch")


def surface_guards(code,keys):
    check=(b'\tif not expected.is_empty() and FileAccess.get_sha256(path)!=expected:\n'
           b'\t\treturn null\n\tvar program:=load(path) as Shader')
    require(code.count(check)==1 and len(re.findall(rb"\bload\s*\(\s*path\s*\)",code))==1,"unbound shader loader")
    for k in sorted(OPTIONAL):
        path=b"res://"+k.encode()
        token=k.split("/")[-1].split(".")[0].upper().encode()
        if k not in keys:
            require(path not in code and not re.search(rb"\b"+token+rb"\b",code),"unlisted shader")
            continue
        pin=f.sha(keys[k]).encode()
        names=re.findall(rb'(?m)^const[ \t]+'+token+rb'[ \t]*:=[ \t]*"([a-f0-9]{64})"[ \t]*\r?$',code)
        require(names==[pin],"optional shader digest "+k)
        branch=b'\t\tpath="'+path+b'"\n\t\texpected='+token+b'\n'
        require(code.count(branch)==1 and code.index(branch)<code.index(check),"path/token mismatch "+k)


def contract_only(subset):
    contract=subset[CONTRACT]
    for label,key in [(b"SHADER",PAPER),(b"SURFACE",SURFACE)]:
        pair=b'const '+label+b' := "'+f.sha(subset[key]).encode()+b'"'
        require(contract.count(pair)==1,"event contract checksum")
        contract=contract.replace(pair,b'const '+label+b' := "<bound>"')
    require(f.sha(contract)==RULE["event_contract"],"unrelated event contract edit")


def event_checks(parts):
    subset={k:v for k,v in parts.items() if k in MANDATORY or k==CUSTOM}
    require(subset.keys() in (MANDATORY,MANDATORY|{CUSTOM}),"incomplete event files")
    require(f.sha(subset[PAPER])==PAPER_PIN,"wrong primary renderer")
    if CUSTOM in subset:
        require(f.sha(subset[CUSTOM])==CUSTOM_PIN,"wrong custom renderer")
    for key,body in subset.items():
        policy.guard_member("events",key,body)
        if key not in VARIABLE:
            require(f.sha(body)==RULE["fixed"][key],"event host, link or library drift: "+key)
    contract_only(subset)
    surface_guards(subset[SURFACE],subset)
    body=subset[EVENT]
    for token,leaf in ((b"SHADER",b'DIR+"paper.gdshader"'),(b"SURFACE",b'DIR+"surface.gd"'),(b"SKIN",b"SKIN")):
        require(body.count(b"FileAccess.get_sha256("+leaf+b") != Contract."+token)==1,"unverified event program")
    require(body.count(b'_surface = load(DIR+"surface.gd") as Script')==1,"unbound surface")
    require(body.count(b'card.fixed_expression = entry.mode=="breath" and record.state.get("closure",-1.0)==0.0')==1,
            "missing expression guard")
    return len(subset)
