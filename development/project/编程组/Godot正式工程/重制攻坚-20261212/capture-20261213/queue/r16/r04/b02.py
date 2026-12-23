"""Wave two, pinned independently of the background and clock hosts."""
from hashlib import sha256
from policy import run, require, t, checks
from deferred import list_jobs

HOST=run.BASE/"host-dev/clock-visual-b02-r01"
WORKER="6fc1828b7115c33a40ffda11ac78e791ed5449b09b6e92d1204c3a29ca100267"
MANIFEST="1dda7248d2a7e910c3dc1a50be08497a948a85b34361a6325ad465a77e6ca9b8"
OVERLAY="6ae80700d02aa79201ed5fea2c815dd5834c2af4c5aeb4a352d2f4a6c77d491b"
AUTOLOAD="02e4bd870bca0b571e4600623a18f92a786212e987cc2644a89ab1d6877cdfb1"
CLOCK_ID="j1-frame60-visual-b02-r01"
STORY=run.BASE/"story-dev/portrait-r04/candidate-r02/manifest.json"
SCOPE="16c85c8c75e89adbb8b03180b69ad5b25de5a424a0be377c8fc3a33cbd520f9d"
DATA=t.document(STORY,SCOPE)
EXPECTED=DATA["expected_engine_log_lines"]
require(EXPECTED.keys()==list_jobs().keys() and DATA["pck_sha256"]==checks.PCK
        and DATA["resource"]=="formal/presentation.gd","Unbound residual layer scope")


def check_log(key,take,receipt):
    scripts=receipt["capture_clock"]["scripts"]
    require(scripts[DATA["resource"]]==dict(original_sha256=DATA["original_sha256"],
            patched_sha256=DATA["candidate_sha256"]),"Wrong presentation override")
    log=t.plain(take/"engine.log").read_bytes()
    hits=[v for v in log.decode("utf-8-sig",errors="replace").splitlines() if "J1_RETAIN" in v]
    require(hits==EXPECTED[key] and receipt["visual_events"]==dict(engine_sha256=sha256(log).hexdigest(),hits=hits),
            "Wrong or missing residual layer hits")

