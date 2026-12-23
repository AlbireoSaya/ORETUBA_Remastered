"""Isolated flowchart checks on the sole E: game, with an optional code-only overlay."""
from profile_motion import *
from overlay import read
from take_evidence import PROFILE
import sys,re
def source(script,personal=False,patch=None,repeat=None):
    t=story_source(False,False)
    t=t[:t.index('func run_case()->void:')]+read('wingprobe.gdpart')+'\n'+read(script+'.gdpart')
    if personal:t=edit(t,'data.profile=="cleared" and not game._playing','data.profile=="personal" and not game._playing')
    if script=='wingeighth':
        # This one probe changes the per-test preference to check menu text.
        # It is confined to title navigation. No playback or gallery viewer.
        t=edit(t,'elif armed and not game.all_ages_enabled():','elif armed and (game._playing or (not game.all_ages_enabled() and not title_menu())):')
        t=edit(t,'check(false,"age-changed")','check(false,"left-title-menu")')
    t=edit(t,'deadline=Time.get_ticks_msec()+770000','deadline=Time.get_ticks_msec()+'+('296000' if script=='wingplay' else '142000'))
    if patch:
        assert patch.resolve(True)==patch and patch.is_relative_to(QA/'map') and patch.is_file()
        mount='\tif not ProjectSettings.load_resource_pack("'+patch.as_posix()+'"):\n\t\tget_tree().quit(81)\n\t\treturn\n'
        mount+='\tdata.change="'+digest(patch)+'"\n'
        t=edit(t,'\tdata.baseline=false',mount+'\tdata.baseline=false')
    return t
def test(tag,script='wingsurvey',*options):
    assert re.fullmatch('[a-zA-Z0-9_]+',script)
    personal='personal'in options
    patch=next((QA/'map'/(k[2:]+'.pck') for k in options if k.startswith('p=')),None)
    repeat=next((k[2:] for k in options if k.startswith('r=')),None)
    def prepare(out):
        if not personal:cleared(out)
        if repeat:
            assert re.fullmatch(r'[a-zA-Z0-9_-]+',repeat)
            d='formal-saves' if personal else 'formal-saves-cleared'
            old=QA/'windows'/repeat/'map'/PROFILE/d
            assert old.resolve(True)==old
            for f in old.glob('route-guide.*.dat'):
                assert f.stat().st_nlink==1 and f.resolve(True)==f and f.stat().st_size<=4096
                safe_write(out/PROFILE/d/f.name,f.read_bytes())
    extra={'WFO_MAP':' '.join(options)}
    if patch:extra['WFO_MOUNT']='1'
    data=run_case(tag,'map',source(script,personal,patch,repeat).encode(),310 if script=='wingplay' else 155,seed=prepare,extra=extra)
    if patch:assert data['change']==digest(patch)
    print(tag,script,len(data['checks']),data.get('final',{}),str(data.get('summary',{}))[:119])
if __name__=='__main__':test(*sys.argv[1:])
