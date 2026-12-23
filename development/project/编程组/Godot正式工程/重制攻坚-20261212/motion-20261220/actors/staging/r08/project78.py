"""Combine the two measured eye changes, in isolation, without changing releases."""
from pathlib import Path
import json
import sys
import left
import prepare as p
import short as s
from build import FACE, SHADER, GUIDES, content, digest, preserve, transform_face
from assemble import parse_all

WIDE = p.EYES/"wide83"
PLATE = "d6e2b2e1967c71dbc6bcdde6b7bdf145aea57536fa03a0f6cc3ed0340d8a9b44"
EXTRA = "1de28e399ea4d992a4afd5851b466d0bdb9e33120f0279399b645ef98b0c3277"
PREFLIGHT = "a4bffe66407e61c8516a8b3f716a27e301fed4e7127d1eceb0368e80266b0c25"
INK = "820e4db28f455e20bdf71389c6e2025d4e2f0a200bd24a10d17f0fdf1eaf86e6"
LEFT = "bb0561cf08e1d70c7f5f2509f35d612c487d87f4fb90c9e46a8c8e7afac026f3"
FINAL = "2e815a9f0ff0626372b5284f876f19dab4fc999d8f3f618ce6a89fae7786a269"


def delta(trial, report, sampled):
    predecessor = content(p.WIDE/"face.gd",p.SOURCE)
    anchor1 = predecessor.index(s.END)
    anchor2 = predecessor.index(p.ANCHOR)
    table = trial[anchor1:trial.index(s.END)]
    marks = trial[anchor2+len(table):trial.index(p.ANCHOR)]
    assert predecessor[:anchor1]+table+predecessor[anchor1:anchor2]+marks+predecessor[anchor2:]==trial
    assert [digest(table),digest(marks)]==report["block_sha256"]
    assert report["predecessor"]==p.PROOF and report["id_sha256"]==EXTRA
    prior = json.loads(content(p.WIDE/"preflight.json",p.PROOF))
    assert report["source_sha256"]==dict(prior["source_sha256"],**{FACE:PLATE})
    assert (report["short"],report["left"])==(s.SHORT,left.HASH)
    changes = s.EXPECTED | left.FORMAL.keys()
    assert set(report["affected"])==changes==set(report["formal_intersections"]["formal_root"])
    assert set(report["relative_to_installed"]["affected"])==set(prior["affected"])|changes
    assert not (changes & set(report["negative"])) and len(report["negative"])==971
    assert json.loads(content(WIDE/"extra.json",EXTRA))==report["affected"]+report["sample_negative"]
    assert report["etch"].keys()==s.EXPECTED and report["maps"].keys()==left.FORMAL.keys()
    old,new=s.opened(predecessor),s.opened(trial)
    assert new.keys()-old.keys()==s.EXPECTED and all(new[k]==v for k,v in old.items())
    for key,source in report["etch"].items():
        record=new[key]
        assert record[:5]==source["source"] and [len(lane)//5 for lane in record[5]]==source["counts"]
    section=marks.split(b"\n",1)[1]
    assert digest(section)==LEFT and len(section)==222
    raw=section.decode().splitlines(keepends=True)
    assert len(raw)==4
    for offset,k in enumerate(left.FORMAL):
        name,donor,nums = p.PAIR.fullmatch("".join(raw[2*offset:2*offset+2])).groups()
        entry=sampled["registered"][k]
        spec=report["maps"][k]
        assert name==k and donor==entry["donor"]==spec["donor"] and spec["side"]==0
        assert spec["map"]==entry["target_to_donor"]
        assert list(map(float,nums.split(",")))==spec["mark"]==entry["closed_in_target"]+entry["open_in_target"]
        assert spec["sampled_min_jacobian"]>0 and spec["sampled_clearance"]>0
    return section


def verify():
    for name,sha in {"left.py":"359e5fcf245b41b041f9523c040d03a342e3aad12f956b6f49db5d1abdd16899",
                     "short.py":"809e7fe25e38a6b6489c4b90627c148bce988b93e8197cd62025c562006433e8",
                     "prepare.py":"6d54e91c476fdbdd4c68a825c1f855af3b576cbd07c37a8e5a0fe2abce4b21b8"}.items():
        content(Path(__file__).resolve().parent/name,sha)
    actors,previous,owners,views,uses,brief=s.summarize()
    brief["test_only"]="Offline alignment and trial evidence. No formal run or approval."
    brief["cheek_measurements"]=s.trial_evidence(uses)
    assert p.encode(brief)==content(s.OUTPUT/"domain.json","4169403933230febe422a1fd40852072c69d2ed9f6a3ff1b29a605cbeb195110")
    assert p.encode(uses)==content(s.OUTPUT/"uses.json",brief["formal_uses_sha256"])
    raw=left.audit()
    assert raw==content(s.OUTPUT/"left-domain.json","9b7dd791edc7f7ecfddff2154974f972079aa6200e295c391c627794e7b0e09a")
    sampled=json.loads(raw)
    source=content(WIDE/"face.gd",PLATE)
    report=json.loads(content(WIDE/"preflight.json",PREFLIGHT))
    mark=delta(source,report,sampled)
    # Reuse the old overlay, normalize only the ten new table entries, and
    # keep both new left-side guards directly after the prior 48 literal pairs.
    pen_report={"items":brief["items"]}
    pen=s.project("wide83",PLATE,actors,previous,owners,views,pen_report)
    start=previous.index(s.ANCHOR)+len(s.ANCHOR)
    ink=pen[start:start+len(pen)-len(previous)]
    assert len(ink)==6988 and digest(ink)==INK
    assert len(ink.splitlines())==10
    slot=pen.index(p.ANCHOR)
    final=pen[:slot]+mark+pen[slot:]
    assert digest(final)==FINAL and len(final)==125635
    assert s.opened(final)==s.opened(source) and len(s.opened(final))==60
    parse_all({FACE:final})
    # Two insertions only. Reverse them byte-for-byte to the 42 signed inputs.
    cheek_start=actors[FACE].index(p.ANCHOR)
    cheeks=previous[cheek_start:previous.index(p.ANCHOR)]
    assert digest(cheeks)==p.BLOCK and len(cheeks)==5752
    assert final.count(ink)==final.count(cheeks+mark)==1
    assert final.replace(ink,b"").replace(cheeks+mark,b"")==actors[FACE]
    assert final.replace(mark,b"").replace(ink,b"")==previous
    # Keep original story adaptation byte-identical where unrelated to either table.
    normalized=transform_face(source)
    def remove_pen_and_notes(unit):
        before,tail=unit.split(s.ANCHOR)
        _,tail=tail.split(s.END)
        return before+s.ANCHOR+s.END+tail.replace(
            b"\t# Left glints in portrait space. The second donor is shifted two pixels.\n", b"")
    assert remove_pen_and_notes(normalized)==remove_pen_and_notes(final)
    all_files=actors|{FACE:final}
    assert [k for k in actors if actors[k]!=all_files[k]]==[FACE]
    assert all_files[SHADER]==actors[SHADER] and all_files[GUIDES]==actors[GUIDES]
    assert b'set_shader_parameter(&"motion_open_pen",null)' in final
    assert b'set_shader_parameter(&"motion_pen_window",Vector2.ZERO)' in final
    assert all(k not in s.opened(final).keys()-s.opened(previous).keys() for k in s.KEEP|s.ASU)
    ink_count=sum(r["columns"] for r in brief["items"].values())
    assert ink_count==297 and pen_report["largest_new_pen"]==2016
    result={"test_only":"Static check of the isolated #77 and #78 combination. No live sign-off.",
            "actors":p.A07,"identity":p.I03,"resources":p.R02,"source":PLATE,"extra":EXTRA,
            "preflight":PREFLIGHT,"prior":p.CANDIDATE,"source_blocks":report["block_sha256"],
            "face":FINAL,"bytes":len(final),"added":len(final)-len(actors[FACE]),
            "blocks":[{"purpose":name,"bytes":len(part),"sha256":digest(part)}
                      for name,part in (("ten_pen_rows",ink),("right_cheeks",cheeks),("left_cheeks",mark))],
            "story_members":len(actors),"untouched":len(actors)-1,"reversed_to_r07":digest(actors[FACE]),
            "preserved":{k:digest(v) for k,v in sorted(actors.items()) if k in (SHADER,GUIDES) or "speech" in k},
            "domain":sampled["combined_with_cheek_and_pen"],"prior_measurements":brief["cheek_measurements"],
            "left":report["maps"],"pen":pen_report,"ink_columns":ink_count,
            "donors":json.loads((p.TARGET/"report.json").read_bytes())["donors"]}
    return {"project/"+FACE:final,"candidate.json":p.encode(result)}


if __name__=="__main__":
    assert sys.argv[1:] in ([],["--write"])
    for name,value in verify().items():
        path=s.OUTPUT/name
        if sys.argv[1:]:
            preserve(path,value)
        assert path.read_bytes()==value
        print(name,len(value),digest(value))
