"""Map the final candidate's effective changes and evidence to each 07 concern."""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
from assemble import release
from classify import MAIN, EXTRA, PROTECT, join

DETAIL = [
    ([184], '第二眼下侧发丝保留原色'),
    ([188, 1015], '第一眼侧发与原睫根交界'),
    ([195, 196, 197], '第三眼早相，收窄刘海与移动睫线交界的亮边'),
    ([198, 200], '第二眼睫上两束细发，按原发色修正发尖'),
    ([459, 460, 779], '第一眼外角补侧发缺口，第二眼收细发尖并减轻接缝'),
    ([469, 470], '第一眼夜景侧发与睫根交界'),
    ([476, 477], '第二眼斜侧发在旧睫根上方的延续'),
    ([579], '第二眼近闭时收窄发侧睫角'),
    ([615], '两种裁幅下第二眼发束与闭合初段的下睑折角'),
    ([652], '第二眼上外角早相弧线及右侧两段细发'),
    ([653], '第二眼上外角早相弧线及右侧两段细发'),
    ([797], '第二眼发束与睫线交界的早相亮边'),
    ([910, 911], '第一眼左下发根轮廓'),
    ([935], '第一眼侧发交界，第二眼发束与睫线早相亮边'),
    ([999], '第一眼泪端与睫缘接触及反光'),
    ([1018], '第三眼发束与睫线早相亮边'),
    ([1077], '第二眼颊侧细发连续性'),
    ([1079], '第一眼蓝灰侧发末端与睫根交界'),
]
NOTES = {slot: watch for slots, watch in DETAIL for slot in slots}
SKIN = {
    547: '第二眼旧睫短痕',
    550: '第一眼下缘肤色与透明边界，避开外侧睫尾',
    1079: '第二眼睫尖附近的旧墨点',
    1080: '第一眼睫尖附近的旧墨点',
}


def read_table(path, signature):
    assert b.sha(path.read_bytes()) == signature
    with path.open(encoding='utf-8-sig') as fp:
        return list(csv.DictReader(fp, delimiter='\t'))


def record(version, emit):
    folder = b.HERE / version
    store = b.HERE / 'coverage'
    manifest = b.load(folder / 'manifest.json')
    delta = b.load(folder / 'delta.json')
    assert b.sha((folder / 'delta.json').read_bytes()) == manifest['delta_sha256']
    frames = b.load(store / (version + '-定相核对.json'))
    assert frames['manifest'] == b.sha((folder / 'manifest.json').read_bytes())
    observations = read_table(store / (version + '-定相核对.tsv'), frames['table_sha256'])
    panels = {p['slot']: p for p in delta.get('panels', {}).values()}
    skin_slots = set()
    for key, expected in manifest['sources'].items():
        if key.startswith('skin/') and key.endswith('/edits.json'):
            source = b.HERE.parent / key
            assert b.sha(source.read_bytes()) == expected
            skin_slots.update(s for e in b.load(source) for s in e['slots'])
    rows = [['槽位', '鉴赏标题', '原标签', '旧表范围', '原点名', '07鉴赏观察', '07剧情代表观察', '07主要检查项',
             '鉴赏相对07', '剧情相对07', '合版处理范围', '风险和复核点', '鉴赏实拍批次', '剧情实拍批次',
             '剧情变动位点', '剧情直接实拍位点', '有同配置07实拍的剧情位点', '鉴赏ID']]
    selected = b.flagged | b.plot_flags | b.named
    assert len(selected) == 181
    outcome = Counter()
    for slot in sorted(selected):
        row, old = b.mapping[slot], b.review[slot]
        samples = [x for x in observations if int(x['槽位']) == slot]
        gallery = [x for x in samples if x['类型'] == '鉴赏']
        story = [x for x in samples if x['类型'] == '剧情']
        assert len(gallery) <= 1
        origin = '鉴赏164' if slot in b.flagged else ('剧情另8' if slot in EXTRA else '点名保留9')
        name, watch = (MAIN | EXTRA).get(slot, ('维持原设置', PROTECT.get(slot, '')))
        if gallery:
            result = '局部修订'
        else:
            result = {'static': '保持静态', 'breath': '保持仅呼吸', 'motion': '沿用原眼动'}[b.modes[slot]]
        if story:
            calls = '局部修订'
        elif not b.uses_by_slot[slot]:
            calls = '无动态调用'
        elif not any(t == 'motion' for _, t in b.uses_by_slot[slot]):
            calls = '保持仅呼吸'
        else:
            calls = '沿用原眼动'
        edits = []
        if samples:
            if slot in skin_slots:
                edits.append('彩色光影下的下睫亮边' if name == '原画光影分界' else '眼下肤色与下睫亮边')
            if slot in panels:
                edits.append(SKIN[slot] + '，贴片改动 ' + str(panels[slot]['pixels']) + ' 像素')
            if 'detail' in delta['owners'][str(slot)]:
                edits.append(NOTES[slot])
            assert edits
            if not gallery:
                edits.insert(0, '仅限剧情眼动')
        else:
            assert str(slot) not in delta['owners']
            edits.append('保留上版，未改动此项')
        ids = sorted(int(t['剧情编号']) for t in story)
        direct = sorted(int(t['剧情编号']) for t in story if t['同配置复用'] == '0')
        compared = sorted(int(t['剧情编号']) for t in story if t['07基线实拍'])
        outcome[origin, bool(samples)] += 1
        rows.append([slot, row['title'], row['row']['label'], origin, int(slot in b.named),
                     old['07图库实拍观察'], old['07剧情实拍观察'], name, result, calls, ' / '.join(edits), watch,
                     join(t['实拍目录'] for t in gallery), join(t['实拍目录'] for t in story), join(ids),
                     join(direct), join(compared), row['row']['id']])
    blob = b.tsv(rows)
    b.save(store / (version + '-逐项范围.tsv'), blob, emit)
    print(version, b.sha(blob), outcome)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('version', type=release)
    parser.add_argument('--emit', action='store_true')
    record(**vars(parser.parse_args()))
