import os,json,re,sys,hashlib
from pathlib import Path as P
b=P('临时/全剧情重译资料-20261211-r01')
j=b/'01_日文原稿/OT'
r=P('工程/我们没有翅膀——格雷塔迦露德与柳木原')
w=r/'资源组/修正/全剧情重译-20261212'
d=w/'说明/隼人尾声'
t=w/'译稿/ot'
f=b/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
sc={v['script']:v for v in map(json.loads,f.open(encoding='utf-8'))}
names=[n for n in sc if "s03_19a"<=n<="s03_24"]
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
 if i['jp']=='「やほろーん」':assert y=='“呀吼～”'
 else:assert all(i['jp'].count(ch)==y.count(ch) for ch in '～♪☆△＊')
 assert all(y.count(o)==y.count(c) for o,c in ('“”','‘’','《》'))
 assert y.count('（')-y.count('）') == i['jp'].count('（')-i['jp'].count('）')
 assert not re.search('[ぁ-ヿ]',y)
 assert re.findall(r'<[-0-9]+>\\',i['jp'])==re.findall(r'<[-0-9]+>\\',dec(y))
 assert re.findall(r'<[-0-9]+>\\\\',y)==[v+'\\' for v in re.findall(r'<[-0-9]+>\\',i['jp'])]
 assert dec(y.replace(r'\n','')).count('\\')==i['jp'].count('\\')
 assert i['jp'].count('\n')==y.count(r'\n')
 if '「' in i['jp']:assert ('“' in y and '”' in y) 
 for a,z in [('鳴ちゃん','小鸣'),('隼人さん','隼人先生'),('ヒゲカン','胡子头儿'),('パルさん','芳春姐'),('パルクレープ','芳春可丽饼'),('アミーゴ','阿米戈'),('カズ君','阿和君'),('ガルーダ','伽鲁炟'),('バニィＤ','巴尼Ｄ'),('グローブ','格罗夫'),('アレキサンダー','亚历山大'),('奈落','奈落'),('コンドル','空多奴'),('多摩いづみ','多摩泉'),('鳳ア鳴','凤肛鸣'),('森里','森里'),('チケドン','奇肯多'),('ヘテロ','异色瞳'),('亜衣ぽん','小亚衣'),('ハードボイルド','硬汉'),('センザンコウ','穿山甲'),('監査官','监察官'),('終の子','终之子'),('ワンツッスッホッ','汪次嘶吼'),('コックピット','驾驶舱'),('メンマ','面魔'),('アレックス','亚历克斯')]:
  if a in i['jp'] and z not in y:warnings.append([n,i['seq'],a,y])
sups={('s03_23a','PC:1416:0'):('…………。','工程7后，原位停顿'),('s03_23a','PC:3256:0'):('…………。','工程26后，原位停顿')}
extras=[]
for n in names:
 original=raw(n);corpus={x['seq']:x for x in original};a=(t/(n+'.txt')).read_text(encoding='utf8').splitlines()
 result[n]=a
 assert (t/(n+'.txt')).read_bytes()==('\n'.join(a)+'\n').encode('utf8')
 assert len(a)==sc[n]['line_count']==len(rows(n))
 for x in original:
  if (n,x['id']) in sups:extras.append(['ot',n,x['id'],x['jp'],*sups[n,x['id']]])
 assert [x['seq'] for x in original if x['kind']!='ascii' and (n,x['id']) not in sups]==[x['lineno'] for x in rows(n)]
 has=bool(sc[n]['title_variants']);assert has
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
   cn={'ＤＪコンドル':'ＤＪ空多奴','フレイムバーズ':'火烈鸟','いづみ':'多摩泉'}.get(z,i['speaker'])
   aliases.append(['ot',n,idx,x['id'],'speaker',z,cn,'沿用' if cn==i['speaker'] else '候选，原框作'+i['speaker']])
 assert len(set(vs))==sc[n]['voice_count']
 summ.append([n,len(a),len(original),sum(x['kind']=='ascii' for x in original),len(vs),len(set(vs)),diff,max(map(len,a)),sum(i['cn']==x for i,x in zip(rows(n),a)),sha(t/(n+'.txt')),sha(j/(n+'.jsonl'))])
assert len(extras)==len(sups)
def c(tag,k):return result['s03_'+tag][k-1]
assert len(names)==8 and sum(len(rows(n)) for n in names)==1485
assert not any(q[4]=='choice' for q in aliases)
assert '帅帅帅帅呆啦' in c('19a',103) and '帅帅帅帅呆' in (t/'s03_12e.txt').read_text('utf8').splitlines()[106]
assert '凤翔' in c('19a',149) and '凤凰寺翔' in c('19a',151) and '雷鬼顿' in c('19a',291)
assert '《面谈》' in c('20a',2)
assert all(c('21a',i)==c('21a',k) for i,k in [(213,247),(220,258),(223,266)])
assert '法兰克隼人' in c('21a',295) and '揉成田隼人' in c('21b',208)
assert '凤肛鸣' in c('21b',398) and '德拉库拉的德拉' in c('21c',6)
assert '黑洞' in c('22a',118) and c('22a',134)==c('22a',146)
assert c('23a',27)==(t/'s03_01a.txt').read_text('utf8').splitlines()[7]
assert c('24',9)==(t/'s02_10.txt').read_text('utf8').splitlines()[2] and c('24',11)==(t/'s01_05.txt').read_text('utf8').splitlines()[3]
assert ''.join(c('24',k)[1]for k in range(12,16))=='空嗯多奴' and c('24',24).endswith('嗡啾嗡呗——”')
if '--write' in sys.argv:output('补充.tsv','source script id jp cn note'.split(),extras)
print('warnings',warnings);assert not warnings
print('total',sum(i[1] for i in summ),'raw',sum(i[2]for i in summ),'voice',sum(i[4]for i in summ),'identical',sum(i[8]for i in summ),'meta',len(aliases))
if '--write' in sys.argv:
 output('逐场核验.tsv','script slots raw ascii voice_slots scene_unique_voice speaker_repaired longest same_as_baseline candidate_sha256 raw_sha256'.split(),summ)
 output('元数据.tsv','source script first_seq id kind jp cn note'.split(),aliases)
 output('原位异读.tsv','source script seq id sob_cp932_byte_offset speaker_jp voice'.split(),edits)
