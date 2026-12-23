"""Stage the unchanged HF2 data for HF4. No old installation is modified or started."""
from hf4 import *
import prepare_hf3 as previous

STAGE = Path("E:/Wingless-20261213-HF4-stage")
FINAL = Path("E:/Wingless-20261213-HF4")

if __name__=="__main__":
    # Full HF2 to HF3 sidecar equivalence is required before reusing the physical copy routine.
    plan()
    previous.STAGE,previous.FINAL,previous.WORK=STAGE,FINAL,WORK
    previous.stage()
