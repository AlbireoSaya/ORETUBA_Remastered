"""Verify J2 offline, no game startup, video extraction or profile use."""
import sys,json,re,hashlib,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import P,R,U,base,pack,film,story,outputs,sha,manifest
def load(f,s=None):
    data=f.read_bytes()
    if s is not None:assert sha(data)==s,f
    return json.loads(data)
def checksum(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def src(k):return pack[k].decode()
def between(t,left,right):return t.split(left,1)[1].split(right,1)[0]
def func(t,name):return t.split('\nfunc '+name+'(',1)[1].split('\nfunc ',1)[0]
def in_order(t,*pieces):
    n=-1
    for x in pieces:n=t.index(x,n+1)
assert sha((P/'r01.json').read_bytes())=='59d2d759fdc93404bdf5d0c95d57e55fdb2f0720a5e603cdb1bb4463dcb711f4'
assert {x.relative_to(P/'project').as_posix()for x in (P/'project').rglob('*')if x.is_file()}==set(outputs)=={film,story}
assert [k for k,b in pack.items() if k.endswith('.gd')and b'ending_movie.call('in b]==['formal/presentation.gd']
gallery='gallery/gallery.gd'
assert {k for k,b in pack.items()if k.endswith('.gd')and (film.encode()in b or b'Film.new('in b)}=={gallery,story}
for marker in ('MovieControls','FilmActions','跳过片尾','正在缓冲'):
    assert [k for k,b in pack.items() if k.endswith('.gd')and marker.encode()in b]==[film]
prod=outputs[film].decode();caller=outputs[story].decode()
assert caller.replace('await current.run_story_ending(', 'await current.run(')==src(story)
assert 'await current.run_story_ending(key,_host._ui.values,settings,decoder)'in caller
assert 'await current.run(key,_settings)' in src(gallery)and 'current.with_photo=with_photo' in src(gallery)
assert '_play_movie.bind(_shelf,true)' in src(gallery)and '_play_movie.bind(key,false)'in src(gallery)
assert '_run(key,options,args,external,false)'in func(prod,'run')
assert '_run(key,options,args,external,true)'in func(prod,'run_story_ending')
assert '_story_ending=story and external!=null and key in Library.PEOPLE'in prod
# Ensure the UI path, decoding, receipt and retry paths continue unmodified.
for n in ('_controls','_back_to_list','_seek_movie','_retire_controls','_gain','_update_gain','_notification','_decide','retire'):
    assert func(prod,n)==func(src(film),n),n
assert between(prod,'\t\t_started=Time.get_ticks_msec()', 'var _duration:Label')==between(src(film),'\t\t_started=Time.get_ticks_msec()', 'var _duration:Label')
assert between(prod,'\t_key=key','\t\t_seeking=false')==between(src(film),'\t_key=key','\t\t_seeking=false')
assert prod.count('_controls()\n')==3  # one gated constructor, two cleanup calls
assert re.findall(r'^\s*(.*?)_controls\(\)$',prod,re.M).count('if not _story_ending:')==1
assert '_bar=D.layer(self,"MovieIssue"' in prod and 'var again:bool=await decision'in prod and 'D.start_focus(retry)' in prod
in_order(func(prod,'_process'),'if _automatic and _decoder._started:','_skip()','if _story_ending:return','_wait.visible','_bar.visible','_top.visible')
in_order(func(prod,'_skip'),'_decoder.skip("player_skip")','if _leaving and not _story_ending:','_bar.hide()','_top.hide()')
in_order(func(prod,'_mute'),'_muted=not _muted','if not _story_ending:','_mute_button.icon','\n\t_update_gain()')
in_order(func(prod,'_pause'),'_paused=not _paused','if not _story_ending:','_play_button.icon','\n\t_decoder.set_paused(_paused)')
handle=func(prod,'handle_input')
in_order(handle,'if _leaving:return true','if _failed:','if _story_ending:','if event is InputEventMouseMotion:')
branch=between(handle,'\tif _story_ending:\n','\tif event is InputEventMouseMotion:')
assert handle.replace('\tif _story_ending:\n'+branch,'')==func(src(film),'handle_input')
assert branch.endswith('\t\treturn true\n')and 'return false'not in branch
assert 'not event.is_pressed() or event.is_echo() or event.is_canceled():return true'in branch
assert 'event.alt_pressed or event.ctrl_pressed or event.meta_pressed or event.shift_pressed:return true'in branch
assert 'event is InputEventJoypadButton and event.is_action_pressed("ui_cancel"):'in branch
assert not any(token in branch for token in ('InputEventMouseMotion','InputEventMouseButton','InputEventScreen','_shown','_bar','_top','KEY_ENTER','ui_accept'))
keys={key.strip():action for group,action in re.findall(r'^\s*(KEY_[A-Z_, ]+):_(\w+)\(\)$',branch,re.M)for key in group.split(',')}
assert keys=={'KEY_S':'skip','KEY_ESCAPE':'skip','KEY_M':'mute','KEY_SPACE':'pause'}
dispatch=src('formal/presentation.gd')
in_order(func(dispatch,'_play_movie'),'match_cue(location,wanted)','if not ending_key.is_empty():','await ending_movie.call(ending_key,args,_movie)','else:','await _movie.play_file(')
assert '_play_adapted_credits(location, action, service)'in dispatch and '_after_misaki_movie(receipt, fence, ending, generation)'in dispatch
assert 'not _own_player and options.get("skip_seen_movies")==true and args.get("h12_seen_film")==true'in prod
assert 'reply.get("state")=="ended" and reply.get("did_start")==true and reply.get("released")==true' in caller
assert 'if key in L.PEOPLE and L.match_cue(_host._reference(state),reply)!=key:continue'in caller
assert 'if Storage.active_mode()!="personal":return'in caller
assert func(src('formal/presentation_movie.gd'),'_retire_skipped_video').count('await get_tree().process_frame')==2
assert 'if _completion.handle_input(event):\n\t\t\tget_viewport().set_input_as_handled()\n\t\treturn'in src('formal/player.gd')
# Bind each exact trigger to its source script, film execution contract and catalog row.
D=R/'成品/我们没有翅膀 重制版/formal_data'
F=D/'执行稿/r07'
library=src('formal/ui/ending/library.gd')
people=json.loads(re.search(r'const PEOPLE = (.+)',library).group(1))
ids=['ot.credits.sr_00','ot.credits.sr_01','ot.credits.sr_02','ot.credits.sr_03','otr.credits.sr_05','ot.credits.sr_04','otv.misaki.ed']
assert people==['asuka','kyo','hiyoko','naru','ai','kobato','misaki']
films=load(D/'ending-r12/library.json',re.search(r'const INDEX_SHA = "(\w+)"',library).group(1))['films']
contract=load(D/'影片合同-r01.json','59fed3658ab95adde761e19d091cf2e412b97919430380c14d94af3749c3c857')['entries']
scenes=load(F/'manifest.json','7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69')['scenes']
rated=load(D/'age-rating-r01.json','550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf')['scenes']
assert {k for k,row in films.items()if row['trigger']}==set(people)
assert 'media.get("use_id")==row.use'in library and 'location.get("scene")==row.trigger'in library and 'row.key==asset'in library
refs=[]
for key,cid in zip(people,ids):
    entry=contract[cid];f=films[key];tr=entry['trigger']
    assert tr['scene']==f['trigger'] and tr['source']==('OTR' if key=='ai'else 'OTV'if key=='misaki'else'OT')
    assert tr['source']+':'+tr['scene']not in rated
    if key=='misaki':media=entry['media'];route='movie.start'
    elif key=='hiyoko':
        media=contract['otv.ed.reference.S02_15C']['media'];route='same_character_japanese_ed'
        assert media['site']=='Task7520:L9142'and media['raw_sha256']in src('formal/controls_ot.gd')and not entry['adapters']
    else:
        adapter,=entry['adapters'];media=adapter['media'];route=adapter['id']
        assert route=='same_character_subtitled_ed'and adapter['activation']=='explicit_product_selection'
    assert media['asset_key']==f['key']and media['use_id']==f['use']
    scene,=[r for r in scenes if (r['source'],r['scene'])==(tr['source'],tr['scene'])]
    rows=load(F/scene['file'],scene['sha256'])['steps']
    assert rows[-1]['resolver']==entry['matched_resolver']
    last=next(r['id']for r in reversed(rows)if r['id'].startswith('line-'))
    mp4=D/f['file'];assert mp4.resolve().is_relative_to(D.resolve())and mp4.suffix=='.mp4'and checksum(mp4)==f['sha']
    refs.append({'key':key,'contract':cid,'trigger':tr,'resume':entry['resume'],'step':rows[-1]['id'],'last_line':last,
                 'scene_sha256':scene['sha256'],'adapter':route,'asset_key':media['asset_key'],'use_id':media['use_id'],
                 'media_site':media['site'],'seconds':f['seconds'],'bytes':mp4.stat().st_size,'media_sha256':f['sha']})
# Count the source/owner combinations and simulate the preconditions, not actual playback.
cases=[]
for key,entry,external in itertools.product(films,('run','run_story_ending'),(False,True)):
    hidden=entry=='run_story_ending' and external and key in people
    cases.append((key,entry,external,hidden))
assert len(cases)==52 and sum(x[-1]for x in cases)==7
result={'manifest':sha((P/'r01.json').read_bytes()),'base':base,'files':manifest['files'],'checks':sha(Path(__file__).read_bytes()),
        'controls':keys,'sources':refs,'combinations':len(cases),'hidden':sum(x[-1]for x in cases),
        'other_movies':sorted(set(films)-set(people)),'limits':'Offline cue, hash, call-path and guard checks. No runtime, decoding, playback or input injection.'}
out=U/'audit-r01.json'
payload=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
if '--save'in sys.argv:
    with out.open('xb')as h:h.write(payload)
assert out.read_bytes()==payload
print(sha(payload),len(refs),sum(v['bytes']for v in refs),keys)