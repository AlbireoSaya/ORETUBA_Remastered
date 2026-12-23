"""Replay the scalar portion of the signed pre-draw guards. No engine or storage writes."""
import sys
import re
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path.insert(0,str(BASE))
from cases import _expression


def guards(path):
    def fn(code,name):
        return re.search(r'^(?:static )?func '+name+r'\(.*?(?=^(?:static )?func |\Z)',code,re.M|re.S)[0]
    s=(path/'project/formal/presentation.gd').read_text('utf8')
    b=(path/'project/motion/bridge.gd').read_text('utf8')
    f=fn(b,'_restored_voice_status')
    raw=f.split('\n\tif ',1)[1].split(':\n',1)[0]
    for key, arg in [
        ('is_inside_tree()','inside'),('is_instance_valid(_host)','host_ok'),
        ('is_same(_accepted_state, state)','accepted'),('is_same(_host._state, state)','current'),
        ('state.get("kind")','kind'),('_host._reference(state)','actual'),
        ('_host._age_rating.protected_interval(ref).is_empty()','safe')]:
        assert key in raw
        raw=raw.replace(key,arg)
    guard=_expression(raw)
    active=fn(s,'_active_sound_snapshot')
    owned=active.split('elif channel == "voice" and ',1)[1].split('\n\t\telif player.get_meta',1)[0]
    branch=_expression(owned.split(':\n',1)[0].replace('_portrait_voice.get("player", 0)','holder').replace('player.get_instance_id()','actual'))
    assert 'player.get_meta("start_frame", -1)' in active
    classic=path.name=='r11'
    if classic:
        assert owned.splitlines()[1].startswith('\t\t\tsounds[channel] = _sound_receipt')
        assert '_portrait_turn += 1' in fn(b,'retire') and '_portrait_turn += 1' in fn(b,'_seek')
        assert 'recover_slot_voice' not in fn(b,'recover_previous')
    else:
        assert 'if _portrait_receipt_valid():' in owned
        assert 'recover_slot_voice' in fn(b,'recover_previous')
    good=dict(inside=True,host_ok=True,turn=3,_portrait_turn=3,epoch=7,_host___progress_epoch=7,
               _accepted_epoch=7,_host___playing=True,_accepted=True,_recovery_blocked=False,
               _transition='',is_fast=False,accepted=True,current=True,kind='line',actual='415/epoch-A',ref='415/epoch-A',
               _host___progress_modes__busy=False,_host___age_rating__ready=True,safe=True)
    failures=[]
    for note,mod in [('valid',{}),('turn',dict(_portrait_turn=4)),('page',dict(current=False)),
                  ('step',dict(actual='424/epoch-A')),('domain',dict(_host___progress_epoch=8)),
                  ('protected',dict(safe=False)),('failed_next_read',dict(current=False,accepted=False,
                                        _portrait_turn=4,actual='415/epoch-B'))]:
        revoked=guard(**{**good,**mod})
        saved=branch(holder=253,actual=253) and (classic or not revoked)
        if revoked and saved:failures.append(note)
        assert revoked==(note!='valid')
        if not revoked:assert saved
    print(path.name,'snapshot mismatch before any explicit rebind',failures)
    assert failures==(['turn','page','step','domain','protected','failed_next_read'] if classic else [])


if __name__=='__main__':
    assert sha256((HERE.parent/'r11/seal.json').read_bytes()).hexdigest()=='3a041bd30647458cfc0c881d367a78393448417c31787ffb550914c8d82d0edb'
    guards(HERE.parent/'r11')
    if (HERE/'project').exists():
        guards(HERE)
