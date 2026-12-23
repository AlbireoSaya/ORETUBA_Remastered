"""Prepare the ordinary chapter host with its source frame layer."""
import importlib.util
from pathlib import Path
import re
import time


HERE = Path(__file__).resolve().parent
CHAPTER = HERE.parent / "host-chapter-20261121-r01"


def prepare(runtime, request):
    spec = importlib.util.spec_from_file_location("np_host_chapter_for_frames", CHAPTER / "prepare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    prepared = module.prepare(runtime, request)
    path = (CHAPTER / "adapter.tjs").as_posix()
    prepared["request"]["chapterAdapter"] = "file://./" + path[0].lower() + path[2:]
    prepared["request"]["eventWatermark"] = True
    evidence = request.get("evidenceStage", True)
    if type(evidence) is not bool:
        raise ValueError("NP stage evidence must be a boolean")
    prepared["request"]["evidenceStage"] = evidence
    bind_publication(prepared["sidecar"])
    return prepared


def sidecar_result(sidecar):
    return sidecar.summary()


def bind_publication(sidecar):
    # Both index paths are placed before KiriKiri can open them.
    watermark = sidecar.inbox / "events-ready.txt"
    terminal = sidecar.inbox / "terminal-ready.txt"
    for path, value in ((watermark, "0|end"), (terminal, "-1|end")):
        with path.open("x", encoding="ascii") as stream:
            stream.write(value)
    source_poll = sidecar.poll

    def poll():
        was_terminal = sidecar.terminal
        source_poll()
        if was_terminal or not sidecar.terminal:
            return
        last = watermark.read_text("ascii")
        if not re.fullmatch(r"[0-9]{1,9}\|end", last):
            raise ValueError("NP source event watermark is malformed")
        draft = terminal.with_suffix(".publish")
        with draft.open("x", encoding="ascii") as stream:
            stream.write(last)
        for attempt in range(9):
            try:
                draft.replace(terminal)
                return
            except PermissionError:
                if attempt == 8:
                    raise
                time.sleep(0.002)

    sidecar.poll = poll
