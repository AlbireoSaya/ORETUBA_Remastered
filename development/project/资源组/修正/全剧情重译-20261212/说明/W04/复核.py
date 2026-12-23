"""在 Galgame 根运行 python -X utf8 <本文件>。仅做 W04 静态复核，默认不改任何文件。"""
from pathlib import Path
from hashlib import sha256
import json, re, difflib, csv, sys, io

D = Path(__file__).resolve().parent
P = D.parents[1]
T = P/'译稿/ot'
Z = Path('临时/全剧情重译资料-20261211-r01')
base = Z/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
b = P.parents[2]
keys = tuple(x['script'] for x in map(json.loads,base.read_text("utf-8-sig").splitlines()) if x['script'].startswith('s02_'))[52:]
files=[base,P/'01_余稿执行方案.md',P/'00_重译工作说明.md',b/'交接/2026-12-11_重制版剧情翻译整改交接.md']
files += [d/n for d in (Path('.zcode/skills/galgame-translation'),b/'作品skill',Z/'03_参考文档/翻译规范/OT',) for n in ('SKILL.md','术语表.md')]
def rd(f):return f.read_text('utf-8-sig')
def js(f):return [json.loads(x) for x in rd(f).splitlines()]
def sha(f):return sha256(f.read_bytes()).hexdigest()
def encode(t):return t.replace('\\','\\\\').replace('\n','\\n')
def norm(x):return x['jp'].strip().removesuffix('$')
def cnread(f):
 a=f.read_bytes().decode('utf8')
 assert '\r' not in a and a.endswith('\n') and not a.startswith('\ufeff')
 return a[:-1].split('\n')
names={'水がめ':'水瓶','水':'水','ウェイトレス':'女服务员','鷲介':'鹫介','カケル':'翔','いづみ':'泉','日和子':'日和子','いづみ？':'泉？','男性編集者':'男编辑','優':'优','紀奈子':'纪奈子','英里子':'英里子','狩男':'狩男','鷲介＆英里子':'鹫介＆英里子'}
names.update({'小鳩':'小鸠','野良犬':'野狗','声':'声音','鷲介＆日和子':'鹫介＆日和子'})
names.update({'男子スタッフ':'男员工','鷲介＆紀奈子':'鹫介＆纪奈子','赤ん坊':'小宝宝','男子Ａ':'男生Ａ','男子Ｂ':'男生Ｂ','男子Ｃ':'男生Ｃ','美空学園男子Ａ':'美空学院男生Ａ','美空学園男子Ｂ':'美空学院男生Ｂ','女性客':'女客人','英里子＆紀奈子':'英里子＆纪奈子','子供':'小孩','駅アナウンス':'车站广播','背後からの声':'身后的声音','帽子の男':'戴帽子的男人','工藤':'工藤','子供の母親':'孩子的妈妈'})
names.update({'いかつい黒人':'一脸凶相的黑人','アニメ声の女':'一口动画腔的女人','アレキサンドリア':'亚历山德里亚','クレープ屋の女性':'可丽饼摊的女人','チケドン':'奇肯多','ドリブラック':'多利布莱克','ドリホワイト':'多利怀特','バニィＤ':'巴尼Ｄ','ブルボンヌ冴子':'布露波卢冴子','三澤':'三泽','女子Ａ':'女生Ａ','女性アナウンス':'女声广播','女性作家':'女作家','女性編集者':'女编辑','小鳥シケル':'小鸟潮','山科':'山科','怪人カルベカロン':'怪人卡尔贝卡隆','新人編集者':'新人编辑','明日香':'明日香','沢井':'泽井','演技口調の男':'说话像在演戏的男人','男性客':'男客人','翔':'翔','軽部鷲介':'轻部鹫介','長井':'长井','鷹志':'鹰志','ＬＲ２００１':'ＬＲ２００１'})
cn={k:cnread(T/(k+'.txt')) for k in keys}
lines={x['script']:x for x in js(base) if x['script'] in keys}
assert tuple(lines)==keys
report=['script\tslots\traw\tascii_excluded\textra\tvoices\tctrl\tjp_breaks\totp_match\totp_total\tsha256']
supp=[['source','script','id','jp','cn','note']]
meta=[['source','script','seq','id','type','jp','cn','note']]
grp=[]
for k in keys:
 f=Z/'01_日文原稿/OT'/(k+'.jsonl')
 fp=Z/'01_日文原稿/Prelude'/(k[1:]+'.jsonl')
 assert not fp.exists()
 files.append(f)
 r=js(f); pre=[]; L=lines[k]['lines']; V=cn[k]
 ids={(a['lineno'],a['index']):a for a in L}
 assert len(ids)==len(L)==len(V)==lines[k]['line_count']
 n=[];sp=set();extra=[];ctrl=0;jpbreak=0
 for row in r:
  idx=(row['seq'],row['index'])
  if idx not in ids:
   if row['kind']=='ascii':continue
   ex = norm(row).replace('　','')
   assert ex in ('…………。',r'<10>\！！！？'),(k,ex)
   supp.append(['ot',k,row['id'],row['jp'],encode(ex),f"在 seq {len(n)} 后。"+('独立惊叹，保留字号。' if '<10>' in ex else '独立停顿。')])
   extra.append(row['pc']);continue
  a=ids[idx]; v=V[a['seq']-1];j=a['jp'];n.append(a['seq'])
  assert a['seq']==len(n)
  assert j==row['jp'].removesuffix('$') and row['speaker_jp']==a['speaker_jp'] and row['voice']==a['voice']
  vv=v
  if '　' in vv:
   assert (k[4:],n[-1]) in [('11a',115),('12a',109),('13a',301),('13c',156),('14e',1),('14e',561),('14f',84),('14f',87),('16a',68)]
   vv=vv.replace('　','')
  assert '花水木大道' not in v and '风见丘' not in v
  assert v and v==v.strip() and not a['empty_slot'] and not re.search(r'[\t　「」『』ぁ-ヿ.,!?;:]|(?<!…)…(?!…)|(?<!—)—(?!—)|\\(?![n\\])(?<!\\\\)',vv), (k,n[-1],v)
  x=v.replace('\\\\','\\').replace('\\n','\n')
  assert re.findall(r'<-?\d+>\\?',j)==re.findall(r'<-?\d+>\\?',x) and j.count('\\')==x.count('\\') and j.count('\n')==x.count('\n')
  ctrl+=len(re.findall(r'<-?\d+>',j));jpbreak+=j.count('\n')
  for z in ('☆','♪','×'):assert j.count(z)==v.count(z)
  pos=k[4:],n[-1]
  book=int(pos in [('16a',68),('16a',70)])
  addq=int(pos==('14f',96))
  swap=int(pos in [('14e',139),('14e',164)])
  extra_titles={'10b':[24,238],'10c':[63,82,164],'10d1':[31],'10d3':[8,19,20],'10e':[92,99],'10f':[2,119,212,261,297],'11a':[23,93],'11b':[26],'11c':[58,72,117,118],'12c':[64,106],'13a':[94,96,98,99],'14a':[83],'14b':[25,162],'14d':[24],'14f':[34]}
  addtitle=int(n[-1] in extra_titles.get(k[4:],[]))+j.count('≪')+int(pos in [('11a',93),('13a',94)])
  assert j.count('「')-book+addq-swap+(0 if '「' in j else j.count('“'))==v.count('“')==v.count('”'), (k,n[-1],j,v)
  assert j.count('『')+(j.count('“') if '「' in j else 0)+book+addtitle+swap==v.count('‘')+v.count('《'),(k,n[-1],j,v)
  assert v.count('‘')==v.count('’') and v.count('《')==v.count('》') and v.count('（')==v.count('）')
  if '『' in j:assert v.count('‘')+v.count('《')>=j.count('『')
  for z,h in {'アレックス２':'亚历克斯２','アレックス３':'亚历克斯３','工藤さん':'工藤先生','えーりん':'英铃','ヨーゼフ':'约瑟夫','オートリカケル':'凤翔','ほほえみインサイド':'微笑内侧','米寿':'米寿','細川玉木':'细川玉木','柳木原フレイムバーズ':'柳木原火烈鸟','玉泉トレーナー':'玉泉教官','日和子さん':'日和子小姐','えりちゃん':'小英里','ひよちゃん':'小日和','千歳くん':'千岁君','トレーナー':'教官',"イーグル":"伊库鲁尔","ガルーダ":"伽鲁炟","伽楼羅":"迦楼罗","パル":"芳春","ブルボンヌ冴子":"布露波卢冴子","ギバラ":"柳木原","花水木通り":"花水木大街","風見ヶ丘":"风见之丘","アルバトロス":"信天翁大厦","ソラ学":"美空学院","ソラガク":"美空学院","蒼穹女学院":"苍穹女子学院","奈落":"奈落","フェニックス":"菲尼克斯","マルチネス":"马汀内斯","ネカフェ":"网吧","グレタガルド":"格雷塔迦露德","アレキサンダー":"亚历山大","フリッキー５":"弗利奇５","祥玄社":"祥玄社","ピンフ通り":"平胡大道","ＹＦＢ":"ＹＦＢ","カラオケ":"卡拉ＯＫ","不良":"不良","美空学園":"美空学院","羽田邸":"羽田家","鳳翔":"凤翔","鳳凰寺カケル":"凤凰寺翔","ヨッくん":"小约","羽田君":"羽田君",'グレタガルド':'格雷塔迦露德','アレキサンダー':'亚历山大','フリッキー５':'弗利奇５','メンズフリーズ':'男士冻结','米田さん':'米田小姐','シュウちゃん':'小鹫','カケルくん':'翔君','たまひよ':'玉日和','ほほえみジェノサイド':'微笑屠杀','千歳さん':'千岁先生','紀奈子さん':'纪奈子同学','英里子さん':'英里子同学','マスター':'老板','鷲介':'鹫介','英里子':'英里子','翔':'翔','カケル':'翔','ギャル':'辣妹','先生':'老师','千歳':'千岁','日和子':'日和子','店長':'店长','玉泉':'玉泉','軽部':'轻部','米田':'米田','紀奈子':'纪奈子','望月':'望月','鳳凰寺':'凤凰寺'}.items():
   alt={('11a',41,'翔'):'健步如飞',('11c',25,'細川玉木'):'小玉木',('12c',116,'紀奈子さん'):'纪奈子小姐',('13a',203,'日和子'):'小日和',('14c',19,'パル'):'帕玛森'}
   h=alt.get((k[4:],n[-1],z),h)
   
   assert z not in j or h in v, (k,n[-1],z,h,v)
  if len(n)==1:
   assert j==lines[k]['title_jp']
   meta.append(['ot',k,1,row['id'],'title',j,v,'标题变体与正文同槽，不增显示。'])
  if row['choice_group_size']:
   meta.append(['ot',k,len(n),row['id'],'choice',j,v,'原稿选择串，同时在工程 lines 和 choices 中。未验跳转。'])
  if a['speaker_jp'] not in sp and a['speaker_jp']:
   q=a['speaker_jp'];sp.add(q)
   meta.append(['ot',k,len(n),row['id'],'speaker',q,names[q],'本场该名框首现。'])
 assert n==list(range(1,len(V)+1))
 assert extra=={'s02_10f':[13676],'s02_12a':[9184,17968],'s02_12c':[21756]}.get(k,[])
 a0=[norm(q) for q in r if q['kind']!='ascii'];a1=[norm(q) for q in pre if q['kind']!='ascii']
 m=difflib.SequenceMatcher(None,a0,a1,autojunk=False)
 hits=sum(x.size for x in m.get_matching_blocks())
 report.append('\t'.join(map(str,[k,len(n),len(r),len(r)-len(n)-len(extra),len(extra),sum(bool(y['voice']) for y in L),ctrl,jpbreak,hits,len(a1),sha(T/(k+'.txt'))])))
assert len(supp)==5 and sum(map(len,cn.values()))==6235
def get(i,n):return cn[keys[i]][n-1]
for i,n,phr in [(0,34,'哆啊银空·凯噜梅西'),(3,164,'《米寿》'),(8,341,'《永远都是棱镜》'),(11,25,'小玉木'),(13,190,'１０×１０×１０☆πＲ'),(13,206,'微兔'),(16,204,'乳沟里的单肩包'),(18,156,'柳木原之姨'),(23,195,'玉容失色'),(24,96,'日禾子'),(26,520,'玉泉主义'),(27,31,'机会'),(28,25,'小鸟潮'),(28,360,'烂努孔'),(29,89,'小鹫'),(29,106,'这就是我的玉泉主义'),(30,27,'人生可真是个好东西')]:
 assert phr in get(i,n),(i,n,phr,get(i,n))
assert get(24,84)==get(24,87)
def write_or_check(name,text):
 f=D/name
 if '--freeze' in sys.argv and not f.exists():
  with f.open('x',encoding='utf8',newline='\n') as h:h.write(text)
 assert rd(f)==text,(f,'mismatch')
for name,rows in [('补充.tsv',supp),('元数据.tsv',meta)]:
 ob=io.StringIO()
 csv.writer(ob,delimiter='\t',lineterminator='\n').writerows(rows)
 write_or_check(name,ob.getvalue())
write_or_check('自验.tsv','\n'.join(report)+'\n')
write_or_check('输入.sha256',''.join(sha(f)+'  '+str(f.resolve().relative_to(Path.cwd()))+'\n' for f in files))
print('\n'.join(report))
print('W04 6235 slots / 4 extras /',len(meta)-1,'metadata rows checked')
