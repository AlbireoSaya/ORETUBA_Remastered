"""Verify episode-five command, pins and controller identity. Limit recording to two."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("last_guard",HERE.parent/"r17/manage.py")
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
guard=old.guard
PINS={
    "../r17/manage.py":"5720cd3b320f2bcc3e0c55f42d8dab95509af926fc16be4d11aa00294a4a5eb1",
    "fifth.py":"4d276e6d098bd13e86bcfac25d191179ee9de7d115c959bbb67382b237393d09",
    "resume_safe.py":"e7733f3f12ea0baaee147c57daff7bff9c34877aabcb3b186f5f8dc80856aa94",
    "templates.json":"30b79b169ddc925b2d41dfc296c8d40068d8d1cbd103bd5d5b109d8360fa511d",
    "publisher/deliver.py":"feb037a154217002445ebf6a6609aab377de274490d739f4bc34a271f68b4f23",
    "../../../encode/gpu/render-r07.py":"1f74d024296d097e84062b538c80bc58471993215f48b6e0ec49b42f10fc3303",
}


def install(pid,born,normal,repairs):
    old.old.old.install(pid,born,normal,repairs)
    for mod in (old.old,old):
        guard.PINNED.update({(mod.HERE/name).resolve():sha for name,sha in mod.PINS.items()})
    guard.PINNED.update({(HERE/name).resolve():sha for name,sha in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.need(guard.COMMAND[5:7]==["--lanes","9"],"Unknown inherited arguments")
    guard.COMMAND[6]="2"
    guard.INITIAL=guard.COMMAND.copy()
    guard.room_ok=lambda disks: disks[0]>=6.313 and disks[1]>=12

    class Two(guard.Policy):
        def next(self,now,value,*args):
            guard.need(value in (1,2),"Only one or two recording lanes")
            return min(2,super().next(now,value,*args))
    guard.Policy=Two


if __name__=="__main__":
    old.old.old.old.old.prior.prior.prior.prior.prior.prior.main(install)
