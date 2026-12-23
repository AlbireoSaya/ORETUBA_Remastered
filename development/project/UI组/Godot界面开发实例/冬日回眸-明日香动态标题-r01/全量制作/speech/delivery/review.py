"""WINGS-SPEECH-03, isolated private screen. No commands may target another process."""
from pathlib import Path
import sys,os,hashlib,json,re
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
SD=HERE.parent
sys.path.insert(0,str(SD.parent/'delivery'))
from compose import *
from seat import guard,launch_private,validate_base
from types import SimpleNamespace
from install import manifest_rows
U=T.parent/'speech/release'
M=S/'证据/口型修订-r03'
C=E/'候选-r2'
SIG={'冻结清单.sha256':'48496d9f2cec21dd6170de5977dfe3ac5897866ed390442343aa886e97b0e377',
  '配套清单.sha256':'53853705daa9c0c386815c3ab54b145f69f3a3ff8cea37dbe15c168ecca0c39f',
  '候选-r2/验证清单.sha256':'1167ab136dbac991734641c050171fff41901e4eb0de2596d1e1573d32cf5b83'}
PACK_PIN='a70bac1c145e29e0e713e5817fb28cd74410b55d086968d21ac2f1c02e8ed2d4'
ASSET_PIN='71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84'
TEXT_PIN='4ad6c371725b507e096df0edf5ae1b7501c8e3af9b4c172db18c7ee427a37a2f'
BASE_PACK=WIN/'AsukaMotion.pck'
BASE_ASSETS=WIN/'AsukaMotion.assets'
def base(deep=False):
    assert not sys.flags.optimize and SD==P/'speech'
    assert U.resolve()==U and M.resolve()==M and SD.resolve()==SD
    assert all(sha(E/k)==h for k,h in SIG.items())
    pins=manifest_rows(E/'冻结清单.sha256')
    checked={k[8:]:v for k,v in pins.items() if k.startswith('project/')}
    assert len(pins)==345 and len(checked)==339
    assert {p.name for p in WIN.iterdir()}=={k[8:] for k in pins if k.startswith('Windows/')}
    assert sha(BASE_PACK)==pins['Windows/AsukaMotion.pck']==PACK_PIN
    assert sha(S/'当前版本.md')==TEXT_PIN and sha(BASE_ASSETS)==ASSET_PIN
    if deep:
        for key in SIG:
            for name,h in manifest_rows(E/key).items():
                assert physical(S/name) and (S/name).resolve().is_relative_to(S) and sha(S/name)==h,name
    return checked

def init():
    U.mkdir(exist_ok=True,parents=True)
    view=U/'Windows/AsukaMotion.assets'
    assert view.resolve()==view
    view.parent.mkdir(exist_ok=True)
    if not view.exists():os.link(BASE_ASSETS,view)
    assert view.samefile(BASE_ASSETS) and physical(view) and not list(view.parent.glob('*.exe'))
    empty=U/'pack-test'
    empty.mkdir(exist_ok=True)
    assert empty.resolve()==empty and not list(empty.iterdir())
    return empty
def validate(mode):
    assert mode=='sample' and guard.app_idle()
    current=base(not (U/'baseline.json').exists())
    assert guard.source()==current
    guard.BASELINE={'project/'+k:v for k,v in current.items()}
    validate_base(mode)
    if not (U/'baseline.json').exists():
        dump(U/'baseline.json',dict(inputs=current,version=SIG,exe=sha(WIN/'AsukaMotion.exe'),pack=PACK_PIN,assets=ASSET_PIN,text=TEXT_PIN))
    assert read(U/'baseline.json')['inputs']==current and guard.app_idle()
def launch(cmd,cwd,env,**kw):
    d=Path(env['ASUKA_OUTPUT'])
    assert cwd==SRC and cmd[1:3]==['--path',str(SRC)] and '--audio-driver' in cmd and 'Dummy' in cmd
    assert d.parent==U and d.resolve()==d and env['ASUKA_CASE']=='sample'
    assert 'WINGS_EDITOR_INPUTS' not in env
    argv=list(cmd)
    argv[1:3]=['--path',str(U/'pack-test'),'--main-pack',str(BASE_PACK)]
    assert argv[argv.index('--script')+1]==str(S/'工具/十四景采样.gd')
    argv[argv.index('--script')+1]=str(SD/'tests/opening.gd')
    assert guard.app_idle() and not list((U/'pack-test').iterdir())
    helpers={p.relative_to(SD).as_posix():sha(p) for p in SD.glob('*/*') if p.parent.name in ['tests','delivery'] and p.is_file()}
    dump(d/'actual.json',dict(cmd=argv,cwd=str(U/'pack-test'),case=env['W14_CASES'],baseline=sha(U/'baseline.json'),
        pack=sha(BASE_PACK),assets=ASSET_PIN,guard=sha(S/'工具/十四景运行.py'),helpers=helpers))
    return launch_private(argv,U/'pack-test',env,**kw)
def run(label,cases):
    assert re.fullmatch(r'[a-z0-9_-]+',label) and not (U/label).exists()
    assert guard.app_idle(),'Existing study active'
    init()
    guard.PROJECT=SRC
    guard.TEMP=U
    guard.HOST=U/'sdk'
    guard.validate_base=validate
    guard.LAUNCH['run_private_observed']=launch
    guard.run(SimpleNamespace(mode='sample',label=label,actions=[],capture=False,frames=0,scenes='',cases=cases,
        timeout=300,verified='',script=''))
    d=U/label
    result=read(d/'result.json')
    assert result['source_unchanged'] and not result['errors'] and result['after']==read(U/'baseline.json')['inputs']
    assert not read(d/'probe.json')['errors'] and 'still in use at exit' not in (d/'godot.log').read_text('utf8')
    print('complete',label,sha(d/'probe.json'))
if __name__=='__main__':run(*sys.argv[1:])
