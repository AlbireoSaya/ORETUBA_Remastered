"""Offline delta on the frozen assignments and a simulated scheduling pass."""
import manage
import holds
from holds import p,repairs
from test_repairs import ARGS, Tests
from rename import open_view
import unittest


def check():
    manage.install(0,0,True,["common-033"])
    manage.guard.check_version()
    assert manage.guard.COMMAND[4]==str(holds.HERE/"resume_safe.py")
    live=open_view()
    plan=p.catalogue()
    for key,item in plan["jobs"].items():
        p.check_source(live,key,item)
    for key in ("common-032","common-198","common-198-alt-555"):
        try:
            repairs.parse(ARGS+["--continue-main","--repair",key])
        except RuntimeError:
            pass
        else:
            raise AssertionError("Unreviewed job accepted")
    for key in ("common-002","common-010","common-033","common-surge-175-176"):
        assert repairs.parse(ARGS+["--continue-main","--repair",key])[0].repair==[key]
    suite=unittest.TestSuite(Tests(n) for n in ("test_originals_and_scheduling","test_output_filter","test_wrong_clock"))
    assert unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
    print("Pinned 11 originals, blocked 032 and both 198, allowed four clock-only repairs, guard checks passed.")


if __name__=="__main__":
    check()

