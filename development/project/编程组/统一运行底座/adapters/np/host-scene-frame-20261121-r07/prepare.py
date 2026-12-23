"""Bind source timing and gate the unchanged chapter device consumer on publication."""
from hashlib import sha256
import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "host-scene-frame-20261121-r06"
CHAPTER = HERE.parent / "host-chapter-20261121-r01" / "adapter.tjs"
CHAPTER_SHA256 = "8be44ea9420dd62b954b1bbccae7ce96e6ba4970d7fc3bf23885d773f4829bdc"


def storage(path):
    raw = path.resolve().as_posix()
    return "file://./" + raw[0].lower() + raw[2:]


def chapter_consumer():
    raw = CHAPTER.read_bytes()
    if sha256(raw).hexdigest() != CHAPTER_SHA256:
        raise ValueError("NP chapter device consumer baseline changed")
    script = raw.decode("utf-8-sig")
    replacements = (
        ("    if (!Storages.isExistentStorage(NPRetainedBackendVariantStorageNameR07(path, bgm.probe++))) return;",
         "    if (id > state.receiverTiming.bgmPublished) return;"),
        ("action.id !== id || action.session_id !== host.runId)",
         "action.id !== id || action.session_id !== host.runId || "
         "action.operation !== state.receiverTiming.bgmOperation)"),
    )
    for old, new in replacements:
        if script.count(old) != 1:
            raise ValueError("NP chapter device publication anchor changed")
        script = script.replace(old, new)
    return script


def prepare(runtime, request):
    spec = importlib.util.spec_from_file_location("np_host_previous_receiver", PREVIOUS / "prepare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    prepared = module.prepare(runtime, request)
    chapter = Path(runtime) / "exchange" / "chapter-device.tjs"
    with chapter.open("x", encoding="utf-8", newline="") as f:
        f.write(chapter_consumer())
    prepared["request"]["chapterAdapter"] = storage(chapter)
    prepared["request"]["timingBase"] = storage(PREVIOUS / "adapter.tjs")
    return prepared


def sidecar_result(sidecar):
    return sidecar.summary()
