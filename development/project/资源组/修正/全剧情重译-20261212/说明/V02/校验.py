"""OTV V02 静态对位。python -X utf8 校验.py [场名或前缀 ...]，默认检查已写场；--freeze 全包完成后仅用一次。"""
import re, json, hashlib, sys
from pathlib import Path
v=Path(__file__).resolve().parent
w=v.parents[1]
g=next(x for x in v.parents if (x/'Galgame.md').exists())
b=g/'临时/全剧情重译资料-20261211-r01'
d=b/'02_工程双语与成品对照/项目六源双语/scene_otv.jsonl'
j=b/'01_日文原稿/OTV'
h=b/'04_原脚本与旧译索引/OTV/原脚本'
t=w/'译稿/otv'
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
load=lambda x:[json.loads(k) for k in x.read_text(encoding='utf-8-sig').splitlines()]
scenes=load(d)[12:]
people=json.loads((j/'说话人日文表.json').read_text(encoding='utf-8-sig'))
titles=['明日香缺席','额外的残务处理','藏人也缺席','屋顶午餐','帮林同学实现恋情','星期天出门去','第一次约会','再见，高内同学','鹰志与咲夜','冬日风暴','垂死的伊库鲁尔','贤者王复苏','失恋的伊库鲁尔','终章～林田同学和我～','解缆～对抗：羽田鹰志～','好幸福的小美咲','别认输，小美咲','好烦恼的小美咲','小美咲复活啦']
names={'女生徒':'女学生','鷹志':'鹰志','鷲介':'鹫介','美咲':'美咲','日和子':'日和子','狩男':'狩男','カケル':'翔','明日香':'明日香','小鳩':'小鸠','京':'京','蔵人':'藏人','高内':'高内','林さん':'林同学','朝ドラっぽい女子':'晨间剧女','車内アナウンス':'车内广播','二年生男子':'二年级男生','高内さん？':'高内同学？','火サスっぽい女':'悬疑剧女','紀奈子':'纪奈子','伽楼羅':'迦楼罗','階下からの声':'楼下传来的声音','麗しい声':'优美的声音','謎の声':'神秘的声音','男子Ａ':'男生Ａ','男子Ｂ':'男生Ｂ','女性客':'女性顾客','上級生Ａ':'高年级生Ａ','声':'声音','図書館職員':'图书馆职员','翔':'翔','咲夜':'咲夜','玉袋さん':'玉袋','玉袋もみ子':'玉袋揉子','デスっぽい声':'死神腔'}
terms={'林田さん':'林田同学','林さん':'林同学','羽田先輩':'羽田前辈','高内さん':'高内同学','フレイムバーズ':'火烈鸟','グレタガルド':'格雷塔迦露德','鷲介':'鹫介','奈落':'奈落','渡来さん':'渡来同学','森里君':'森里君','世界が平和でありますように':'愿世界和平','日和子さん':'日和子小姐','タカシ君':'鹰志君','羽田君':'羽田君','美咲さん':'美咲同学','小鳩さん':'小鸠','千歳さん':'千岁先生','アレキサンダー':'亚历山大','面談':'面谈','取り決め':'约定','スイッチオフ':'关闭开关','コックピット':'驾驶舱','スクランブル':'紧急出动','班長':'组长','委員長':'班长','山科さん':'山科同学','針生さん':'针生同学','渡来明日香':'渡来明日香','私立美空学園':'私立美空学院','美空学園':'美空学院','ギャルゲー':'美少女游戏','卒アル':'毕业纪念册','残務処理':'残务处理','ガルーダ':'伽鲁炟','伽楼羅':'迦楼罗','イーグル':'伊库鲁尔','タマちゃん':'小玉','死神サン':'死神先生','グロリアス':'GLORIOUS','ロイヒテン・グレタ':'洛伊希滕·格雷塔','角砂糖':'方糖','ファック':'法克','えっと':'那个','ええと':'那个'}
meta=['source\tscript\tid\tjp\tcn\tnote']
assert len(scenes)==len(titles)
def source(k,sc):
    s=sc['script']
    raw=(h/s).read_text(encoding='cp932')
    live=re.sub(r'(?m)^[\t ]*//.*$', '', raw)
    jp=load(j/(s+'.jsonl'))
    tasks=dict(re.findall(r'\[(Task\d+)\]\s*\{([^{}]*)\}',live))
    assert sc['next']==([] if s in ['M09_02','P03_01D'] else [scenes[k+1]['script']]) and sc['choices']==[]
    assert not re.search(r'^\s*:Choice\b',live,re.M)
    vs=sc['title_variants']
    assert len(vs)==(2 if s.startswith('P') else 1)
    assert [o['jp'] for o in vs]==re.findall(r':SceneName\s+"(.+?)"',raw)
    assert [sc['title_jp']]==re.findall(r':SceneName\s+"(.+?)"',live)
    for i,o in enumerate(vs):
        assert o['jp']==sc['title_jp']
        meta.append('\t'.join(['otv',s,'SceneName@'+str(o['offset']),o['jp'],titles[k],'原脚本起始章名' if not i else '工程 title_variants 同名副项，原脚本此处为注释，不增显示']))
    assert len(jp)==len(sc['lines'])==sc['line_count']
    assert sum(bool(x.get('voice')) for x in jp)==sc['voice_count']
    assert len(re.findall(r'(?m)^\s*:(?:Text|Message)\s+"',live))==len(jp),s
    for i,(o,l) in enumerate(zip(jp,sc['lines']),1):
        assert i==l['seq']==l['lineno']
        assert l['empty_slot']==(s=='M09_02' and i==1)==(o['jp']=='　')
        assert o['jp'].replace('\\n','\n')==l['jp'] and o.get('voice','')==l['voice'] and o.get('speaker_jp','')==l['speaker_jp'],(s,i)
        assert o['kind']==('synopsis' if i==1 and s.startswith('M') else 'message'),(s,i,o)
        key,field,num=o['id'].split(':')
        body=tasks[key]
        assert re.search(':'+field+r'\s+"(.+?)"',body)[1]==o['jp'],(s,i,o)
        if o.get('voice'):assert re.search(r':Voice\s+(\d+)',body)[1]==o['voice']
        if 'speaker_id' in o:
            sid=str(o['speaker_id'])
            assert re.search(r':Name\s+(\d+)',body)[1]==sid and people[sid]==o['speaker_jp'],(s,i,o)
            n=o['speaker_jp']
            assert names[n]==l['speaker'],(s,i,n,l['speaker'])
            meta.append('\t'.join(['otv',s,key+':Name:1',n,names[n],f'名字框 Name{sid}，seq {i}，按原位显示']))
for k,sc in enumerate(scenes):source(k,sc)
sel=tuple(x for x in sys.argv[1:] if not x.startswith('--'))
freeze='--freeze' in sys.argv
manifest=v/'V02-r01.sha256'
m=v/'补充.tsv'
assert not freeze or not sel
assert 29==sum(l['jp'].count('「　」') for sc in scenes for l in sc['lines'])
print(len(scenes),'scenes',sum(sc['line_count'] for sc in scenes),'slots',sum(sc['voice_count'] for sc in scenes),'voice',len(meta)-1,'supplement rows, 19 live titles, 4 commented, 29 blanks and one empty slot')
def check(sc,p):
    s=sc['script']
    z=p.read_bytes()
    assert not z.startswith(b'\xef\xbb\xbf') and not b'\r' in z and z.endswith(b'\n')
    lines=z.decode('utf8').splitlines()
    assert len(lines)==sc['line_count'],(s,len(lines),sc['line_count'])
    for i,(l,c) in enumerate(zip(sc['lines'],lines),1):
        x=l['jp']
        assert (c=='')==l['empty_slot'] and c.strip()==c and c.count('\\n')==x.count('\n'),(s,i,c)
        assert x.count('「　」')==c.count('　')==c.count('“　”')+c.count('‘　’'),(s,i,x,c)
        assert not re.search(r'\\(?!n)|[ぁ-ヿ「」『』,!?;:.\t]|(?<!…)…(……)*(?!…)|(?<!—)—(——)*(?!—)',c),(s,i,c)
        assert all(c.count(lf)==c.count(rt) for lf,rt in ['“”','‘’','（）','《》']),(s,i,c)
        if x.startswith('「') and x.endswith('」'):assert c.startswith('“') and c.endswith('”'),(s,i,x,c)
        if x.startswith('「')!=c.startswith('“') and '“' not in x and '「　」' not in x:print('quote',s,i,x,c)
        for jp,cn in terms.items():
            if jp in x and cn not in c:print('term',s,i,jp,c)
        for mark in '…！？':
            if x.count(mark)>c.count(mark):print('weaker',s,i,mark,c)
    print(s,len(lines),'slots',sum(y.count('\\n') for y in lines),'breaks',sc['voice_count'],'voice')
files=[d,j/'说话人日文表.json',Path(__file__),v/'梗与疑点.md',m,v/'前奏诗联校.py',v/'前奏诗联校差量.tsv',v/'前奏诗独译.tsv',w/'说明/P02/P02-r01.tsv']
for sc in scenes:
    s=sc['script']
    p=t/(s+'.txt')
    if freeze or manifest.exists() or (s.startswith(sel) if sel else p.exists()):check(sc,p)
    files.extend([j/(s+'.jsonl'),h/s,p])
if freeze:
    with m.open('x',encoding='utf-8',newline='') as f:f.write('\n'.join(meta)+'\n')
    with manifest.open('x',encoding='utf-8',newline='') as f:
        for p in files:f.write(sha(p)+'  '+p.relative_to(g).as_posix()+'\n')
if manifest.exists():
    assert m.read_text(encoding='utf8').splitlines()==meta
    for row in manifest.read_text(encoding='utf-8').splitlines():
        a,rel=row.split('  ',1)
        assert sha(g/rel)==a,rel
    print(manifest.name,sha(manifest),'OK')
