import os,json,re,sys,hashlib
from pathlib import Path as P
b=P('临时/全剧情重译资料-20261211-r01')
j=b/'01_日文原稿/OT'
r=P('工程/我们没有翅膀——格雷塔迦露德与柳木原')
w=r/'资源组/修正/全剧情重译-20261212'
d=w/'说明/T03'
t=w/'译稿/ot'
f=b/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
sc={v['script']:v for v in map(json.loads,f.open(encoding='utf-8'))}
names=[n for n in sc if "s01_05"<=n<="s01_08f"]
def raw(n):return list(map(json.loads,(j/(n+'.jsonl')).open(encoding='utf-8')))
def rows(n):return sc[n]['lines']
import csv
sou=b/'04_原脚本与旧译索引/OT/原脚本'
summ=[];aliases=[];edits=[];warnings=[];result={}
def sha(k):return hashlib.sha256(k.read_bytes()).hexdigest()
def dec(s):return s.replace(r'\\','\\')
def output(name,header,parts):
 with (d/name).open('x',encoding='utf-8',newline='') as fd:
  writer=csv.writer(fd,delimiter='\t',lineterminator='\n')
  writer.writerow(header);writer.writerows(parts)
def check(y,i):
 assert y==y.strip() and bool(y)==bool(i["jp"].strip()),(i,y)
 assert not re.search(r'[\r\n\t　，]{2,}|[　「」『』〜]|[!?.,;:]|(?<!…)…(?!…)|(?<!—)—(?!—)',y.replace('SHUFFLE! ON THE STAGE','')),(i['seq'],y)
 assert all(i['jp'].count(ch)==y.count(ch) for ch in '～♪☆△')
 assert all(y.count(o)==y.count(c) for o,c in ('“”','‘’','《》'))
 assert y.count('（')-y.count('）') == i['jp'].count('（')-i['jp'].count('）')
 assert '野望' not in y and not re.search('[ぁ-ヿ]',y.replace('パンケーキ','').replace('パン','') if n=='s01_06b' and i['seq'] in (13,17,21,59) else y)
 assert re.findall(r'<[-0-9]+>\\',i['jp'])==re.findall(r'<[-0-9]+>\\',dec(y))
 assert re.findall(r'<[-0-9]+>\\\\',y)==[v+'\\' for v in re.findall(r'<[-0-9]+>\\',i['jp'])]
 assert dec(y.replace(r'\n','')).count('\\')==i['jp'].count('\\')
 assert i['jp'].count('\n')==y.count(r'\n')
 if '「' in i['jp']:assert '“' in y and '”' in y
 for a,z in [('先輩','前辈'),('アニキ','大哥'),('ヨージ','小鹰志'),('針生先輩','针生前辈'),('Ｒ－ウィング','Ｒ翼'),('暗黒街の王','暗黑街之王'),('瑠樺ちゃん','小榴桦'),('鷹は舞いおりた','《鹰已降落》'),('鷹は舞い降りた','《鹰已降落》'),('鷹おり','《鹰落》'),('うにうに','海胆海胆'),('エビ塩とんこつラーメン','虾盐豚骨拉面'),('チキンフィレサンド','鸡排三明治'),('グレタガルド','格雷塔迦露德'),('聖騎士ホーク','圣骑士霍克'),('ペガサス','佩格萨斯'),('ガルーダ','伽鲁炟'),('ファルコン','法卢空'),('イーグル','伊库鲁尔'),('万色の四枚羽根','万色四羽翼'),('信長の野心','《信长之野心》'),('上杉家','上杉家'),('天馬','天马'),('世界が平和でありますように','愿世界和平'),('残務処理','残务处理'),('シャイニングウィザード','闪耀魔术师'),('渡来さん','渡来同学'),('森里君','森里君'),('Ｗさん','Ｗ同学'),('ブルガリ','布加里'),('騎士団','骑士团'),('大聖剣グレタカリバー','大圣剑格雷塔卡利巴'),('叔母','舅妈'),('叔父','舅舅'),('アルバトロス','信天翁大厦'),('御影クリヤ','御影栗谷'),('美空学園','美空学院'),('ソラ学','美空学院'),('卒文','毕业纪念册'),('卒業文集','毕业纪念册'),('豆パン君','豆面包君'),('セントヘレナ','圣赫勒拿'),('針生さん','针生同学'),('針生蔵人','针生藏人'),('スパロウ','丝帕萝'),('グロリアス','GLORIOUS'),('ロックバード','ＲＯＣ－ＢＩＲＤ'),('ささやきマテリアル','《低语材料》'),('山科さん','山科同学'),('高内さん','高内同学'),('ロイヒテン・グレタ','洛伊希滕·格雷塔'),('グレタニン','格雷塔宁'),('ホーク・シアンブルー','霍克·希安布鲁'),('プリンセス・ダヴ','妲朴小公主')]:
  if a in i['jp'] and z not in y:warnings.append([n,i['seq'],a,y])
sups={('s01_06d','PC:48328:0'):('…………。','工程336后，原位停顿'),('s01_08d0','PC:32048:0'):('…………。','工程169后，原位停顿'),('s01_05a','PC:28:0'):('来自中二楼','章题。工程第1槽是简介，不能覆盖')}
extras=[]
for n in names:
 original=raw(n);corpus={x['seq']:x for x in original};a=(t/(n+'.txt')).read_text(encoding='utf8').splitlines()
 result[n]=a
 assert (t/(n+'.txt')).read_bytes()==('\n'.join(a)+'\n').encode('utf8')
 assert len(a)==sc[n]['line_count']==len(rows(n))
 for x in original:
  if (n,x['id']) in sups:extras.append(['ot',n,x['id'],x['jp'],*sups[n,x['id']]])
 assert [x['seq'] for x in original if x['kind']!='ascii' and (n,x['id']) not in sups]==[x['lineno'] for x in rows(n)]
 if n!='s01_05a':assert sc[n]['title_variants'][0]['jp']==rows(n)[0]['jp']
 vs=[];seen=set();diff=0
 for idx,(i,y) in enumerate(zip(rows(n),a),1):
  assert i['seq']==idx and not i['empty_slot']
  x=corpus[i['lineno']]
  assert i['jp']==x['jp'].removesuffix('$')
  assert i['index']==x['index']
  try:check(y,i)
  except AssertionError: print(n,idx,i["jp"],y);raise
  if i['voice']:vs.append(i['voice'])
  if (i['voice'],i['speaker_jp'])!=(x['voice'],x['speaker_jp']):
   key=(i['speaker_jp']+'\\'+i['voice']+'$&').encode('cp932')
   off=(sou/(n+'.sob')).read_bytes().find(key);assert off>=0
   edits.append(['ot',n,idx,x['id'],off,i['speaker_jp'],i['voice']]);diff+=1
  if idx==(1 if n=="s01_05a" else 2):aliases.append(['ot',n,idx,x['id'],'synopsis',i['jp'],y,'与正文同槽，简介'])
  if idx==1 and n!='s01_05a':aliases.append(['ot',n,idx,x['id'],'title',i['jp'],y,'与正文同槽'])
  if x['choice_group_size']:
   assert sc[n]['choices'][x['index']]['text_jp']==x['jp']
   aliases.append(['ot',n,idx,x['id'],'choice',i['jp'],y,'与正文同槽，另核 choices'])
  if i['speaker_jp'] and i['speaker_jp'] not in seen:
   z=i['speaker_jp'];seen.add(z)
   cn={'ルカ':'榴桦','タカシ':'汰架示'}.get(z,i['speaker'])
   aliases.append(['ot',n,idx,x['id'],'speaker',z,cn,'沿用' if cn==i['speaker'] else '候选，原框作'+i['speaker']])
 assert len(set(vs))==sc[n]['voice_count']
 summ.append([n,len(a),len(original),sum(x['kind']=='ascii' for x in original),len(vs),len(set(vs)),diff,max(map(len,a)),sum(i['cn']==x for i,x in zip(rows(n),a)),sha(t/(n+'.txt')),sha(j/(n+'.jsonl'))])
assert len(extras)==len(sups)
def c(tag,k):return result['s01_'+tag][k-1]
assert c('05',4)=='“♪嗒啦嗒～，嗒嗒啦啦，嗒嗒啦～，嗒嗒啦啦，嗒嗒啦～”' and c('05',8)=='“♪锵咔锵，嚓嚓～锵咔锵，嚓嚓～”'
assert '空多奴上好' in c('05',9) and '空多奴上好' in c('05',13)
assert '《来自深渊的情书》' in c('05',7) and '金纳肯·卡尔马奇' in c('05',6)
assert c('05a',2)==c('05a',9)==c('05a',27) and c('05a',28)!=c('05a',29)
assert all('GLORIOUS·玛特利亚' in c(tag,no) for tag,no in [('06a',28),('06e',14)])
assert '摸拟游戏' in c('07d',37) and '模拟游戏' in c('07d',38)
assert all('《SHUFFLE! ON THE STAGE》' in c('07d',i) for i in [46,112])
assert c('08d0',1)=='京迦露德'
assert '羽田君一点都不平庸' in c('08d0',111) and '一点都不平庸' in c('08d0',105)
assert '一直都想帮上谁的忙' in c('08d0',143) and '一直都想帮上谁的忙' in c('08d4',60) and '一直都想帮上谁的忙' in c('08e1',34)
assert c('08d4',1) in c('08d4',239) and c('08d4',1) in c('08d4',342)
assert all('噗唷' in c('08d3',k) for k in (12,24))
assert '我随时都可以啊' in c('08e2',27)
assert c('08e2',56)=='愿世界和平。'
assert not any('针生同学藏人' in q or '毕业文集' in q or '侄子' in q for a in result.values() for q in a)
assert '你把它毁了' in c('08d4',365) and '连这最后一点旧情都不顾了' in c('08d4',369)
assert '哌甲酯' in c('07e',65)
assert c('05b',2).endswith(r'\n')
assert sum(1 for x in aliases if x[4]=='speaker' and x[7]!='沿用')==4
assert len(names)==30 and sum(len(rows(n)) for n in names)==3189
assert c('07d',52)==c('07d',59)==c('07d',63) and c('07d',63)!=c('07d',65)
assert '浪头' in c('06e',149) and '浪头' in c('08f',21) and '浪头' in c('08f',25)
assert len([q for q in aliases if q[4]=='choice'])==8
print('extras',extras)
if '--write' in sys.argv:output('补充.tsv','source script id jp cn note'.split(),extras)
print('warnings',warnings);assert not warnings
print('total',sum(i[1] for i in summ),'raw',sum(i[2]for i in summ),'voice',sum(i[4]for i in summ),'identical',sum(i[8]for i in summ),'meta',len(aliases))
if '--write' in sys.argv:
 output('逐场核验.tsv','script slots raw ascii voice_slots scene_unique_voice speaker_repaired longest same_as_baseline candidate_sha256 raw_sha256'.split(),summ)
 output('元数据.tsv','source script first_seq id kind jp cn note'.split(),aliases)
 output('原位异读.tsv','source script seq id sob_cp932_byte_offset speaker_jp voice'.split(),edits)

