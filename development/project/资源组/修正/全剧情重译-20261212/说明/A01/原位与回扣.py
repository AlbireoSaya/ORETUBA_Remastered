from pathlib import Path
import csv,hashlib,json,sys
D=Path(__file__).resolve().parent
W=D.parents[1]/'译稿/ota'
P=next(p for p in D.parents if (p/'Galgame.md').exists())/'临时/全剧情重译资料-20261211-r01'
B=P/'02_工程双语与成品对照/项目六源双语/scene_ota.jsonl'
J=lambda f:list(map(json.loads,f.read_text('utf-8-sig').splitlines()))
S={r['script']:r for r in J(B) if r['script'].startswith(('11_1','11_2','11_3'))}
C={n:(W/(n+'.txt')).read_text('utf-8').splitlines()for n in S}
T={n:(P/'04_原脚本与旧译索引/OTA/原脚本'/(n+'.tob')).read_bytes()for n in S}
H=lambda b:hashlib.sha256(b).hexdigest()
meta=['source\tscript\tid\tjp\tcn\tnote']
summary=['script\tslots\traw_jp\tvoice_tags\tcn_chars\tmax_chars\ttob_sha256']
names=set()
count=voice=slots=0
for n,scene in S.items():
 raw=J(P/'01_日文原稿/OTA'/(n+'.jsonl')); data=T[n]; labels={}
 for i,r in enumerate(raw,1):
  a=r['jp'];o=r['offset']
  if a:
   assert data.startswith(a.encode('cp932'),o),(n,i,o)
   assert not any(q in a for q in ['\\','\n','\r','\t'])
  else:assert (n,i)in [('11_3b0',81),('11_3b0',82),('11_3d0',60),('11_3d0',61)]
  if r['speaker_jp']:labels.setdefault((r['speaker_jp'],scene['lines'][i-1]['speaker']),[]).append(str(i))
 assert scene['title_jp']==raw[0]['jp']==scene['title_variants'][0]['jp']
 meta.append('\t'.join(['ota',n,raw[0]['id'],raw[0]['jp'],C[n][0],'标题元数据与正文 seq 1 同步']))
 for (jp,cn),indices in labels.items():
  meta.append('\t'.join(['ota',n,'speaker:'+','.join(indices),jp,cn,'沿用工程名字框，不写进正文']))
 nr=sum(bool(r['jp'])for r in raw);nv=sum(bool(r['voice'])for r in raw)
 summary.append('\t'.join(map(str,[n,len(raw),nr,nv,sum(map(len,C[n])),max(map(len,C[n])),H(data)])))
 count+=nr;voice+=nv;slots+=len(raw)
P0=P/'02_工程双语与成品对照/项目原位与路线/正文对位/OTA选择补齐.jsonl'
help_rows={x['scene']:x for x in J(P0)if x['scene']in S}
supp=list(csv.DictReader((D/'补充.tsv').read_text('utf-8').splitlines(),delimiter='\t'))
assert len(supp)==8
for r in supp:
 n=r['script'];data=T[n];pos=int(r['id'].split(':')[1])
 assert data.startswith(r['jp'].encode('cp932'),pos)
 if r['note'].startswith('提示'):
  desc=help_rows[n]
  z=desc['prompt'];a=z['source'];i=z['legacy']['seq']
  assert r['jp']==z['jp'] and z['message_index']==int(r['id'].split(':')[2])
  assert H(data)==desc['original']['sha256'] and pos==a['offset'] and H(data[pos:pos+a['length']])==a['sha256']
  assert r['cn']==C[n][i-1] and C[n][i]==''
assert b'MIY1046' in T['11_3d0'][10028:10043]
def line(n,i):return C['11_'+n][i-1]
assert '明日香好' in line('1b',19) and '明日香好' in line('1b',20)
assert '老公说了算' in line('1b',102) and '老公说了算' in line('1b',252)
assert line('2c',57)==line('2c',100)==line('2c',126) and line('2c',60)==line('2c',102)==line('2c',128)
assert all('妹、妹妹妹' in line(n,i)for n,i in [('2c',79),('2c',82),('3d0',39)])
assert '妹、妹妹？' in line('2c',81)
assert '黄麻怪' in line('3a',53) and '林田美咲' in line('3a',54)
assert line('3d1',101)==line('3d2',81)==line('3d3',103) and line('3d2',3)==line('3d3',4)
assert all('就爱粗的' in line('3d1',x)for x in [66,84,86,93,94])
assert all('哈里·库洛德'in line(n,i)for n,i in [('3b0',44),('3d2',31)])
assert '鹰已降落'in line('3d2',4) and all('鹰落'in line('3d2',i)for i in [23,39])
assert '孟吉可德'in line('3b1',7)
print('scenes',len(S),'slots',slots,'raw coordinates',count,'voice tags',voice,'blank',sum(x.count('')for x in C.values()),'prompts',len(help_rows),'choices',sum(r['note'].startswith('选项')for r in supp),'name rows',len(meta)-len(S)-1)
if '--save'in sys.argv:
 for name,lines in [('标题与名字框-r02.tsv',meta),('原位-r02.tsv',summary)]:
  with (D/name).open('x',encoding='utf-8',newline='\n')as fp:fp.write('\n'.join(lines)+'\n')
