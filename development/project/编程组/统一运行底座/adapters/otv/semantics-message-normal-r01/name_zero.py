"""Include display Name0 from the original adv table for old scene caches."""
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ADV = (HERE.parents[6] /
       "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original/adv.txt")
ADV_SHA256 = "9a7bf518996dea1634166db3927269f4ee2d51f21170e327369a4a92f77524d1"


def with_name_zero(frontend, replace_once):
    raw = ADV.read_bytes()
    if sha256(raw).hexdigest() != ADV_SHA256:
        raise ValueError("Changed OTV adv Name table")
    rows = re.findall(r'^\s*:Name0\s+"([^"]+)"\s*,\s*0\s*$',
                      raw.decode("cp932"), re.MULTILINE)
    if len(rows) != 1:
        raise ValueError("Ambiguous OTV original Name0")
    anchor = "var segment = model.last_begin.segment;"
    fix = "\n    if(segment.name_id == 0 && segment.name_text == \"\")\n"
    fix += "        segment.name_text = " + json.dumps(rows[0], ensure_ascii=False) + ";"
    return replace_once(frontend, anchor, anchor + fix)
