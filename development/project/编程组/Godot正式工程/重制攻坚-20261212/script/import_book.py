"""One-way import from the frozen translation review. Only creates a NEW master."""
from book import *
from argparse import ArgumentParser

SHA_MAIN = '66beac6b75fc5c587e6b8914ed076f0f08277b336a096f2a5152dfcce444e9ba'
SHA_INDEX = '60a2e908034d7aa68ad5f649d027d4f2663d5e697b4d1b2fc97a25ad0548753e'


class Import:
    def __init__(self):
        self.docs = {}
        self.rows = {}
        self.sites = {}
        self.annex = {}
        self.metrics = Counter()
        self.names = {}
        self.scene_names = {}
        self.np_names = defaultdict(list)
        self.prompt_names = {}
        self.patches = {}
        self.fixed = {(a,jp):(name,int(count)) for a,jp,name,count in table(HERE/'导入名框复核.tsv')}
        self.fixed_hits = Counter()
        self.originals = {}
        self.targets = set()

    def add(self, filename, header, rows):
        self.docs[filename] = dump_tsv([header, *rows])

    def verify(self):
        for f, digest in [('日中对读.tsv', SHA_MAIN), ('逐场索引.tsv', SHA_INDEX)]:
            ensure(sha((READING/f).read_bytes()) == digest, '非本轮冻结稿', f)
        for entry in read(READING / '全篇清单.sha256').splitlines():
            digest, path = entry.split('  ', 1)
            ensure(sha((RED/path).read_bytes()) == digest, '全篇清单不符', path)
            self.metrics['清单核验'] += 1

    def read_names(self):
        # Scope is intentional. No substring replacement and no inference from a voice ID.
        # P02's last two anonymous-assistant labels are documented in prose only.
        p02 = read(NOTES/'P02/梗与疑点.md')
        ensure('第 2、9 句' in p02 and '「助理导演」' in p02,'P02 逐位依据')
        for seq, pc in ((2,160),(9,804)):
            self.names[key('otp','buru01',seq)] = 'ＡＤさん','助理导演',f'PC:{pc}:0'
        for p in sorted(NOTES.glob('*/元数据.tsv')):
            for src, sc, seq, site, role, jp, cn, why in table(p):
                if role == 'speaker':
                    k = src, sc, jp
                    ensure(self.scene_names.setdefault(k, cn) == cn, '同场同名多义', k)
        for p in sorted(NOTES.glob('F*/逐场名框.tsv')):
            for sc, seq, site, jp, cn, old in table(p):
                self.scene_names['ot', sc, jp] = cn
        for p in sorted(NOTES.glob('H*/名字框.tsv')):
            for src, sc, seq, site, jp, old, cn, voice in table(p):
                self.names[key(src, sc, seq)] = jp, cn, site
        for p in sorted(NOTES.glob('A*/标题与名字框-*.tsv')):
            for src, sc, scope, jp, cn, why in table(p):
                if scope.startswith('speaker:'):
                    for seq in scope[8:].split(','):
                        self.names[key(src, sc, seq)] = jp, cn, None
        for p in sorted(NOTES.glob('R*/完整名框.tsv')):
            for sc, seq, offset, jp, cn, voice in table(p):
                self.names[key('otr', sc, seq)] = jp, cn, 'FILE:' + offset + ':' + str(int(seq)-1)
        self.v_names = {}
        for p in sorted(NOTES.glob('V*/补充.tsv')):
            for src, sc, site, jp, cn, why in table(p):
                if ':Name:' in site:
                    self.v_names[sc, site.replace(':Name:', ':Message:')] = jp, cn
        for z in jsonl(POS / 'OT增量台词附属.jsonl'):
            sc = z['scene'].removesuffix('.sob')
            self.names[key('ot_extra', sc, z['seq'])] = z['speaker_jp'], z['speaker_cn'], f"PC:{z['source_address']}:{z['index']}"
        for sc, seq, file, code, jp, cn, voice, same in table(NOTES / 'N01/全卷-r03-名框和语音.tsv'):
            self.np_names[key('np', sc, seq)].append((file, code, jp, cn, voice))
        for s, seq, orig, site, jp, _, voice, *rest in table(EXTRA/'名框与语音误拆70处.tsv'):
            ident = key('ot_extra', s, orig) if seq == '增量' else key('ot', s, seq)
            self.patches[ident] = (site, jp, voice)
        for p in sorted(NOTES.glob('A*/补充.tsv')):
            for src, sc, site, jp, cn, why in table(p):
                if why.startswith(('说话人', '名字框')):
                    v = re.search(r'\b[A-Z]{3}\d{4}', why)
                    self.prompt_names[sc] = (jp, cn, v.group(0) if v else re.search('[A-Z]{3}[0-9]{4}', why).group(0))

    def scene(self, src, sc, rows, old):
        # Per-scene dossier cut from the read-only original-language archive.
        raw = BUNDLE/'01_日文原稿'/SOURCE[src]/(sc+'.jsonl')
        native = {r['id']: r for r in jsonl(raw)} if raw.is_file() else {}
        self.originals[f'{src}/{sc}'] = sha(raw.read_bytes()) if raw.is_file() else ''
        if src != 'ot_extra':
            ensure(len(rows) == len(old['lines']), '工程句数', src, sc)
        out = []
        for j, x in enumerate(rows, 1):
            a, b, seq, site, kind, jpname, voice, jp, cn, anno, handoff, rlink = x
            ident = key(src, sc, seq)
            ensure((a, b) == (src, sc) and ident not in self.rows, '场景/重复 ID', ident)
            ensure((src == 'ot_extra' or int(seq) == j), 'seq', ident)
            name = original_name = ''
            if src != 'ot_extra':
                q = old['lines'][j-1]
                ensure(q['seq'] == j and (q.get('speaker_jp') or '') == jpname and str(q.get('voice') or '') == voice, '原位提示', ident)
                ensure(flat(q['jp']) == jp or kind == 'choice_prompt', '工程原文', ident)
                original_name = q.get('speaker') or ''  # Only for the before/after metric.
            if kind == 'choice_prompt':
                q = self.ota_prompts[sc]
                ensure(q['legacy']['seq'] == j and flat(q['jp']) == jp and
                       site == f"FILE:None:{q['message_index']} + TOB:{q['source']['offset']}", 'OTA 恢复位', ident)
                self.metrics['OTA 提示'] += 1
                rawline = {}
            else:
                rawline = native[site]
                rawjp = flat(rawline.get('jp'))
                ensure(jp == rawjp or (src in ('ot','otp') and jp == rawjp.removesuffix('$')), '日文原位', ident)
                if src != 'np' and (rawline.get('speaker_jp') or '') != jpname:
                    ensure(self.patches.get(ident) == (site, jpname, voice), '名框误拆表外', ident)
                    self.metrics['修正误拆'] += 1
                if src == 'ot_extra':
                    ensure(rawline['seq'] == int(seq), 'OT 增量原序', ident)
            ensure(bool(cn) == bool(jp.strip()), '空白', ident, repr(jp))
            if not cn:
                self.metrics['原空位'] += 1
            if ident in self.names:
                jp0, name, pin = self.names[ident]
                ensure(jp0 == jpname and (pin is None or site == pin), '名字框', ident, jp0, jpname, pin, site)
                self.targets.add(ident)
            elif (src, sc, jpname) in self.scene_names:
                name = self.scene_names[src, sc, jpname]
            elif jpname and src in ('ot','otp'):
                # The remaining 108 source/name pairs were checked against the glossary,
                # P02/P04, H01-H04 and matching reviewed labels before freezing the import.
                name = self.fixed[src,jpname][0]
                self.fixed_hits[src,jpname] += 1
            if src == 'ot_extra' and jpname:
                # These four scenes have different older generic names at the splice.
                # 01d and 04b continue in R's split files, while OT numbering is sparse.
                dest = sc
                if ((sc == 's03c_01d' and digits(site)>=12496) or
                    (sc == 's03c_04b' and digits(site)>=51132)):
                    dest += '1'
                paired = self.rows[key('otr',dest,rlink)]
                ensure(paired[3]==jpname, 'OT 原序与 R 名框指向',ident,rlink)
                self.metrics['OT增量名框对位']+=1
                if sc in ('s03c_02b','s03c_03a','s03c_03b','s03c_05a') and name!=paired[4]:
                    ensure(jpname in ('男の声Ａ','男の声Ｂ','男の声Ｃ','女','ギャル男Ａ','ギャル男Ｂ','作業員Ａ','作業員Ｂ','監督'),
                           '未复核增量标签',ident)
                    self.metrics['OT增量名框沿用对应校读']+=1
                else:
                    ensure(name==paired[4],'增量标签差异待核',ident)
                name=paired[4]
            if src == 'otv' and jpname:
                expected, name = self.v_names[sc, site]
                ensure(expected == jpname, 'Name/Message', ident)
            if src == 'np' and ident in self.np_names:
                # R07 had a single submission per row. R10 resolves actual uses by CODE.
                uses = self.np_names[ident]
                ensure(all(int(n[0]) == digits(site) for n in uses), 'NP FILE', ident)
                same_name = {n[3] for n in uses}
                name = uses[0][3] if len(same_name) == 1 else next((r[3] for r in uses if r[2] == jpname), uses[0][3])
            if kind == 'choice_prompt' and sc in self.prompt_names:
                name = self.prompt_names[sc][1]
            if src!='np' and kind!='choice_prompt':
                ensure(bool(jpname)==bool(name),'名框缺漏',ident)
            if original_name != name:
                self.metrics['按名框表或提示定位'] += 1
            ensure(not re.search('[ぁ-ヺ]', name), '日文名框残留', ident, name)
            role = '正文'
            if not cn:
                role = '空位'
            elif kind in ('title', 'summary', 'choice_prompt'):
                role = {'title':'章题', 'summary':'简介', 'choice_prompt':'提示'}[kind]
            elif rawline.get('choice_group_size'):
                role = '选项'
            elif src in ('ot', 'ot_extra', 'otp') and site == 'PC:28:0':
                role = '章题'
            elif src == 'np' and sc in ('start_oretuba', 'system'):
                role = '控制文字'
            elif src == 'otp' and sc in ('gameinit','title','title2','history'):
                role = '系统文字'
            if src == 'ot' and sc == 's00_00':
                role = '简介' if seq == '1' else '章题'
            row = [ident, site, kind, jpname, name, voice, jp, cn, anno, handoff, rlink, role]
            loc = (src, sc, site)
            ensure(loc not in self.sites, '原位重复', loc)
            self.sites[loc] = ident
            self.rows[ident] = row
            out.append(row)
        return out

    def main(self):
        self.ota_prompts = {r['scene']:r['prompt'] for r in jsonl(POS / 'OTA选择补齐.jsonl')}
        self.index = table(READING/'逐场索引.tsv')
        self.scenes = {}
        data = table(READING/'日中对读.tsv')
        self.metrics['主附表合计'] = len(data)
        for src, (scene_count, line_count) in BASIC.items():
            old = {} if src == 'ot_extra' else {s['script']:s for s in jsonl(WORK/f'资源组/剧本/scene_{src}.jsonl')}
            expected = [x for x in self.index if x[0] == src]
            ensure(len(expected) == scene_count and sum(int(t[2]) for t in expected) == line_count, '来源规模', src)
            for _, sc, n, first, last, f, route, digest in expected:
                seq = data[int(first)-2:int(last)-1] if first else []
                ensure(len(seq) == int(n), '场索引', sc)
                text = [row[8] for row in seq]
                if src == 'ot_extra':
                    blob = ('\n'.join(text)+'\n').encode('utf-8')
                else:
                    blob = (RED/f).read_bytes()
                    ensure(blob.decode('utf-8-sig').splitlines() == text, '逐场稿', f)
                ensure(sha(blob) == digest, '逐场哈希', sc)
                self.scenes[src, sc] = self.scene(src, sc, seq, old.get(sc))
        ensure(len(self.rows) == 99666 and self.metrics['原空位'] == 79 and self.metrics['修正误拆'] == 70, self.metrics)
        ensure(self.targets == self.names.keys(), '未匹配名框', list(self.names.keys()-self.targets)[:5])
        ensure(self.fixed_hits=={k:v[1] for k,v in self.fixed.items()},'核定名框适用范围有异')

    def validate(self):
        self.verify()
        self.read_names()
        self.main()
        from supplements import annexes
        annexes(self)
        # The review table is independently recoverable, including its BOM and LF.
        header = read(READING/'日中对读.tsv').splitlines()[0].split('\t')
        flat_rows = (r for a,s,*_ in self.index for r in self.scenes[a,s])
        ensure(sha(dump_tsv([header,*projections(flat_rows)])) == SHA_MAIN,'原表回环')
        # B2 applies only after the frozen A1 source has passed every original check.
        for filename, ident, col, old, new in (
            ('ot/s01_01a.tsv', 'ot/s01_01a#5', 7, '“ぼく”', '“僕(boku)”'),
            ('附表/旁读译文.tsv', 'variant/B2120', 2, '《あたとど》', '《泪有人懂》'),
        ):
            rows = list(csv.reader(io.StringIO(self.docs[filename].decode('utf-8-sig')), delimiter='\t', strict=True))
            row, = [r for r in rows if r[0] == ident]
            ensure(row[col].count(old) == 1, 'B2 修订原值', ident)
            row[col] = row[col].replace(old, new)
            self.docs[filename] = dump_tsv(rows)
            if ident in self.rows:
                self.rows[ident][col] = row[col]
        flat_rows = (r for a,s,*_ in self.index for r in self.scenes[a,s])
        ensure(sha(dump_tsv([header,*projections(flat_rows)])) == B2_MAIN and
               sha(self.docs['附表/旁读译文.tsv']) == B2_VARIANTS, 'B2 修订回环')
        self.add('输入标识.tsv', ('来源/场景','日文原位SHA256'), self.originals.items())
        self.docs['结构校验.json'] = compact({name: shape(name,blob) for name,blob in self.docs.items()})
        self.docs['导入依据.json'] = compact({'schema':'wingless-master/1', 'header':header, 'main_sha256':SHA_MAIN,
            'index_sha256':SHA_INDEX, 'review_list_sha256':sha((READING/'全篇清单.sha256').read_bytes()),
            'counts':self.metrics})
        print(json.dumps(self.metrics, ensure_ascii=False))


def run():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--create',action='store_true',help='只在不存在母稿时创建。已有稿件绝不覆写。')
    args = parser.parse_args()
    b = Import()
    b.validate()
    if args.create:
        BOOK.mkdir(parents=True,exist_ok=False)
        for path, data in b.docs.items():
            put(BOOK/path, data)
    diffs = [name for name,blob in b.docs.items() if not (BOOK/name).is_file() or (BOOK/name).read_bytes()!=blob]
    ensure(not diffs, '已有母稿相对冻结稿变化', len(diffs), diffs[:4])
    print(f'逐字节核对 {len(b.docs)} 个文件')


if __name__ == '__main__':
    run()
