"""Read-only by default. --seal creates one new ledger under I/title/latency."""
import argparse
import hashlib
import io
import json
import unittest

import baseline
import burst
import eye_margin
import flow_return
import test_checks


def assemble():
    suites = unittest.defaultTestLoader.loadTestsFromTestCase(test_checks.TestLedger)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suites)
    baseline.require(result.wasSuccessful(),log.getvalue())
    return dict(format="motion-title-observations/1",
                checks=result.testsRun,
                interface01=baseline.collect(),
                control_doubles=burst.collect(),
                hiy09_model=eye_margin.collect(),
                preflight10=flow_return.plan())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seal",action="store_true")
    parser.add_argument("--capture",action="store_true",help="requires verified uiint05 flow-return")
    args = parser.parse_args()
    if args.capture:
        ledger = {"format":"motion-title-uiint05/1","capture":flow_return.collect()}
        output = "uiint05.json"
    else:
        ledger = assemble()
        output = "ledger01.json"
    data = (json.dumps(ledger,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    root = baseline.I/"title/latency"
    path = root/output
    if args.seal:
        baseline.require(root.is_dir() and root.resolve()==root and root.drive.lower()=="x:",root)
        with path.open("xb") as f:
            f.write(data)
    if path.is_file():
        baseline.require(path.read_bytes()==data,"existing ledger differs")
        print(output,len(data),hashlib.sha256(data).hexdigest())
    else:
        print(data.decode(),end="")


if __name__=="__main__":
    main()
