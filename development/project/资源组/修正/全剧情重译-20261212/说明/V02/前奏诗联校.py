"""联校已经独译、回读的两组候选，按逐句取舍重排 PSV 独占的四场正文。仅首轮生成可带 --apply，平时只读。"""
import csv, json, re, hashlib, sys
from pathlib import Path
v=Path(__file__).resolve().parent
w=v.parents[1]
g=next(x for x in v.parents if (x/'Galgame.md').exists())
b=g/'临时/全剧情重译资料-20261211-r01/01_日文原稿'
t=w/'译稿'
first=v/'前奏诗独译.tsv'
delta=v/'前奏诗联校差量.tsv'
apply='--apply' in sys.argv
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h,delimiter='\t'))
def lines(f):return f.read_text(encoding='utf-8-sig').splitlines()
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def emit(f,items):
    with f.open('x',encoding='utf-8',newline='') as h:h.write('\n'.join(items)+'\n')
frozen={l['script']:l for l in rows(w/'说明/P02/P02-r01.tsv')}
# 逐句比较 V02 独译和 P02-r01 新译后择优。以下为 V02 句号；末项空值取 V02 独译，其余取两版合校结果。
decisions="""A9|去掉汗味前的虚顿，以“汗味”和“味道”承接。
A18|她邀请听众同庆一周年，仍是殷勤口吻。
A29|回应道歉用“没事”，保留吞吐。|第二次是“啊，抱歉”“没、没事”。
A34|中文省略号结句。|啊，多么可靠的前辈……
A38|朝令夕改，与上一句请求大家别挤相连。
A40|中文省略号结句，避免“而且糟糕了”硬转。|哎呀，不好了，前辈看上去好难受！讨厌，怎么办……他会不会在想，这个女孩子可真沉啊……
A72|高内听了怪话反问，依分表。|“哈？”
A84|与前句存入和后文保存记忆一致，补回追问的语气。
A87|えっと 依表用“那个”。|“那个，是这样的，刻在脑子里的信息，是会随着时间慢慢淡去的。”
B15|唤醒记忆无须加“亲手”。
B17|美咲走下天桥的台阶，并非要往桥底下走。|我用手心捂住脸颊，不用看也知道，肯定红透了。不知不觉，两只脚已经迈下了美空学院门前那座天桥的台阶。
B45|ええと 依表用“那个”，保留跟踪狂的谦辞掩饰。|我这么一说，好朋友小玉就管我叫跟踪狂。那个……与其说是一直，不如说，我时常在法律许可的范围内，有幸瞻仰一下前辈的风采。
B49|決まった女性 是已经有固定女友，区别于自己也有心上人。
B99|小玉一声禁止有两层含义，接得更直。
B115|ちょっと 保留三次，她只有第三次才敢说下去。
B139|中文省略号结句。|唉……可是呢，怎么心里还是有点受打击啊……
B140|通じていた 带私通之感，夸大背叛，接前后两个美化委员的笑话。|我的好朋友总共就那么几个，居然还有一个背着我，跟我的情敌暗通款曲。
C13|夸张反复的是“死”，不叠“肯定”“定了”。
C14|小玉计较自己被反复杀死，回扣上句。
C22|先安静，后出现特别吵的人。
C28|えっとえっと 按表保留两次。
C62|满分５分，避免让中文读者误会她美术不及格。|“交给我吧，我美术可是拿了满分５分的，看我大笔一挥，让真相大白于天下。还能捧个普、普～、普～什么奖回来呢。”
C103|一心向往恋爱的少女不用全国上下一心的口号。|“是呀，我上网的时候常看到哦，全国各地那些憧憬着恋爱的少女们，一个个都喘着粗气，盼着细川老师那甜得要～命的爱情故事呢？”
C108|ええと 依表，加口头停顿。|“就说到，那个，叫什么来着，琳达喜欢的那个人。原田同学？”
C137|编故事的两人谈世界观，保住创作语境。|“对呀～，就他一个人破坏世界观嘛。说起来，这里面为什么会有个Ｈ来着？”
C142|看见不想见的前辈，顺过语序。
C150|叙述中店名用外双引号。
C153|“出了名的见个女孩”断句不明。|“而且我也是后来才知道，那人还挺有名呢，出了名的爱搭讪，见个女孩子就上去搭话。”
C161|中文省略号结句。
C164|居たたまれない 是坐立不安，并非无法坐下。|“诶诶～，可是我，怎么说呢，实在是坐立难安……呜呜呜。”
D29|再次接上句的矛盾和苦恼。
D51|道歉变成顶嘴。
D54|内心独白结句口语一些。
D68|工作人员大叔改自然称呼，保留下句和第71句的大叔。|图书馆的大叔催我出门，语气里满是歉意。
D69|图书馆大叔劝孩子打电话时说妈妈，美咲心里才说母亲。|“要不，你看，给你妈妈打个电话，让她来接你，好不好？”
D89|谢谢与您之间有气口，避免“谢谢，您”念成两句。
D97|“给你吧”未必是借伞，えっと 依表。|“嗯，我决定了，我要去跟前辈道谢，谢谢他那天给我伞。然后，告诉他我的名字，虽然已经知道了，还是要问问前辈的名字，还有，那个，再聊些什么……”
D118|带着鼻音，掩饰失落。
D126|按 OT 纪奈子对日和子昵称，已和总控确认。
D132|同 D126，回扣眼下这位朋友。"""
choice={}
for l in decisions.splitlines():
    key,why,*custom=l.split('|')
    assert key not in choice and len(custom)<=1
    choice[key]=(why,custom[0] if custom else None)
if apply:
    assert not delta.exists() and not first.exists() and not (v/'V02-r01.sha256').exists()
prev={} if apply else {(r['script'],int(r['seq'])):r['cn'] for r in rows(first)}
draft=['source\tscript\tseq\tcn']
diff=['otv_script\totv_seq\totp_script\totp_seq\totp_id\tP02_r01正文\tV02_r01正文\t理由']
assert len(choice)==len(decisions.splitlines())
tot=prefix=0
changes=[]
to_write={}
for c in 'ABCD':
    ps='P03_01'+c
    op=ps.lower()
    vp=t/'otv'/(ps+'.txt')
    base=b/'Prelude'/(op+'.jsonl')
    cmp=t/'otp'/(op+'.txt')
    assert frozen[op]['原稿SHA256']==sha(base)
    if apply:assert frozen[op]['译稿SHA256']==sha(cmp)
    ov=lines(vp)
    source=[json.loads(l) for l in lines(b/'OTV'/(ps+'.jsonl'))]
    otp=[z for z in map(json.loads,lines(base)) if z['kind']!='ascii']
    if apply:pt=lines(cmp)
    else:
        # 联校后，P02 可按主笔安排另行修订。用差量逆推出 P02-r01 正文，以其冻结哈希验证，不读取后续活动稿。
        old={int(r['otv_seq']):r['P02_r01正文'] for r in rows(delta) if r['otv_script']==ps}
        pt=[frozen[op]['title_cn候选']]
        for i,oj in enumerate(otp[1:],1):
            pref=re.match(r'^<-?\d+>\\',oj['jp'])
            pt.append((pref[0]+'\\' if pref else '')+old.get(i,ov[i-1]))
        assert hashlib.sha256(('\n'.join(pt)+'\n').encode('utf8')).hexdigest()==frozen[op]['译稿SHA256']
    assert len(ov)==len(source)==len(otp)-1==len(pt)-1
    assert pt[0]==frozen[op]['title_cn候选'] and otp[0]['jp']==frozen[op]['title_jp']
    selected=[]
    for i,(x,y) in enumerate(zip(source,otp[1:]),1):
        tot+=1
        key=c+str(i)
        jp=y['jp'].removesuffix('$')
        tag=re.match(r'^<-?\d+>\\',jp)
        cc=pt[i]
        if tag:
            lead=tag[0]+'\\'
            assert cc.startswith(lead)
            cc=cc[len(lead):]
            jp=jp[len(tag[0]):]
            prefix+=1
        assert jp==x['jp'] and '\\' not in cc,(key,jp,x['jp'])
        if x.get('speaker_jp','')!=y['speaker_jp'] or bool(x.get('voice'))!=bool(y['voice']):
            changes.append((key,x['id'],y['id'],y['speaker_jp'],y['voice']))
        orig=ov[i-1] if apply else prev[ps,i]
        draft.append('\t'.join(['otv',ps,str(i),orig]))
        if key in choice:
            why,manual=choice[key]
            cn=manual or orig
            assert cn!=cc,(key,cc)
            diff.append('\t'.join([ps,str(i),op,str(i+1),y['id'],cc,cn,why]))
        else:cn=cc
        selected.append(cn)
    to_write[vp]=selected
    if not apply:assert selected==ov
assert changes==[('A98','Task1510:Message:1','PC:11192:0','高内','MAS0044')],changes
assert tot==581 and prefix==15 and len(diff)-1==len(choice)
if apply:
    emit(first,draft)
    emit(delta,diff)
    for p,cn in to_write.items():p.write_text('\n'.join(cn)+'\n',encoding='utf8',newline='')
else:assert draft==lines(first) and diff==lines(delta)
print(tot,'equal Japanese slots,',prefix,'OTP-only prefixes,',len(diff)-1,'proposed deltas to P02-r01.',changes)
