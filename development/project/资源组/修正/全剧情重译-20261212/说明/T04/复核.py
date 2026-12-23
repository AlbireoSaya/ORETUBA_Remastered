import os,json,re,sys,hashlib
from pathlib import Path as P
b=P('临时/全剧情重译资料-20261211-r01')
j=b/'01_日文原稿/OT'
r=P('工程/我们没有翅膀——格雷塔迦露德与柳木原')
w=r/'资源组/修正/全剧情重译-20261212'
d=w/'说明/T04'
t=w/'译稿/ot'
f=b/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
sc={v['script']:v for v in map(json.loads,f.open(encoding='utf-8'))}
names=[n for n in sc if "s01_09a"<=n<="s01_19a"]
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
 assert not re.search(r'[\r\n\t　，]{2,}|[　「」『』〜]|[!?.,;:]|(?<!…)…(?!…)|(?<!—)—(?!—)',y.replace('SHUFFLE!','')),(i['seq'],y)
 assert re.findall('[！？]{2,}',i['jp'])==re.findall('[！？]{2,}',y)
 if i['jp']!='「ぼんじゅーる」':assert all(i['jp'].count(ch)==y.count(ch) for ch in '～♪☆△')
 assert all(y.count(o)==y.count(c) for o,c in ('“”','‘’','《》'))
 assert y.count('（')-y.count('）') == i['jp'].count('（')-i['jp'].count('）')
 assert '野望' not in y and not re.search('[ぁ-ヿ]',y)
 assert re.findall(r'<[-0-9]+>\\',i['jp'])==re.findall(r'<[-0-9]+>\\',dec(y))
 assert re.findall(r'<[-0-9]+>\\\\',y)==[v+'\\' for v in re.findall(r'<[-0-9]+>\\',i['jp'])]
 assert dec(y.replace(r'\n','')).count('\\')==i['jp'].count('\\')
 assert i['jp'].count('\n')==y.count(r'\n')
 if '「' in i['jp']:assert ('“' in y and '”' in y) or ('「ウイングクエスト」' in i['jp'] and '《WING QUEST》' in y)
 for a,z in [('先輩','前辈'),('掲示板','论坛'),('白銀の天馬','白银天马'),('黄金の鷹','黄金之鹰'),('アスカ姫','阿斯嘉'),('翼人兵','翼人兵'),('水鏡の塔','水镜之塔'),('ウィングクエスト','《WING QUEST》'),('ウイングクエスト','《WING QUEST》'),('アニキ','大哥'),('ヨージ','小鹰志'),('針生先輩','针生前辈'),('Ｒ－ウィング','Ｒ翼'),('暗黒街の王','暗黑街之王'),('瑠樺ちゃん','小榴桦'),('鷹は舞いおりた','《鹰已降落》'),('鷹は舞い降りた','《鹰已降落》'),('鷹おり','《鹰落》'),('うにうに','海胆海胆'),('エビ塩とんこつラーメン','虾盐豚骨拉面'),('チキンフィレサンド','鸡排三明治'),('グレタガルド','格雷塔迦露德'),('聖騎士ホーク','圣骑士霍克'),('ペガサス','佩格萨斯'),('ガルーダ','伽鲁炟'),('ファルコン','法卢空'),('イーグル','伊库鲁尔'),('万色の四枚羽根','万色四羽翼'),('信長の野心','《信长之野心》'),('上杉家','上杉家'),('天馬','天马'),('世界が平和でありますように','愿世界和平'),('残務処理','残务处理'),('シャイニングウィザード','闪耀魔术师'),('渡来さん','渡来同学'),('森里君','森里君'),('Ｗさん','Ｗ同学'),('ブルガリ','布加里'),('騎士団','骑士团'),('大聖剣グレタカリバー','大圣剑格雷塔卡利巴'),('叔母','舅妈'),('叔父','舅舅'),('アルバトロス','信天翁大厦'),('御影クリヤ','御影栗谷'),('美空学園','美空学院'),('ソラ学','美空学院'),('卒文','毕业纪念册'),('卒業文集','毕业纪念册'),('豆パン君','豆面包君'),('セントヘレナ','圣赫勒拿'),('針生さん','针生同学'),('針生蔵人','针生藏人'),('スパロウ','丝帕萝'),('グロリアス','GLORIOUS'),('ロックバード','ＲＯＣ－ＢＩＲＤ'),('ささやきマテリアル','《低语材料》'),('山科さん','山科同学'),('高内さん','高内同学'),('ロイヒテン・グレタ','洛伊希滕·格雷塔'),('グレタニン','格雷塔宁'),('ホーク・シアンブルー','霍克·希安布鲁'),('プリンセス・ダヴ','妲朴小公主')]:
  if (n,i['seq'],a) in {('s01_09a',58,'渡来さん'),('s01_10a',39,'渡来さん'),('s01_14e',117,'ヨージ'),('s01_14c',63,'渡来さん')}:continue
  if a in i['jp'] and z not in y:warnings.append([n,i['seq'],a,y])
sups={('s01_'+tag,'PC:'+pc+':0'):('…………。','工程'+seq+'后，原位停顿')for tag,pc,seq in [('10c','708','2'),('10d','668','2'),('11a','4512','31'),('11a','11376','69'),('11b2','628','2')]}
for tag,pc,seq in [('14b','26260','156'),('14e','2596','12'),('14f2','1132','5'),('14g','2776','17'),('14g','3144','20'),('14h','2764','18')]:sups['s01_'+tag,'PC:'+pc+':0']=('…………。','工程'+seq+'后，原位停顿')
sups['s01_14f2','PC:28:0']=('WING QUEST','工程1前，标题')
sups['s01_14h','PC:28:0']=('Ｉ．Ｓ．Ｈ','工程1前，标题')
extras=[]
for n in names:
 original=raw(n);corpus={x['seq']:x for x in original};a=(t/(n+'.txt')).read_text(encoding='utf8').splitlines()
 result[n]=a
 assert (t/(n+'.txt')).read_bytes()==('\n'.join(a)+'\n').encode('utf8')
 assert len(a)==sc[n]['line_count']==len(rows(n))
 for x in original:
  if (n,x['id']) in sups:extras.append(['ot',n,x['id'],x['jp'],*sups[n,x['id']]])
 assert [x['seq'] for x in original if x['kind']!='ascii' and (n,x['id']) not in sups]==[x['lineno'] for x in rows(n)]
 has=bool(sc[n]['title_variants']);assert has==(n not in ['s01_14f2','s01_14h'])
 if has:assert sc[n]['title_variants'][0]['jp']==rows(n)[0]['jp']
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
  if idx==1+has:aliases.append(['ot',n,idx,x['id'],'synopsis',i['jp'],y,'与正文同槽，简介'])
  if has and idx==1 :aliases.append(['ot',n,idx,x['id'],'title',i['jp'],y,'与正文同槽'])
  if x['choice_group_size']:
   assert sc[n]['choices'][x['index']]['text_jp']==x['jp']
   aliases.append(['ot',n,idx,x['id'],'choice',i['jp'],y,'与正文同槽，另核 choices'])
  if i['speaker_jp'] and i['speaker_jp'] not in seen:
   z=i['speaker_jp'];seen.add(z)
   cn={'ホークの従士Ａ':'霍克的侍从Ａ','ホークの従士Ｂ':'霍克的侍从Ｂ','ホークの従者Ａ':'霍克的侍从Ａ','アスカの侍女':'阿斯嘉的侍女','王女アスカ':'阿斯嘉公主','母親':'母亲','アナウンス':'语音提示'}.get(z,i['speaker'])
   aliases.append(['ot',n,idx,x['id'],'speaker',z,cn,'沿用' if cn==i['speaker'] else '候选，原框作'+i['speaker']])
 assert len(set(vs))==sc[n]['voice_count']
 summ.append([n,len(a),len(original),sum(x['kind']=='ascii' for x in original),len(vs),len(set(vs)),diff,max(map(len,a)),sum(i['cn']==x for i,x in zip(rows(n),a)),sha(t/(n+'.txt')),sha(j/(n+'.jsonl'))])
assert len(extras)==len(sups)
def c(tag,k):return result['s01_'+tag][k-1]
assert c('09d',60)==(w/'说明/T01/局部.tsv').read_text('utf8').splitlines()[1].split('\t')[3]
assert '指定号码拒接名单' in c('09b',238)
assert all('０２' in c(tag,k) for tag,k in [('09b',241),('09d',149),('11b2',13)])
assert '０３' in c('10g1',286) and '恋人' in c('10g1',287)
assert '大有进展' in c('09c4',59)
assert '够猛' in c('09d',69) and '够萌' in c('09d',70) and '《SHUFFLE! ON THE STAGE》' in c('09d',74)
assert '咻哇嚓' in c('10b',141) and '咔咔咔' in c('10b',171)
assert c('10b',211)[1:-1] in c('10c',69)
assert '恕我得罪了' in c('10c',100)
assert c('10d',1)=='这是个“如果”的故事。' and c('10f',96)=='“这是个‘如果’的故事。”'
assert '阿斯嘉' in c('10d',150) and '念起来' in c('10d',153)
assert '一直都想帮上谁的忙' in c('09c0',97) and c('10f',1)=='我一直都想帮上谁的忙'
assert '卷帘门' in c('10f',91) and '１０４' in c('10e',59)
assert c('10g1',36)==(t/'s01_06e.txt').read_text('utf8').splitlines()[203]
assert '天长地久' in c('10g1',135) and '巴布～' in c('11a',24)
assert c('11b1',152)=='‘山科同学’' and c('11b1',153)==c('11b1',152)*16
assert c('09d',157)[1:].split('。')[0]+'。' in c('11b2',18)
assert not any('针生同学藏人' in q or '毕业文集' in q or '侄子' in q for a in result.values() for q in a)
assert len(names)==52 and sum(len(rows(n)) for n in names)==7259
assert len([q for q in aliases if q[4]=='choice'])==7
assert '边缘女孩' in c('12b',99) and c('12b',153)==c('12b',154) and c('13b',224)==c('13b',225)
assert '洛克巴' in c('13b',100) and '《生天使无套酱》' in c('13c2',3)
assert '羽田Yōji' in c('14e',117) and '寻找翅膀' in c('14f2',52)
assert c('14g1',113).find('分离性身份障碍')>=0 and c('14g1',187).find('天长地久')>=0
assert result['s01_14g1'][2:31]==result['s01_14g2'][2:31] and '厚生劳动省' in c('14g2',139)
assert c('14f2',80)==c('14j1',53) and '栽' in c('14j1',233) and '栽' in c('14j1',234)
assert c('13e',152).replace('７','完')==c('14j2',19) and '最稀饭你啦' in c('14l',159)
assert c('15a',142)=='被子被掀飞了。' and '想做个想象力丰富的人' in c('16a',69)
assert '小榴桦' in c('17a',16) and '波妲子' in c('17a',67) and '小咕咕' in c('18a',17)
assert c('19a',20)==c('14j2',37)=='愿世界和平。'
if '--write' in sys.argv:output('补充.tsv','source script id jp cn note'.split(),extras)
print('warnings',warnings);assert not warnings
for item in csv.DictReader((d/'往包文件.tsv').open(encoding='utf8'),delimiter='\t'):
 p=t/(item['script']+'.txt');old=d/'旧版'/p.relative_to(w)
 assert sha(old)==item['before_sha256'] and sha(p)==item['after_sha256']
 assert len(p.read_text('utf8').splitlines())==len(rows(p.stem))
for item in csv.DictReader((d/'往包差量.tsv').open(encoding='utf8'),delimiter='\t'):
 p=t/(item['script']+'.txt');old=d/'旧版'/p.relative_to(w);num=int(item['seq'])-1
 assert old.read_text('utf8').splitlines()[num]==item['before'] and p.read_text('utf8').splitlines()[num]==item['after']
 assert rows(p.stem)[num]['jp']==item['jp']
for line,k in zip((t/'s01_03b.txt').read_text('utf8').splitlines()[76:81],[56,58,59,60,61]):
 assert (t/'s01_08d0.txt').read_text('utf8').splitlines()[k-1][1:-1]==line
assert '选上杉家，打通《信长之野心》' in (t/'s01_01a.txt').read_text('utf8')
print('total',sum(i[1] for i in summ),'raw',sum(i[2]for i in summ),'voice',sum(i[4]for i in summ),'identical',sum(i[8]for i in summ),'meta',len(aliases))
if '--write' in sys.argv:
 output('逐场核验.tsv','script slots raw ascii voice_slots scene_unique_voice speaker_repaired longest same_as_baseline candidate_sha256 raw_sha256'.split(),summ)
 output('元数据.tsv','source script first_seq id kind jp cn note'.split(),aliases)
 output('原位异读.tsv','source script seq id sob_cp932_byte_offset speaker_jp voice'.split(),edits)

