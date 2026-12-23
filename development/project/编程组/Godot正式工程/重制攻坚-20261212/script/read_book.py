"""Make a single searchable Chinese reading copy solely from 母稿. No engine files required."""
from book import *
from argparse import ArgumentParser

READ_COPY = HERE/'《我们没有翅膀 重制版》全剧情剧本.txt'
SECTIONS = {
    'ot':'本篇 · PC',
    'ot_extra':'本篇 · PC 亚衣增补',
    'otr':'全年龄 R · 亚衣与衔接',
    'otv':'PS Vita · 美咲与衔接',
    'ota':'After Story · 后日谈',
    'otp':'Prelude · 前奏诗',
    'np':'NavelPlus · 明日香短篇',
}


def visible(s):
    return SIZE_PREFIX.sub('',display(s),count=1).replace('\n','\n          ')


def reading(root=BOOK):
    catalog = table(root/'场次.tsv')
    annex = root/'附表'
    validate_structure(root)
    scenes = {(a,s):table(root/a/(s+'.tsv')) for a,s,*_ in catalog}
    ensure(len(scenes)==733 and sum(map(len,scenes.values()))==99666,'导读场数')
    values = {r[0]:r[7] for rows in scenes.values() for r in rows}
    more = table(annex/'场外显示.tsv')
    values.update({r[0]:r[5] for r in more})
    values.update({r[0]:r[2] for r in table(annex/'旁读译文.tsv')})
    extra = defaultdict(list)
    for ident,site,kind,sid,jp,cn,note in more:
        a,s,num = bucket(ident)
        label = kind
        if kind=='补显':
            label = (note.split(' ')[0] if a=='ot' else ('门牌' if (s,site)==('02_03f','PC:444:0') else '停顿'))
        if kind=='诗图':
            label = '开篇诗 ' + sid[6:8]
        extra[a,s].append((ident,site,label,'',cn))
    np = defaultdict(list)
    for ident,pc,raw,name,voice in table(annex/'NP逐次名框.tsv'):
        np[ident].append((pc,name))
    prompts = {sc:name for sc,raw,name,voice in table(annex/'提示名框.tsv')}
    choices = defaultdict(list)
    for code,ident in table(annex/'NP选项.tsv'):
        choices[ident].append(code)
    alt = {ident:(voice,cn) for ident,voice,jp,cn,seconds,digest in table(annex/'声轨另文.tsv')}
    op16 = {r[0]:r[4] for r in table(annex/'亚衣拒绝支.tsv')}
    out=[]
    line=out.append
    line('我们没有翅膀 重制版　｜　全剧情剧本')
    line('　　中文阅读本　·　含全部分支、成人内容和结局剧透')
    line('')
    line('这份阅读本由同目录的「母稿」统一生成。要修订文字，请修改母稿后重新导出。')
    line('用 Ctrl+F 搜索一句话、章题、人物名或稿件 ID。例如检索 ot/s01_03b#77 可直接找到该句。')
    line('按来源、场景与原位排列。相邻场景可能属于互斥分支。每场的路线索引供查找，实际进入条件由游戏判定。')
    line('【】内为显示名，〔〕内为编辑标记。正文外的声轨另读、移植旁读和回访索引单独标识。')
    line('正文保留原译标点，字号控制只在游戏里生效。NP 同一句有多个调用时，在句后列出 CODE。')
    line('空位按原样登记。系统文字、标签、另版内容和未使用的分支都保留，不能用本文统计实际游玩步数。')
    line('')
    line('目次')
    for i,(a,name) in enumerate(SECTIONS.items(),1):
        n,count = BASIC[a]
        line(f'　卷 {i}　{name}　〔{a}〕　{n} 场 · {count:,} 句位')
    line('　附录一　其他版本的简介')
    line('　附录二　移植旁读与异文')
    line('　附录三　各版回访简介原位')
    line('')
    seen=set()
    def render(item):
        ident,site,label,who,cn = item
        ensure(ident not in seen,'重复导出',ident)
        seen.add(ident)
        tag = f'〔{label}〕' if label else ''
        speaker = f'【{who}】' if who.strip() else ''
        suffix = ''
        if ident in choices:
            suffix='　〔选项 CODE ' + '、'.join(choices[ident]) + '〕'
        if ident in op16:
            suffix=f'　〔拒绝支 op16 {op16[ident]}〕'
        if len(np[ident])>1:
            suffix='　〔'+'　'.join('CODE '+pc+('【'+n+'】' if n!=who else '') for pc,n in np[ident])+'〕'
        line(f'{ident}　{tag}{speaker}{visible(cn)}{suffix}')
        if ident in alt:
            voice,text=alt[ident]
            line('　　　〔声轨另读 · '+voice+'〕'+visible(text))
    for i,(a,name) in enumerate(SECTIONS.items(),1):
        line('━'*34)
        line(f'卷 {i}　{name}　〔{a}〕')
        for src,sc,n,titles,summary,routes in catalog:
            if src!=a:
                continue
            head,body=[],[]
            for ident,site,kind,jp_name,who,voice,jp,cn,note,handoff,r,role in scenes[a,sc]:
                label = '' if role=='正文' else role
                if role=='提示':
                    who=prompts.get(sc,who)
                if ident in np:
                    who=np[ident][0][1]
                elif src=='np' and role=='正文':
                    label='标签' if kind=='label' else '控制文字'
                item=(ident,site,label,who,cn)
                (head if role in ('章题','简介') and sc!='start_oretuba' else body).append(item)
            for item in extra.pop((a,sc),[]):
                (head if item[2] in ('章题','简介') else body).append(item)
            if a in ('ot','otp','ot_extra'):
                body.sort(key=lambda x:digits(x[1]))
            if a=='otr' and sc=='s03c_01d':
                # The three extra menu literals precede the trailing empty slots.
                body.sort(key=lambda x: 2 if x[2]=='空位' and x[0]!=f'{a}/{sc}#1'
                          else 1 if x[2] in ('提示','选项') else 0)
            title=visible(values[titles.split('|')[0]]) if titles else ''
            line('')
            line('─'*32)
            line(f'◆ {a}/{sc}　{title}')
            if routes:
                line('　路线索引　'+routes)
            for item in head:
                render(item)
            if head:
                line('')
            for item in body:
                render(item)
            if n=='0':
                line('　〔原场无文字〕')
    line('')
    line('━'*34)
    line('附录一　其他版本的简介')
    for items in extra.values():
        for item in items:
            ensure(item[2]=='简介另文','孤立附项',item[0])
            render(item)
    ensure(len(seen)==99666+356,'漏句',len(seen))
    line('')
    line('━'*34)
    line('附录二　移植旁读与异文')
    line('　按原脚本和原位检索。首见另译时附全文，同文可按「→」后的稿件 ID 回查。')
    for group,src,scene,site,kind,mode,ident,jp in table(annex/'移植旁读.tsv'):
        ref = f'{group}　{src}/{scene} @ {site}　〔{mode}〕'
        if ident in seen:
            line(f'{ref} → {ident}')
        else:
            seen.add(ident)
            line(f'{ref}　{ident}　{visible(values[ident])}')
    ensure(seen==set(values),'旁读漏句',len(set(values)-seen))
    line('')
    line('━'*34)
    line('附录三　各版回访简介原位')
    line('　按「→」后的稿件 ID 回查，竖线隔开的原位共享同一条简介。')
    for no,src,scene,site,ident,h in table(annex/'回访原位.tsv'):
        ensure(ident in seen or (no=='1253' and not ident),'回访原位',no)
        line(f'{no}　{src}/{scene} @ {site} → '+(ident or '〔空位〕'))
    line('')
    line('全书完　｜　733 场 · 99,666 句位 · 356 项场外文字 · 37 条声轨另读 · 4,633 处移植旁读 · 1,253 条回访索引')
    return ('\r\n'.join(out).replace('\r\n','\n').replace('\n','\r\n')+'\r\n').encode('utf-8-sig')


def review_table():
    """Recover the upstream twelve columns from the current master, including sparse OT numbering."""
    rows=[]
    validate_structure(BOOK)
    for a,sc,n,*_ in table(BOOK/'场次.tsv'):
        name=a+'/'+sc+'.tsv'
        path=BOOK/name
        part=table(path)
        ensure(len(part)==int(n),'句位数',name)
        rows.extend(part)
    ensure(len(rows)==99666,'主附表规模')
    return dump_tsv([load(BOOK/'导入依据.json')['header'],*projections(rows)])


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true',help='只读核对阅读本与 B2 冻结稿')
    mode.add_argument('--restore-table',action='store_true',help='按需回投十二列日中对读 TSV，另存到临时目录且不覆盖')
    args=p.parse_args()
    if args.restore_table:
        path=OUT/'回投日中对读.tsv'
        path.parent.mkdir(parents=True,exist_ok=True)
        data=review_table()
        with path.open('xb') as f:
            f.write(data)
        print(path,len(data),sha(data))
    else:
        data=reading()
        if args.check:
            ensure(READ_COPY.read_bytes()==data,'阅读本需重新导出')
            ensure(sha(review_table())==B2_MAIN and sha((BOOK/'附表/旁读译文.tsv').read_bytes())==B2_VARIANTS,
                   '与 B2 冻结版不同')
        else:
            put(READ_COPY,data)
        print(READ_COPY.name,len(data),sha(data))
