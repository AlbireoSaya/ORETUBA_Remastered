"""Hash the complete audio stream of an original member without launching a player.

Pass a seekable file-like object at offset zero or a filename. PyAV may be
installed normally or added to sys.path from the project's private media tools.
"""
from binascii import crc32
from contextlib import nullcontext
from hashlib import sha256
from os import PathLike
import sys

import av


# Ogg uses the forward CRC-32 polynomial with zero initial/final values.
_REVERSE_BITS = bytes(int(f"{n:08b}"[::-1], 2) for n in range(256))

def _ogg_crc(page):
    reflected = crc32(page.translate(_REVERSE_BITS), 0xFFFFFFFF) ^ 0xFFFFFFFF
    return int.from_bytes(reflected.to_bytes(4, "little").translate(_REVERSE_BITS), "big")


def validate_audio_container(source):
    """Check member boundaries without decoding. Reset the input cursor to zero."""
    handle = open(source, "rb") if isinstance(source, (str, bytes, PathLike)) else nullcontext(source)
    with handle as f:
        try:
            size = f.seek(0, 2)
            f.seek(0)
            head = f.read(12)
            if head[:4] == b"OggS":
                f.seek(0)
                serial = sequence = None
                while f.tell() < size:
                    block = f.read(27)
                    if len(block) != 27 or block[:5] != b"OggS\x00":
                        raise ValueError("Incomplete or unexpected Ogg page header")
                    stream_id = int.from_bytes(block[14:18], "little")
                    number = int.from_bytes(block[18:22], "little")
                    flags = block[5]
                    if serial is None:
                        if not flags & 2:
                            raise ValueError("Ogg member has no beginning of stream")
                        serial = stream_id
                    elif stream_id != serial or flags & 2 or number != (sequence + 1) % (1 << 32):
                        raise ValueError("Ogg page sequence does not describe one complete stream")
                    sequence = number
                    laces = f.read(block[26])
                    if len(laces) != block[26] or f.tell() + sum(laces) > size:
                        raise ValueError("Truncated Ogg page")
                    payload = f.read(sum(laces))
                    page = block[:22] + bytes(4) + block[26:] + laces + payload
                    if _ogg_crc(page) != int.from_bytes(block[22:26], "little"):
                        raise ValueError("Ogg page CRC mismatch")
                    if flags & 4:
                        if f.tell() != size:
                            raise ValueError("Bytes after Ogg EOS require member or chained-stream inspection")
                        return {"pcm_integrity": "ogg_pages_crc_bos_eos"}
                raise ValueError("Ogg member has no end of stream")
            if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
                limit = int.from_bytes(head[4:8], "little") + 8
                if limit > size or limit < 12:
                    raise ValueError("Truncated or invalid WAVE RIFF container")
                pcm_align = None
                data_size = None
                while f.tell() + 8 <= limit:
                    chunk = f.read(8)
                    length = int.from_bytes(chunk[4:], "little")
                    end = f.tell() + length
                    if end > limit:
                        raise ValueError("Truncated WAVE chunk")
                    if chunk[:4] == b"fmt ":
                        fmt = f.read(min(length, 40))
                        if len(fmt) < 16:
                            raise ValueError("WAVE format header is incomplete")
                        tag = int.from_bytes(fmt[:2], "little")
                        if tag == 0xFFFE and len(fmt) >= 40:
                            tag = int.from_bytes(fmt[24:28], "little")
                        if tag in (1, 3):
                            pcm_align = int.from_bytes(fmt[12:14], "little")
                    if chunk[:4] == b"data":
                        if data_size is not None:
                            raise ValueError("Multiple WAVE data chunks require independent inspection")
                        data_size = length
                    f.seek(min(limit, end + length % 2))
                if data_size is None:
                    raise ValueError("WAVE member has no data chunk")
                result = {"pcm_integrity": "wave_riff_and_data_size"}
                if pcm_align:
                    if data_size % pcm_align:
                        raise ValueError("WAVE PCM data ends in a partial sample frame")
                    result["declared_samples"] = data_size // pcm_align
                return result
            return {"pcm_integrity": "decoder_packets"}
        finally:
            f.seek(0)


def audio_identity(source, *, container_format=None):
    """Return a format-qualified hash of one complete, unresampled PCM stream."""
    if sys.byteorder != "little":
        raise ValueError("This installation expects little-endian s32 PCM")

    integrity = validate_audio_container(source)
    digest = sha256()
    samples = 0
    layout_name = None
    sample_rate = None
    converter = None

    def collect(frames):
        nonlocal samples
        for frame in frames:
            if frame.is_corrupt:
                raise ValueError("Corrupt PCM output frame")
            size = frame.samples * len(frame.layout.channels) * 4
            # FFmpeg's plane may have padding after the last sample.
            digest.update(memoryview(frame.planes[0])[:size])
            samples += frame.samples

    with av.open(source, mode="r", format=container_format) as container:
        if len(container.streams.audio) != 1 or len(container.streams.video) > 0:
            raise ValueError("Index individual audio streams and media containers separately")
        stream = container.streams.audio[0]
        stream.codec_context.thread_count = 1
        def decoded_frames():
            for packet in container.demux(stream):
                if packet.is_corrupt:
                    raise ValueError("Corrupt source audio packet")
                for decoded in packet.decode():
                    if decoded.is_corrupt:
                        raise ValueError("Corrupt decoded source frame")
                    yield decoded

        for frame in decoded_frames():
            if converter is None:
                sample_rate = frame.sample_rate
                layout_name = frame.layout.name
                channels = len(frame.layout.channels)
                converter = av.audio.resampler.AudioResampler(
                    format="s32", layout=frame.layout, rate=sample_rate
                )
            if frame.sample_rate != sample_rate or frame.layout.name != layout_name:
                raise ValueError("The input changes format within one audio stream")
            collect(converter.resample(frame))
        if converter is None:
            raise ValueError("No audio frames decoded")
        collect(converter.resample(None))

    if "declared_samples" in integrity and integrity["declared_samples"] != samples:
        raise ValueError("Decoded frame count differs from original PCM data length")
    return {
        **integrity,
        "pcm_sha256": digest.hexdigest(),
        "pcm_format": "s32le",
        "channel_layout": layout_name,
        "sample_rate": sample_rate,
        "channels": channels,
        "samples": samples,
        "decoder": f"PyAV {av.__version__}",
    }
