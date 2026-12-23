"""Derive the sealed R12 gallery media index, without converting media or copying the game."""
from pathlib import Path
import os, json, hashlib, re, shutil, collections
W = Path(__file__).resolve().parent
P = W.parents[3]
ROOT = P.parents[1]
T = ROOT/'临时/翼重制攻坚-20261212/finale'
DATA = ROOT/'成品/我们没有翅膀_Godot试玩/formal_data'
OUT = W/'sidecars/formal_data'
def read(f): return json.loads(f.read_text('utf-8-sig'))
def output(f,data):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
roles=['asuka','kyo','hiyoko','naru','ai','kobato','misaki']
edmap=dict(zip(roles,['asuka','miyako','hiyoko','naru','ai','kobato','misaki']))
creditids=['ot.credits.sr_00','ot.credits.sr_01','ot.credits.sr_02','ot.credits.sr_03','otr.credits.sr_05','ot.credits.sr_04','otv.misaki.ed']
catalog=read(DATA/'presentation-movies.json')
contract=read(DATA/'影片合同-r01.json')['entries']
mkey='loose::media/data/ED_hiyoko.usm'
hiyoko=contract['otv.ed.reference.S02_15C']['media']
assert hiyoko['asset_key']==mkey and hiyoko['use_id']==598892
up=P/'编程组/视频超分_1080p60_H264_交付/03_ED与PSV_960x544/ed_hiyoko.mp4'
sha=digest(up)
assert sha=='6116e060552d3ac2077b03db2b24b5c577546c0784f539d7528447d2abada4e2'
relative=f'media/61/{sha}.mp4'
target=T/'sidecars/formal_data'/relative
target.parent.mkdir(parents=True,exist_ok=True)
if not target.exists(): os.link(up,target)
assert target.samefile(up)
catalog['movies'].append(dict(source='OTV',asset_key=mkey,scene='S02_15C',use_id=598892,
    raw_sha256=hiyoko['raw_sha256'],sha256=sha,source_movie_sha256=sha,
    resource_path='res://'+relative,file_relative_path=relative,raster_size=[1920,1080],duration_seconds=225.048,
    subtitle_carriage='original_japanese_credits_no_bilingual_lyrics',video_fit='contain',backend='mp4_plugin',runtime_verified=False))
catalog['unbound']=[r for r in catalog['unbound'] if r['asset_key']!=mkey]
output(OUT/'presentation-movies.json',catalog)
index={}
for name in ['asu21b','miy14','hiy26','nar26a','ai_39','kob28a','mis79','bg75','bg22c','bg19b','bg72b']:
    pic=P/'资源组/美术统一_交付/CG背景'/(name+'.jpg')
    dest=OUT/'ending-r12'/pic.name
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copyfile(pic,dest)
    assert digest(dest)==digest(pic)
    index[name]=digest(pic)
films={}
for m in read(DATA/'oped-resources.json')['movies'] + [catalog['movies'][-1]]:
    key=m['asset_key']
    r=m['file_relative_path']
    if 'ED_' in key:
        role=next(k for k,v in edmap.items() if key=='loose::media/data/ED_'+v+'.usm')
        cue=contract[creditids[roles.index(role)]]
        source=hiyoko if role=='hiyoko' else cue['media'] if role=='misaki' else cue['adapters'][0]['media']
        assert source['asset_key']==key and source['source']=='OTV'
        trigger=cue['trigger']['scene']
        title='片尾曲'
    else:
        op={'NP':('np','NavelPlus'), 'OTA':('ota','后日谈'), 'OTV':('op00','角色介绍') if 'OP00' in key else ('op03','序章'), 'OT':('op1','本篇 · Ⅰ') if 'op1' in key else ('op2','本篇 · Ⅱ')}
        if m['source'] not in op:continue
        role,title=op[m['source']]
        trigger=''
        source={}
    assert role not in films
    assert m['sha256']==digest(target if role=='hiyoko' else DATA/r)
    films[role]=dict(file=r,sha=m['sha256'],key=key,seconds=m['duration_seconds'],title=title,trigger=trigger,use=source.get('use_id',-1))
assert set(roles)<=films.keys()
tracks={}
for fn in sorted((DATA/'presentation-media').glob('*.json')):
    for row in read(fn):
        ref=row.get('reference',{})
        key=ref.get('asset_key') or ref.get('product_asset') or ''
        cmd=str(row.get('native_dependency'))
        if not ('bgm' in key.lower() or 'audio.bgm.start' in cmd or ':bgm[' in str(ref.get('step_id',''))):continue
        path=(row.get('files') or {}).get('main') or ''
        if not path.endswith(('.wav','.ogg')) or not path.startswith('res://media/'):continue
        source,scene=ref['source'],ref['scene']
        label=re.search(r'bgm\d+[a-z]?',key.lower())
        track=tracks.setdefault(path,dict(path=path,visits=[],sources=[],code=label.group().upper() if label else ''))
        if source not in track['sources']:track['sources'].append(source)
        node=source+':'+scene
        if node not in track['visits']:track['visits'].append(node)
music=sorted(tracks.values(),key=lambda v:(not v['code'],v['code'],v['sources'][0],v['path']))
for i,v in enumerate(music):
    if not v['code']:v['code']='Track %03d'%(i+1)
    v['id']='music:'+Path(v['path']).stem
output(OUT/'ending-r12/library.json',dict(photos=index,films=films,music=music))
print(len(films),'films',len(index),'stills',len(music),'music items',collections.Counter(s for v in music for s in v['sources']))
print('library',digest(OUT/'ending-r12/library.json'))
print([(k,v['trigger'],v['use']) for k,v in films.items()])



