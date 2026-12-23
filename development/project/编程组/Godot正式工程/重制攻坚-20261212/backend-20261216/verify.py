"""Validate real private-desktop evidence against independent I9 opening and story frames."""
from pathlib import Path
from hashlib import sha256
import json,sys
from PIL import Image, ImageChops, ImageStat
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
WORK=ROOT/'临时/翼重制后端-20261216/exec'
BACKDROP='OT:PIC.LPK/bg41e.elg'
MUSIC='ea09e8203484a06b4268e97e4951ecb8c5d97c317998c8cbed8d41e2255df1f7.ogg'
INTERRUPTION='967743facdcad8cf4ea4ac48f917cb4fcf9646107094c0feb3f12c63da039e41.ogg'
def read(path):
    return json.loads(path.read_bytes())
def crop(folder,event):
    with Image.open(folder/(event+'.png')) as im:
        assert im.size==(1920,1080)
        return im.convert('RGB').crop((250,155,1670,690))
def meta(folder,expected=None):
    m=read(folder/'terminal.json')
    assert m['cleanup_ok'] and m['returncode']==0 and m['desktop_owned'] and m['desktop_closed']
    assert not m['errors'] and not m['observer_errors'] and m['desktop_mode']=='private' and not m['timed_out']
    assert m['probe']==sha256((folder/'probe.gd').read_bytes()).hexdigest()
    assert expected is None or m['pck']==expected
    return m
def events(folder):
    out=[json.loads(line) for line in (folder/'events.jsonl').read_text('utf8').splitlines()]
    assert out[0]['audio']=='Dummy' and out[0]['user'].startswith(folder.as_posix()+'/roaming/')
    assert not any(row['event'] in ['miss','missing row'] for row in out)
    return out
def find(seq,name):
    return next(row for row in seq if row['event']==name)
def score(a,b):
    return round(sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3,5)
def music(log,baseline=False):
    tracks=[r for r in log if r['event']=='tracks']
    live=lambda desc:desc and desc[1] and not desc[2] and desc[3]=='FormalMusic'
    bad=[r for r in tracks if live(r['tracks'].get('bgm')) and r['tracks']['bgm'][0].endswith(INTERRUPTION)]
    assert bool(bad)==baseline
    poem=next(r for r in tracks if r['tracks'].get('movie') and r['tracks']['movie'][1:]==[True,False,'Master' if find(log,'start')['early'] else 'FormalMusic',True] and abs(r['tracks']['movie'][0]-29.731)<0.002)
    body=next(r for r in tracks if live(r['tracks'].get('bgm')) and r['tracks']['bgm'][0].endswith(MUSIC))
    assert poem['ms']<body['ms']
    if not baseline:assert all(not live(r['tracks'].get('bgm')) for r in tracks if r['ms']<body['ms'])
    return {'bad_starts':len(bad),'poem_ms':poem['ms'],'native_ms':body['ms'],'early':find(log,'start')['early']}
def baseline():
    for case in ['base01','base03','base04']:
        meta(WORK/case,'d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814')
    song=music(events(WORK/'base01'),True)
    a=find(events(WORK/'base03'),'log889')
    b=find(events(WORK/'base04'),'linear889')
    assert a['text']==b['text'] and a['at']==b['at'] and not a['whole'] and a['visible'] and b['whole']
    delta=score(crop(WORK/'base04','linear889'),crop(WORK/'base03','log889'))
    assert delta>75
    return {'music':song,'same_line':a['at'],'before_delta':delta}
def verify(folder,expected):
    info=meta(folder,expected)
    case=info['case']
    if case in ['menus','slots','runtime']:
        line=next(row for row in (folder/'result.txt').read_text('utf8').splitlines() if row.startswith(('RESULT ','SLOTS ')))
        data=json.loads(line.split(' ',1)[1])
        if case=='runtime':
            assert data['successful']==96987 and data['counts']['menus']==53 and not data['failures'] and not data['unvisited']
        if case=='slots':assert len(data['checks'])==22 and all(data['checks'].values())
        if case=='menus':assert not data['errors'] and data['counts']['OT rejected']==216
        return data
    assert info['windows'] and info['windows'][0]['visible']
    log=events(folder)
    result={'case':case,'frame_deltas':{},'stage':{}}
    seq=[r for r in log if r['event']=='step']
    assert not any(r['at'].endswith(' blocked') for r in seq)
    for r in log:
        if r.get('reason')=='whole_upgrade_actual_admission_unbound':
            raise AssertionError((case,r['at'],'unbound stage'))
    def picture(label):
        return read(folder/(label+'.json'))
    def cast(label,*actors):
        present={v['asset'].get('asset_key') for v in picture(label)['layers'].values()}
        assert set('OT:CHR.LPK/'+key+'.elg' for key in actors)<=present,(label,present)
    def receipt(scene,offsets):
        actual=[r['at'] for r in log if r['event']=='receipt' and r['status']=='ot_stage_approx_complete']
        for pc in offsets:assert f'{scene}.sob/ot-approx:{scene}.sob:{pc}' in actual,(case,pc)
        result.setdefault('actions',{})[scene]=offsets
    for r in log:
        e=r['event']
        if case=='recover' and e in ['frozen95','recovered95'] and not r.get('whole'):
            result[e]='static'
            continue
        if e=='start':
            result['music']=music(log)
            assert r['early']==(case=='personal-early')
            assert find(log,'body')['at']=='s01_01a.sob/line-13'
        elif e=='flow':
            assert r['confirm'] and (r['can_jump'] or r['pending']==r['node'])
        elif e=='log':assert r['yes']
        elif e in ['save','save2','save-check']:assert r['status']=='saved'
        elif e in ['load','load2']:assert r['status']=='loaded'
        elif e in ['load-check','j1']:assert r['loaded']
        elif e=='rejected':assert r['refused']
        elif e=='switch':assert r['final']['active']==r['to'] and r['foreign']==(r['to']=='cleared')
        elif e=='continue':assert r['ok']
        elif e=='summary':
            assert r['unique']==689 and r['kinds']['bookmark']==606 and r['kinds']['prelude_checkpoint']==44 and not r['issues']
            result['summary']=r
        if e in ['prelude','owner']:
            assert all(r[k] for k in ['live','bound','again','admitted','ok']), r
            assert r['kind']=='line' and r['next'].startswith(r['id'][3:]+'/') and r['next']!=r.get('start',r.get('at'))
            if e=='prelude':assert r['scope']==r['id'][3:] and r['open']
            result.setdefault(e,[]).append(r['id'])
        if r.get('saved')==0 and e.startswith('at') and e.endswith(('Before','Load','Next','128')):
            assert r['whole'] and r['plan'] and r['admitted']==r['plan'] and r['kind']=='line',(e,r['at'])
            result['stage'][e]=[r['at'],r['whole']]
            if e.endswith('Load'):
                before=e[:-4]+'Before'
                assert find(log,before)['text']==r['text']
                assert picture(e)['background']['asset']==picture(before)['background']['asset']
                result['frame_deltas'][e]=score(crop(folder,before),crop(folder,e))
        if r.get('saved')!=0 or not r['at'].startswith('s01_02a.sob/line-'):continue
        line=int(r['at'].split('-')[-1])
        result['stage'][e]=[line,r['whole'],r['owner']]
        assert r['whole'] and r['admitted']==r['plan'] and r['plan'] and r['kind']=='line' and not r['modal'], e
        if line<79:continue
        snap=read(folder/(e+'.json'))
        assert r['owner'] and (line==1181 or r['scope']['scene']=='s01_02a.sob'),e
        if line in [79,83,95,889,895,1181]:
            assert snap['background']['asset']['asset_key']==BACKDROP,e
        if line in [889,895]:
            key='linear'+str(line)
            ref=find(events(WORK/'base04'),key)
            assert r['visible'] and r['text']==ref['text']
            assert snap['layers']['0']['asset']['asset_key']=='OT:CHR.LPK/kaz01a.elg'
            delta=score(crop(WORK/'base04',key),crop(folder,e))
            assert delta==0,(e,delta)
            result['frame_deltas'][e]=delta
    if case in ['personal-pulse','personal-pose']:
        receipt('s01_02a',[51704,51768,51808,51972,52012,52076])
        assert find(log,'after')['at']=='s01_02b.sob/line-9'
        assert find(log,'after')['live']
        cast('old1181','kaz01f','asu08i')
    if case in ['personal-pose','personal-quick']:
        receipt('s01_02a',[41348])
        cast('pose938Load','kaz01b','asu08d')
        cast('pose942','kaz01a','asu08d')
        assert score(crop(folder,'pose938Before'),crop(folder,'pose938Load'))==0
    if case=='poses':
        receipt('s01_08e2',[5856,6020])
        cast('at120Next','miy04i')
        cast('at128','miy04e')
        assert picture('at17Load')['background']['asset']['asset_key']=='OT:PIC.LPK/miy04a.elg'
    if case=='released':
        receipt('s01_08e2',[8128,8192,8232,8396,8436,8500])
        assert find(log,'after')['at']=='s01_08f.sob/line-9'
    if case=='single' or any(r['event']=='at239Load' for r in log):
        receipt('s01_04a',[11212])
        cast('at239Next','kob02n')
    if case in ['strips','released']:
        assert picture('at296Load')['background']['asset']['asset_key']=='OT:PIC.LPK/bg26c.elg'
        cast('at138Next','mas01c')
    if case=='independent':
        receipt('s01_04b2',[8840,8880,9044,9084,9148])
        receipt('s01_07b',[10280,10400,10440,10604,10644,10708])
    if case=='navigation':
        assert find(log,'recalls')['denied']==find(log,'recalls')['count']==26
        assert find(log,'favorite')['match'] and find(log,'favorite')['toggle'] and find(log,'favorite')['count']==1
        cancel=find(log,'cancel')
        assert cancel['confirmed'] and cancel['dismissed'] and cancel['at'].endswith('/line-83') and cancel['live']
        assert find(log,'options')['count']==2 and find(log,'back-choice')['match']
        branches=[r['at'] for r in log if r['event']=='after']
        assert branches==['s01_02d1.sob/line-14','s01_02d2.sob/line-14']
        result['branches']=branches
    if case=='integrity':
        test=find(log,'protection')
        assert all(test[k] for k in ['correct','shifted_rejected','restored','choice_rejected','choice'])
        result['negative']=test
    required={'bankprev' :['after79'],'previous':['load13','after79'],'priorlong':['load13','after79','after889','after895'],
        'titlelong':['titleHead','title83','revisit83','revisit889','revisit895','jump889','jump895'],
        'loglong':['normal83','log14','log79','log83','log889','log895'],
        'saveload':['load14','load83','load83b','load95'],'flowhead':['flowEarly','normal83','log14','log83','flow79'],
        'personal-early':['start','poem','body','log79','flow79'],'personal-j1':['j1','j1Jump','j1Resume'],
        'domain':['rejected','manual14','manual83','continue','resume83','resume95'],'audit':['summary'],'owners':['owner'],'preludes':['prelude'],
        'personal-align':['manual889','manual895','manual1181'],'legacy':['auto79'],
        'personal-pulse':['old1181','after'],'personal-pose':['old1181','pose938Load','pose942','new1181Load','after'],
        'personal-quick':['pose938Load','pose942'],'navigation':['favorite14','favorite83','back-choice'],
        'single':['at239Load','at239Next'],'recover':['frozen95','recovered95'],'integrity':['protection'],'poses':['at120Load','at120Next','at128','at17Load','at17Next'],
        'independent':['at183Load','at224Load','at94Load'],'strips':['at296Load','at296Next','at138Next'],
        'released':['at172Load','at296Next','at138Next']}
    for key in required[case]:find(log,key)
    if case=='recover':
        assert any(r.get('whole') and r['event'] in ['restart95','recovered95'] for r in log)
    if case=='owners':assert len(set(result['owner']))==30
    if case=='preludes':assert len(set(result['prelude']))==8
    return result
if __name__=='__main__':
    if not __debug__:raise SystemExit("Verification requires Python assertions.")
    rev,name,*cases=sys.argv[1:]
    expected=read(WORK/rev/'delta.json')['pck']
    report={'sha256':expected,'i9':baseline(),'results':{}}
    for label in cases:
        report['results'][label]=verify(WORK/label,expected)
        print('Verified',label)
    with (WORK/rev/(name+'.json')).open('x',encoding='utf8') as out:json.dump(report,out,indent=2,ensure_ascii=False)

