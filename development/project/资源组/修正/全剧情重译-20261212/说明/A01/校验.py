from pathlib import Path
import hashlib,json,re,sys
D=Path(__file__).resolve().parent
W=D.parents[1]/'译稿/ota'
P=next(p for p in D.parents if (p/'Galgame.md').exists())/'临时/全剧情重译资料-20261211-r01'
B=P/'02_工程双语与成品对照/项目六源双语/scene_ota.jsonl'
S={r['script']:r for r in map(json.loads,B.read_text('utf-8-sig').splitlines()) if r['script'].startswith('11_')}
H=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
rows=['script\tlines\tvoiced\tblank\tlongest\tcn_sha256\tjp_sha256\tscene_sha256']
terms={'針生さん':'针生同学','渡来さん':'渡来同学','山科さん':'山科同学','羽田君':'羽田君','グレタガルド':'格雷塔迦露德','アルバトロス':'信天翁大厦','高内':'高内','美空学園':'美空学院','針生先輩':'针生前辈','森里':'森里','鷹志':'鹰志','明日香':'明日香','小鳩':'小鸠','咲夜':'咲夜','柳木原':'柳木原','佐久間':'佐久间','ウイングクエスト':'WING QUEST','パヤシダ':'林田'}
for n in list(S)[:int(sys.argv[1])]:
 f=W/(n+'.txt');j=P/'01_日文原稿/OTA'/(n+'.jsonl');src=list(map(json.loads,j.read_text('utf-8-sig').splitlines()))
 cn=f.read_text('utf8').splitlines()
 assert len(src)==len(cn)==len(S[n]['lines']),(n,len(src),len(cn))
 for i,(r,g,c)in enumerate(zip(src,S[n]['lines'],cn),1):
  a=r['jp']or''
  assert g['seq']==i and a==g['jp'] and (r['voice']or'')==(g['voice']or'') and (r['speaker_jp']or'')==(g['speaker_jp']or''),(n,i,'align')
  assert bool(c)==((n,i)not in [('11_3b0',82),('11_3d0',61)]),(n,i,'empty')
  assert not re.search(r'[\t「」『』ぁ-ヿ　,!?:;\\]|(?<!…)…(?!…)|(?<!—)—(?!—)',c) and c==c.strip(),(n,i,c)
  assert all(c.count(x)==c.count(y) for x,y in ('“”','‘’','《》','（）')),(n,i,c)
  if a.startswith('「') and not c.startswith('“') or a.startswith('『') and not c.startswith('‘'):print('Q',n,i,c)
  for jp,zh in terms.items():
   if jp in a and zh not in c:print('T',n,i,jp,c)
 rows.append('\t'.join(map(str,[n,len(cn),sum(bool(x['voice'])for x in src),cn.count(''),max(map(len,cn)),H(f),H(j),hashlib.sha256(json.dumps(S[n],ensure_ascii=False,sort_keys=True).encode()).hexdigest()])))
 print(n,len(cn),cn.count(''),H(f)[:12])
if len(sys.argv)>2:
 with (D/sys.argv[2]).open('x',encoding='utf8',newline='\n')as fh:fh.write('\n'.join(rows)+'\n')
