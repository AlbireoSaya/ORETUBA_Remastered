"""Record the unchanged R09 watch observations and the basis of each disposition.
An observation stays an observation unless a later signed visual record supersedes it.
"""
from __future__ import annotations
import argparse
from collections import Counter
from review_more import previous,prepare,review,PREV,U,H,read,sha,dump,checked

# Grouping is solely by the observed feature. The individual signed statements,
# screen rectangles and magnifications remain in each row.
RECHECK={87:'鼻侧仍有离开闭睫的棕笔，延展原睫遮挡范围。',
    96:'右上睑出现浅波形复线，局部平缓上睑取色。',
    126:'左额发在原比例下可见平端，按同束方向伸长。',
    190:'右下红棕色短痕落在原睫末端，调整下界后再验。'}
RETAIN={
    1:'闭睫中央竖纹很淡，未见重新切断侧发。',
    2:'画右睫尾下只留微点。放大定位，原尺寸未见长痕。',
    3:'放大可分出一点和明暗差，未形成不连续硬边。',
    4:'深点很小且在睫尾与发端之间，保留原发线。',
    5:'画右发尾短缺口仍记观察。扩大补色可能损伤浅色发边。',
    6:'睫尾近发侧有短折和极淡竖纹，未见成片越界。',
    9:'漫画式睫尖和细亮笔保留。眼下旧框已经很淡。',
    10:'上侧发角在两倍可辨，范围小，眉形和双人边界保留。',
    20:'低侧睫尾的短浅角在发尖接触处，原轮廓未中断。',
    23:'旧短痕只余两点，未见再现的平行带。',
    24:'棕点靠近原颊部白点，留住白点和腮红笔画。',
    31:'外端短褐角与上睫原位重合。保留交界阴影。',
    34:'微点放大可见，原尺寸双眉和眼下轮廓完整。',
    36:'原深发与浅皮相接处有小折。第二位可见眼无旧弧线。',
    39:'金发下缘有浅缺口和褐点，未见大块断发。',
    40:'极淡两点原比例难辨，未损失眉形。',
    43:'睫尾微角及两点靠近原汗珠，保留汗珠和腮红。',
    46:'侧发小角两倍较清晰。半闭瞳光相邻，不扩大遮挡。',
    51:'画左只有一点，双人发际原方片均已收回。',
    52:'两粒小点在细发下方，不改变连续的发线。',
    54:'近看仅剩极小微点，半闭发梢未粘连。',
    55:'后排单眼贴蓝发，微尖在放大核查中可辨。',
    56:'微点在睫线中段下方，不截断两侧发束。',
    57:'两点很浅，闭睫与眉线分开。',
    58:'小突边贴近侧发线，留住细束和眉弧。',
    61:'极短暗尖与原睫末端接近，邻近额发和痣不动。',
    62:'淡紫点放大可见。保留与痣相邻的小范围。',
    63:'黑发边上的微小亮阶已缩窄，未形成独立大角。',
    66:'放大可辨的内眦小点未与发根连成断线。',
    75:'浅斜边靠近腮红，两倍才见锯齿，留住原红晕。',
    76:'闭睫末端轻折，半闭无扩大。',
    78:'差分笔触已保留，内侧浅平面的边缘靠近红色发梢。',
    88:'原下缝已闭合，微角放大才可辨。',
    90:'镜片高光和鼻梁连续，发梢局部钝口另核连续相。',
    91:'两细发近同向，未越眉，保留镜片细亮线。',
    92:'眼外棕点小，闭合笔触上的亮纹来自同图风格。',
    95:'后排斜发附近短平面，放大可分，侧护及眉线另有数值核验。',
    97:'竖线消退，发际仅有小阶，未见重睫。',
    100:'后排内眦微尖与发束接近，前后双眉保留。',
    109:'前后人物只有眼角小折和淡点，原亮边已淡。',
    110:'右睫浅折较轻，另一位的细点在腮红旁。',
    111:'半闭睫尾轻折，面侧微阶未扩大。',
    112:'仅一位有标眼，睫尾贴发短折无跨人干扰。',
    116:'左睫中段仍略折，眼下亮框已弱化为淡弧。',
    119:'旧长线仅余一点，未与原脸缘高光连为一段。',
    120:'下部桃色与红晕略有差异，保留红晕层次。',
    122:'腮红上方仍偏平，未见旧白三角。',
    123:'右外发际轻折，斜发主体和下缘均连续。',
    125:'前景发尖略钝，后排脸缘角块已收。',
    129:'数束发尖偏钝，睫尾近发际处衔接略直。',
    132:'耳侧白缺口消退。外睫贴发处仍有微阶。',
    140:'原双上睑与虹膜重影已消，留下很淡的闭睫弧。',
    145:'细暗点只在高倍率可辨，前后斜睫和半闭线已接通。',
    150:'鼻侧小折属于同条睫线，未见分离瞳孔。',
    151:'鼻侧细阶下有极淡斜痕，额发主体连续。',
    159:'棕红微点与小钝梢仍保留，未见矩形补片。',
    164:'左上淡折边与右下小点主要在放大时可辨。',
    167:'后排上睑处有极浅平行折，旧竖纹消退。',
    170:'临近原红晕仍可见小亮点，未见大块越界。',
    175:'极细竖纹和小粉色色差，保留睫末笔锋。',
    181:'左眼鼻侧稍生硬，右侧窄纹不构成长条色带。',
    185:'亮笔来自同画闭眼差分 NAR25A，未另添亮点。左外微角另记。',
    187:'低对比浅弧和浅 V 线在放大下可见。',
    191:'侧缘微凸在放大后可见，保留原腮红与眉线。',
    192:'睫中央几条浅纹未跨出睫线，贴发处局限于细亮边。',
    195:'两侧方块收回，外侧小折靠近发边。',
    198:'交界红线末端仍有小凸，避免擦去原脸部线稿。',
    199:'脸缘红线末端稍平。与相近差分一致保留。',
    200:'小凸延续原脸缘，半闭眉与睫尾仍分离。',
    201:'浅突边靠近红色线稿，不使用固定色块填平。',
    203:'内侧小折在线宽改变处，另一人发卡下无旧上睫。',
    204:'内侧细线与粗线连接略直，发卡与眉形保留。',
    209:'近鼻侧小点贴近斜线末端，面积小。',
    218:'银发、眼镜、眉线接近，两倍以上见短点，不扩大眼部遮挡。',
    219:'银灰发束前置，睫尖一点保留，避免误擦镜框。',
    220:'下弧和暗点细小，右侧发梢放大可辨小折。',
    221:'下内角微棕点与外尾淡线保留，原过亮片已收。',
    232:'发际小平角和鼻侧极细棕点均未形成分离眼线。',
    235:'保留脸缘高光和外端细笔，旧肤色三角已缩小。',
    239:'发隙浅斜面和极小浅点保留，原眉线连续。'
}

def classify(write=False):
    rows=previous()
    revised,signature=prepare(11)
    seen={q['n'] for q in revised}
    grades=Counter(r['current']['adjudication'] for r in rows if r['n'] in seen)
    assert grades==Counter(issue=28,watch=9,ok=1)
    skip=[r for r in rows if r['n'] not in seen and r['current']['adjudication']=='watch']
    assert len(skip)==84 and {z['n'] for z in skip}==(set(RECHECK)|set(RETAIN))
    assert not set(RECHECK)&set(RETAIN)
    data=[]
    for row in skip:
        n=row['n']
        data.append(dict(n=n,id=row['id'],asset_sha256=row['asset_sha256'],verdict='watch',
            disposition='trial14' if n in RECHECK else 'retain_watch',
            reason=RECHECK.get(n,RETAIN.get(n)),reference=row['current']['observation']))
    approved={}
    for group in PREV:
        notes,sig=review(group,3,revised)
        approved[group]=dict(sha256=sig,grades=dict(Counter(z['verdict'] for z in notes)))
    index=dict(signed=signature['label'],reference=sha(U/'events-r09.jsonl'),r11=approved,
               revised=dict(grades),previous_watch=len(skip),retry=sorted(RECHECK),unchanged=len(RETAIN))
    if write:
        index['rows']=checked(U/'watch-r09.jsonl',dump(data))
        print(checked(U/'watch-r09.json',dump([index])))
    print(index)
    return data,index

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    classify(ap.parse_args().write)

