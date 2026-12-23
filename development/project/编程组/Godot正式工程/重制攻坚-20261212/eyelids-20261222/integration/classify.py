"""Per-picture routing from the prior 07 gallery/plot observations."""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b

# One main inspection point per picture. Preserve the actual observations
# for secondary effects and for group notes referring to a different variant.
PACKETS = [
    ('眼下浅框与斜边', '检查下睫亮边是否被重新混入，保留眼周色调与腮红',
     [176, 184, 188, 201, 469, 470, 476, 477, 487, 489, 575, 576, 615, 654, 656, 677, 797,
      798, 892, 964, 965, 1015, 1019, 1020, 1021, 1077, 1080]),
    ('原画光影分界', '比对颊侧投影、反射和色温，防止把原有明暗边抹平',
     [185, 186, 498, 499, 541, 542, 543, 544, 737, 738, 740]),
    ('已标定脸颊的短痕', '旧版已停用下睫回混，按单卡检查贴片边界与颊侧高光',
     [547, 550, 1071]),
    ('发束断点或缺口', '沿每根侧发复核眼帘前后层，避免误露原上睫和虹膜',
     [198, 200, 459, 460, 653, 779, 935, 1079]),
    ('刘海与睫毛交界', '检查起闭时的薄亮边、眼角和发丝相交处，保留另一个人的眨眼',
     [18, 19, 20, 21, 195, 196, 197, 232, 534, 537, 618, 664, 670, 776, 777, 861, 862,
      933, 947, 991, 992, 1018, 1085, 1088, 1095]),
    ('发尖形状', '弱化钝端或过锐的发尖前，核实原画是否故意虚化',
     [11, 16, 17, 175, 202, 204, 205, 484, 495, 497, 577, 578, 587, 623, 720, 721, 889,
      926, 928, 977, 981, 986, 987, 988, 1084]),
    ('眼角与睫线', '检查上下睑接触前后的细角和亮点，保护原睫弧度及瞳孔位置',
     [233, 234, 467, 468, 485, 486, 496, 620, 858, 860, 931, 932, 996, 1017, 1068, 1083, 1090, 1094]),
    ('软睑的下缘渐变', '软睑另有补色分支，同槽位的剧情卡可能使用不同眼数及程序',
     [619, 663, 725, 948, 1134]),
    ('软睑的发丝轮廓', '在软睑局部遮挡中检查发际齿边及变细的发尖，保留发丝投影',
     [12, 178, 480, 579, 658, 683, 719, 722, 723, 782, 783, 784, 857, 910, 911, 974, 978, 994,
      1096, 1132, 1142]),
    ('软睑的睫角与亮点', '检查小眼、柔焦和高反差图的睫尾，不扩大到整张脸',
     [40, 41, 42, 187, 192, 481, 718, 739, 1076]),
    ('闭眼差分配对', '对齐原有闭眼差分和近闭位置，避免重影或误改原画交叉睫尾',
     [180, 181, 182, 209, 211, 613, 627, 676, 1073]),
    ('日和子闭眼原画', '保留 HIY13B 的原笔触和双高光，复查近闭睫下细缘',
     [491, 492]),
    ('泪缘接触', '检查泪光与睫线交点在半闭至回睁的连续性，防止高光闪跳', [999]),
]
PLOT = [
    ('仅剧情有眼动', '保留鉴赏仅呼吸，单独检查剧情眼位、发尖及眼下浅边', [190, 193, 490, 652, 662, 859]),
    ('剧情与鉴赏异卡', '鉴赏用软睑且原评正常，另核剧情基本材质的眼下浅边', [998, 1000]),
]
MAIN = {slot: (name, check) for name, check, slots in PACKETS for slot in slots}
EXTRA = {slot: (name, check) for name, check, slots in PLOT for slot in slots}
assert sum(len(row[2]) for row in PACKETS) == len(MAIN) == 164, (len(MAIN), b.flagged - MAIN.keys())
assert MAIN.keys() == b.flagged, (b.flagged - MAIN.keys(), MAIN.keys() - b.flagged)
assert EXTRA.keys() == b.plot_flags - b.flagged
assert b.named - b.flagged == {194, 206, 207, 493, 494, 546, 551, 552, 553}

PROTECT = {
    194: '明日香-16 静态，剧情 9190 保持停用',
    206: '明日香-21 静态，剧情 15233 保持停用',
    207: '明日香-21 静态，剧情 15261 保持停用',
    493: '原闭眼差分，仅呼吸', 494: '原闭眼差分，仅呼吸',
    546: '原评正常，保留腮红和亮点，与 547 分卡',
    551: '原有泪线越过下睑，仅呼吸',
    552: '原评正常，保留睫尾和侧发，与 550 分卡',
    553: '原闭眼差分，仅呼吸',
}
OBS = ['槽位', '鉴赏标题', '标签', '上轮点名', '本轮试点', '鉴赏模式', '鉴赏眼数', '鉴赏可能材质',
       '鉴赏判定07', '鉴赏观察07', '剧情代表判定07', '剧情代表观察07', '主要检查项', '风险与复核',
       '剧情眨眼位点', '剧情可能材质', '剧情仅呼吸位点', '鉴赏图ID', '鉴赏卡', '剧情眨眼卡']


def join(values):
    return ','.join(map(str, sorted(set(values))))


def row(slot):
    m, old = b.mapping[slot], b.review[slot]
    g = [t for t in b.grows if t['slot'] == slot]
    s = [t for t in b.srows if t['slot'] == slot]
    name, check = (MAIN | EXTRA).get(slot, ('维持原设置', PROTECT.get(slot, '')))
    assert check and len(g) <= 1
    return [slot, m['title'], m['row']['label'], int(slot in b.named), int(slot in b.PILOT),
            b.modes[slot], old['图库眼数'], join(v for t in g for v in t['programs']),
            old['07图库结论'], old['07图库实拍观察'], old['07剧情结论'], old['07剧情实拍观察'], name, check,
            join(t['use_id'] for t in s), join(v for t in s for v in t['programs']),
            join(u for u, mode in b.uses_by_slot[slot] if mode == 'breath'), m['row']['id'],
            b.gallery.get(m['row']['id'], {}).get('id', ''), join(t['card'] for t in s)]


def write(emit):
    for path, selected in [('鉴赏164项分类.tsv', b.flagged), ('剧情另8项.tsv', EXTRA), ('点名11组23张.tsv', b.named)]:
        blob = b.tsv([OBS, *(row(s) for s in sorted(selected))])
        b.save(b.HERE / path, blob, emit)
        print(path, len(selected), b.sha(blob))
    print(Counter(v[0] for v in MAIN.values()))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--emit', action='store_true')
    write(ap.parse_args().emit)
