"""Publish one reviewed backend package. All paths are fixed to the 2026-12-18 release."""
from pathlib import Path
import argparse,datetime,hashlib,json,os,re,shutil,subprocess,tempfile
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
GAME=ROOT/'成品/我们没有翅膀 重制版'
BACKUP=ROOT/'备份/我们没有翅膀 重制版/backend-20261218-r08'
WORK=ROOT/'临时/翼重制后端-20261216/exec'
PACK='Wingless.pck'
OLD='8d9a72ff5a47c043d5ef4b328fff7e096a334eda4ff931d1eb185cc7c0d97772'
FIXED={
    'Wingless.exe':'d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562',
    'override.cfg':'1401686e46e55ea823cdca7df81940f166b4e479a29283426e73728b537d31d8',
    'wingless_display_1440.gd':'19c8941d2e656817c22cf898ceb6f282133b40d90b98500f32c944c803cb40a6',
    'wingless_display_1440.pck':'6720cafb57e41008b72debe001e16cbccb92a419ea5a78d1557caf1be4792285'}
def check(condition,message):
    if not condition:raise RuntimeError(message)
def digest(file):
    with file.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
        return h.hexdigest()
def verify(pin):
    data={name:digest(GAME/name) for name in [*FIXED,PACK]}
    check(data=={**FIXED,PACK:pin},'The release baseline changed.')
    return data
def backup():
    manifest=verify(OLD)
    BACKUP.mkdir(parents=True)
    with (GAME/PACK).open('rb') as src,(BACKUP/PACK).open('xb') as dst:
        shutil.copyfileobj(src,dst,1<<20)
        dst.flush()
        os.fsync(dst.fileno())
    check(digest(BACKUP/PACK)==OLD and not (GAME/PACK).samefile(BACKUP/PACK),'Backup verification failed.')
    with (BACKUP/'release.json').open('x',encoding='utf8') as out:
        json.dump({'saved':[PACK],'release':manifest,'time':datetime.datetime.now().astimezone().isoformat()},out,indent=2)
    print('Verified separate r08 package',OLD)
def closed():
    check(os.name=='nt','Windows required.')
    script="""$ErrorActionPreference='Stop'
$procs=Get-CimInstance Win32_Process -Filter "Name='Wingless.exe'"
foreach($p in $procs){if(!$p.ExecutablePath -or $p.ExecutablePath -ieq $env:WINGLESS_TARGET_EXE){exit 1}}"""
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
                          creationflags=subprocess.CREATE_NO_WINDOW,env={**os.environ,'WINGLESS_TARGET_EXE':str(GAME/'Wingless.exe')})
    check(result.returncode==0,'The production executable is open or its state cannot be checked.')
def deploy(action,rev,approved_sha):
    check(re.fullmatch(r'r[0-9]+',rev),'Invalid revision.')
    manifest=json.loads((WORK/rev/'delta.json').read_bytes())
    check(manifest['pck']==approved_sha and manifest['base']==OLD,'Revision differs from the reviewed package.')
    check(digest(BACKUP/PACK)==OLD and not (GAME/PACK).samefile(BACKUP/PACK),'Missing independent backup.')
    check(json.loads((BACKUP/'release.json').read_bytes())['release']=={**FIXED,PACK:OLD},'Unexpected baseline.')
    rollback=action=='rollback'
    src=BACKUP/PACK if rollback else WORK/rev/PACK
    prior,target=(approved_sha,OLD) if rollback else (OLD,approved_sha)
    check(digest(src)==target,'Incorrect source.')
    before=verify(prior)
    if action=='check':
        print('Ready for review',rev,approved_sha)
        return
    closed()
    with tempfile.NamedTemporaryFile(prefix='Wingless-',suffix='.pending',dir=WORK,delete=False) as f:
        stage=Path(f.name)
        with src.open('rb') as source:shutil.copyfileobj(source,f,1<<20)
        f.flush()
        os.fsync(f.fileno())
    check(digest(stage)==target,'Incomplete staged package.')
    closed()
    verify(prior)
    os.replace(stage,GAME/PACK)
    after=verify(target)
    now=datetime.datetime.now().astimezone()
    with (WORK/rev/f'{action}-{now:%Y%m%d-%H%M%S-%f}.json').open('x',encoding='utf8') as out:
        json.dump({'time':now.isoformat(),'before':before,'after':after,'backup':OLD},out,indent=2)
    print(action,rev,after[PACK])
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['backup','check','publish','rollback'])
    cli.add_argument('revision',nargs='?')
    cli.add_argument('approved_sha',nargs='?')
    a=cli.parse_args()
    if a.action=='backup':backup()
    else:deploy(a.action,a.revision or '',a.approved_sha)
