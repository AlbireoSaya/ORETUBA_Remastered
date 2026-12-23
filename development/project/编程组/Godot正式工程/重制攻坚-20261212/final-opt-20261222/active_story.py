"""Same all-ages storyline on the main Windows desktop, silent and private profiles."""
from profile_motion import *

def test(label,base=False,cap=120):
    t=story_source(base,False)
    assert 'game.all_ages_enabled()' in t and 'stage_has_protected_asset' in t
    r=run_case(label,'bench',t.encode(),360,base=base,cap=cap,foreground=True)
    assert r['baseline']==base and r['all_ages'] and len(r['visits'])==4
    d=QA/'windows'/label
    save_json(d/'summary.json',summary(r))
    print(load(d/'bench/active-window.json'))
if __name__=='__main__':test(sys.argv[1],'--base' in sys.argv,60 if '--60' in sys.argv else 120)
