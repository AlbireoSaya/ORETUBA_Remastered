"""Independent UI expectations. No read access to a user profile."""
from copy import deepcopy

PEOPLE = {
    "asuka": ("渡来明日香", [("asu21", "夏日风信"), ("asu20", "冬日回眸")]),
    "kyo": ("山科京", [("miy01", "烟店窗口"), ("miy05", "夕照微笑")]),
    "hiyoko": ("玉泉日和子", [("hiy10a", "灯下围巾"), ("hiy09", "躲在身后")]),
    "naru": ("凤鸣", [("nar25", "清晨扎发"), ("nar13", "低头浅笑")]),
    "ai": ("香田亚衣", [("ai_36a", "肩后回望"), ("ai_38", "带泪的笑")]),
    "kobato": ("羽田小鸠", [("kob28a", "敲门重逢"), ("kob27", "雪光心愿")]),
    "misaki": ("林田美咲", [("mis76", "一怀传单"), ("mis74a", "天台午餐")]),
}
LABELS = {"auto": "风中的阳伞"}
for person, rows in PEOPLE.values():
    for scene, title in rows:
        LABELS[scene] = person + " · " + title
LABELS["tl2_bg1"] = "初晴 · 四人"
ALL = list(LABELS)[1:]
SINGLES = {k: [s for s, _ in row] + (["tl2_bg1"] if k == "kobato" else [])
           for k, (_, row) in PEOPLE.items()}
FALSE_FLAGS = {
    "flow_good_end_returns_v1": {"ai": True, "asuka": 1, "naru": "true"},
    "h12_confirmed_endings": {"all": True, "misaki": True, "ai": 1, "kobato": True},
    "h12_seen_films": {"ai": True, "naru": True}, "side_ota": True,
    "np_asuka_clear": True, "otv_misaki_clear": True,
}
OLD = """[audio]
master_volume=46
[formal_ui]
voice_volume=0.62
note_duration=11.0
note_interval=5.5
text_size=37
[reading]
continue_voice=false
credits_presentation="original"
[np_r10]
voice_enabled=false
[ot_reference_effects]
H9_0_6=0
"""
SETS = {
    "base": ["baseline"],
    "smoke": ["cold", "kobato", "domain"],
    "people": list(PEOPLE) + ["misaki-old","misaki-denied"],
    "options": ["old", "restart", "reset-restart", "malformed", "sizes"],
    "flow": ["domain", "domain-empty", "story", "prelude", "flow-direct", "flow-return", "gallery-help"],
}
SETS["all"] = ["cold", "early", "locked"] + SETS["people"] + ["gallery"] + SETS["options"] + SETS["flow"]
RESUME = {"restart": "old", "reset-restart": "restart"}
CASES = SETS["base"] + SETS["all"]


def flags(people):
    p = {}
    for person in people:
        bank = "h12_confirmed_endings" if person == "ai" else "flow_good_end_returns_v1"
        p.setdefault(bank, {})[person] = True
    return p


def plan(case):
    if case not in CASES:
        raise ValueError(case)
    people = list(PEOPLE) if case in ("gallery", "sizes", "story") else []
    if case in PEOPLE:
        people = [case]
    if case in ("old", "restart", "reset-restart", "prelude"):
        people = ["asuka"]
    if case == "domain":
        people = ["ai"]
    if case in ("early","flow-direct"):
        people = ["kobato"]
    available = [s for s in ALL if any(s in SINGLES[k] for k in people)]
    progress = flags(people)
    if case == "locked":
        progress = deepcopy(FALSE_FLAGS)
    if case == "gallery-help":
        from help_model import SEED
        progress = deepcopy(SEED)
    if case in ("misaki-old", "misaki-denied"):
        progress = {"otv_misaki_clear": True, "otv_misaki_movie_viewed": True}
        if case == "misaki-old":
            available = list(SINGLES["misaki"])
    if case == "story" or case in RESUME:
        progress = {}
    config = OLD if case in ("old", "baseline") else ""
    title = quality = "auto"
    if case in ("locked", "domain-empty"):
        title = "tl2_bg1"
    if case in ("misaki-old", "misaki-denied"):
        title = "mis76"
    if case == "domain":
        title, quality = "ai_38", "high"
    if case == "early":
        title, quality = "tl2_bg1", "low"
    if case == "flow-direct":
        title, quality = "kob27", "high"
    if case == "flow-return":
        title, quality = "hiy09", "high"
    if case == "prelude":
        title, quality = "asu21", "high"
    if case == "sizes":
        title, quality = "hiy09", "high"
    if case == "story":
        title, quality = "kob27", "low"
    if case == "malformed":
        config = '[formal_ui]\nmotion_title="asuka"\nmotion_quality=21\n'
    if title != "auto":
        config = f'[formal_ui]\nmotion_title="{title}"\nmotion_quality="{quality}"\n'
    if case == "restart":
        title, quality = "asu20", "low"
    return dict(case=case, expected=available, labels=LABELS, all_ids=ALL, seed=progress,
                domain="cleared" if case in ("story","flow-return") else "personal",
                title=title, quality=quality, cfg=config, resume=RESUME.get(case, ""),
                startup=title if title in available or case=="flow-return" else "auto")


def selftest():
    assert len(PEOPLE) == 7 and len(LABELS) == len(set(LABELS.values())) == 16
    assert len(CASES) == len(set(CASES)) and set(ALL) == {s for a in SINGLES.values() for s in a}
    for case in CASES:
        p = plan(case)
        if case in PEOPLE:
            assert p["expected"] == SINGLES[case] and sum(map(len, p["seed"].values())) == 1
            assert ("tl2_bg1" in p["expected"]) == (case == "kobato")
        if p["resume"]:
            assert p["resume"] in CASES and not (p["seed"] or p["cfg"])
    assert plan("locked")["startup"] == "auto" and not plan("locked")["expected"]
    assert plan("domain")["expected"] == ["ai_36a", "ai_38"]
    assert plan("domain-empty")["expected"] == [] and plan("domain-empty")["startup"] == "auto"
    assert plan("misaki-old")["seed"] == plan("misaki-denied")["seed"]
    assert plan("misaki-old")["startup"] == "mis76" and plan("misaki-denied")["startup"] == "auto"
    assert plan("gallery")["expected"] == ALL
    assert plan("gallery-help")["seed"] == {"ot_flags":{"249":1}} and not plan("gallery-help")["expected"]
    assert plan("flow-direct")["startup"]=="kob27" and plan("flow-direct")["expected"]==SINGLES["kobato"]
    assert plan("flow-return")["startup"]=="hiy09" and not plan("flow-return")["expected"] and not plan("flow-return")["seed"]
    assert plan("early")["expected"] == ["kob28a","kob27","tl2_bg1"] and plan("early")["startup"] == "tl2_bg1"
    assert plan("cold")["cfg"] == "" and plan("old")["cfg"] == OLD
    assert flags(["ai"]) == {"h12_confirmed_endings": {"ai": True}}
