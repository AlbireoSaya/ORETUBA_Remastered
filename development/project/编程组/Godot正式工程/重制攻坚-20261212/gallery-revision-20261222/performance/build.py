"""Cumulative performance overlays on sweep16. Writes only a new numbered release."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zlib
if not __debug__ or not sys.dont_write_bytecode:
    raise SystemExit("Use python -B -X utf8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import fields
import specialize
BASE=Path("E:/Wingless-Eyelids-20261222b/integration/r16/project/motion/events")
OUT=Path("E:/Wingless-Gallery-20261222/performance")
META=HERE.parents[1]/'eyelids-20261222b/integration/r16/manifest.json'
PIN='ca497624e87cacccc6d9f3bd972a7adef0de42ac904d2ba9ad6d78acd8270d7b'
ART={624:'stance',625:'stance',626:'stance',984:'aloft',1097:'rise',1143:'live'}
sha=lambda b:hashlib.sha256(b).hexdigest()
pack=lambda v:(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
assert sha(META.read_bytes())=='eddfa12ad76ca0bac2b3eb5d60a0e55c1f5a9a7ad6decd9266b626b4f6d31cdf'


def old(name):
    raw=(BASE/name).read_bytes()
    assert sha(raw)==json.loads(META.read_bytes())['files']['motion/events/'+name]
    return raw.decode()


def once(t,a,b):
    assert t.count(a)==1, (a,t.count(a))
    return t.replace(a,b)


def shader(name):
    common='''uniform sampler2D perf_map : filter_linear, repeat_disable;
uniform vec4 perform_a;
uniform vec4 perform_b;
uniform vec4 perform_c;
'''
    if name in ['live','aloft']:
        program=old('soft_lids.gdshader' if name=='live' else 'basic.gdshader')
        program=specialize.prepare(program,name)
    else:
        program='shader_type canvas_item;\nrender_mode unshaded;\n'
    return (program+common+(HERE/(name+'.gdshader.inc')).read_text(encoding='utf-8')).encode()


def overlay():
    files={'beat.gd':(HERE/'beat.gd').read_bytes()}
    profiles={}
    for name in sorted(set(ART.values())):
        w,h,blob=fields.make(name)
        assert len(zlib.decompress(blob))==w*h*4
        files[name+'.bin']=blob
        program=files[name+'.gdshader']=shader(name)
        profiles[name]=[sha(program),w,h,sha(blob),len(blob)]
    cards=json.loads(old('index.json'))['items']|json.loads(old('lids.json'))
    roles={}
    for slot,name in ART.items():
        if slot==984: key='cg:ota_yy_01'
        elif slot==1097: key='cg:yy_71'
        else:
            key='ordinary:'+fields.CATALOG[slot-1]['image']['sha256']
        card=cards[key]
        assert card['group']=={624:'MIY04',625:'MIY04A',626:'MIY04B',984:'ota_yy_01',1097:'yy_71',1143:'MIY55'}[slot]
        roles[card['sha256']]=name
    assert len(roles)==6
    s=old('surface.gd')
    block='const PERF_CARD := '+json.dumps(roles)+'\nconst PERF := '+json.dumps(profiles)+'\n'
    s=once(s,'const COLS := 161',block+'const COLS := 161')
    s=once(s,'\t_lash_reference(card)','\tif not _bind_performance(card):\n\t\treturn\n\t_lash_reference(card)')
    s=once(s,'\tif card.has("paired") or card.get("soft",false)==true or','\tif _performance in ["aloft","live"] or card.has("paired") or card.get("soft",false)==true or')
    s=once(s,'\tif _programs.has(path):','''\tvar show: String = PERF_CARD.get(card.get("sha256",""),"")
\tif not show.is_empty():
\t\tpath = "res://motion/events/" + show + ".gdshader"
\t\texpected = PERF[show][0]
\tif _programs.has(path):''')
    s=once(s,'\tif raw:\n\t\treturn\n','\tif raw:\n\t\treturn\n\tif not _performance.is_empty():\n\t\t_perform(t,state)\n')
    s+='\n'+(HERE/'perform.gd.inc').read_text(encoding='utf-8')
    files['surface.gd']=s.encode()
    return files


def write(path,blob,emit):
    if emit and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as fp: fp.write(blob)
    assert path.read_bytes()==blob, path


def main(version,emit):
    assert re.fullmatch('r[0-9]{2}',version)
    project=OUT/version/'project'
    assert project.resolve()==project and project.is_relative_to(OUT)
    files={'motion/events/'+k:v for k,v in overlay().items()}
    for name,blob in files.items(): write(project/name,blob,emit)
    assert set(files)=={f.relative_to(project).as_posix() for f in project.rglob('*') if f.is_file()}
    report=dict(version=version,base=PIN,slots=ART,files={k:sha(v) for k,v in files.items()},
                sources={p.name:sha(p.read_bytes()) for p in sorted(HERE.iterdir()) if p.suffix in ['.py','.gd','.inc']})
    for name in report['sources']:
        write(OUT/version/'source'/name,(HERE/name).read_bytes(),emit)
    write(HERE/version/'manifest.json',pack(report),emit)
    print(version,sha(pack(report)),len(files),sum(map(len,files.values())),report['files'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version')
    parser.add_argument('--emit',action='store_true')
    args=parser.parse_args()
    main(args.version,args.emit)
