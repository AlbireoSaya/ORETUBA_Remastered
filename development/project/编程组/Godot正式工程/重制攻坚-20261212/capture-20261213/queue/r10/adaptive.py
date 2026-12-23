"""r10 capacity policy, with the original r09 single-owner lock and once-only recovery."""
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"r09"))
import guard as previous

PIN="228f46a4aa2826c10b74a545cad3b5d92860270d884270e0197179a93d66b774"


class Policy:
    def __init__(self):
        self.samples=[]
        self.pending=None
        self.active=None
        self.changed=-1e9
        self.tight_since=None

    def reset(self,t,active):
        self.active=active
        self.samples=[]
        self.tight_since=None
        self.changed=t

    def next(self,t,value,active,ram,cpu,ready,disks):
        previous.need(1<=value<=9 and type(active) is int and 0<=active<=16,"录制路数异常")
        if self.active!=active or (self.samples and t-self.samples[-1][0]>12):
            self.reset(t,active)
        if ram<6 or not disks:
            # Emergency limits remain immediate. Only the controller can stop a worker.
            self.reset(t,active)
            self.pending=None
            return 1
        if self.pending is not None:
            # A normal reduction is a single outstanding request. It has not freed RAM yet.
            if active>self.pending:
                return value
            self.pending=None
            self.reset(t,active)
        self.samples=[p for p in self.samples if t-p[0]<=95]
        self.samples.append((t,ram,cpu))
        window=t-self.samples[0][0]
        avg_cpu=sum(p[2] for p in self.samples)/len(self.samples)
        avg_ram=sum(p[1] for p in self.samples)/len(self.samples)
        minimum=min(p[1] for p in self.samples)
        if ram<6.75:
            self.tight_since=t if self.tight_since is None else self.tight_since
        else:
            self.tight_since=None
        tight=self.tight_since is not None and t-self.tight_since>=15
        hot=window>=90 and avg_cpu>=92
        if active>value:
            # An inherited low target or a previous emergency has no outstanding
            # ordinary reduction. Restoring up to current occupancy cannot add work.
            recent=[p for p in self.samples if t-p[0]<=18]
            if t-recent[0][0]>=12 and min(p[1] for p in recent)>=6.85 and not hot:
                self.changed=t
                return min(9,active)
            return value
        if active>1 and (tight or hot):
            self.pending=min(9,active-1)
            self.changed=t
            return self.pending
        # A new worker needs extra headroom. Already running workers don't need
        # the same bytes reserved a second time.
        if ram<8.25:
            return min(value,max(1,active))
        if not ready or active!=value or value==9:
            return value
        if value<4:
            # Recover a small safe baseline without waiting several 180 s cycles.
            recent=[p for p in self.samples if t-p[0]<=21]
            low=min(p[1] for p in recent)
            if (t-recent[0][0]>=15 and t-self.changed>=15 and low>=8.5
                    and sum(p[2] for p in recent)/len(recent)<=78):
                self.changed=t
                return min(4,value+int((low-6)//2.5))
        elif (window>=90 and t-self.changed>=90 and avg_cpu<=78 and
              minimum>=8.25 and avg_ram>=9 and ram>=8.5):
            self.changed=t
            return value+1
        return value


def install():
    previous.PINNED[Path(previous.__file__).resolve()]=PIN
    previous.Policy=Policy


if __name__=="__main__":
    install()
    try:
        previous.main()
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

