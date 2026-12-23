"""Resolve the original OTA text-history portrait request without opening the game."""

from hashlib import sha256
from pathlib import Path
import runpy
import struct
import sys


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[7]
SEM = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
INSTALL = Path("D:/Gal/[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)")
sys.path.insert(0, str(SEM / "ota-3221-routes"))
from native_system_routes import IMAGE, PE_SHA, Uc, UC_ARCH_X86, UC_MODE_32
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDI, UC_X86_REG_ESP

sys.path.insert(0, str(SEM / "ota-3220-gallery"))
from source_staff_media import GAME, Reader, lpk_media
from PIL import Image


BASE = 0x400000
START = 0x43BE94
REQUEST = 0x43BEE9
NO_REQUEST = 0x43BF2B
SOUND_OWNER, VOICE_INFO, ALIASES, STRINGS, STORY, ROW, ARG, STACK = (
    0x02000000 + i * 0x20000 for i in range(8)
)
SOURCE_TOOLS = PROJECT / "工具/lucifen"
SCRIPT_EXTRACTOR = SOURCE_TOOLS / "lucifen_extract/extract_lpk.py"
ROUNDTRIP = PROJECT / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTA-roundtrip/voiceinf.dat"
EXPORTED = HERE.parents[4] / "krkr素材库/ota"


def sha(data):
    return sha256(data).hexdigest()


def close(archive):
    archive["mm"].close()
    archive["f"].close()


def raw_voice_info():
    archive = lpk_media.load(str(INSTALL / "SCRIPT.LPK"), GAME)
    try:
        entry = lpk_media.info(archive, "voiceinf.dat")
        assert entry["eflags"] == 1 and entry["so"] == 785 and entry["sc"] == 683
        raw = archive["mm"][entry["off"]:entry["off"] + entry["sc"]]
        tools = runpy.run_path(str(SCRIPT_EXTRACTOR))
        code = tools["lzss_uncompress"](raw, entry["so"])
        decoded = tools["decrypt_resource"](code, True, True, archive["k1"])
        assert decoded == ROUNDTRIP.read_bytes()
        return decoded
    finally:
        close(archive)


def entries(raw):
    pos = raw[0] + 1
    assert raw[1:pos] == b"OGG\0"
    total, count = struct.unpack_from("<II", raw, pos)
    assert (total, count) == (56, 31)
    pos += 8
    aliases = []
    for group in range(count):
        for _ in range(2):
            pos += raw[pos] + 1
        number = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        for _ in range(number):
            length = raw[pos]
            name = raw[pos + 1:pos + 1 + length]
            pos += length + 1
            assert name[-1] == 0 and name[:-1].isascii()
            aliases.append((name[:-1].decode("ascii"), group))
    assert pos == len(raw) and len(aliases) == total
    return aliases


class PortraitRequest:
    def __init__(self, aliases):
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        self.cpu.mem_map(BASE, (len(IMAGE) + 0xfff) & ~0xfff)
        self.cpu.mem_write(BASE, IMAGE)
        first_free = STACK + 0x20000
        assert SOUND_OWNER >= BASE + len(IMAGE), (hex(SOUND_OWNER), len(IMAGE))
        self.cpu.mem_map(SOUND_OWNER, first_free - SOUND_OWNER)
        self.word(STORY + 0x470, SOUND_OWNER)
        self.word(STORY + 0x95f8, VOICE_INFO)
        self.word(SOUND_OWNER + 0x234, VOICE_INFO)
        self.word(VOICE_INFO + 0xFC, len(aliases))
        self.word(VOICE_INFO + 0x100, ALIASES)
        for index, (alias, group) in enumerate(aliases):
            source = STRINGS + 64 * index
            self.cpu.mem_write(source, alias.encode("ascii") + b"\0")
            self.cpu.mem_write(ALIASES + index * 8, struct.pack("<II", source, group))
        self.cpu.hook_add(UC_HOOK_CODE, self.stop, begin=REQUEST, end=REQUEST)
        self.cpu.hook_add(UC_HOOK_CODE, self.stop, begin=NO_REQUEST, end=NO_REQUEST)

    def word(self, address, value=None):
        if value is None:
            return int.from_bytes(self.cpu.mem_read(address, 4), "little")
        self.cpu.mem_write(address, struct.pack("<I", value))

    def string(self, address):
        return bytes(self.cpu.mem_read(address, 48)).split(b"\0", 1)[0].decode("ascii")

    def stop(self, cpu, at, _size, _ctx):
        sp = cpu.reg_read(UC_X86_REG_ESP)
        if at == REQUEST:
            fmt = self.string(self.word(sp + 4))
            part = self.string(self.word(sp + 8))
            assert fmt == "SYS/TH_%s.ELG"
            self.result = {"request": fmt % part, "capture_va": hex(at)}
        else:
            raw = cpu.reg_read(UC_X86_REG_EAX)
            signed = raw if raw < 0x80000000 else raw - 0x100000000
            self.result = {"request": None, "capture_va": hex(at), "lookup_or_pointer_value": signed}
        cpu.emu_stop()

    def run(self, alias, lookup_available=True):
        self.word(SOUND_OWNER + 0x234, VOICE_INFO if lookup_available else 0)
        self.word(ROW + 4, ARG if alias is not None else 0)
        if alias is not None:
            self.cpu.mem_write(ARG, alias.encode("ascii") + b"0001\0")
        sp = STACK + 0x10000
        self.word(sp + 0x20, STORY)
        self.cpu.reg_write(UC_X86_REG_ESP, sp)
        self.cpu.reg_write(UC_X86_REG_EBX, 0)
        self.cpu.reg_write(UC_X86_REG_EDI, ROW)
        self.result = None
        self.cpu.emu_start(START, 0x43BF30, count=15000)
        assert self.result is not None
        return self.result


def matching_media(names):
    archive = lpk_media.load(str(INSTALL / "SYS.LPK"), GAME)
    matches = []
    try:
        for name in sorted(names):
            member = name.split("/", 1)[1].lower()
            assert lpk_media.has(archive, member)
            raw = lpk_media.read(archive, member)
            assert raw.startswith(b"ELG")
            reader = Reader(raw)
            rgba = reader.decode().convert("RGBA")
            local = EXPORTED / "sys" / f"ota_{Path(member).stem}.png"
            with Image.open(local) as png:
                expected = png.convert("RGBA")
                assert expected.size == rgba.size and expected.tobytes() == rgba.tobytes(), name
            matches.append({
                "request": name, "asset_key": f"ota:sys.lpk:{member}", "member": member,
                "source_archive": "SYS.LPK", "source_member_sha256": sha(raw),
                "decoded_rgba_sha256": sha(rgba.tobytes()), "canvas": list(rgba.size),
                "origin": [reader.offset_x, reader.offset_y],
                "decoded_local_asset": local.relative_to(PROJECT).as_posix(),
                "local_png_sha256": sha(local.read_bytes()),
            })
    finally:
        close(archive)
    return matches


def build():
    lpk_media.KEYS = str(SOURCE_TOOLS / "Lucifen-Tools/LPK-Keys.json")
    voice_data = raw_voice_info()
    aliases = entries(voice_data)
    model = PortraitRequest(aliases)
    outcomes = []
    for index, (alias, group) in enumerate(aliases):
        expected = alias if index < 30 else "X" if index < 42 else "Y"
        case = model.run(alias)
        assert case["request"] == f"SYS/TH_{expected}.ELG", (index, alias, case)
        outcomes.append({"alias": alias, "original_alias_index": index, "original_speaker_group": group, **case})
    negative = {
        "no_voice_name": model.run(None), "no_alias_prefix_match": model.run("ZZZ"),
        "voice_table_missing": model.run("ASU", lookup_available=False),
    }
    assert [case["lookup_or_pointer_value"] for case in negative.values()] == [0, -3, -5]
    identities = matching_media({row["request"] for row in outcomes})
    assert len(identities) == 32
    return {
        "original_exe_evidence_sha256": PE_SHA, "original_voiceinf_sha256": sha(voice_data),
        "source_positive_aliases": outcomes, "negative_paths": negative, "asset_identities": identities,
    }
