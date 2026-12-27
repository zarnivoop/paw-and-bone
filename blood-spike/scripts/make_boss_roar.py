#!/usr/bin/env python3
"""Synthesize the original phase-shift boss roar (no external samples).

Writes web/assets/audio/boss-roar.wav: 0.78s mono 16-bit at 22.05 kHz, a low
growl with a downward sweep, harmonic bite and a filtered-noise breath.
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web/assets/audio/boss-roar.wav"
RATE = 22050
SECONDS = 0.78


def main() -> None:
    rng = random.Random(0xB055)
    n = int(RATE * SECONDS)
    samples = []
    noise_state = 0.0
    for i in range(n):
        t = i / RATE
        u = t / SECONDS
        # Pitch drops from ~92 Hz to ~58 Hz with a slow growl wobble.
        f = 92.0 - 34.0 * u + 6.0 * math.sin(2 * math.pi * 11.0 * t)
        phase = 2 * math.pi * f * t
        tone = math.sin(phase) + 0.55 * math.sin(2 * phase + 0.4) + 0.28 * math.sin(3 * phase + 0.9)
        # Filtered noise adds breath/grit (one-pole low-pass).
        noise_state += 0.16 * (rng.uniform(-1.0, 1.0) - noise_state)
        grit = noise_state * 1.7
        # Envelope: quick attack, held growl, release; a second pulse half-way.
        attack = min(1.0, t / 0.045)
        release = min(1.0, (SECONDS - t) / 0.16)
        env = attack * release * (0.72 + 0.28 * math.exp(-((t - 0.34) / 0.09) ** 2))
        v = (0.68 * tone + 0.42 * grit) * env
        v = max(-1.0, min(1.0, v * 0.86))
        samples.append(int(v * 32767))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes, {SECONDS}s)")


if __name__ == "__main__":
    main()
