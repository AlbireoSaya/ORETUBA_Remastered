"""E-first placement at admission only. All active r12/r13 reservations still count."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r13"))
from reserve import SpaceQueue, G, checks, options, run, runtime


class EQueue(SpaceQueue):
    free_lane = False

    def publish_free_lane(self):
        # The free-lane path checks headroom but does not debit a provisional X copy.
        self.free_lane = True
        try:
            return super().publish_free_lane()
        finally:
            self.free_lane = False

    def launch(self,key,row):
        if self._budget is not None and self._room is not None and self.root.anchor!=self.spill.anchor:
            room = self._room
            if (row["phase"]=="capture" and row.get("capture_volume")=="X"
                    and room["E"]>=max(12*G,row["cap"]+6*G)):
                # r05 has reserved cap on X and checked the X scratch floor. Only
                # transfer the media cap, never release any encoder reservation.
                room["E"] -= row["cap"]
                room["X"] += row["cap"]
                row["capture_volume"] = "E"
            elif (row["phase"]=="publish" and key in self._fresh and row.get("volume")=="X"
                    and room["E"]>=row["size"]+6*G
                    and not any((folder/row["take"]).exists() for folder in self.folders.values())):
                room["E"] -= row["size"]
                if not self.free_lane:
                    room["X"] += row["size"]
                row["volume"] = "E"
        return super().launch(key,row)


def main():
    args = options(sys.argv[1:])
    if not args.status:
        checks.version()
    runtime.install()
    runtime.resume.Revised = EQueue
    return runtime.main()

