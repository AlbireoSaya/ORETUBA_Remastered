"""Compare the user-visible columns, never the archival source columns, with the Japanese."""
from book import *
from read_book import READ_COPY
import unicodedata as ud

KANA = re.compile('[\u3040-\u30fa\u30fc-\u30ff\u31f0-\u31ff\uff66-\uff9f\U0001aff0-\U0001afff\U0001b000-\U0001b16f]')
REPEAT = re.compile('[々〆〻〱-〵]')
HAN = re.compile('[㐀-䶿一-鿿豈-﫿\U00020000-\U000323af]')
JAPANESE = re.compile('拝|売|込|読|様|帰|本当|一生悬命|大丈夫|生徒|弁当|马鹿|案内|注文|御中|毕业式|取缔役|夜露死苦|荒鬼灿陀阿|初回特典|共依存|修学旅行|押忍')
CATEGORIES = {'ot/s01_04o':'古典语法', 'ot/s01_06b':'松饼双关', 'ot/s03_15b':'寻呼机输入',
              'ot/s03_15h':'寻呼机落款', 'ot/s03_16a':'寻呼机回扣', 'otp/staff':'演职员原署名'}


def pairs():
    for a,s,*_ in table(BOOK/'场次.tsv'):
        for k,site,kind,raw,name,_,jp,cn,*_,role in table(BOOK/a/(s+'.tsv')):
            yield k,site,role,jp,cn
            if raw or name:
                yield k,site,'名框',raw,name
    for f,i,j in [('场外显示',4,5),('旁读译文',1,2),('声轨另文',2,3),('提示名框',1,2),('NP逐次名框',2,3)]:
        for r in table(BOOK/'附表'/(f+'.tsv')):
            yield r[0],r[1] if f not in ('旁读译文','提示名框') else '',f+(r[2] if f=='场外显示' else ''),r[i],r[j]


def norm(s):
    return ''.join(c for c in ud.normalize('NFKC',display(SIZE_PREFIX.sub('',s))) if ud.category(c)[0] in 'LN')


def longest(jp,cn):
    # One representative longest contiguous Han match per entry. Never join across punctuation.
    top = ''
    for span in re.findall(HAN.pattern+'{4,}',jp):
        for start in range(len(span)-3):
            for stop in range(len(span),start+max(3,len(top)),-1):
                if span[start:stop] in cn:
                    top = span[start:stop]
                    break
    return top


def rare(c):
    try:
        c.encode('gb2312')
        return False
    except UnicodeEncodeError:
        return True


def check_edits():
    # Compare the actual products with the archived editions down to bytes.
    targets = [('ot/s01_01a.tsv','ot/s01_01a#5','“ぼく”','“僕(boku)”','scenes/ot/s01_01a.json'),
               ('附表/旁读译文.tsv','variant/B2120','《あたとど》','《泪有人懂》','readings.json')]
    old = OUT/'A1原件'
    text = (old/READ_COPY.name).read_bytes()
    for name,k,before,after,fn in targets:
        src = (old/'母稿'/name).read_bytes()
        line, = [l for l in src.splitlines() if l.startswith(k.encode()+b'\t')]
        ensure(line.count(before.encode())==1 and text.count(before.encode())==1,'旧稿定位',k)
        ensure(src.replace(line,line.replace(before.encode(),after.encode()))==(BOOK/name).read_bytes(),'超出指定字段',k)
        text = text.replace(before.encode(),after.encode())
        data = (BATCH/'script'/PRODUCT.relative_to(OUT)/fn).read_bytes()
        ensure(data.count(before.encode())==1 and data.replace(before.encode(),after.encode())==(PRODUCT/fn).read_bytes(),
               '运行正文、声号或旧档校验差量异常',fn)
    ensure(text==READ_COPY.read_bytes(),'阅读本差量')
    pos = [r[1:4] for r in table(BOOK/'附表/移植旁读.tsv') if r[6]=='variant/B2120']
    ensure(sorted(pos)==[['otr','s04_25b','FILE:6680:33'],['otv','S04_25B','Task840:Message:1']],pos)


def run():
    check_edits()
    counts, retained, same, normalized, names, grouped = (Counter() for _ in range(6))
    records = [['稿件ID','原位或声号','类别','检查项','日文','中文','最长同形汉字串','同现扩展字','关注词']]
    silent = {r[0] for r in table(BOOK/'附表/NP逐次名框.tsv') if not r[2] and not r[3]}
    for k,site,typ,jp,cn in pairs():
        counts[typ]+=1
        flags=[]
        ensure('ぼく' not in cn and 'あたとど' not in cn,'漏译或残留',k,site)
        if jp.strip() and not cn.strip():
            ensure(typ=='名框' and k in silent,'空译或漏名框',k,site)
            grouped['NP逐次调用无名框']+=1
        if KANA.search(cn) or REPEAT.search(cn):
            group = CATEGORIES[k.split('#')[0]]
            retained[group]+=1
            flags.append(group+('·假名' if KANA.search(cn) else '·叠字'))
        if '名框' in typ:
            ensure(not flags,'名框含假名',k)
            if cn.strip() and jp==cn:
                names[cn]+=1
            continue
        if not cn:
            continue
        if jp==cn:
            flags.append('原样')
            same[cn]+=1
        t=norm(cn)
        if t==norm(jp):
            cat='纯符号' if not t else '含假名' if KANA.search(cn) else '含汉字' if HAN.search(cn) else '数英'
            normalized[cat]+=1
            if t:
                flags.append('去标点后同形·'+cat)
        han=longest(jp,cn)
        uncommon=''.join(sorted(c for c in set(HAN.findall(cn)) if c in jp and rare(c)))
        words='、'.join(JAPANESE.findall(cn))
        if han: flags.append('连续汉字≥4')
        if uncommon: flags.append('日中同现非GB2312汉字')
        if words: flags.append('关注词')
        if flags:
            records.append([k,site,typ,'、'.join(flags),jp,cn,han,uncommon,words])
            grouped.update(flags)
    ensure(retained=={'古典语法':2,'松饼双关':4,'寻呼机输入':7,'寻呼机落款':4,'寻呼机回扣':7,'演职员原署名':25},retained)
    ensure(grouped['原样']==77 and sum(names.values())==25168 and len(names)==47,'同形数变化')
    report=dict(字段数=counts,同形非空名框=names,逐字相同非空文本=same,去标点空白并统一宽度=normalized,
                假名或叠字=retained,多项可重叠=grouped,详情行数=len(records)-1)
    put(OUT/'日文复核.tsv',dump_tsv(records))
    put(OUT/'日文复核.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    run()
