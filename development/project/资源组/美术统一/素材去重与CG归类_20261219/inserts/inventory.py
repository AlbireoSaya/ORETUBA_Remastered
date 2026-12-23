"""Join usage, inspection outcome and selected-source evidence, without loading any image."""
import json
import re
import argparse
from collections import Counter

from build import OUT, Q, RATING, LINKS, SELECTED, CALLS, PICS, EXCLUDED, encode
from build import rows, require, sha


# Family names bound only the inspection queue. The externally produced, evidence-backed
# usage ledger is checked independently below, never converted into a preview grant.
QUEUE = re.compile(r'^(?:bg71$|bg_black$|bg_white$|bgi|bld|cg_cin|cin|cit|ec|ef|end_|sl_|sr|st_cin|wipe_|zz_)', re.I)
CHECKED_HOLD = {
    112: '展开的纸页内嵌人物小图，图文与照片没有独立的内容核验。',
    119: '手写分工表下缘另有局部头像涂鸦，人物信息及完整内容不能确认。',
    120: '黑色卡片有文字与红色飞溅状纹样，标志含义和内容边界仍有疑义。',
    748: '抽屉内有文具、封面图和小照片。以桌面道具检索，内嵌人物的内容未能单独确认。',
}
# Narrative cues below identify the object or programme only. They do not identify
# people and do not grant admission, even if the gallery entry has an all-ages tag.
CUES = {
    67: 'np_a03_a0#22 书名和文库信息',
    93: 'ot_s03_13a#17 倾倒的箱子及周围散落物',
    94: 'ot_s03_11c#171 上网后整理线索',
    97: 'ot_s04_01c2#100 后座动作',
    98: 'ot_s03_03l1#217 车门与后座动作',
    101: 'ot_s01_05#3 广播报时',
    102: 'ot_s03_08c1#215 冲突时捡起物品',
    111: 'ot_s02_08a#40 句段依次出现',
    112: 'ot_s04_25c#127 展开封存纸页',
    115: 'ot_s01_03b#41 乐队网站',
    117: 'ot_s02_12a#106 粉色网页',
    118: 'ot_s01_07f#62 屏幕中的虚拟形象',
    119: 'ot_s01_06d#233 工作分配活页纸',
    120: 'ot_s03_08c1#35 黑色卡片',
    121: 'ot_s02_03a#82 精装书',
    138: 'ot_s04_04a#39 待续播报',
    139: 'ot_s04_04a#40 节目转入下一段',
    142: 'ot_s04_04a#34 喝彩',
    143: 'ot_s04_04a#33 喝彩',
    144: 'ot_s04_04a#27 剧场节目',
    145: 'ot_s04_04a#47 动画节目',
    146: 'ot_s04_04a#70 成绩评价',
    147: 'ot_s04_04a#13 新闻节目',
    148: 'ot_s04_04a#78 电视推销',
    149: 'ot_s04_04a#25 赞助广告',
    150: 'ot_s04_04a#42 场外讲述',
    151: 'ot_s04_05a#65 切换频道',
    152: 'ot_s04_04a#65 剧集预告',
    753: 'ota_13_2a#3 夜间到家',
    754: 'ota_13_3a#10 室内物件',
    755: 'ota_11_5c#54 翻查说明书',
    756: 'ota_41_2#25 神社工作',
    757: 'ota_24_1a#62 漫画杂志',
    758: 'ota_32_1#111 展开的书页',
    759: 'ota_32_1#95 小说',
    760: 'ota_14_2a#58 漫画社原稿',
    761: 'ota_14_2a#62 漫画社相关回忆',
    1100: 'otv_M07_01#73 工作中的对话',
    1104: 'otv_M07_02#37 脱离奈落的演出',
}
GENERIC = {
    'face_inset': '只能证实为局部特写，缺少本版独立的画面内容及安全说明。',
    'group_inset': '群像构图有记录，逐人着装和出镜范围未确认。',
    'object_inset': '用点仅能定位局部演出。图中是否另有人物、附图或特殊内容尚无逐件正面依据。',
    'screen_inset': '能确认电视外框与节目位置，缺少屏幕内具体画面的独立证据。',
    'drawing_inset': '有图画插片记录，具体内容和人物情境未逐版核实。',
    'eyecatch_card': '过场用途或标题字样有依据，画面中是否另含人物、人物着装等未充分证实。',
    'prelude_staff': 'staff.sob 的片尾名单或商标叠在人物图上，底图人物和服装未核实。',
}


def closed_item(row, usage):
    k = row['key']
    selected = SELECTED.get(k)
    gate = selected['selected_gate'] if selected else row['age_gate']
    chosen = selected['selected_source_key'] if selected else None
    code, reason = None, None
    index = row.get('gallery_index')
    if index in CHECKED_HOLD:
        code, reason = 'embedded_content', CHECKED_HOLD[index]
    elif row['age_gate'] != 'all_ages':
        code, reason = 'missing_rating', '当前记录没有直接的全年龄依据，不能按同名、同工单或相邻变体授权。'
    elif gate != 'all_ages':
        code, reason = 'selected_version', '同工单有全年龄成员，但实际选用的本版原件没有独立全年龄依据。'
    elif (selected and not selected['selected_unrated_visits']) or (
            selected is None and not set(row['visits']).difference(RATING['scenes'])):
        code, reason = 'no_ordinary_call', '没有可独立引用的同源非分级场次。保留原有场次限制。'
    else:
        code = 'no_frame_evidence'
        reason = GENERIC.get(usage['rule'])
        require(bool(reason), ('missing closure', k, usage['rule']))
    pointer = 'kinds/kinds.jsonl#' + k
    evidence = [pointer]
    if selected:
        evidence.append('links/selected.jsonl#' + k)
    if index in CUES:
        evidence.append('资源组/演出、剧本同源用点附近 · ' + CUES[index] + '。只作语境。')
    if row['label'].lower() in ('cin081', 'cin083', 'cin085', 'cin087', 'cin088'):
        evidence.append('工程记录/2026-09-19_对于我们没有翅膀格雷塔迦露德与柳木原美术交付整理与素材补回的修改.md#55 · 蜡笔画白边与画布差分不互代。')
    if row['label'].lower() == 'cin074d':
        evidence.append('本版没有可核实图，不沿用其他备忘录条目的完成标记。')
    if k == 'h:cin032':
        evidence.append('高清历史源为 OT，鉴赏 984 是 OTR，原件键不同。')
    if k == 'h:wipe_18':
        evidence.append('NP 片尾黑幕和 OTV 黑幕共用工单，保留 NP 独立门禁。')
    # Call rows point to the original metadata without including any dialogue.
    return dict(key=k, label=row['label'], path=row['path'], sha256=row['sha256'],
                kind=usage['kind'], subtype=usage['subtype'], source_keys=row['source_keys'],
                selected_source_key=chosen, call_rows=row['call_rows'], age_gate=row['age_gate'],
                selected_gate=gate, inspection='original_held' if index in CHECKED_HOLD else 'metadata',
                preview_ok=False, code=code, reason=reason, evidence=evidence)


def inventory():
    inspections = rows(OUT / 'visual.jsonl')
    visual = {r['key']: r for r in inspections}
    usages = {r['key']: r for r in rows(Q / 'kinds/kinds.jsonl')}
    require(len(visual) == len(inspections), 'duplicate inspection')
    require(set(LINKS) == set(usages), 'incomplete metadata join')
    seeds = {r['key'] for r in LINKS.values() if r['key'].startswith('g:') and r['old_kind'] == 'cutin'}
    family = seeds | {k for g in seeds for k in LINKS[g]['related_keys']}
    scope = {k for k, r in LINKS.items() if QUEUE.match(r['label'])}
    documented = {k for k, u in usages.items() if
                  u['rule'] == 'np_ending_bg' or (u['kind'] in ('cutin', 'other') and u['rule'] != 'window_variant')}
    require(scope == documented, ('scope conflict', sorted(scope ^ documented)[:8]))
    require(len(seeds) == 172 and Counter(k[0] for k in family) == dict(g=172, h=159, a=14), 'expanded family')
    require(family <= scope and set(visual) <= scope and not scope & EXCLUDED, 'scope or owner conflict')
    closed = []
    for k, r in LINKS.items():
        if k not in scope:
            continue
        require({CALLS[j]['asset_key'] for j in r['call_rows']} == set(r['source_keys']), k)
        if k in visual:
            x = visual[k]
            require(x['kind'] == usages[k]['kind'] and x['sha256'] == r['sha256'] and x['path'] == r['path'], k)
            require(x.get('preview_ok') is True and not x['review'], k + ' preview status')
        else:
            closed.append(closed_item(r, usages[k]))
    require(len(closed) + len(visual) == len(scope), 'coverage gap')
    # Keep a short, ordered ledger for all 172 gallery entries and their related keys.
    status = {x['key']: x['code'] for x in closed}
    status.update(dict.fromkeys(visual, 'inspected'))
    ledger = []
    for idx, pic in enumerate(PICS):
        k = 'g:' + pic['id']
        if k not in seeds:
            continue
        r = LINKS[k]
        ledger.append(dict(index=idx, key=k, label=r['label'], sha256=r['sha256'],
                           kind=usages[k]['kind'], subtype=usages[k]['subtype'], status=status[k],
                           related={m: status[m] for m in r['related_keys']}))

    def report(keys):
        return {prefix: dict(Counter(status[k] for k in keys if k[0] == prefix))
                for prefix in 'gha' if any(k[0] == prefix for k in keys)}

    docs = {'closed.jsonl': encode(closed), 'cutin-ledger.jsonl': encode(ledger)}
    counts = dict(format='WINGS-ART-01/inserts-r1', scope=len(scope), gallery_cutins=len(seeds),
                  family=len(family), inspected=len(visual), closed=len(closed), distinct_checked_files=len(
                  {r['sha256'] for r in visual.values()}), by_family=report(family), by_scope=report(scope),
                  by_inspection=dict(Counter(r['inspection'] for r in [*closed, *inspections])),
                  unidentified=sum(x.get('unidentified_count', 0) for x in inspections),
                  kind=dict(Counter(usages[k]['kind'] for k in scope)),
                  preview_kind=dict(Counter(x['kind'] for x in inspections)),
                  previous_kind=dict(Counter(LINKS[k]['old_kind'] for k in scope)),
                  reclassified=sum(usages[k]['kind'] != LINKS[k]['old_kind'] for k in scope),
                  visual_sha256=sha(OUT / 'visual.jsonl'), plate_sha256=sha(OUT / 'plate-extrema.jsonl'))
    docs['coverage.json'] = (json.dumps(counts, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    return docs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    flag = parser.add_mutually_exclusive_group(required=True)
    flag.add_argument('--write', action='store_true')
    flag.add_argument('--check', action='store_true')
    opt = parser.parse_args()
    for name, body in inventory().items():
        dest = OUT / name
        if opt.write:
            tmp = dest.with_suffix(dest.suffix + '.tmp')
            tmp.write_bytes(body)
            tmp.replace(dest)
        else:
            require(dest.read_bytes() == body, name + ' drift')
        print(name, sha(dest))
