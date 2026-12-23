"""V02-r02。默认核冻结版；--live 对照在用 OTP，--freeze 仅用于首次生成。"""
import sys, contextlib, csv, io, json, re, hashlib
from pathlib import Path
v=Path(__file__).resolve().parent
w=v.parents[1]
g=next(x for x in v.parents if (x/'Galgame.md').exists())
t=w/'译稿/otv'
out=w/'译稿/otp'
arc=v/'旧版-r01'
prev=v/'V02-r01.sha256'
fixed=v/'V02-r02.sha256'
delta=v/'返修差量-r02.tsv'
report=v/'前奏诗联校结果-r02.tsv'
paired=v/'前奏诗对位-r02.tsv'
audit=w/'独审/Q06-r01.md'
freeze='--freeze' in sys.argv
live=freeze or '--live' in sys.argv
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
def lines(f):return f.read_text(encoding='utf-8-sig').splitlines()
def rows(f):return list(csv.DictReader(lines(f),delimiter='\t'))
def head(text):return hashlib.sha256(('\n'.join(text)+'\n').encode('utf8')).hexdigest()
def emit(p,data):
    with p.open('x',encoding='utf8',newline='') as f:f.write('\n'.join(data)+'\n')
assert sha(audit)=='fc5a3b903c9f08904dece7983b1199a6756a3e7e9f86da6d1ad160f5f7c5b4b1'
assert sha(prev)=='cf62063f175f9305e8d86a2c98670906861a785d77cfeb8b8caa52505dcef7c4'
changes={'M03_02':[166,262,284],'M04_03':[263],'M05_02':[128],'M06_02':[101,134,151],
         'M07_01':[167,181],'M08_01':[29,127,153,198,262,263,272],'M09_01':[8],'M09_02':[11],
         'P03_01A':[4,47],'P03_01B':[17],'P03_01C':[31,122],'P03_01D':[97,122]}
assert sorted(p.stem for p in arc.glob('*.txt'))==sorted(changes)
def baseline(p):return arc/p.name if p.parent==t and p.stem in changes else p
paths=[]
for row in lines(prev):
    a,rel=row.split('  ',1)
    p=g/rel
    assert sha(baseline(p))==a,p
    paths.extend([p,baseline(p)])
assert len(lines(prev))==66
# 已核哈希的旧版校验入口中，复用原始源位检查与文本检查函数，旧版对活动文件的哈希比较由上面的归档对位承担。
checkfile=v/'校验.py'
setup=checkfile.read_text(encoding='utf8').split('\nfor sc in scenes:\n')[0]
q={'__file__':str(checkfile)}
args=sys.argv
sys.argv=[str(checkfile)]
exec(compile(setup,str(checkfile),'exec'),q)
sys.argv=args
scenes,check,src,load,meta=[q[k] for k in ('scenes','check','j','load','meta')]
assert lines(v/'补充.tsv')==meta and len(meta)==1926
assert sum(':Name:' in r for r in meta)==1902
diff=['source\tscript\tseq\tid\tspeaker_jp\tvoice\tjp\tV02_r01\tV02_r02\t前一槽\t后一槽']
cn={}
trans=[]
for sc in scenes:
    s=sc['script']
    p=t/(s+'.txt')
    with contextlib.redirect_stdout(io.StringIO()) as buf:check(sc,p)
    output=buf.getvalue().splitlines()
    print(output[-1])
    for warning in output[:-1]:
        assert warning.startswith('quote '),warning
        trans.append(warning.split(' ')[1:3])
    old=lines(baseline(p))
    updated=cn[s]=lines(p)
    assert len(old)==len(updated)
    jp=load(src/(s+'.jsonl'))
    changed=[i for i,(x,y) in enumerate(zip(old,updated),1) if x!=y]
    assert changed==changes.get(s,[]),(s,changed)
    for i in changed:
        r=jp[i-1]
        rec=['otv',s,str(i),r['id'],r.get('speaker_jp',''),r.get('voice',''),r['jp'],old[i-1],updated[i-1],updated[i-2],updated[i]]
        assert all('\n' not in x and '\t' not in x for x in rec)
        diff.append('\t'.join(rec))
assert trans==[['M04_03','97'],['M04_03','183'],['P03_01D','79']],trans
alltext=[l for z in cn.values() for l in z]
assert len(alltext)==3204 and alltext.count('')==1 and sum(l.count('\\n') for l in alltext)==27 and sum(l.count('　') for l in alltext)==29
assert sum(sc['voice_count'] for sc in scenes)==1301 and len(diff)==27
def get(s,i):return cn[s][i-1]
assert '常有' in get('M03_02',166) and '受得住' in get('M03_02',262)
assert not re.search('[他她]',get('M04_03',263)) and '下回' in get('M04_03',286)
assert get('M05_02',128).endswith('。Ｎａｖｅｌ。') and 'Takashi' in get('M07_01',50) and 'Yōji' in get('M07_01',51)
assert all('唔' in get(s,i) and '嗯' not in get(s,i) for s,i in [('P03_01A',4),('M09_01',8),('M08_01',29)])
assert '嗯' in get('M08_01',33)
assert all('玉泉' in get('M07_01',n) and '多摩泉' not in get('M07_01',n) for n in [167,181])
assert '多摩泉小姐' in get('M08_01',127) and '日和子小姐' in get('M07_01',169)
assert not any('病例' in get('M08_01',n) for n in [153,198])
assert '喜欢上她' in get('M08_01',263) and '谢谢您选了我' in get('M08_01',272) and '对不起' in get('M08_01',274)
assert '可以谈恋爱' in get('M08_01',266) and '可以谈恋爱' in get('M09_02',7)
assert '我撇下好朋友，拔腿就跑' in get('P03_01B',125) and '坐到自己座位上以后' in get('P03_01B',127)
print('V02-r01 via 12 archives OK; 26 changed slots, 27 breaks, 1 empty, 29 masks')
# 对位 P02。按本侧中文及该侧原有标题和控制还原 P02 的 r01 和联校版，以两版各自哈希作核据。
m=w/'说明/P02'
prior={r['script']:r for r in rows(m/'P02-r01.tsv')}
basep=m/'P02-r02.tsv'
assert sha(basep)=='5b525507b4ff0bb99cfd1a51c01f505125f5b2967a0c09c9cdd4c61e860d3813'
paths.append(basep)
fixed_p={r['script']:r for r in rows(basep)}
archive_delta={(r['otv_script'],int(r['otv_seq'])):r for r in rows(v/'前奏诗联校差量.tsv')}
assert len(archive_delta)==40
titles={r['script']:r for r in rows(v/'补充.tsv') if r['id']=='SceneName@27' and r['script'].startswith('P03')}
newfive={'A4':'んっ 气声用唔。','A47':'载客率修饰车厢。','C31':'被孤独的海洋淹没，留出下句救赎。','C122':'扣帽子，避免混用背黑锅。','D122':'再度奔跑，心情已变。'}
reword={'B17':'前往校园，刚开始下天桥。','D97':'据伞致谢，保留大叔所说借伞与美咲记得的给伞两种表述。'}
stable=['otv_script\totv_seq\totp_script\totp_seq\totp_id\tP02_r01\tV02_r01\t统一稿\t处置\t理由']
pcs=['otv_script\totp_script\t共用槽\totp首槽标题\totp字号数\totv有声\totp有声\tP02_r01_SHA256\tOTP联校版_SHA256\tOTV联校版_SHA256']
prefix=[]
voices=[]
mismatch=[]
tog=0
for letter in 'ABCD':
    s='P03_01'+letter
    op=s.lower()
    otp_src=src.parent/'Prelude'/(op+'.jsonl')
    assert sha(otp_src)==prior[op]['原稿SHA256']
    paths.append(otp_src)
    oj=[r for r in load(otp_src) if r['kind']!='ascii']
    ov=load(src/(s+'.jsonl'))
    assert oj[0]['jp']==titles[s]['jp']==prior[op]['title_jp']
    assert titles[s]['cn']==prior[op]['title_cn候选']
    assert len(ov)==len(oj)-1
    vp=t/(s+'.txt')
    before=lines(baseline(vp))
    oldotp=[titles[s]['cn']]
    newotp=[titles[s]['cn']]
    leadnum=0
    for i,(a,y) in enumerate(zip(ov,oj[1:]),1):
        tag=letter+str(i)
        jp=y['jp'].removesuffix('$')
        lead=re.match(r'^<-?\d+>\\',jp)
        ctrl=''
        if lead:
            ctrl=lead[0]+'\\'
            jp=jp[len(lead[0]):]
            prefix.append(tag)
            leadnum+=1
        assert a['jp']==jp
        if a.get('speaker_jp','')!=y['speaker_jp'] or bool(a.get('voice'))!=bool(y['voice']):
            voices.append((tag,a['id'],y['id'],y['speaker_jp'],y['voice']))
        prev_v=before[i-1]
        now=get(s,i)
        d=archive_delta.get((s,i))
        prev_p=prev_v
        if d:
            assert d['V02_r01正文']==prev_v and int(d['otp_seq'])==i+1 and d['otp_id']==y['id']
            prev_p=d['P02_r01正文']
            why=reword.get(tag,d['理由'])
            status='按原联校' if now==prev_v else '原联校再润'
            assert (now!=prev_v)==(tag in reword)
        elif tag in newfive:
            status='两版同修'
            why=newfive[tag]
        else:assert now==prev_v
        if d or tag in newfive:
            stable.append('\t'.join([s,str(i),op,str(i+1),y['id'],prev_p,prev_v,now,status,why]))
        oldotp.append(ctrl+prev_p)
        newotp.append(ctrl+now)
        tog+=1
    assert head(oldotp)==prior[op]['译稿SHA256']
    assert head(newotp)==fixed_p[op]['译稿SHA256']
    assert fixed_p[op]['title_cn候选']==titles[s]['cn'] and fixed_p[op]['title_jp']==titles[s]['jp']
    if live:
        real=lines(out/(op+'.txt'))
        assert len(newotp)==len(real)
        mismatch.extend((op,n,a,z) for n,(a,z) in enumerate(zip(newotp,real),1) if a!=z)
        if not mismatch:assert head(newotp)==sha(out/(op+'.txt'))
    pcs.append('\t'.join([s,op,str(len(ov)),titles[s]['cn'],str(leadnum),str(sum(bool(z.get('voice')) for z in ov)),str(sum(bool(z.get('voice')) for z in oj)),head(oldotp),head(newotp),sha(vp)]))
assert prefix=='A35 B13 B42 B63 B69 B80 B123 B148 C19 C33 C38 C42 C158 D40 D121'.split()
assert voices==[('A98','Task1510:Message:1','PC:11192:0','高内','MAS0044')]
assert tog==581 and len(stable)==46
print(tog,'equal JP, 4 titles,',len(prefix),'OTP sizes,',len(voices),'voice/name differences, 40 prior and 5 joint changes')
if live:
    assert not mismatch,(len(mismatch),mismatch[:4])
    print('Live OTP same after 4 titles, 15 controls, 581/581')
paths.extend([prev,audit,v/'返修说明-r02.md',Path(__file__),delta,report,paired])
paths=list(dict.fromkeys(paths))
if freeze:
    assert all(not f.exists() for f in [delta,report,paired,fixed])
    emit(delta,diff)
    emit(report,stable)
    emit(paired,pcs)
    emit(fixed,[sha(p)+'  '+p.relative_to(g).as_posix() for p in paths])
if fixed.exists():
    assert lines(delta)==diff and lines(report)==stable and lines(paired)==pcs
    assert lines(fixed)==[sha(p)+'  '+p.relative_to(g).as_posix() for p in paths]
    print(fixed.name,len(paths),'files',sha(fixed),'OK')
