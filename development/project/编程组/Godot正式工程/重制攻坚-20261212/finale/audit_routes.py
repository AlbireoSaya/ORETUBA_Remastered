"""Read-only review of actual action, cleanup, story continuation and unlock evidence."""
from pathlib import Path
import json, hashlib
W=Path(__file__).resolve().parent
ROOT=W.parents[5]
T=ROOT/'临时/翼重制攻坚-20261212/finale'
D=ROOT/'成品/我们没有翅膀_Godot试玩/formal_data'
def read(f): return json.loads(f.read_text('utf-8-sig'))
def sha(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def main():
    doc=read(W/'sidecars/formal_data/ending-r12/library.json')
    assert sha(W/'sidecars/formal_data/ending-r12/library.json') in (W/'project/formal/ui/ending/library.gd').read_text('utf8')
    aliases={a['old_uri']:a for a in read(D/'audio-exact-byte-aliases.json')['aliases']}
    audio={}
    for row in doc['music']:
        uri=row['path']
        if uri in aliases:
            hit=aliases[uri]
            assert hit['sha256']==row['id'][6:]
            uri=hit['chosen_uri']
        path=D/uri.removeprefix('res://')
        if row['id'] not in audio:
            assert path.stat().st_size>0 and sha(path)==path.stem==row['id'][6:],uri
            audio[row['id']]=path
        else:assert path==audio[row['id']]
    assert len(audio)==161
    for row in doc['films'].values():
        f=D/row['file']
        assert sha(f if f.exists() else T/'sidecars/formal_data'/row['file'])==row['sha']
    for name,digest in doc['photos'].items():
        assert sha(W/'sidecars/formal_data/ending-r12'/(name+'.jpg'))==digest
    path=T/'routes-r09/routes.json'
    data=read(path)
    order=['misaki','asuka','kyo','hiyoko','naru','ai','kobato']
    tails={'asuka':'OT:s01_19a.sob','kyo':'OT:s01_19a.sob','hiyoko':'OT:s02_17a.sob',
           'naru':'OT:s03_24.sob','ai':'OTR:s03_24.tob','kobato':'OT:s04_29a.sob','misaki':'OTV:M09_02'}
    assert set(order)==data.keys()
    for i,key in enumerate(order):
        r=data[key]
        assert r['accepted'] and r['ok'] and r['result_page'] and r['stamp']==key
        assert r['terminal']==tails[key] and len(r['ed'])==1 and r['lines_after_ed']>0
        ed=r['ed'][0]
        assert ed['asset_key']==doc['films'][key]['key'] and ed['use_id']==doc['films'][key]['use']
        assert ed['state']=='cancelled' and ed['released'] and ed['cancel_input']=='player_skip'
        assert r['first_seven']==(i==6) and set(r['unlocked'])==set(order[:i+1]) and r['seen']==[]
        assert set(r['bank'])==set(order[:i+1]+(['all'] if i==6 else []))
        print(key,ed['asset_key'].split('/')[-1],int(ed['use_id']),r['lines'],r['lines_after_ed'],r['terminal'],r['first_seven'])
    assert set(map(str,range(418,445)))==set(data['misaki']['otv_read'])
    assert data['misaki']['ed'][0]['post_movie_site']==147592
    natural=read(T/'routes-r10/routes.json')['kyo']
    assert natural['ok'] and natural['speed']==1 and natural['ed'][0]['state']=='ended' and natural['seen']==['kyo']
    assert abs(natural['film_wall_ms']/1000-doc['films']['kyo']['seconds'])<2
    seg=read(T/'routes-r11/routes.json')
    assert all(r['ok'] for r in seg.values()) and seg['kyo']['audio']['voice_playing'] and seg['kyo']['audio']['music_playing']
    assert seg['previous']['choice_button']['rows']==['row-0','row-1','row-2']
    assert seg['misaki']['source_route'] and seg['misaki']['otv_read']==['418']
    faults=read(T/'routes-r13/routes.json')
    assert all(r['ok'] for r in faults.values())
    assert faults['asuka']['retried'] and faults['kyo']['confirmed_skip']
    assert faults['kyo']['bank']==faults['kyo_again']['bank'] and faults['kyo_again']['seen']==[]
    assert read(T/'contracts-r02/contract.json')['ok']
    print('OK',len(doc['films']),'films',len(doc['photos']),'stills',len(audio),'unique audio streams',sum(e['lines']for e in data.values()),'line states')
if __name__=='__main__':main()

