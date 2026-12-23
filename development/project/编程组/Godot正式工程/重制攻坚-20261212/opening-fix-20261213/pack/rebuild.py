"""Independently reconstruct the candidate and compare the full PCK SHA256."""
import argparse, tempfile, re
from pathlib import Path
from hf1 import WORK, BASE, PCK, SCRIPT, inputs, write_pack, check, read, require, save, digest

def rebuild(job):
    base, raw = inputs()
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)
        write_pack(BASE/PCK, {**base,SCRIPT:raw}, path/PCK)
        proof = check(path, base, raw)
        require(proof == read(job/"delta.json") == check(job,base,raw), "Rebuild mismatch")
        save(job/"rebuild.json", {"pck":proof["pck"], "delta":digest(job/"delta.json"),
                                  "bytes":(path/PCK).stat().st_size})
        print(proof["pck"])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    args = parser.parse_args()
    require(re.fullmatch(r"r[0-9]{2,3}",args.revision), "Bad revision")
    rebuild(WORK/args.revision)
