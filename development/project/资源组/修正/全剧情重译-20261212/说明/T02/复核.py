import os,json,re,sys,hashlib
from pathlib import Path as P
b=P('临时/全剧情重译资料-20261211-r01')
j=b/'01_日文原稿/OT'
r=P('工程/我们没有翅膀——格雷塔迦露德与柳木原')
w=r/'资源组/修正/全剧情重译-20261212'
d=w/'说明/T02'
t=w/'译稿/ot'
f=b/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
sc={v['script']:v for v in map(json.loads,f.open(encoding='utf-8'))}
names=[n for n in sc if "s01_03a"<=n<="s01_04o"]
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
 assert not re.search(r'[\r\n\t　，]{2,}|[　「」『』〜]|[!?.,;:]|(?<!…)…(?!…)|(?<!—)—(?!—)',y),(i['seq'],y)
 assert i['jp'].count('～')==y.count('～')
 assert all(y.count(o)==y.count(c) for o,c in ('“”','‘’','《》'))
 assert y.count('（')-y.count('）') == i['jp'].count('（')-i['jp'].count('）')
 assert '野望' not in y and not re.search('[ぁ-ヿ]',y.replace('ける','').replace('けり','').replace('ぞ',''))
 assert re.findall(r'<[-0-9]+>\\',i['jp'])==re.findall(r'<[-0-9]+>\\',dec(y))
 assert dec(y).count('\\')==i['jp'].count('\\')
 assert i['jp'].count('\n')==y.count(r'\n')
 if '「' in i['jp']:assert '“' in y and '”' in y
 for a,z in [('掲示板','论坛'),('少年課','少年科'),('地域安全課','地区安全科'),('先輩','前辈'),('エビ塩とんこつラーメン','虾盐豚骨拉面'),('ルカ君','榴桦君'),('グレタガルド','格雷塔迦露德'),('聖騎士ホーク','圣骑士霍克'),('ペガサス','佩格萨斯'),('ガルーダ','伽鲁炟'),('ファルコン','法卢空'),('イーグル','伊库鲁尔'),('万色の四枚羽根','万色四羽翼'),('信長の野心','《信长之野心》'),('上杉家','上杉家'),('天馬','天马'),('世界が平和でありますように','愿世界和平'),('残務処理','残务处理'),('シャイニングウィザード','闪耀魔术师'),('渡来さん','渡来同学'),('森里君','森里君'),('Ｗさん','Ｗ同学'),('ブルガリ','布加里'),('騎士団','骑士团'),('大聖剣グレタカリバー','大圣剑格雷塔卡利巴'),('叔母','舅妈'),('叔父','舅舅'),('アルバトロス','信天翁大厦'),('御影クリヤ','御影栗谷'),('美空学園','美空学院'),('ソラ学','美空学院'),('卒文','毕业纪念册'),('卒業文集','毕业纪念册'),('豆パン君','豆面包君'),('セントヘレナ','圣赫勒拿'),('針生さん','针生同学'),('針生蔵人','针生藏人'),('スパロウ','丝帕萝'),('グロリアス','GLORIOUS'),('ロックバード','ＲＯＣ－ＢＩＲＤ'),('ささやきマテリアル','《低语材料》'),('山科さん','山科同学'),('高内さん','高内同学'),('ロイヒテン・グレタ','洛伊希滕·格雷塔'),('グレタニン','格雷塔宁'),('ホーク・シアンブルー','霍克·希安布鲁'),('プリンセス・ダヴ','妲朴小公主')]:
  if a in i['jp'] and z not in y:warnings.append([n,i['seq'],a,y])
sups={('s01_03b','PC:3536:0'):('…………。','工程21后，原位停顿'),('s01_04b2','PC:5508:0'):('…………。','工程44后，原位停顿'),('s01_04n','PC:28:0'):('ＣＮ之梦','章题。工程第1槽是简介，不能覆盖')}
extras=[]
for n in names:
 original=raw(n);corpus={x['seq']:x for x in original};a=(t/(n+'.txt')).read_text(encoding='utf8').splitlines()
 result[n]=a
 assert (t/(n+'.txt')).read_bytes()==('\n'.join(a)+'\n').encode('utf8')
 assert len(a)==sc[n]['line_count']==len(rows(n))
 for x in original:
  if (n,x['id']) in sups:extras.append(['ot',n,x['id'],x['jp'],*sups[n,x['id']]])
 assert [x['seq'] for x in original if x['kind']!='ascii' and (n,x['id']) not in sups]==[x['lineno'] for x in rows(n)]
 if n!='s01_04n':assert sc[n]['title_variants'][0]['jp']==rows(n)[0]['jp']
 vs=[];seen=set();diff=0
 for idx,(i,y) in enumerate(zip(rows(n),a),1):
  assert i['seq']==idx and not i['empty_slot']
  x=corpus[i['lineno']]
  assert i['jp']==x['jp'].removesuffix('$')
  assert i['index']==x['index']
  check(y,i)
  if i['voice']:vs.append(i['voice'])
  if (i['voice'],i['speaker_jp'])!=(x['voice'],x['speaker_jp']):
   key=(i['speaker_jp']+'\\'+i['voice']+'$&').encode('cp932')
   off=(sou/(n+'.sob')).read_bytes().find(key);assert off>=0
   edits.append(['ot',n,idx,x['id'],off,i['speaker_jp'],i['voice']]);diff+=1
  if idx==(1 if n=="s01_04n" else 2):aliases.append(['ot',n,idx,x['id'],'synopsis',i['jp'],y,'与正文同槽，简介'])
  if idx==1 and n!='s01_04n':aliases.append(['ot',n,idx,x['id'],'title',i['jp'],y,'与正文同槽'])
  if x['choice_group_size']:
   assert sc[n]['choices'][x['index']]['text_jp']==x['jp']
   aliases.append(['ot',n,idx,x['id'],'choice',i['jp'],y,'与正文同槽，另核 choices'])
  if i['speaker_jp'] and i['speaker_jp'] not in seen:
   z=i['speaker_jp'];seen.add(z)
   cn={'母親':'母亲','レポーター':'记者','昌子の友人Ａ':'昌子的朋友Ａ','昌子の友人Ｂ':'昌子的朋友Ｂ'}.get(z,i['speaker'])
   aliases.append(['ot',n,idx,x['id'],'speaker',z,cn,'沿用' if cn==i['speaker'] else '候选，原框作'+i['speaker']])
 assert len(set(vs))==sc[n]['voice_count']
 summ.append([n,len(a),len(original),sum(x['kind']=='ascii' for x in original),len(vs),len(set(vs)),diff,max(map(len,a)),sum(i['cn']==x for i,x in zip(rows(n),a)),sha(t/(n+'.txt')),sha(j/(n+'.jsonl'))])
assert len(extras)==len(sups)
def c(tag,k):return result['s01_'+tag][k-1]
assert c('03a',112)==c('03a',270) and c('03a',113)==c('03a',271) and c('03a',114)==c('03a',272)
assert c('04b1',159)==c('04b2',64)==c('04c',53)
assert c('04b1',158)==c('04b2',63)
assert c('04f1',44)!=c('04f2',24)
assert result["s01_04f1"][35:43]==result["s01_04f2"][15:23]
assert result["s01_04f1"][44:]==result["s01_04f2"][24:]
assert c('04g',57)[1:-1] in c('04d',59) and c('04g',89)[1:-1] in c('04d',54)
assert '和Ｗ同学出去玩' in c('03d',27) and '和Ｗ同学出去玩' in c('04h',99)
assert c('04c',162).startswith(c('04i',96)[:-2]) and c('04c',162).startswith(c('04m1',30).replace('我们','我'))
assert c('04m2',1) in c('04l',51) and c('04m2',1) in c('04l',53)
assert c('04k',16)[2:]==c('04k',18)[2:]
assert c('04o',93)==c('04o',96)==c('04o',106)==c('04o',115)
assert not any('针生同学藏人' in q or '毕业文集' in q or '侄子' in q for a in result.values() for q in a)
print('extras',extras)
if '--write' in sys.argv:output('补充.tsv','source script id jp cn note'.split(),extras)
print('warnings',warnings);assert not warnings
print('total',sum(i[1] for i in summ),'raw',sum(i[2]for i in summ),'voice',sum(i[4]for i in summ),'identical',sum(i[8]for i in summ),'meta',len(aliases))
if '--write' in sys.argv:
 output('逐场核验.tsv','script slots raw ascii voice_slots scene_unique_voice speaker_repaired longest same_as_baseline candidate_sha256 raw_sha256'.split(),summ)
 output('元数据.tsv','source script first_seq id kind jp cn note'.split(),aliases)
 output('原位异读.tsv','source script seq id sob_cp932_byte_offset speaker_jp voice'.split(),edits)


# Q05 / T02 r02
assert c('04i',1)=='约好的放学后' and c('04h',179).count('我才不需要朋友')==1
assert '班委' in c('04g',23) and '咱' not in c('04g',23) and '说别人的事' in c('04g',24) and '也是班委' in c('04g',39)
assert '遮住了我的太阳' in c('03b',77)
assert '向俺汇报' in c('03d',72) and '我——是俺' in c('03d',12)
assert '露卡' in c('03b',62) and '榴桦君' in c('03d',70) and '榴桦君' in c('03d',99)
assert 'ＢＢＳ' in c('03b',35) and '挨个儿回了帖' in c('04k',66)
assert '系结法' in c('04o',24) and '毕业' not in c('04d',28)
assert '请、请您' in c('04n',61) and all('舔' not in c('04n',k) for k in [82,84,116,121])
assert c('04e',53).count('前辈')==2 and '前辈' in c('04c',31) and '学长' in c('04c',20)
assert not any(re.search('留言板|少年课|地区安全课|露卡君|约好了的放学后|学姐|遮避|鲜虾盐味豚骨拉面',q) for a in result.values() for q in a)
assert sum('掲示板' in i['jp'] for n in names for i in rows(n))==7
