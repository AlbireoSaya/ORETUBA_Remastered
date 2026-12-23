"""Read original startup LOGO frames by exact r05 use. No frame files are materialized."""

from bisect import bisect_right
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sqlite3


@dataclass(frozen=True)
class Use:
    source: str
    scene: str
    site: int | str
    use_id: int
    asset_key: str


@dataclass(frozen=True)
class Frame:
    ordinal: int
    image_index: int
    start_ms: int
    duration_ms: int
    position: tuple[int, int]
    flags: int


@dataclass(frozen=True)
class Image:
    size: tuple[int, int]
    rgba: bytes


@dataclass(frozen=True)
class Update:
    phase: str
    frame: Frame | None = None


def digest(data):
    return sha256(data).hexdigest()


class Clip:
    """One selected LAG and the exact, verified index next to the r05 catalog."""

    def __init__(self, raw, canonical_id, load_in_effect_child, body):
        self.raw = raw
        self.canonical_id = canonical_id
        self.load_in_effect_child = load_in_effect_child
        self.container_canvas = tuple(body["canvas"])
        self.duration_ms = body["duration_ms"]
        self.original_terminal = tuple(body["original_terminal_record"])
        self.frames = tuple(
            Frame(item["ordinal"], item["image_index"], item["start_ms"], item["duration_ms"],
                  tuple(item["position"]), item["flags"])
            for item in body["frames"]
        )
        self.starts = tuple(frame.start_ms for frame in self.frames)
        self.images = tuple(body["images"])
        self._decoded = {}

    def prepare(self, decode_elg):
        """Decode the unique members before admitting the task to the host clock."""
        for frame in self.frames:
            self.read_image(frame, decode_elg)

    def read_image(self, frame, decode_elg):
        index = frame.image_index
        if index not in self._decoded:
            entry = self.images[index]
            offset = entry["offset"]
            encoded = self.raw[offset:offset + entry["bytes"]]
            if digest(encoded) != entry["raw_sha256"]:
                raise ValueError(f"Original ELG range mismatch at index {index}")
            image = decode_elg(encoded)
            if list(image.size) != entry["size"] or digest(image.rgba) != entry["rgba8_sha256"]:
                raise ValueError(f"Decoded ELG pixels differ at index {index}")
            self._decoded[index] = image
        return self._decoded[index]


def open_clip(version_root, use):
    """Resolve all five identity fields to the one canonical LAG byte entity."""
    version = Path(version_root).resolve()
    db = (version / "catalog.sqlite3").as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(db, uri=True)) as connection:
        result = connection.execute("""
            SELECT canonical_id, c.original_status, c.selection_evidence_json, o.relative_path, o.byte_sha256
            FROM asset_call c JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id)
            WHERE c.use_id=? AND c.source=? AND c.scene=? AND c.site_json=? AND c.asset_key=?
              AND c.selection_status='selected_native_animation_payload' AND p.part='main' AND o.format='lag'
            """, (use.use_id, use.source, use.scene, json.dumps(use.site, ensure_ascii=False), use.asset_key)).fetchall()
    if len(result) != 1:
        raise LookupError(f"Original LAG use not admitted: {use}")
    canonical_id, original_status, evidence_json, relative, file_sha = result[0]
    evidence = json.loads(evidence_json)
    if evidence.get("requires_format_consumer") != "original_LAG_ELG_animation":
        raise ValueError(f"Wrong animation consumer for {canonical_id}")
    source_evidence = (version / evidence["source_evidence"]).read_bytes()
    raw = (version / relative).read_bytes()
    if digest(raw) != file_sha or digest(source_evidence) != evidence["source_evidence_sha256"]:
        raise ValueError(f"LAG or its original index differs: {canonical_id}")
    metadata = json.loads(source_evidence)["animations"][evidence["original_animation_record"]]
    return Clip(raw, canonical_id, original_status != "indirect", metadata)


def read_elg(encoded):
    """Reference decoder using the existing Lucifen Reader on the source member bytes."""
    from elg2png import Reader

    reader = Reader(encoded)
    with reader.decode() as original:
        if reader.p != len(encoded):
            raise ValueError(f"ELG consumed {reader.p} of {len(encoded)} bounded bytes")
        with original.convert("RGBA") as rgba:
            return Image(rgba.size, rgba.tobytes())


class Player:
    """Original startup playback mode. The caller owns the original task and display layer."""

    def __init__(self, clip):
        if not clip.load_in_effect_child:
            raise ValueError("This parent reference starts only through its original Logo child")
        self.clip = clip
        self.initial = clip.frames[0]
        self._ordinal = 0
        self._clock_start = None
        self._last_elapsed = 0
        self._phase = "playing"

    def update(self, clock_ms):
        """Clock is the sampled integer-ms original task clock. A draw event may be absent."""
        if self._phase == "terminal":
            self._phase = "complete"
        if self._phase != "playing":
            return Update(self._phase)
        if self._clock_start is None:
            self._clock_start = clock_ms
        elapsed = (clock_ms - self._clock_start) & 0xFFFFFFFF
        if elapsed < self._last_elapsed or elapsed >= 0x80000000:
            raise ValueError("Original animation clock moved backwards")
        self._last_elapsed = elapsed
        ordinal = bisect_right(self.clip.starts, elapsed) - 1
        if elapsed >= self.clip.duration_ms:
            self._phase = "terminal"
        if self._ordinal == ordinal:
            return Update(self._phase)
        self._ordinal = ordinal
        return Update(self._phase, self.clip.frames[ordinal])

    def cancel(self):
        """Drop the local animation after the caller's original cancel branch selects its task."""
        if self._phase not in {"complete", "cancelled"}:
            self._phase = "cancelled"
        return Update(self._phase)

