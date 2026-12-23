import os,json,re,sys,hashlib
from pathlib import Path as P
b=P('临时/全剧情重译资料-20261211-r01')
j=b/'01_日文原稿/OT'
r=P('工程/我们没有翅膀——格雷塔迦露德与柳木原')
w=r/'资源组/修正/全剧情重译-20261212'
d=w/'说明/T01'
t=w/'译稿/ot'
f=b/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
sc={v['script']:v for v in map(json.loads,f.open(encoding='utf-8'))}
names=['s01_01a']+['s01_02'+i for i in ['a','b','c','d1','d2','e','f1','f2']]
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
 assert all(y.count(o)==y.count(c) for o,c in ('“”','‘’','《》','（）'))
 assert '野望' not in y and not re.search('[ぁ-ヿ]',y.replace('“ぼく”',''))
 assert re.findall(r'<[-0-9]+>\\',i['jp'])==re.findall(r'<[-0-9]+>\\',dec(y))
 assert dec(y).count('\\')==i['jp'].count('\\')
 assert i['jp'].count('\n')==y.count(r'\n')
 if '「' in i['jp']:assert '“' in y and '”' in y
 for a,z in [('先輩','前辈'),('叔父','舅舅'),('叔母','舅妈'),('おじいさん','老爷爷'),('グレタガルド','格雷塔迦露德'),('聖騎士ホーク','圣骑士霍克'),('ペガサス','佩格萨斯'),('ガルーダ','伽鲁炟'),('ファルコン','法卢空'),('イーグル','伊库鲁尔'),('万色の四枚羽根','万色四羽翼'),('信長の野心','《信长之野心》'),('上杉家','上杉家'),('天馬','天马'),('世界が平和でありますように','愿世界和平'),('残務処理','残务处理'),('シャイニングウィザード','闪耀魔术师'),('渡来さん','渡来同学'),('森里君','森里君'),('Ｗさん','Ｗ同学'),('ブルガリ','布加里'),('騎士団','骑士团'),('大聖剣グレタカリバー','大圣剑格雷塔卡利巴')]:
  if a in i['jp'] and z not in y:warnings.append([n,i['seq'],a,y])
for n in names:
 original=raw(n);corpus={x['seq']:x for x in original};a=(t/(n+'.txt')).read_text(encoding='utf8').splitlines()
 result[n]=a
 assert len(a)==sc[n]['line_count']==len(rows(n))
 assert [x['seq'] for x in original if x['kind']!='ascii']==[x['lineno'] for x in rows(n)]
 assert sc[n]['title_variants'][0]['jp']==rows(n)[0]['jp']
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
  if idx==1:aliases.append(['ot',n,idx,x['id'],'title',i['jp'],y,'与正文同槽'])
  if x['choice_group_size']:
   assert sc[n]['choices'][x['index']]['text_jp']==x['jp']
   aliases.append(['ot',n,idx,x['id'],'choice',i['jp'],y,'与正文同槽，另核 choices'])
  if i['speaker_jp'] and i['speaker_jp'] not in seen:
   z=i['speaker_jp'];seen.add(z)
   cn={'アスカの侍女':'阿斯嘉的侍女','ホークの従士Ａ':'霍克的侍从Ａ','ホークの従士Ｂ':'霍克的侍从Ｂ','光の矢ヴェルナー':'光之矢维尔纳','疾風の爪牙バルド':'疾风爪牙巴尔德','白き炎のアンドレ':'白色之炎安德烈','ダダダダダリウス':'达达达达达里乌斯','あきれた勇士たち':'傻眼的勇士们','桃色吐息のルイス':'桃色吐息路易斯','わりと強いウーリ':'还挺强的乌利','脇汗が凄いガトー':'腋汗惊人的加托','オレの好きなレオ':'我喜欢的雷欧','微笑みジェノサイ':'微笑屠杀','いますぐキスミー':'现在就吻我','天国に一番近い島':'离天国最近的岛','恋人も濡れる街角':'恋人也淋湿的街角','聖士ペガサス':'圣士佩格萨斯','おしゃまなエドガ':'小大人埃德加','わがままジュリア':'任性的朱莉娅','独ツ眼のクラウス':'独眼克劳斯','火山岩ドミニク':'火山岩多米尼克','皮肉屋コニー':'毒舌科尼','老け顔のイザーク':'老成脸伊扎克','右曲がりのハイン':'向右弯的海因','将星テオドシウス':'将星狄奥多西','花粉症のベルダ':'花粉症贝尔达'}.get(z,i['speaker'])
   if z.startswith('ホーク三銃士'):cn='霍克三剑客'+z[-1]
   if z.startswith('ホーク四大天王'):cn='霍克四大天王'+z[-1]
   aliases.append(['ot',n,idx,x['id'],'speaker',z,cn,'沿用' if cn==i['speaker'] else '候选，原框作'+i['speaker']])
 assert len(set(vs))==sc[n]['voice_count']
 summ.append([n,len(a),len(original),len(original)-len(a),len(vs),len(set(vs)),diff,max(map(len,a)),sum(i['cn']==x for i,x in zip(rows(n),a)),sha(t/(n+'.txt')),sha(j/(n+'.jsonl'))])
with (d/'局部.tsv').open(encoding='utf8') as u:part=list(csv.DictReader(u,delimiter='\t'))
assert len(part)==2
for x in part:
 n=x['script'];i=rows(n)[int(x['seq'])-1]
 assert x['source']=='ot' and '信長の野心' in i['jp'] and any(a['seq']==i['lineno'] and a['jp'].removesuffix('$')==i['jp'] for a in raw(n))
 check(x['cn'],i)
assert result[names[4]][-4:]==result[names[5]][-4:]
assert result[names[7]][31:34]==result[names[8]][107:110]
assert result[names[8]][115].count('现实')==rows(names[8])[115]['jp'].count('現実')
assert len(edits)==11
assert not warnings
assert sum('前辈' in y and '先輩' in i['jp'] for tag,a in result.items() for y,i in zip(a,rows(tag)))==4
assert sum(k[6]=='微笑屠杀' and k[5]=='微笑みジェノサイ' for k in aliases)==1
assert result['s01_02b'][101].count('大姐姐')==1
assert result['s01_01a'][30].count('选上杉家，打通《信长之野心》')==1
print('warnings',warnings)
print('total',sum(i[1] for i in summ),'raw',sum(i[2]for i in summ),'voice',sum(i[4]for i in summ),'identical',sum(i[8]for i in summ),'meta',len(aliases))
if '--write' in sys.argv:
 output('逐场核验.tsv','script slots raw ascii voice_slots scene_unique_voice speaker_repaired longest same_as_baseline candidate_sha256 raw_sha256'.split(),summ)
 output('元数据.tsv','source script first_seq id kind jp cn note'.split(),aliases)
 output('原位异读.tsv','source script seq id sob_cp932_byte_offset speaker_jp voice'.split(),edits)


# Q05 / T01 r04
heard=[(n,i['seq'],i['voice']) for n,v in result.items()for i,y in zip(rows(n),v)if 'かかか' in i['jp']]
assert heard==[('s01_02a',246,'KAZ1047'),('s01_02b',17,'KAZ1071'),('s01_02e',34,'KAZ1087')]
assert all(result[n][k-1].count('咔咔咔')==1 for n,k,_ in heard)
assert not any('咔哈哈' in y for a in result.values() for y in a)
assert '你还没遇见喜欢的人啊' in result['s01_02b'][138]
assert '痛痛快快地让你甩了我' in result['s01_02b'][141]
