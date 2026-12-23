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
亜衣ぽん 小亚衣""".splitlines())
term_ex={('02_03b',142,'多摩いづみ')}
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
 pair=table(memo/'联校'/(k+'.tsv'))
 assert len(pair)==len(lines)
 peer=r/'译稿/ot'/('s'+k+'.txt')
 w=rd(peer).splitlines()
 match=sha(peer)==pair[0]['本篇译稿SHA256']
 if not match:print(k,'本篇候选已换版，按本包联校记录复核')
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
   names.add(s);lookup('speaker',s,{'水がめ':'水瓶','いづみ':'泉','いづみ？':'泉？'}.get(s,l['speaker']))
  assert c.count(r'\n')==j.count('\n') and c.count('\\')==2*j.count('\\')+c.count(r'\n'),(k,n,'反斜杠')
  cp=c.replace('\\\\','\\')
  assert re.findall(r'<-?\d+>\\?',cp)==re.findall(r'<-?\d+>\\?',j) and prefix(j)==prefix(cp),(k,n,'前缀')
  ctrl+=bool(prefix(j))
  assert not re.search(r'[「」『』　―─〜]|(?<!…)…(?!…)|(?<!—)—(?!—)|[\r\t\nぁ-ヿ]',c),(k,n,c)
  c.encode('gbk')
  if l['kind']=='dialogue' and '「' in j:
   assert cp.removeprefix(prefix(cp)).startswith('“') and c.endswith('”'),(k,n,c)
  qc=re.sub(r'(?<=[Ａ-Ｚａ-ｚ])’(?=[Ａ-Ｚａ-ｚ ]+)','',c)
  for a,b in ['“”','‘’','《》','（）']:
   assert qc.count(a)==qc.count(b),(k,n,a,c)
  assert c.count('…')>=j.count('…') and c.count('～')+j.count('～ごらん')>=j.count('～') and re.findall('[！？]{2,}',c)==re.findall('[！？]{2,}',j) and c.count('☆')>=j.count('♪'),(k,n,j,c)
  for src,dst in terms.items():
   if src in j:
    assert dst in c or (k,n,src) in term_ex,(k,n,src,c)
    stats['术语命中']+=1
  assert int(y['OTP序号'])==n and y['OTP定稿']==c and y['OTP独译初稿'].strip(),(k,n)
  stats[y['核读结论']]+=1
  if y['核读结论']=='联校同文':
   idx=int(y['OT序号'])-1;other=ot['s'+k]['lines'][idx]
   assert bare(j)==bare(other['jp']) and all(other[a]==l[a] for a in ('kind','voice','speaker_jp'))
   if match or k=="02_03j":assert bare(cp)==bare(w[idx].replace('\\\\','\\')),(k,n,y)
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
frozen=memo/(memo.name+'-r02.tsv')
if frozen.exists():
 runs=table(frozen)
 assert {x['script'] for x in runs}==set(sc) and len(runs)==len(sc)
 for x in runs:
  k=x['script']
  assert x['原稿SHA256']==sha(inp/(k+'.jsonl')) and x['译稿SHA256']==sha(out/(k+'.txt'))
  assert x['title_jp']==sc[k]['title_jp'] and x['title_cn候选']==val(k[3:],1)
  assert x['首槽原位']==next(t['id'] for t in map(json.loads,rd(inp/(k+'.jsonl')).splitlines()) if t['kind']!='ascii')
 print('冻结译稿回读通过')
refs=memo/'材料与依据-r02.tsv'
if refs.exists():
 for x in table(refs):
  if x['类别']=='说明':assert x['SHA256']==sha(Path(x['路径'])),x
 print('说明与联校回读通过')

assert 'Tamaizumi' in val('03b',47) and 'Tamaizumi' in val('03b',142)
assert '多摩泉' in val('03b',57) and 'Tama·Izumi' in val('03e',182)
assert '玉泉' in val('03g',12) and '多摩泉' not in val('03g',12)
assert '凤凰寺翔' in val('03i',93) and '凤翔' in val('03g',236)
assert '小鹫' in val('03e',193) and '试试看' in val('03g',195) and '试试看' in val('03g',221)
assert val('03g',388)=='是' and val('03g',389)=='不是' and val('03g',390)=='不好说'
assert all(val('03g',a)==val('03g',b) for a,b in ((303,331),(307,334),(312,337),(313,338),(315,340)))
assert all(val('03g4',a).endswith('心里淌着泪。') for a in (59,69,73))
assert val('03h',37)==val('03i',110)=='“真开心啊。”'
assert val('03i',172)=='“哦，美空学院啊。大伙儿都叫它‘空学’。嚯，那儿可都是聪明人啊。”'
assert val('03i',193).count('去死')==6 and val('03i',232).count('喀啦咯咯，喀啦咯咯，咚咯咚。')==2
assert val('03j',37)==val('03j',39) and val('03j',180)=='愿世界和平。'
for n in range(170,179):
 a=sc['02_03j']['lines'][n-1];b=ot['s02_04a']['lines'][n-168]
 assert a['jp'].replace('アレキサンドリア！　','アレキサンドリア、')==b['jp'],(n,a,b)
print('姓名、对白回扣和跨场电话对应通过')

prev=lambda f:memo/'旧版-r01'/f.resolve().relative_to(r)
def earlier(f):return prev(f) if prev(f).exists() else f
edits={(z['script'],int(z['seq'])):z for z in table(memo/'差量-r02.tsv')}
assert len(edits)==8
for z in table(memo/'P03-r01.tsv'):
 k=z['script'];f=out/(k+'.txt');g=earlier(f)
 assert sha(g)==z['译稿SHA256']
 for i,(before,after) in enumerate(zip(rd(g).splitlines(),rd(f).splitlines(),strict=True),1):
  if before==after:continue
  ln=edits.pop((k,i))
  assert before==ln['r01'] and after==ln['r02'] and ln['jp']==sc[k]['lines'][i-1]['jp']
  assert after==rd(r/'译稿/ot'/('s'+k+'.txt')).splitlines()[i]
assert not edits
for z in table(memo/'材料与依据-r01.tsv'):
 if z['类别']=='说明':assert sha(earlier(Path(z['路径'])))==z['SHA256']
assert val('03g',46).endswith('散会啦！”') and '大合笑' in val('03i',14)
print('旧稿复原、转录句及八处差量通过')
