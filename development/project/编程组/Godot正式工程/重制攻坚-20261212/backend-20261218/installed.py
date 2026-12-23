"""Smoke-test the installed game, using only the existing private-desktop host."""
import json,sys,re
from release import ROOT,WORK,GAME,BACKUP,OLD,FIXED,digest,verify,closed
sys.path.insert(0,str(ROOT/'临时/翼重制攻坚-20261212/display1440-r02'))
import verify_private as seat
from PIL import Image, ImageStat

def main(label):
    assert re.fullmatch('[a-zA-Z0-9-]+',label)
    assert seat.GAME==GAME
    pinned='41b7e3c45e5ae73dbf40a107d72429b47a6f0e157705a941abbf98257288e569'
    assert digest(BACKUP/'Wingless.pck')==OLD and not (GAME/'Wingless.pck').samefile(BACKUP/'Wingless.pck')
    prior=verify(pinned)
    closed()
    # Retain the original private launch, window ownership and capture checks.
    # Only change the output location to this task's private folder.
    seat.HERE=WORK
    out=WORK/label
    profile=out/'profile'
    result=seat.run(label,profile,[('title','capture',1.5),('settled','capture',.25),('exit','close',0)])
    terminal=result['run']
    assert terminal['returncode']==0 and terminal['desktop_closed'] and terminal['desktop_owned'] and terminal['desktop_mode']=='private'
    assert terminal['cleanup_ok'] and not terminal['observer_errors'] and not result['errors'] and not terminal['timed_out']
    assert [r['stage'] for r in result['stages']]==['title','settled','exit']
    assert (profile/'roaming'/seat.PROFILE).is_dir()
    with Image.open(out/'settled.png') as img:
        assert max(ImageStat.Stat(img.convert('RGB')).stddev)>15
    after=verify(pinned)
    assert prior==after
    with (out/'installed.json').open('x',encoding='utf-8') as f:
        json.dump({'game':str(GAME/'Wingless.exe'),'identity':after,'backup':OLD,'profile':str(profile),'audio_driver':'Dummy','frame':digest(out/'settled.png')},f,ensure_ascii=False,indent=2)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Safety guards require Python assertions.')
    main(sys.argv[1])