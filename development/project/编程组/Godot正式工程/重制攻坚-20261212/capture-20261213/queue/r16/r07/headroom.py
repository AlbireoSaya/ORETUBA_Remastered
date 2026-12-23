"""Size the incremental metadata of newly admitted E recordings only."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r06"))
import budget as b

BASELINE="a6dc2727113dc1bcd13de50951f986ee26b04ffb2b56a6406e94d54d5c2f7782"
PREVIOUS=b.G//2
PER_CAPTURE=64<<20


class HeadroomQueue(b.MediaQueue):
    def launch(self,key,row):
        discounted=row["phase"]=="capture" and self.offer is not None and self.offer[0] is row
        result=super().launch(key,row)
        if discounted and row.get("capture_volume")=="E":
            self.__dict__.setdefault("_admitted_e",{})[key]=(row,row.get("take"))
        return result

    def other_reservations(self,room):
        other=super().other_reservations(room)
        # Legacy, unknown, X and foreign recorders retain the r06 allowance.
        full=len(self.foreign)
        for key in self.active:
            row=self.rows[key]
            if row["phase"]!="capture":
                continue
            known,name=getattr(self,"_admitted_e",{}).get(key,(None,None))
            if known is not row or not name or name!=row.get("take") or row.get("capture_volume")!="E":
                full+=1
        room["X"]-=full*(PREVIOUS-PER_CAPTURE)
        return other


def install():
    path=(HERE.parent/"r06/budget.py").resolve()
    b.require(Path(b.__file__).resolve()==path and b.run.digest(path)==BASELINE
              and b.METADATA in (PREVIOUS,PER_CAPTURE) and b.NEW_E_MARGIN==2*b.G+b.METADATA,
              "Unexpected r06 budget")
    b.install()
    b.METADATA=PER_CAPTURE
    b.NEW_E_MARGIN=2*b.G+PER_CAPTURE
    b.s.v.repairs.RepairQueue=HeadroomQueue


def main():
    install()
    if "--status" not in sys.argv:
        b.s.clock.worker()
        b.s.v.clock.worker()
    return b.s.v.repairs.main()
