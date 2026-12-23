"""项目根 python -X utf8 本脚本。只读。原稿、工程、交付物逐槽对位，参照本篇如已改版只提示。"""
from pathlib import Path
import json,csv,re,hashlib,collections
memo=Path(__file__).resolve().parent
r=memo.parents[1]
out=r/'译稿/otp'
p=Path('临时/全剧情重译资料-20261211-r01')
inp=p/'01_日文原稿/Prelude'
base=p/'02_工程双语与成品对照/项目六源双语/scene_otp.jsonl'
rd=lambda f:f.read_text('utf-8-sig')
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(base)=='e16a164e8c7fe9a355bdff047121d9e0372159775ec73585a7e3b504bef6be63'
allsc={s['script']:s for s in map(json.loads,rd(base).splitlines())}
ix=int(memo.name[-1])
family=f'0{ix-1}_'
sc={k:v for k,v in allsc.items() if k.startswith(family)}
ot={s['script']:s for s in (json.loads(q) for q in rd(base.with_name('scene_ot.jsonl')).splitlines() if '"s'+family in q[:180])}
assert len(sc)==16
def table(f):
 return list(csv.DictReader(rd(f).splitlines(),delimiter='\t'))
def val(k,n):
 return rd(out/(family+k+'.txt')).splitlines()[n-1]
def prefix(t):
 return re.match(r'^(?:<-?\d+>\\?)?',t)[0]
def bare(j):
 return j.removeprefix(prefix(j)).strip().removesuffix('$').strip()
sup={(v['script'],v['id']):v for v in table(memo/'补充.tsv')}
ref={(v['script'],v['id']):v for v in table(r/'总览/前奏诗补充显示32处.tsv') if v['script'] in sc}
assert sup.keys()==ref.keys() and len(sup)=={3:17,4:4}[ix]
meta={(v['script'],v['id'],v['type']):v for v in table(memo/'元数据.tsv')}
stats=collections.Counter()
terms=dict(z.split() for z in """柳木原 柳木原
花水木通り 花水木大街
カケル 翔
ピンフ通り 平胡大道
鳳凰寺カケル 凤凰寺翔
鳳翔 凤翔
鷲介 鹫介
紀奈子 纪奈子
美空学園 美空学院
玉泉 玉泉
日和子 日和子
千歳 千岁
ひよちゃん 小日和
米田 米田
多摩いづみ 多摩泉
アレキサンダー 亚历山大
シュウちゃん 小鹫
ヒノエリ 日野艾莉
えりちゃん 小英里
英里子 英里子
狩男 狩男
アミーゴ 阿米戈
ヴァガヤロ 瓦加亚罗
マスター 老板
タカシ 鹰志
フリファ 弗利奇
うにうに 海胆海胆
メンフリ 男士冻结
世界が平和 愿世界和平
カズ君 阿和君
亜衣ぼん 亚衣宝
亜衣ぽん 小亚衣
エージ 艾七
プラチナ 普纳奇纳
マルチネス 马汀内斯
チケドン 奇肯多
バニィＤ 巴尼Ｄ
コーダイン 科达因
森里 森里
左右田 左右田
ペガサス 佩格萨斯
ギバラ 柳木原
小鳩 小鸠
ホーメイ 霍梅
フレイムバーズ 火烈鸟
ファルコン 法卢空
Ｎ－２Ｂ Ｎ－２Ｂ
ハリー 哈里
モンキホーテ 孟吉可德
モンキホウーテ 孟吉可乌德
亜衣 亚衣
蒼穹女学院 苍穹女子学院
オオトリカケル 大鸟翔
パル 芳春
春恵 春惠
ドラクラ 德拉库拉
和馬 和马
俺様 本大爷""".splitlines())
term_ex={('03_02a',213,'プラチナ')}
segments=table(memo/'联校/连续段.tsv')
diff={(z['OTP场'],int(z['OTP序'])):z for z in table(memo/'联校/异文.tsv')}
assert len(diff)==24
assert len(rd(memo/'联校/03_02b前328独译.txt').splitlines())==328
for k,v in sc.items():
 f=out/(k+'.txt');jp=inp/(k+'.jsonl')
 lines=f.read_text('utf8').splitlines()
 assert f.read_bytes()==('\n'.join(lines)+'\n').encode('utf8')
 assert len(lines)==len(v['lines'])==v['line_count']
 assert len({z['voice'] for z in v['lines'] if z['voice']})==v['voice_count']
 org={z['seq']:z for z in map(json.loads,rd(jp).splitlines()) if z['kind']!='ascii'}
 assert v['title_jp']==v['lines'][0]['jp'] and v['title_variants'][0]['offset']==28 and org[1]['pc']==28
 names=set()
 choices=[z['text_jp'] for z in v['choices']]
 p=[z for z in segments if z['OTP场']==k]
 peer=r/'译稿/ot'/('s'+k+'.txt')
 w=rd(peer).splitlines()
 match=sha(peer)==p[0]['本篇译稿SHA256']
 if not match:print(k,'本篇已换版，检查联校依据')
 assert len(w)==len(ot['s'+k]['lines'])
 pair=[]
 for z in p:
  if not z['OTP起']:continue
  pair.extend((a,a-int(z['OTP起'])+int(z['OT起']),z['日文']) for a in range(int(z['OTP起']),int(z['OTP止'])+1))
 if k in ['03_01a','03_02a']:
  rec=table(memo/'联校'/(k+'.tsv'))
  assert [e['OTP定稿'] for e in rec]==lines
 ctrl=0
 for n,(l,c,y) in enumerate(zip(v['lines'],lines,pair,strict=True),1):
  x=org.pop(l['index']);j=x['jp'].removesuffix('$')
  assert n==l['seq'] and j==l['jp'] and x['voice']==l['voice'] and x['speaker_jp']==l['speaker_jp'] and x['kind']==l['kind'],(k,n,'原位',j,l['jp'])
  assert bool(c.strip())==bool(j.strip())==bool(not l['empty_slot']) and c==c.strip(),(k,n,'空值')
  def lookup(tag,jp,cn):
   z=meta.pop((k,x['id'],tag))
   assert z['jp']==jp and z['cn']==cn and int(z['seq'])==n,(tag,k,n,z)
   stats[tag]+=1
  if n==1:lookup('title',j,c)
  if choices and choices[0]==j:
   lookup('choice',choices.pop(0),c)
  s=x['speaker_jp']
  if s and s not in names:
   names.add(s);lookup('speaker',s,{"太ったハゲ":"胖秃子","ハゲの仲間たち":"秃子的同伙","左にいたレゲエ風":"左边的雷鬼男","右にいたギャル男":"右边的潮男","奥にいたロン毛":"里头的长毛","ロン毛のツレ":"长毛的同伴","小娘":"丫头","監督":"工头","不良Ａ":"不良少年Ａ","不良Ｂ":"不良少年Ｂ","不良Ｃ":"不良少年Ｃ","エージ":"艾七"}.get(s,l['speaker']))
  assert c.count(r'\n')==j.count('\n') and c.count('\\')==2*j.count('\\')+c.count(r'\n'),(k,n,'反斜杠')
  cp=c.replace('\\\\','\\')
  assert re.findall(r'<-?\d+>\\?',cp)==re.findall(r'<-?\d+>\\?',j) and prefix(j)==prefix(cp),(k,n,'前缀')
  ctrl+=bool(prefix(j))
  assert not re.search(r'[「」『』　―─〜]|(?<!…)…(?!…)|(?<!—)—(?!—)|[\r\t\nぁ-ヿ]',c),(k,n,c)
  c.encode('gbk')
  if l['kind']=='dialogue' and bare(j).startswith('「'):
   assert cp.removeprefix(prefix(cp)).startswith('“') and c.endswith('”'),(k,n,c)
  qc=re.sub(r'(?<=[Ａ-Ｚａ-ｚ])’(?=[Ａ-Ｚａ-ｚ ]+)','',c)
  if (k,n)==("03_03g",43):qc=qc.replace("ＢＲＥＡＫＩＮ’","ＢＲＥＡＫＩＮ")
  for a,b in ['“”','‘’','《》','（）']:
   assert qc.count(a)==qc.count(b),(k,n,a,c)
  assert c.count('…')>=j.count('…') and c.count('～')+j.count('～ごらん')>=j.count('～') and re.findall('[！？]{2,}',c)==re.findall('[！？]{2,}',j) and c.count('☆')>=j.count('♪'),(k,n,j,c)
  for src,dst in terms.items():
   if src in j:
    assert dst in c or (k,n,src) in term_ex,(k,n,src,c)
    stats['术语命中']+=1
  i,jj,op=y
  assert n==i
  other=ot['s'+k]['lines'][jj-1]
  assert all(other[a]==l[a] for a in ('kind','voice','speaker_jp'))
  assert (op=='equal')==(bare(j)==bare(other['jp']))
  if (k,n) in diff:
   rec=diff.pop((k,n))
   assert rec['PC']==x['id'] and rec['定稿']==c and rec['声标']==x['voice'] and int(rec['OT序'])==jj
   stats[rec['异文']]+=1
  elif match:
   assert op=='equal' and j==other['jp'] and c==w[jj-1],(k,n,jj)
  if k not in ('03_01a','03_02a') and (k!='03_02b' or n>328):
   stats['续译']+=1
   stats['续译日文相同']+=int(j==other['jp'])
  stats['正文槽']+=1;stats['有声标记']+=bool(x['voice']);stats['空值']+=not bool(c)
  stats['换行']+=j.count('\n');stats['音符']+=j.count('♪');stats['语气补停顿']+=c.count('…')>j.count('…')
 stats['控制前缀']+=ctrl
 assert not choices
 for x in org.values():
  key=(k,x['id']);s=sup.pop(key);u=ref[key]
  assert x['jp'].removesuffix('$').strip()==s['jp']==u['原文'] and s['cn']==u['中文候选'] and not x['voice']
  assert str(x['seq'])==u['原稿序号'] and u['等待PC'] in s['note']
  stats['补充显示']+=1
 print(k,len(lines),sum(bool(z['voice']) for z in v['lines']),ctrl,max(map(len,lines)),sha(f))
assert not sup and not meta and stats['正文槽']=={3:2511,4:2925}[ix]
assert stats['choice']=={3:5,4:4}[ix]
print(stats)
frozen=memo/(memo.name+'-r01.tsv')
if frozen.exists():
 runs=table(frozen)
 assert {x['script'] for x in runs}==set(sc) and len(runs)==len(sc)
 for x in runs:
  k=x['script']
  assert x['原稿SHA256']==sha(inp/(k+'.jsonl')) and x['译稿SHA256']==sha(out/(k+'.txt'))
  assert x['title_jp']==sc[k]['title_jp'] and x['title_cn候选']==val(k[3:],1)
  assert x['首槽原位']==next(t['id'] for t in map(json.loads,rd(inp/(k+'.jsonl')).splitlines()) if t['kind']!='ascii')
 print('冻结译稿回读通过')
refs=memo/'材料与依据-r01.tsv'
if refs.exists():
 for x in table(refs):
  if x['类别']=='说明':assert x['SHA256']==sha(Path(x['路径'])),x
 print('说明与联校回读通过')


assert not diff and stats['续译']==2150 and stats['续译日文相同']==2142
assert stats['前缀异文']==5 and stats['日文异文']==11 and stats['控制前缀']==27 and stats['音符']==15
assert '铂金色' in val('02a',213)
assert all('你谁啊' in val('01a',n) for n in (4,7,23,42)) and val('02b',431).endswith('你谁啊？')
assert all(w in val('02a',i) for i,w in [(24,'麻取'),(25,'名取'),(26,'缉毒搜查官'),(44,'工地'),(64,'等……'),(218,'凤，翔'),(221,'大鸟翔'),(226,'小鱼'),(260,'瓦加亚罗'),(266,'××××'),(388,'阿米戈'),(392,'法卢空')])
assert val('02b',196)==val('02b',404)
assert '柳木原！火烈！鸟——！' in val('02b',94) and val('03g',110).endswith(val('02b',94))
assert all(w in val('02b',i) for i,w in [(8,'底鼓'),(13,'果阿迷幻舞曲'),(48,'八十'),(49,'２０×３'),(103,'入Ｍ'),(104,'入梅'),(176,'＜约定＞'),(218,'阿和君'),(232,'本大爷'),(263,'嗷——！？'),(292,'叫巴尼君超音速秒杀'),(376,'千岁鹫介')])
assert val('02a',330).startswith('<16>') and not val('02a',340).startswith('<')
assert all(val('03g',n).startswith('<12>\\\\') for n in range(174,177))
assert val('03k',11)=='<10>“鸣！”' and '霍梅……该说是鸣' in val('03k',19)
assert all(w in val('03a',i) for i,w in [(117,'ＦＵＴＵＲＥ'),(129,'倒数第三任'),(190,'德拉，德拉库拉的德拉'),(192,'欧陆舞曲'),(249,'空桶')])
assert '紧身裙' not in val('03a',192) and '正经答复' in val('03b',155) and '小亚衣' in val('03e',54)
assert val('03d',1)=='把人推开也是一种温柔' and val('03d',1) in val('03d',88)
assert all(w in val('03d',i) for i,w in [(84,'红背蜘蛛'),(98,'孟吉可乌德'),(99,'孟吉可德'),(126,'乌'),(157,'霍梅'),(161,'姓凤，名鸣')])
assert all(w in val('03h',i) for i,w in [(101,'禁止步行'),(102,'不～行'),(128,'钥匙挂在心口'),(150,'小子'),(151,'和尚')])
assert all(w in val('03i',i) for i,w in [(9,'淡紫色'),(148,'黑乎乎的人'),(150,'一身黑'),(153,'黑皮肤'),(265,'死亡激流金属'),(307,'成田工务店接单')])
assert val('03i',19).count('２３厘米')==3 and val('03e',328)=='“愿世界和平。”' and val('03k',61)==val('02a',155)=='愿世界和平。'
print('删变、姓名、分支前后及回扣通过')
