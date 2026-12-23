"""Only dispatchable repairs may pre-empt a recording lane. Expand quarantine to 224."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r04"))
import second as s

SHEET=s.run.BASE/"story-dev/portrait-r04/holds-r02.json"
SHA="68989e25633c3e9a856c3a898b6cc88442ea720a5f473f02f512c5a9fedc6a35"
EXTRA={"common-surge-210-224":"common-224","common-224-kyo-choice-1":"common-224-kyo-1",
       "common-224-kyo-choice-2":"common-224-kyo-2"}
data=s.t.document(SHEET,SHA)
s.require(data["pck_sha256"]==s.p.checks.PCK and not data["errors"]
          and {k:v["segments"] for k,v in data["holds"].items()}==
          {k:[v] for k,v in (s.legacy024.HOLDS|EXTRA).items()},"Changed quarantine table")


class EligibleQueue(s.SecondQueue):
    def issue(self):
        keys=self.selected_keys
        try:
            self.selected_keys={k for k in keys if self.permitted(k)}
            return super().issue()
        finally:
            self.selected_keys=keys


def install():
    s.install()
    s.legacy024.HOLDS.update(EXTRA)
    s.v.repairs.RepairQueue=EligibleQueue


def main():
    install()
    if "--status" not in sys.argv:
        s.clock.worker()
        s.v.clock.worker()
    return s.v.repairs.main()

