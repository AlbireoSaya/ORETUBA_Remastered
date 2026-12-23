"""Immutable physical hosts and the story owner's seven event lists."""
from hashlib import sha256
from policy import run, require, t, checks

HOST=run.BASE/"host-dev/clock-visual-r01"
WORKER="67cf2f65a943d3801b481c82f6620376e4abb3aa9376f3f51c4130ab5693f567"
MANIFEST="8d4ecf357fd185dc78ec3c9028f913a1ce2fb7ea08dcba0c7035cf3c8d956930"
OVERLAY="5db284459602e315b794312c7aea0a9077f173bb04ce7fe0d26bacac5b70bde3"
AUTOLOAD="ae83f18f3a4f5861f72f980d83cd87296f359b632bcea3822c8e6fd48c6d9590"
CLOCK_ID="j1-frame60-visual-r01"
STORY=run.BASE/"story-dev/portrait-r04/candidate-r01/manifest.json"
SCOPE="3283dedb267034cde7d7c52cc229332a6f6b5c0e4e2b8276f253530c9bab20c0"
DATA=t.document(STORY,SCOPE)
EXPECTED=DATA["expected_engine_log_lines"]
require(len(EXPECTED)==7 and DATA["pck_sha256"]==checks.PCK and DATA["resource"]=="formal/presentation.gd",
        "Wrong presentation repair scope")


def check_log(key,take,receipt):
    scripts=receipt["capture_clock"]["scripts"]
    require(scripts[DATA["resource"]]==dict(original_sha256=DATA["original_sha256"],
            patched_sha256=DATA["candidate_sha256"]),"Wrong presentation source or candidate")
    log=t.plain(take/"engine.log").read_bytes()
    hits=[v for v in log.decode("utf-8-sig",errors="replace").splitlines() if "J1_RETAIN" in v]
    require(hits==EXPECTED[key] and receipt["visual_events"]==dict(engine_sha256=sha256(log).hexdigest(),hits=hits),
            "Changed engine log or wrong presentation events")

