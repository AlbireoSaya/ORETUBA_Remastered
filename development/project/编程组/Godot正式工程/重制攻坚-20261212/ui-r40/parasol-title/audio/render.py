"""Render the three original title cues and a reproducible default-mix preview.

Python 3 with NumPy. No assets, sample libraries or network access required.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import wave

import numpy as np

RATE = 32_000
SFX = Path(__file__).resolve().parents[1] / "project/r40/parasol/sfx"
D4, FS4, A4 = (440 * 2 ** ((n - 69) / 12) for n in (62, 66, 69))


def db(value):
    return round(20 * np.log10(max(1e-12, float(value))), 2)


def rms(x):
    return np.mean(x * x) ** .5


def fade(x):
    return np.sin(.5 * np.pi * np.clip(x, 0, 1)) ** 2


def felt(t, rng):
    """A brief compressed fibre sound, with the high band rolled away."""
    f = np.fft.rfftfreq(len(t), 1 / RATE)
    band = sum(amount * np.exp(-.5 * ((f - hz) / width) ** 2)
               for hz, width, amount in [(510, 143, .66), (971, 280, .5), (1670, 386, .32)])
    noise = np.fft.irfft(np.fft.rfft(rng.standard_normal(len(t))) * band, len(t))
    return noise / rms(noise) * fade(t / .0039) * np.exp(-t / .012)


def strike(t, hz, seed, decay, softness):
    """Damped modes of the key, its paired string, and a short wood resonance."""
    rng = np.random.default_rng(seed)
    result = .088 * felt(t, rng)
    # Relative frequency, strength, loss, attack in ms. The felt damps
    # upper modes early. Small deviations keep the articulation from buzzing.
    modes = [
        (1., .81, 1., 9.5), (.9966, .24, .95, 12.5),
        (2.002, .38, .59, 6.1), (3.011, .17, .42, 5.4),
        (4.023, .07, .36, 6.5), (5.05, .021, .30, 6.3),
    ]
    for i, (ratio, gain, sustain, attack) in enumerate(modes):
        bend = .000044 * (1 - np.exp(-t / .009))
        phase = 2 * np.pi * ratio * hz * (t + bend) + rng.uniform(-.45, .45)
        a = attack * softness / 1000
        env = fade(t / a) * np.exp(-np.maximum(0, t - a * .7) / (sustain * decay))
        result += gain / (softness if i > 1 else 1.) * env * np.sin(phase)
    # Low-Q resonances belong to the same small instrument for every note.
    for f, gain, sustain in [(272, .19, .015), (614, .21, .011), (1260, .1, .008)]:
        phase = rng.uniform(0, 2*np.pi)
        result += gain * np.sin(2*np.pi*f*t + phase) * fade(t / .005) * np.exp(-t / sustain)
    return result


def render(duration_ms, target_db, notes):
    t = np.arange(duration_ms * RATE // 1000) / RATE
    x = np.zeros_like(t)
    for ms, hz, weight, seed, decay_ms, softness in notes:
        k = round(ms * RATE / 1000)
        x[k:] += weight * strike(t[:len(t)-k], hz, seed, .001 * decay_ms, softness)
    # A scattering of soft early reflections. No feedback or sustained bed.
    reflected = np.zeros_like(x)
    for ms, amp in [(12.46,.058), (18.19,.047), (24.8,.032), (30.67,-.029),
                    (38.72,.021), (47.25,-.013), (53.73,.009), (62.06,-.006)]:
        k = round(ms * RATE / 1000)
        reflected[k:] += amp * x[:-k]
    x += reflected
    x *= fade(t / .002) * fade((t[-1] - t) / .036)
    x *= 10 ** (target_db / 20) / rms(x[:int(.070 * RATE)])
    assert np.max(abs(x)) < .4
    return np.rint(x * 32768).astype("<i2").tobytes()


def sources():
    # Delay, tone, articulation weight, fixed seed, e-folding time, felt compliance.
    return {
        "touch": render(149, -25.1, [(0, FS4, 1., 307, 28, .90),
                                    (11, A4, .135, 311, 32, 1.55)]),
        "open": render(521, -20.6, [(0, D4, 1., 751, 82, 1.08),
                                    (32, FS4, .20, 937, 94, 2.30),
                                    (99, A4, .70, 757, 97, 1.83)]),
        "return": render(420, -22.1, [(0, FS4, .84, 739, 61, 1.24),
                                      (81, D4, .66, 991, 81, 1.94)]),
    }


def measure(data):
    x = np.frombuffer(data, "<i2") / 32768
    magnitude = np.abs(np.fft.rfft(x)) ** 2
    freq = np.fft.rfftfreq(len(x), 1 / RATE)
    return {
        "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        "ms": len(x) * 1000 / RATE, "peak_dbfs": db(np.max(abs(x))),
        "rms_dbfs": db(rms(x)), "first_70ms_rms_dbfs": db(rms(x[:2240])),
        "first_last_samples": [int(x[0]*32768), int(x[-1]*32768)],
        "last_5ms_peak_dbfs": db(np.max(abs(x[-160:]))),
        "first_peak_ms": round(np.argmax(abs(x)) * 1000 / RATE, 2),
        "spectral_centroid_hz": round(np.average(freq, weights=magnitude)),
        "energy_above_3k_db": db((magnitude[freq > 3000].sum() / magnitude.sum()) ** .5),
    }


def audition(folder, assets):
    # Real source PCM, example 80% master × 80% UI. A sweep of seven
    # buttons every 46 ms passes only three touches through a 125 ms gate.
    take = np.zeros(round(4.8 * RATE))
    schedule = [(230, "touch", 1.), (675, "touch", 1.), (1150, "touch", 1.),
                (1288, "touch", .52), (1426, "touch", .52),
                (1970, "open", 1.), (2870, "return", 1.),
                (3490, "touch", 1.), (3670, "open", 1.), (4300, "return", 1.)]
    for ms, name, gain in schedule:
        x = np.frombuffer(assets[name], "<i2") / 32768
        i = ms * RATE // 1000
        take[i:i + len(x)] += x * gain * .8 * .8
    samples = np.rint(take * 32768).astype("<i2").tobytes()
    with wave.open(str(folder / "preview.wav"), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        w.writeframes(samples)
    return {"sha256": hashlib.sha256((folder/"preview.wav").read_bytes()).hexdigest(),
            "schedule_ms_cue_gain": schedule, "default_master_ui": [.8, .8],
            "peak_dbfs": db(np.max(np.abs(take)))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate the runtime PCM.")
    parser.add_argument("--preview", type=Path, help="Output folder for WAV and report.")
    args = parser.parse_args()
    assets = {}
    for key, pcm in sources().items():
        path = SFX / (key + ".pcm")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pcm)
        assets[key] = path.read_bytes()
        if assets[key] != pcm:
            raise ValueError("PCM drift: " + path.name)
    report = {"mono_s16le_hz": RATE, "cues": {k: measure(v) for k, v in assets.items()}}
    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
        report["preview"] = audition(args.preview, assets)
        (args.preview/"render.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


