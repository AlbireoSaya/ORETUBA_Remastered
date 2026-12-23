"""Normalize the review annexes once. A reused sentence has a reference, never a copy."""
from book import *


def annexes(b):
    d = {}
    pos = {}
    titles = defaultdict(list)
    summaries = {}
    entries = []

    def extra(src, sc, site, kind, jp, cn, step='', note=''):
        ident = key(src, sc, '+'+site)
        ensure(ident not in d and (src, sc, site) not in b.sites, '重复补充', ident)
        ensure(cn and jp, '补充为空', ident)
        d[ident] = [ident, site, kind, step, flat(jp), flat(cn), note]
        pos[src, sc, site] = ident
        return ident

    for ident, x in b.rows.items():
        a, sc, seq = bucket(ident)
        if x[-1] == '章题':
            titles[a, sc].append(ident)
        if x[-1] == '简介':
            summaries[a, sc] = ident
    for p in sorted(NOTES.glob('*/补充.tsv')):
        for src, sc, site, jp, cn, note in table(p):
            if src == 'ot' and site == 'PC:28:0' and (src, sc, site) not in b.sites:
                titles[src,sc].append(extra(src, sc, site, '章题', jp, cn))
            elif src == 'ota':
                if note.startswith('选项'):
                    extra(src, sc, site, '选项', jp, cn)
                elif note.startswith('提示'):
                    r = b.rows[key(src, sc, b.ota_prompts[sc]['legacy']['seq'])]
                    ensure(r[7] == cn, '提示不同', sc)
            elif src == 'otr':
                kind = '提示' if site == 'FILE:14494' else '选项' if site in ('FILE:14556','FILE:14565') else '简介'
                ref = extra(src, sc, site, kind, jp, cn)
                if kind == '简介':
                    summaries[src, sc] = ref
            elif src == 'otv' and site.startswith('SceneName@'):
                if (src, sc) not in titles:
                    titles[src,sc].append(extra(src, sc, site, '章题', jp, cn))
                else:
                    z = d[titles[src,sc][0]]
                    ensure(z[4:6] == [jp, cn], '重复章题另文', sc)
                    z[6] = '同文再现 ' + site
    np_menu = []
    for src, sc, site, jp, cn, note in table(NOTES/'N01/补充-r03.tsv'):
        if site.startswith('name@'):
            ensure(site == 'name@51486' and any(item[2:4] == (jp, cn) for item in b.np_names['np/a03_a0#44']), 'NP 名框')
            continue
        file = site.split('@')[1]
        match = [x for x in b.scenes['np','start_oretuba'] if x[1].split(':')[1] == file]
        ensure(len(match) == 1 and match[0][6:8] == [jp, cn], 'NP 标题/选项', site)
        ref = match[0][0]
        if site.startswith('title@'):
            titles[src, sc].append(ref)
            b.rows[ref][-1] = '章题'
        else:
            np_menu.append([site.split('@')[0][4:], ref])
            b.rows[ref][-1] = '选项'
    b.add('附表/NP选项.tsv', ('CODE','稿件ID'), np_menu)
    np_uses = []
    for ident, uses in b.np_names.items():
        for file, code, jp, cn, voice in uses:
            ensure(ident in b.rows, 'NP CODE', ident)
            np_uses.append([ident, code, jp, cn, voice])
    b.add('附表/NP逐次名框.tsv', ('稿件ID','CODE','原名框','显示名','声号'),np_uses)

    for src, sc, site, step, seq, before, after, kind, jp, prefix, cn, digest in table(EXTRA/'OT补充显示95处.tsv'):
        extra(src,sc,site,'补显',jp,prefix + cn,step,kind+' '+before+' → '+after)
    for src, sc, site, seq, jp, cn, step, wait, *_ in table(EXTRA/'前奏诗补充显示32处.tsv'):
        extra(src,sc,site,'补显',jp,cn,step,'等待 PC '+wait)
    for src, sc, seq, idx, op25, literal, op12, op16, resume, jpname, voice, jp, cn, old in table(NOTES/'R01/拒绝支22次显示.tsv'):
        ident = key(src, sc, seq)
        r = b.rows[ident]
        ensure(r[1] == f'FILE:{literal}:{idx}' and r[3] == jpname and r[5] == voice and r[6:8] == [jp, cn]
               and (not old or old == 'site-line-'+op16), 'R拒绝支对位', ident)
        entries.append([ident,op25,literal,op12,op16,resume])
    b.add('附表/亚衣拒绝支.tsv', ('稿件ID','op25','literal','op12','op16','resume'),entries)
    poem = load(EXTRA/'poem-zh-cn.json')
    for sc, pc, art, digest, jp, note, cn in table(EXTRA/'开场诗逐图校勘.tsv'):
        ensure(poem[art[6:-4]] == cn, '开场诗', art)
        extra('ot', sc, 'ART:'+pc,'诗图',jp,cn,art,note)
    voice_rows = []
    for f in [EXTRA/'另有台词的32条声轨.tsv', EXTRA/'另有台词的4条声轨续表.tsv', NOTES/'F03/原声另读.tsv']:
        for src,sc,seq,site,voice,secs,sub,heard,cn,comment,path,digest,*tail in table(f):
            ident = key(src,sc,seq)
            r = b.rows[ident]
            ensure(r[1] == site and r[5] == voice, '声轨另读', ident, site, voice, r[1:6])
            voice_rows.append([ident,voice,heard,cn,secs,digest])
    ensure(len(voice_rows)==37, '声轨数')
    b.add('附表/声轨另文.tsv', ('稿件ID','声号','日语听写摘词','另读中文','秒','声轨SHA256'),voice_rows)
    b.add('附表/提示名框.tsv', ('场景','原名框','显示名','声号'), [[sc,*row] for sc,row in b.prompt_names.items()])

    # All source-specific replays, including duplicate native sites and the genuine blank.
    variant = {}
    for group,no,src,sc,site,jp,cn,note in table(EXTRA/'章节简介版本异文36处.tsv'):
        variant[src,sc,site] = extra(src,sc,site,'简介另文',jp,cn)
    chapter_rows = []
    for no,src,sc,sites,title,used,lookup,digest in table(EXTRA/'章节简介原位1253条.tsv'):
        if lookup.startswith('异文表组'):
            ref = variant[src,sc,sites]
        elif lookup.startswith('亚衣回访'):
            if src == 'ot':
                ref = b.sites['ot_extra',sc,sites]
            else:
                ref = summaries['otr',sc.lower()]
        elif lookup == '空白行，另列':
            ref = ''
        else:
            ref = lookup
        ensure(not ref or ref in b.rows or ref in d, '简介', no, ref)
        if src == 'ot':
            a, script, num = bucket(ref)
            ensure(b.rows[ref][1] == sites and script == sc, 'OT 简介原位', sc)
            b.rows[ref][-1] = '简介'
            summaries[a,sc] = ref
        if src == 'otr' and (src,sc) in summaries and not lookup.startswith('异文表组'):
            ensure(summaries[src,sc] == ref and d[ref][1] == sites, 'R 简介原位', sc)
        chapter_rows.append([no,src,sc,sites,ref,digest])
    b.add('附表/回访原位.tsv', ('序号','版本','原脚本','原位','稿件ID','原始日文字段SHA256'),chapter_rows)
    b.add('附表/场外显示.tsv', ('稿件ID','原位','用途','执行标识','日文','中文','说明'),d.values())
    versions(b,variant,summaries)
    catalog = []
    for src, sc, count, start, end, path, route, digest in b.index:
        ids = titles[src,sc]
        summary = summaries.get((src,sc),'')
        if src in ('ot','ot_extra'):
            ensure(ids and summary, 'OT元数据', src, sc)
        catalog.append([src,sc,count,'|'.join(ids),summary,route])
    b.add('场次.tsv', ('来源','场景','位置数','章题稿件ID（多项按原序）','简介稿件ID','历史路线参考'),catalog)
    for (src,sc),rows in b.scenes.items():
        b.add(f'{src}/{sc}.tsv',HEAD,rows)
    b.metrics.update({'独立附项':len(d),'声轨另读':len(voice_rows),'R拒绝支':len(entries),'NP逐次名框':len(np_uses),
                      '简介原位':len(chapter_rows),'简介异文':len(variant),'NP复用句位':len(np_uses)-len(b.np_names)})


def versions(b, variant, summaries):
    alt = {}
    for f in sorted((EXTRA/'版本旁读').glob('*.tsv')):
        for group,src,sc,site,jp,cn in table(f):
            ensure(group not in alt, '重复旁读组',group)
            alt[group] = jp,cn
    pvs = {(sc,site):(jp,cn) for sc,site,otp,seq,pc,jp,pjp,cn,note in table(EXTRA/'前奏诗与PSV的24处差别.tsv')}
    raw = {tuple(r[:4]):r[7] for r in table(EXTRA/'R与PSV在六源主表外的异文.tsv')}
    records, quoted, cn_rows = [], {}, []
    for group,src,sc,site,kind,mode,path,lookup,note in table(EXTRA/'版本旁读逐位索引.tsv'):
        jp = raw[group,src,sc,site]
        if mode == '版本另译':
            ident = 'variant/'+group
            old, cn = alt[group]
        elif mode == '另起停顿':
            ident,old,cn = 'pause/'+group,jp,lookup
        elif mode == '同文对位':
            a,s = Path(path).parts[-2:]
            ident = key(a,Path(s).stem,lookup)
            ensure(ident in b.rows, '同文', ident)
        elif mode == '前奏诗对读':
            ident = 'psv/'+sc+'@'+site
            old,cn = pvs[sc,site]
        elif mode == '亚衣简介':
            ident = summaries['otr',sc.lower()]
        elif mode == '简介异文':
            ident = variant[src,sc,site]
        else:
            raise ValueError(mode)
        if mode in ('版本另译','另起停顿','前奏诗对读'):
            ensure(quoted.setdefault(ident, (old,cn))[1] == cn, '异文ID冲突',ident)
        records.append([group,src,sc,site,kind,mode,ident,jp])
    used = {x[0] for x in records if x[5]=='版本另译'}
    redirected = set(alt) - used
    ensure(len(raw)==len(records)==4633 and len(used)==1872 and len(redirected)==7
           and redirected <= {x[0] for x in records if x[5]=='简介异文'}, '旁读表规模',len(alt))
    # Keep the exact Japanese spelling at each site. Store the translation once.
    b.add('附表/移植旁读.tsv',('检索组','版本','原脚本','原位','类别','采用','稿件ID','原位日文'),records)
    b.add('附表/旁读译文.tsv',('稿件ID','代表日文','中文'),[(k,*v) for k,v in quoted.items()])
    b.metrics['移植旁读原位'] = len(records)
