from pathlib import Path
import hashlib, json
from collections import Counter
import numpy as np
from PIL import Image

ROOT=Path.cwd()
PROJECT=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原'
NP=PROJECT/'资源组/剧本/Godot正式剧本/逐场演出/NP'
OUT=NP/'明日香后段原录同步脸-r01'
FINAL=PROJECT/'资源组/游戏资源库/五源定稿候选/r05'
MEDIA=PROJECT/'资源组/游戏资源库/原始媒体'
VIS=ROOT/'临时/FIVE-SEM-20261128-godot-cues/np-route-visual-index-r01'
FACE=(0,416,320,720)
REC='dd9de862806b1631fc892b454fd2c6c4552d343317e25c7d82d6d244629ca985'
TARGET={'a04_a4','a05_b1','a06_a0','a06_b4'}
ROUTE=['a01_a0','a01_b0','a01_c0','a02_a0','a02_b0','a03_a0','a03_b0','a04_a0','a04_a4','a04_b0','a05_a0','a05_d0','a05_b0','a05_b1','a06_a0','a06_b4','a06_c0']

def jread(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def jlread(p): return [json.loads(x) for x in p.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
def shab(b): return hashlib.sha256(b).hexdigest()
def shaf(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def dumpjl(p,rows): p.write_text(''.join(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n' for x in rows),encoding='utf-8')

OUT.mkdir(parents=True,exist_ok=True)
uses=[x for x in jlread(NP/'np-r04-动态同步脸/动态同步脸原位条件.jsonl') if x['scene'].split(':')[-1] in TARGET]
regrows=jlread(NP/'np-r04-动态同步脸/动态同步脸原始登记.jsonl')
regby={x['original_face_request'].lower():x for x in regrows}
scripts=jlread(PROJECT/'资源组/剧本/scene_np.jsonl')
scriptby={x['scene_id']:x for x in scripts}
align=jlread(NP/'np-r03-素材对位/NP素材对位-r02.jsonl')
manifest=jlread(MEDIA/'manifest-NP.jsonl')
manifestby={x['name'].lower():x for x in manifest if x.get('kind')=='image' and x.get('name')}

line_rows=[]
for u in uses:
 sid=u['scene'].split(':')[-1]
 original=jread(NP/f'np-r02/各场/{sid}.json')
 found=[s for s in original['sites'] if s.get('site',{}).get('CODE')==u['site']['CODE'] and u['use_id'] in s.get('resource_use_ids',[])]
 if len(found)!=1: raise RuntimeError(f'no unique r02 site for {sid}/{u["use_id"]}')
 site=found[0]; ref=site['line_ref']
 line=next(x for x in scriptby['np_'+sid]['lines'] if x['seq']==ref['seq'])
 reg=next((r for r in regrows if any(z.get('registered_speaker_sha256')==u.get('registered_speaker_sha256') for z in r.get('explicit_registrations',[]))),None)
 line_rows.append({
  'recording_id':'N03-route','recording_sha256':REC,'scene_id':sid,'scene_member':u['scene'],
  'coordinate':u['site']['coordinate'],'CODE':u['site']['CODE'],'FILE':u['site']['FILE'],'use_id':u['use_id'],
  'r04_body_seq':u['body_seq'],'np_r02_line_seq':ref['seq'],'line_seq_matches':u['body_seq']==ref['seq'],
  'r04_registered_speaker_sha256':u.get('registered_speaker_sha256'),
  'r04_registered_name_from_registry':reg['explicit_registrations'][0]['original_speaker'] if reg else None,
  'original_nameplate_from_np_r02':ref.get('original_speaker',''),
  'original_window_text_kind':ref.get('original_window_text_kind'),'r02_director_note':site.get('director'),
  'jp':line['jp'],'jp_sha256':shab(line['jp'].encode('utf-8')),'jp_sha256_matches_np_r02':shab(line['jp'].encode('utf-8'))==ref.get('jp_sha256'),
  'cn':line.get('cn',''),'voice_id':line.get('voice',''),'scene_np_speaker_jp':line.get('speaker_jp',''),
  'scene_np_speaker_matches_original_nameplate':(line.get('speaker_jp','') or '')==(ref.get('original_speaker','') or ''),
  'same_block_binding_evidence_raw':u.get('same_block_binding_evidence'),
  'lexically_prior_candidates_raw':u.get('lexically_prior_matching_additions_in_scene',[]),
  'condition':u.get('condition'),'required_context':u.get('required_context'),
  'active_binding_claim':'not established by registration or pixel similarity'
 })
line_rows.sort(key=lambda x:(ROUTE.index(x['scene_id']),x['r04_body_seq']))
dumpjl(OUT/'后段动态脸逐UseID原位对照.jsonl',line_rows)

# Map unique draw-producer aliases to exact registered originals and unified r05 face IDs.
aliases={p['source_bustshot'].lower() for r in regrows for p in r.get('selected_story_draw_producers',[]) if p.get('source_bustshot')}
candidates=[]; templates=[]
for alias in sorted(aliases):
 reg=regby.get(alias); m=manifestby.get(alias)
 if not reg or not m: continue
 for ri,z in enumerate(reg.get('explicit_registrations',[])):
  speaker=z.get('original_speaker','')
  if speaker not in {'明日香','日和子'}: continue
  matches=[x for x in align if x.get('asset_key')==m['asset_key'] and x.get('role')=='synchronized_face_crop' and x.get('library_selection')=='selected_original']
  a=matches[0] if matches else None; part=a.get('parts',[{}])[0] if a else {}
  src=MEDIA/m['path']; final=FINAL/part['path'] if a else None
  row={'alias':alias,'registered_speaker':speaker,
   'producer_scenes':sorted({p.get('scene','').split(':')[-1] for rr in regrows if rr['original_face_request'].lower()==alias for p in rr.get('selected_story_draw_producers',[]) if p.get('source_bustshot','').lower()==alias}),
   'original_archive':reg['source_asset']['archive'],'original_member':reg['source_asset']['original_member'],'original_member_index':reg['source_asset']['member_index'],
   'original_raw_sha256':reg['source_asset']['raw_sha256'],'normalized_source_png':str(src.relative_to(ROOT)),
   'normalized_source_file_sha256':m['sha256'],'source_rgba8_sha256':m.get('rgba8_sha256'),'registered_crop_xywh':z.get('crop_xywh'),
   'final_mapping_status':'mapped_selected_original' if a else 'no_selected_original_face_row',
   'final_canonical_id':a.get('canonical_id') if a else None,'final_object_path':str(final.relative_to(ROOT)) if final else None,
   'final_object_file_sha256':part.get('sha256') if a else None,'registration_index':ri}
  if a:
   if not src.is_file() or not final.is_file(): raise FileNotFoundError((src,final))
   si=Image.open(src).convert('RGBA'); fi=Image.open(final).convert('RGBA')
   srgba=shab(si.tobytes()); frgba=shab(fi.tobytes())
   row.update({'source_file_sha_matches_manifest':shaf(src)==m['sha256'],'final_file_sha_matches_alignment':shaf(final)==part['sha256'],
               'source_and_final_rgba8_equal':si.size==fi.size and srgba==frgba and srgba==a['canonical_id'].rsplit('-',1)[-1]})
   crop=z.get('crop_xywh')
   if crop and si.size==(1280,720):
    x,y,w,h=crop; tmpl=si.crop((x,y,x+w,y+h)).resize((320,304),Image.Resampling.BICUBIC)
    templates.append({'alias':alias,'speaker':speaker,'canonical_id':a['canonical_id'],'image':np.asarray(tmpl,dtype=np.uint8)})
  candidates.append(row)
dumpjl(OUT/'候选源Png登记裁框与定稿资产.jsonl',candidates)

frame_specs=[
 ('A04_A4_seq12',75.0,VIS/'frames/t0075.0_A04-A4-unique.png','A04_A4:12','明日香','鼻眼镜CG；左下头像框未见动态脸立绘，CG中明日香面孔属于另一构图。'),
 ('A04_A4_seq20',90.0,VIS/'frames/t0090.0_A04-A4-followup.png','A04_A4:20','明日香','同一鼻眼镜CG；左下头像框未见动态脸立绘。'),
 ('A05_B1_seq33',1145.0,VIS/'frames/t1145.0_B1-anchor.png','A05_B1:33','','旁白，无姓名牌；CG面孔未落入左下头像框。'),
 ('A05_B1_seq188',1500.0,VIS/'frames/t1500.0_B1-late.png','A05_B1:188','明日香','姓名牌明日香；左下头像框未见动态脸立绘。'),
 ('A06_A0_seq2',1575.0,VIS/'frames/t1575.0_A06-A0.png','A06_A0:2',None,'路线锚点，不用于给本场UseID指定姓名；左下头像框未见动态脸立绘。'),
 ('A06_A0_seq16',1605.0,VIS/'frames/t1605.0_A06-A0-grayscale.png','A06_A0:16',None,'黑白走廊；左下头像框未见动态脸立绘。'),
 ('A06_A0_seq32_pts1638',1638.0,OUT/'frames/np-route-01638.0s.png','A06_A0:32','','旁白样本；左下头像框未见动态脸立绘。'),
 ('A06_A0_seq33',1640.0,VIS/'frames/t1640.0_A06-A0-late.png','A06_A0:33','鷹志','姓名牌鹰志；不是本场两个动态UseID的直接台词帧。'),
 ('A06_A0_seq34_pts1642',1642.0,OUT/'frames/np-route-01642.0s.png','A06_A0:34','鷹志','原片姓名牌鹰志，实际日文行与原位页 A06_A0 行34 对上。'),
 ('A06_B4_seq2',1650.0,VIS/'frames/t1650.0_A06-B4.png','A06_B4:2','鷹志','B4初段；左下头像框未见动态脸立绘。'),
 ('A06_B4_seq3_pts1651',1651.0,OUT/'frames/np-route-01651.0s.png','A06_B4:3','','开门旁白行未见姓名牌/动态脸立绘。'),
 ('A06_B4_seq3_pts1652',1652.0,OUT/'frames/np-route-01652.0s.png','A06_B4:3','','开门旁白正文；头像框空。'),
 ('A06_B4_transition_pts1653',1653.0,OUT/'frames/np-route-01653.0s.png','A06_B4:3','','白闪转场帧，不用于给任何动态UseID分配脸。'),
 ('A06_B4_seq11_pts1654',1654.0,OUT/'frames/np-route-01654.0s.png','A06_B4:11','','PTS1654.000为第11行叙述礼物CG，姓名牌空。'),
 ('A06_B4_seq11_pts1664_5',1664.5,OUT/'frames/np-route-01664.5s.png','A06_B4:11','','同一叙述CG，左下仍未见同步头像。'),
 ('A06_B4_seq11',1665.0,VIS/'frames/t1665.0_A06-B4-CG.png','A06_B4:11','','同一叙述和礼物CG；无动态头像框控制帧。'),
]
score_rows=[]
for sid,t,path,line,name,note in frame_specs:
 if not path.is_file(): raise FileNotFoundError(path)
 observed=np.asarray(Image.open(path).convert('RGB').crop(FACE),dtype=np.int16)
 scored=[]
 for tmpl in templates:
  rgba=tmpl['image']; mask=rgba[:,:,3]>=250
  if int(mask.sum())<1000: continue
  mae=float(np.abs(rgba[:,:,:3].astype(np.int16)-observed)[mask].mean())
  scored.append({'alias':tmpl['alias'],'speaker':tmpl['speaker'],'canonical_id':tmpl['canonical_id'],'opaque_pixel_count':int(mask.sum()),'mae_rgb_opaque':round(mae,4)})
 scored.sort(key=lambda z:z['mae_rgb_opaque'])
 score_rows.append({'sample_id':sid,'recording_id':'N03-route','recording_sha256':REC,'media_offset_s':t,
  'source_frame':str(path.relative_to(ROOT)),'source_frame_sha256':shaf(path),'screen_roi_xywh':[0,416,320,304],
  'observed_nameplate':name,'observed_anchor':line,'manual_visual_review':note,
  'best_asuka_candidates_by_mae':[x for x in scored if x['speaker']=='明日香'][:5],
  'best_hiyoko_controls_by_mae':[x for x in scored if x['speaker']=='日和子'][:3],
  'all_scores_are_rankings_only':True,'active_original_binding_claim':False})
dumpjl(OUT/'原片头像区候选像素筛查.jsonl',score_rows)

r12=jread(NP/'np-r12-明日香路线实录/同源路线映射.json')
r12b4=next(x for x in r12['timeline'] if x.get('id')=='a06-b4')
b4doc=jread(NP/'np-r02/各场/a06_b4.json')
seq11=next(x for x in b4doc['sites'] if x.get('site',{}).get('CODE')==1696)
seq5=next(x for x in line_rows if x['scene_id']=='a06_b4' and x['r04_body_seq']==5)
seq8=next(x for x in line_rows if x['scene_id']=='a06_b4' and x['r04_body_seq']==8)
pts={'recording_id':'N03-route','recording_path':'临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/np-v101-original/natural-03-asuka-ending-02/recordings/2026-11-28 20-26-22.mkv',
 'recording_sha256_sealed_r12':REC,'r12_timeline_entry_id':r12b4['id'],'r12_samples_s':r12b4['samples_s'],'r12_visible_anchors':r12b4['visible_anchors'],
 'pairing_note':'r12列出样本时点和锚点数组；本记录不将数组擅自解释为逐项配对。',
 'direct_sample':{'file':'frames/np-route-01654.0s.png','requested_media_offset_s':1654.0,'ffmpeg_copyts_pts_time':1654.0,'stream_time_base':'1/1000','stream_pts':1654000,
  'frame_sha256':shaf(OUT/'frames/np-route-01654.0s.png'),'observed_original_line':'A06_B4 seq11','observed_japanese':'そしたらそのうち小鳩が降りてきて、渡来さんを見て、泣いた。',
  'np_r02_CODE':seq11['site']['CODE'],'np_r02_FILE':seq11['site']['FILE'],'np_r02_nameplate':seq11.get('line_ref',{}).get('original_speaker',''),
  'dynamic_use_seq5':{'use_id':seq5['use_id'],'CODE':seq5['CODE'],'FILE':seq5['FILE'],'jp':seq5['jp'],'original_nameplate':seq5['original_nameplate_from_np_r02']},
  'dynamic_use_seq8':{'use_id':seq8['use_id'],'CODE':seq8['CODE'],'FILE':seq8['FILE'],'jp':seq8['jp'],'original_nameplate':seq8['original_nameplate_from_np_r02']},
  'finding':'PTS1654.000直接画面是seq11叙述CG且无姓名牌；不以此帧为seq5/8选择脸证据。原r12保留。'}}
(OUT/'1654媒体PTS与r12锚点差异.json').write_text(json.dumps(pts,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

mismatch=Counter(x['scene_id'] for x in line_rows if not x['scene_np_speaker_matches_original_nameplate'])
summary={'schema':'np-original-dynamic-face-evidence/1','recording_id':'N03-route','recording_sha256':REC,
 'scope':{'scene_use_counts':dict(Counter(x['scene_id'] for x in line_rows)),'dynamic_use_count':len(line_rows),
  'scene_np_name_mismatches':sum(not x['scene_np_speaker_matches_original_nameplate'] for x in line_rows),
  'scene_np_name_mismatches_by_scene':dict(mismatch),'all_japanese_text_hashes_match_np_r02':all(x['jp_sha256_matches_np_r02'] for x in line_rows),'route_scenes':ROUTE},
 'face_screen_geometry':{'xywh':[0,416,320,304],'source_crop_xywh':[480,0,400,380],'resize':[320,304]},
 'candidate_assets':{'count':len(candidates),'mapped_selected_original_count':sum(x['final_mapping_status']=='mapped_selected_original' for x in candidates),
  'unmapped_aliases':sorted({x['alias'] for x in candidates if x['final_mapping_status']!='mapped_selected_original'}),'library':'五源定稿候选/r05'},
 'r04_actual_original_selection_observed':jread(NP/'np-r04-动态同步脸/动态同步脸复核.json').get('actual_original_selection_observed'),
 'visual_samples':[x['sample_id'] for x in score_rows],
 'runtime_state_limit':'r04要求scrmsg调用scrgrp4时原状态；本批未观察原引擎内部活动脸表，注册候选/像素近邻不等于活动绑定。'}
(OUT/'复算摘要.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
