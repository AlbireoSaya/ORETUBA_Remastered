"""项目根执行 python -X utf8 本脚本。只读，核 P02，并回查 P01 共用声音与 PSV 美咲篇的日文。"""
from pathlib import Path
import hashlib, re, json, csv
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
sc={k:v for k,v in allsc.items() if not k.startswith(('p01','p02','02_','03_'))}
assert len(sc)==18
def table(f):
 return list(csv.DictReader(rd(f).splitlines(),delimiter='\t'))
def val(k,n):
 return rd(out/(k+'.txt')).splitlines()[n-1]
def prefix(t):
 return re.match(r'^(?:<-?\d+>\\?)?',t)[0]
sup={(v['script'],v['id']):v for v in table(memo/'补充.tsv')}
ref={(v['script'],v['id']):v for v in table(r/'总览/前奏诗补充显示32处.tsv') if v['script'] in sc}
assert sup.keys()==ref.keys() and len(sup)==6
fonts={('gameinit','PC:3600:0'):'ＭＳ ゴシック',('gameinit','PC:3944:0'):'ＭＳ ゴシック',('gameinit','PC:4232:0'):'ＭＳ Ｐゴシック'}
common={}; counts=[0]*10
terms='''学級委員 班长
紀奈子さん 纪奈子同学
米田さん 米田小姐
学ラン 学生制服
学食 食堂
昇降口 门厅
ソラガク 美空学院
エントランスロビー 门厅大堂
シュウちゃん 小鹫
えりちゃん 小英里
タマちゃん 小玉
リンダ 琳达
ひよちゃん 小日和
マスター 老板
天神大 天神大学
カズ君 阿和君
亜衣ぼん 亚衣宝
島袋 岛袋
軽部っち 轻部哥
ヒゲ 胡子
パル 芳春
ギバラ 柳木原
小鳩 小鸠
鳳君 凤君
カケル 翔
玉泉 玉泉
美咲 美咲
細川 细川
鷲介 鹫介
美空学園 美空学院
満夜 满夜
羽田 羽田
渡来さん 渡来同学
高内 高内
亜衣 亚衣
狩男 狩男
春恵 春惠
和馬 和马
軽部 轻部
プラチナ 普纳奇纳
チケドン 奇肯多
紀奈子 纪奈子
英里子 英里子
アレキサンダー 亚历山大
ポンちゃん 小椪柑
シトラス 西特拉斯
ミネオラ 米内奥拉
アオ女 苍女
蒼穹女学院 苍穹女子学院
ロス 洛城
ロサンゼルス 洛杉矶
鳳翔 凤翔
ブルオラ 布鲁奥拉
マルチネス 马汀内斯
藤城穂乃香 藤城穗乃香
蛎崎うに 蛎崎海胆
ささやきマテリアル 低语材料
ほほえみインサイド 微笑内侧
押忍 押忍
夜露死苦 夜露死苦
多摩いづみ 多摩泉
紀奈子ちゃん 小纪奈子
ソラガク 美空学院
うーん 唔～
スロット 存档位
クイックセーブ 快速保存
クイックロード 快速读取'''.splitlines()
terms=dict(z.split() for z in terms)
for k,v in allsc.items():
 if not k.startswith(('p01','p02')): continue
 for l,c in zip(v['lines'],rd(out/(k+'.txt')).splitlines(),strict=True):
  if l['voice']: common.setdefault(l['voice'],[]).append((k,l['seq'],l['jp'],c))
for k,v in sc.items():
 f=out/(k+'.txt');jp=inp/(k+'.jsonl')
 lines=f.read_text('utf8').splitlines()
 assert f.read_bytes()==('\n'.join(lines)+'\n').encode('utf8')
 assert len(lines)==len(v['lines'])==v['line_count']
 assert len({z['voice'] for z in v['lines'] if z['voice']})==v['voice_count']
 org={z['seq']:z for z in map(json.loads,rd(jp).splitlines()) if z['kind']!='ascii'}
 assert not v['choices']
 if v['title_jp']:
  assert v['title_jp']==v['lines'][0]['jp'] and v['title_variants'][0]['offset']==28 and org[1]['pc']==28
  counts[4]+=1
 if k.startswith('p03'):
  psv=list(map(json.loads,rd(inp.parent/'OTV'/(k.upper()+'.jsonl')).splitlines()))
  for l,z in zip(v['lines'][1:],psv,strict=True):
   assert l['jp'].removeprefix(prefix(l['jp']))==z['jp'],(k,l['seq'],z)
   counts[5]+=1;counts[6]+=bool(prefix(l['jp']))
 ctrl=0
 for n,(l,c) in enumerate(zip(v['lines'],lines,strict=True),1):
  x=org.pop(l['index']);j=x['jp'].removesuffix('$')
  assert n==l['seq'] and j==l['jp'] and x['voice']==l['voice'] and x['speaker_jp']==l['speaker_jp'] and x['kind']==l['kind'],(k,n,'原位')
  assert bool(c.strip())==bool(j.strip())==bool(not l['empty_slot']) and c==c.strip(),(k,n,'空值')
  assert c.count(r'\n')==j.count('\n') and c.count('\\')==2*j.count('\\')+c.count(r'\n'),(k,n,'反斜杠')
  cp=c.replace('\\\\','\\')
  assert re.findall(r'<-?\d+>\\?',cp)==re.findall(r'<-?\d+>\\?',j) and prefix(j)==prefix(cp),(k,n,'前缀')
  ctrl+=bool(prefix(j))
  assert re.findall(r'%\w+|GdiSprite|DLL|DVD',j,re.ASCII)==re.findall(r'%\w+|GdiSprite|DLL|DVD',c,re.ASCII)
  assert not re.search(r'[「」『』　―─〜]|(?<!…)…(?!…)|(?<!—)—(?!—)|[\r\t\n]',c),(k,n,c)
  c.encode('gbk')
  test=c
  if k=='staff' and n in {*range(4,34),35,36,37,38,46,47,48,49,50}:
   assert c.endswith(' '+j[:-1].split('　')[1]+'”'),(k,n,'署名')
   test=c.split(' ')[0]
  if k=='staff' and n in {*range(40,46),52,53,54}:
   assert c[1:-1]==j[1:-1];test=''
  assert not re.search(r'[ぁ-ヿ]',test),(k,n,c)
  if l['kind']=='dialogue':
   assert cp.removeprefix(prefix(cp)).startswith('“') and c.endswith('”'),(k,n,c)
  qc=re.sub(r'(?<=[Ａ-Ｚａ-ｚ])’(?=[Ａ-Ｚａ-ｚ ]+)','',c)
  for a,b in ['“”','‘’','《》','（）']:
   assert qc.count(a)==qc.count(b),(k,n,a,c)
  assert c.count('…')==j.count('…')+2*((k,n) in [('p03_01b',46),('p03_01d',90)]) and c.count('～')>=j.count('～') and re.findall('[！？]{2,}',c)==re.findall('[！？]{2,}',j) and c.count('☆')>=j.count('♪'),(k,n,j,c)
  if '俺' in c:assert x['voice'].startswith(('TEN','KAZ','CHI','BAN','LR2')),(k,n,c)
  for src,dst in terms.items():
   if src in j:assert dst in c,(k,n,src,c)
  if 'おっぱい' in j and (k,n)!=('p04_01c',128):
   assert ('胸部' if n==1 else '奶子') in c,(k,n,c)
  if x['voice']:common.setdefault(x['voice'],[]).append((k,n,j,c))
  counts[0]+=1;counts[1]+=bool(x['voice']);counts[2]+=not bool(c);counts[3]+=bool(prefix(j))
  counts[7]+=j.count('%s');counts[8]+=j.count('\n');counts[9]+=j.count('♪')
 for x in org.values():
  key=(k,x['id'])
  if key in fonts:
   assert fonts.pop(key)==x['jp']
  else:
   s=sup.pop(key);u=ref[key]
   assert x['jp'].removesuffix('$').strip()==s['jp']==s['cn']==u['原文']==u['中文候选'] and not x['voice']
   assert str(x['seq'])==u['原稿序号'] and u['等待PC'] in s['note']
   assert max(l['seq'] for l in v['lines'] if l['index']<x['seq'])=={'p04_01a':64,'p04_02b':249}[k]
 print(k,len(lines),sum(bool(z['voice']) for z in v['lines']),ctrl,max(map(len,lines)),sha(jp),sha(f))
assert not sup and not fonts and counts[0]==2240 and counts[5:7]==[581,15]
assert rd(out/'title.txt')==rd(out/'title2.txt')
assert val('staff',8).split(' ')[1]==val('staff',31).split(' ')[1]=='籐野らん”'
assert val('staff',65).split('Ｎ')[0][1:].replace('‘','“').replace('’','”') in rd(r/'总览/开场诗.md')
pairs=[]
for voice,z in common.items():
 if len(z)>1 and any(e[0] in sc for e in z):
  assert len({e[2] for e in z})==len({e[3] for e in z})==1,(voice,z)
  pairs.append((voice,*[f'{a}/{b}' for a,b,_,_ in z]))
assert len(pairs)==20
print('工程槽/语音标记/空值/控制前缀/标题/PSV同文/其中前缀异文/%s/换行/音符',counts)
print('补充显示',len(ref),'同声同文',len(pairs))
frozen=memo/'P02-r03.tsv'
if frozen.exists():
 runs=table(frozen)
 assert {x['script'] for x in runs}==set(sc) and len(runs)==len(sc)
 for x in runs:
  k=x['script']
  assert x['原稿SHA256']==sha(inp/(k+'.jsonl')) and x['译稿SHA256']==sha(out/(k+'.txt'))
  assert x['title_jp']==(sc[k]['title_jp'] or '') and x['title_cn候选']==(val(k,1) if x['title_jp'] else '')
  assert x['首槽原位']==next(t['id'] for t in map(json.loads,rd(inp/(k+'.jsonl')).splitlines()) if t['kind']!='ascii')
 print('冻结译稿回读通过')

def prev(f):
 backup=memo/'旧版-r02'/f.resolve().relative_to(r)
 return backup if backup.exists() else f
expected={(x['script'],int(x['seq'])):x for x in table(memo/'差量-r03.tsv')}
assert len(expected)==1
counter=0
for z in table(memo/'P02-r02.tsv'):
 k=z['script'];f=out/(k+'.txt')
 assert sha(prev(f))==z['译稿SHA256']
 for n,(old,new) in enumerate(zip(rd(prev(f)).splitlines(),rd(f).splitlines(),strict=True),1):
  if old==new:continue
  reported=expected.pop((k,n))
  assert old==reported['r02'] and new==reported['r03']
  assert reported['voice']==sc[k]['lines'][n-1]['voice'] and reported['jp']==sc[k]['lines'][n-1]['jp']
  assert prefix(old)==prefix(new)
  counter+=1
assert not expected and counter==1 and set((x['script'],x['seq']) for x in table(memo/'差量-r03.tsv'))=={('p04_02a','164')}
assert val('p04_02a',164).endswith('帮俺圆这个梦！”')
for z in table(memo/'材料与依据-r02.tsv'):
 if z['类别']!='参考':assert sha(prev(Path(z['路径'])))==z['SHA256']
print('r02 恢复对照，变更',counter)
checks=0;ctrl=[];changed=[]
for k in ('p03_01a','p03_01b','p03_01c','p03_01d'):
 other=r/'译稿/otv'/(k.upper()+'.txt')
 vs=list(map(json.loads,rd(inp.parent/'OTV'/(k.upper()+'.jsonl')).splitlines()))
 for n,(x,y,c) in enumerate(zip(sc[k]['lines'][1:],vs,rd(other).splitlines(),strict=True),2):
  t=val(k,n).replace('\\\\','\\')
  assert t.removeprefix(prefix(t))==c,(k,n,c,t)
  if prefix(t):ctrl.append((k[-1],n-1))
  if (x['speaker_jp'],bool(x['voice']))!=(y.get('speaker_jp',''),bool(y.get('voice'))):changed.append((k,n,x['speaker_jp'],x['voice']))
  checks+=1
assert ctrl==[(a,i) for a,ns in [('a',[35]),('b',[13,42,63,69,80,123,148]),('c',[19,33,38,42,158]),('d',[40,121])] for i in ns]
assert checks==581
assert changed==[('p03_01a',99,'高内','MAS0044')],changed
assert val('p03_01b',127)=='“……咦？”'
assert all('小日和' in val('p03_01d',i) for i in (127,133))
assert all('梦物语' in val(k,i) for k,nn in [('p04_02a',[164]),('p04_02b',[255,267,268,271])] for i in nn)
assert '伊库' in val('p04_02a',182) and '１９楼' in val('p04_02a',183)
assert '回礼' in val('p04_02b',94) and '厚脸皮' in val('p04_02b',95)
print('美咲联校同文',checks,'字号差',len(ctrl),'名框或声标有无差',changed)
if (memo/'材料与依据-r03.tsv').exists():
 for z in table(memo/'材料与依据-r03.tsv'):
  if z['类别']=='交付':assert sha(Path(z['路径']))==z['SHA256'],z
 print('r03 交付摘要回读通过')
