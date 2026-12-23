"""Keep r10's guard. Validate all third-wave arguments before reconstructing the exact command."""
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("spill_guard",HERE.parent/"r10/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r10/manage.py":"485098da466cb437fcc2487b1fc89656c09f200a2e89bf5ecd27c9e086e6a768",
    "third.py":"fb21f3b2171211708a264521d940d72a19c07e0f14b3f6593c0669b9c456c12f",
    "resume_safe.py":"5de3d5858e565115694dd2f7a27c6a46b066935451c7710bb82a890a716866de",
    "frozen.json":"ad149f54b620ce0bdf18ba8b66701ef429cb9c4f8f360438f88f4d3f6de81743",
}


def install(pid,born,normal,repairs):
    guard.need(normal and len(set(repairs))==len(repairs),"Main queue and unique corrections required")
    prior.install(pid,born,normal,[])
    import third
    third.install()
    plan=third.scope()
    for key in repairs:
        third.correction(plan["jobs"][key])
        guard.COMMAND.extend(["--repair",key])
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.PINNED.update({third.HOST/name:digest for name,digest in third.clock.PINS.items()})
    guard.PINNED[third.STORY]="3a522339daf386a4698e8030ed866aa522760d6a83c3538bb8a5411b63a29f0c"
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    prior.prior.prior.prior.prior.main(install)
