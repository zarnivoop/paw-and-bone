#!/usr/bin/env python3
"""Paw & Bone - original soundtrack generator (pure synthesis, no samples).

Renders four seamless-loop OGG tracks for the game:

    title.ogg      "The Fence's Price"   100 BPM, D minor   (start / hero / Missions / Unlocks)
    fight.ogg      "Scrap & Snarl"       124 BPM, G minor   (combat loop)
    boss.ogg       "The Guild's Due"     142 BPM, F phrygian (boss phase loop)
    appraiser.ogg  "Sly Business"        104 BPM, A minor   (The Fence's camp / shop)

Everything is generated with numpy + the Python standard library. Only ffmpeg
(libvorbis) is used to encode the finished WAV masters to 44.1 kHz stereo OGG
and to measure EBU R128 loudness. The output is deterministic: fixed seeds,
fixed arrangement, fixed mastering.

Usage (from the repo root):

    python3 scripts/make_music.py                # render all four tracks
    python3 scripts/make_music.py --only title   # render one track
    python3 scripts/make_music.py --stems        # print stem levels / limiter stats

Metrics land in art-research/audio/qa/music_metrics.json.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

SR = 44100
TWO_PI = 2.0 * math.pi
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "web" / "assets" / "audio"
ART_DIR = ROOT.parent / "art-research" / "audio"
QA_DIR = ART_DIR / "qa"

# ---------------------------------------------------------------------------
# Note helpers
# ---------------------------------------------------------------------------

_PC = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
    "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10,
    "B": 11,
}
_NOTE_RE = re.compile(r"^([A-Ga-g][#b]?)(-?\d)$")


def note(name: str) -> int:
    """Scientific pitch notation ('C4' = 60) -> MIDI note number."""
    m = _NOTE_RE.match(name.strip())
    if not m:
        raise ValueError(f"bad note name: {name!r}")
    return 12 * (int(m.group(2)) + 1) + _PC[m.group(1)[0].upper() + m.group(1)[1:]]


def midi_hz(m: float) -> float:
    return 440.0 * (2.0 ** ((float(m) - 69.0) / 12.0))


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


# ---------------------------------------------------------------------------
# Envelopes
# ---------------------------------------------------------------------------

def env_gate(n: int, dur: float, attack: float = 0.004, release: float = 0.05,
             decay: float = 0.0, sustain: float = 1.0, sr: int = SR) -> np.ndarray:
    """ADSR-ish gate envelope: linear attack, optional exponential decay to
    `sustain`, cosine release after `dur` seconds. Length is `n` samples,
    where n should cover dur + release."""
    t = np.arange(n, dtype=np.float64) / sr
    e = np.ones(n, dtype=np.float64)
    if attack > 0.0:
        e *= np.clip(t / attack, 0.0, 1.0)
    if decay > 0.0:
        body = sustain + (1.0 - sustain) * np.exp(-np.maximum(t - attack, 0.0) / decay)
        e *= body
    if release > 0.0:
        r = np.clip((dur + release - t) / release, 0.0, 1.0)
        e *= 0.5 - 0.5 * np.cos(math.pi * r)
    else:
        e *= (t <= dur).astype(np.float64)
    return e


def env_pad(n: int, dur: float, attack: float, release: float, sr: int = SR) -> np.ndarray:
    """Smooth cosine attack / cosine release envelope for pads."""
    t = np.arange(n, dtype=np.float64) / sr
    a = np.clip(t / max(attack, 1e-6), 0.0, 1.0)
    a = 0.5 - 0.5 * np.cos(math.pi * a)
    r = np.clip((dur + release - t) / max(release, 1e-6), 0.0, 1.0)
    r = 0.5 - 0.5 * np.cos(math.pi * r)
    return a * r


# ---------------------------------------------------------------------------
# Filtering utilities (spectral domain, exact and fast in numpy)
# ---------------------------------------------------------------------------

def lp_gain(fc: float, q: float = 0.7071):
    def g(f):
        r = f / fc
        return 1.0 / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
    return g


def hp_gain(fc: float, q: float = 0.7071):
    def g(f):
        r = f / fc
        return (r * r) / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
    return g


def bp_gain(fc: float, q: float = 1.2):
    def g(f):
        r = f / fc
        return (r / q) / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
    return g


def fft_apply(x, gain_fn, sr: int = SR, pad: bool = True):
    """Apply a magnitude response to a signal (or stereo pair) via FFT.
    With pad=True the signal is zero-padded, avoiding circular wrap."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        return np.stack([fft_apply(x[0], gain_fn, sr, pad),
                         fft_apply(x[1], gain_fn, sr, pad)])
    n = len(x)
    if n == 0:
        return x.copy()
    if pad:
        nfft = 1 << int(math.ceil(math.log2(n + sr // 4)))
        xp = np.zeros(nfft, dtype=np.float64)
        xp[:n] = x
    else:
        nfft = n
        xp = x
    X = np.fft.rfft(xp)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    X *= gain_fn(f)
    return np.fft.irfft(X, nfft)[:n]


def fft_convolve(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    """Convolve mono x with mono ir, returning len(x) samples."""
    n = len(x)
    nfft = 1 << int(math.ceil(math.log2(n + len(ir))))
    X = np.fft.rfft(x, nfft)
    H = np.fft.rfft(ir, nfft)
    return np.fft.irfft(X * H, nfft)[:n]


def spectral_noise(n: int, rng: np.random.Generator, gain_fn, sr: int = SR) -> np.ndarray:
    """Unit-RMS coloured noise via spectral shaping."""
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    y = np.fft.irfft(X * gain_fn(f), n)
    rms = math.sqrt(float(np.mean(y * y))) + 1e-12
    return y / rms


def band_noise(n: int, rng: np.random.Generator, lo: float, hi: float,
               order: int = 2, sr: int = SR) -> np.ndarray:
    def g(f):
        f = np.maximum(f, 1e-3)
        lp = 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
        hp = (f / lo) ** order / np.sqrt(1.0 + (f / lo) ** (2 * order))
        return lp * hp
    return spectral_noise(n, rng, g, sr)


def sweep_noise(rng: np.random.Generator, dur: float, f_start: float, f_end: float,
                *, q: float = 1.6, kind: str = "band", attack: float = 0.01,
                release: float = 0.03, stereo: bool = True, sr: int = SR,
                nfft: int = 2048) -> np.ndarray:
    """Noise whose filter centre sweeps exponentially from f_start to f_end
    (STFT overlap-add). Returns unit-RMS stereo/mono with envelope applied."""
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    win = np.hanning(nfft + 1)[:-1]
    hop = nfft // 4
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    nfram = 1 + (n + nfft - 1) // hop

    def render(noise):
        xp = np.concatenate([np.zeros(nfft), noise, np.zeros(nfft)])
        out = np.zeros(len(xp))
        norm = np.zeros(len(xp))
        for i in range(nfram):
            s = i * hop
            frame = xp[s:s + nfft] * win
            tt = (s + nfft / 2 - nfft) / sr
            tt = min(max(tt, 0.0), dur)
            fc = f_start * (f_end / f_start) ** (tt / max(dur, 1e-6))
            r = freqs / fc
            if kind == "band":
                g = (r / q) / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
            elif kind == "lp":
                g = 1.0 / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
            else:
                g = (r * r) / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
            out[s:s + nfft] += np.fft.irfft(np.fft.rfft(frame) * g, nfft) * win
            norm[s:s + nfft] += win * win
        return (out / np.maximum(norm, 1e-6))[nfft:nfft + n]

    if stereo:
        y = np.stack([render(rng.standard_normal(n)), render(rng.standard_normal(n))])
        y /= math.sqrt(float(np.mean(y * y))) + 1e-9
    else:
        y = render(rng.standard_normal(n))
        y /= math.sqrt(float(np.mean(y * y))) + 1e-9
    env = np.ones(n)
    if attack > 0:
        env *= np.clip(t / attack, 0.0, 1.0) ** 2
    if release > 0:
        env *= np.clip((dur - t) / release, 0.0, 1.0) ** 2
    return y * env if stereo else y * env


# ---------------------------------------------------------------------------
# Oscillators
# ---------------------------------------------------------------------------

def additive_tone(freq, n: int, *, kind: str = "saw", fc=1000.0, q: float = 0.7071,
                  duty: float = 0.5, phase0: float = 0.0, max_harm: int = 40,
                  sr: int = SR) -> np.ndarray:
    """Band-limited additive oscillator (saw / square / pulse / triangle / sine)
    with a 2-pole resonant lowpass magnitude applied per harmonic. `freq` and
    `fc` may be scalars or per-sample arrays, which allows filter envelopes and
    pitch glides without any aliasing-prone wavetable or block processing."""
    if np.isscalar(freq):
        t = np.arange(n, dtype=np.float64) / sr
        phi = TWO_PI * float(freq) * t + phase0
        fmax = float(freq)
        f_arr = None
    else:
        f_arr = np.asarray(freq, dtype=np.float64)
        phi = phase0 + TWO_PI * np.cumsum(f_arr) / sr
        fmax = float(np.max(f_arr))
    fc_arr = None if np.isscalar(fc) else np.asarray(fc, dtype=np.float64)
    fc_max = float(fc) if np.isscalar(fc) else float(np.max(fc))
    kmax = min(max_harm, max(1, int(0.42 * sr / max(fmax, 20.0))))
    # harmonics that the lowpass would bury anyway need not be computed
    kmax = min(kmax, max(6, int(6.0 * fc_max / max(fmax, 20.0)) + 2))
    y = np.zeros(n, dtype=np.float64)
    for k in range(1, kmax + 1):
        if kind == "saw":
            a = 1.0 / k
        elif kind == "square":
            if k % 2 == 0:
                continue
            a = 1.0 / k
        elif kind == "pulse":
            a = (4.0 / (k * math.pi)) * math.sin(math.pi * k * duty) * 0.78
            if abs(a) < 1e-9:
                continue
        elif kind == "triangle":
            if k % 2 == 0:
                continue
            a = (8.0 / (math.pi ** 2 * k * k)) * (1.0 if ((k - 1) // 2) % 2 == 0 else -1.0)
        else:  # sine
            if k > 1:
                break
            a = 1.0
        fk = k * (float(freq) if f_arr is None else f_arr)
        if fc_arr is None:
            r = fk / fc
            filt = 1.0 / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
        else:
            r = fk / fc_arr
            filt = 1.0 / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2 + 1e-18)
        y += a * filt * np.sin(k * phi)
    return y


def blep_osc(freq: float, n: int, *, kind: str = "saw", duty: float = 0.5,
             phase0: float = 0.0, sr: int = SR) -> np.ndarray:
    """PolyBLEP saw / square / pulse oscillator (scalar frequency, cheap)."""
    dt = freq / sr
    ph = (phase0 / TWO_PI + dt * np.arange(n, dtype=np.float64)) % 1.0

    def blep(t):
        y = np.zeros_like(t)
        m = t < dt
        x = t[m] / dt
        y[m] = x + x - x * x - 1.0
        m = t > 1.0 - dt
        x = (t[m] - 1.0) / dt
        y[m] = x * x + x + x + 1.0
        return y

    if kind == "saw":
        return 2.0 * ph - 1.0 - blep(ph)
    if kind == "square":
        return np.where(ph < 0.5, 1.0, -1.0) + blep(ph) - blep((ph + 0.5) % 1.0)
    # pulse: difference of two saws phase-shifted by `duty`
    s1 = 2.0 * ph - 1.0 - blep(ph)
    ph2 = (ph + duty) % 1.0
    s2 = 2.0 * ph2 - 1.0 - blep(ph2)
    return (s1 - s2) * 0.5 + (2.0 * duty - 1.0)


# ---------------------------------------------------------------------------
# Song container
# ---------------------------------------------------------------------------

class Song:
    def __init__(self, name: str, bpm: float, bars: int, *, tail: float = 6.0,
                 swing16: float = 0.5, seed: int = 1, target_lufs: float = -14.0):
        self.name = name
        self.bpm = float(bpm)
        self.bars = int(bars)
        self.beat = 60.0 / self.bpm
        self.bar_s = 4.0 * self.beat
        self.step_s = self.beat / 4.0
        self.loop_s = self.bars * self.bar_s
        self.swing16 = float(swing16)
        self.L = int(round(self.loop_s * SR))
        self.tail = int(round(tail * SR))
        self.N = self.L + self.tail
        self.rng = random.Random(seed)
        self.np = np.random.default_rng(seed)
        self.stems: dict[str, np.ndarray] = {}
        self.rev = np.zeros((2, self.N), dtype=np.float64)
        self.dly = np.zeros((2, self.N), dtype=np.float64)
        self.kicks: list[float] = []
        self.target_lufs = target_lufs
        self.stem_gain_db: dict[str, float] = {}
        self.meta: dict = {}
        self.sidechain_spec: list[tuple[str, float, float]] = []

    # -- timing ------------------------------------------------------------
    def t(self, step: float) -> float:
        """16th-note grid step (bar*16 + step16, may be fractional) -> seconds."""
        base = step * self.step_s
        if self.swing16 != 0.5:
            i = math.floor(step)
            if i % 2 == 1:
                base += (self.swing16 - 0.5) * (self.beat / 2.0)
        return base

    def bar(self, bar: int, step: float = 0.0) -> float:
        return self.t(bar * 16.0 + step)

    # -- buffers -----------------------------------------------------------
    def stem(self, name: str) -> np.ndarray:
        b = self.stems.get(name)
        if b is None:
            b = np.zeros((2, self.N), dtype=np.float32)
            self.stems[name] = b
        return b

    def add(self, stem: str, sig, t: float, gain: float = 1.0, pan: float = 0.0,
            rev: float = 0.0, dly: float = 0.0) -> None:
        sig = np.asarray(sig)
        if sig.ndim == 1:
            gl = math.cos((pan + 1.0) * math.pi / 4.0)
            gr = math.sin((pan + 1.0) * math.pi / 4.0)
            L = sig * gl
            R = sig * gr
        else:
            L = np.asarray(sig[0], dtype=np.float64)
            R = np.asarray(sig[1], dtype=np.float64)
            if pan > 0:
                L = L * (1.0 - pan)
            elif pan < 0:
                R = R * (1.0 + pan)
        i = int(round(t * SR))
        if i < 0:
            L = L[-i:]
            R = R[-i:]
            i = 0
        n = min(len(L), self.N - i)
        if n <= 0:
            return
        buf = self.stem(stem)
        buf[0, i:i + n] += (L[:n] * gain).astype(np.float32)
        buf[1, i:i + n] += (R[:n] * gain).astype(np.float32)
        if rev:
            g = gain * rev
            self.rev[0, i:i + n] += (L[:n] * g)
            self.rev[1, i:i + n] += (R[:n] * g)
        if dly:
            g = gain * dly
            self.dly[0, i:i + n] += (L[:n] * g)
            self.dly[1, i:i + n] += (R[:n] * g)


# ---------------------------------------------------------------------------
# Drums
# ---------------------------------------------------------------------------

def _norm_peak(y: np.ndarray, peak: float = 0.95) -> np.ndarray:
    m = float(np.max(np.abs(y))) + 1e-12
    return y * (peak / m)


def synth_kick(rng, tune: float = 50.0, length: float = 0.42, pitch_sweep: float = 3.6,
               pitch_tau: float = 0.034, amp_tau: float = 0.15, click: float = 0.32,
               drive: float = 1.9, body: float = 0.8) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = tune * (1.0 + (pitch_sweep - 1.0) * np.exp(-t / pitch_tau))
    ph = TWO_PI * np.cumsum(f) / SR
    env = np.exp(-t / amp_tau) * np.clip((length - t) / 0.02, 0.0, 1.0)
    y = np.sin(ph) * env
    y += body * 0.16 * np.sin(2.0 * ph) * env
    if click > 0:
        cenv = np.exp(-t / 0.004)
        c = band_noise(n, rng, 1400.0, 6500.0) * cenv * click
        c += np.sin(TWO_PI * 1750.0 * t) * np.exp(-t / 0.0022) * click * 0.5
        y += c * 0.42
    y = np.tanh(y * drive) / math.tanh(drive)
    return _norm_peak(y, 0.96)


def synth_snare(rng, *, tone: float = 185.0, length: float = 0.30, tone_tau: float = 0.055,
                noise_tau: float = 0.115, noise_lo: float = 1100.0, noise_hi: float = 9000.0,
                body: float = 0.72, bright: float = 0.8, drive: float = 1.5,
                clap: bool = False, clap_mix: float = 0.0) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = tone * (1.0 + 0.55 * np.exp(-t / 0.012))
    tone_sig = (np.sin(TWO_PI * np.cumsum(f) / SR) * np.exp(-t / tone_tau) * 0.78
                + np.sin(TWO_PI * 1.62 * tone * t) * np.exp(-t / (tone_tau * 0.55)) * 0.24)
    nz = band_noise(n, rng, noise_lo, noise_hi) * np.exp(-t / noise_tau)
    air = band_noise(n, rng, 5200.0, 14000.0) * np.exp(-t / (noise_tau * 0.55))
    y = body * tone_sig + bright * nz * 0.72 + 0.26 * air
    if clap or clap_mix > 0:
        cl = np.zeros(n)
        for dt_ms in (0.0, 7.5, 15.0, 24.0):
            i0 = int(dt_ms * 0.001 * SR)
            if i0 >= n:
                continue
            seg = band_noise(n - i0, rng, 750.0, 4200.0) * np.exp(-np.arange(n - i0) / SR / 0.085)
            cl[i0:] += seg * (0.9 if dt_ms == 0 else 0.62)
        cl = _norm_peak(cl, 0.9)
        m = clap_mix if clap_mix > 0 else 0.55
        y = y * (1.0 - 0.35 * m) + cl * m * 1.05
    y *= np.clip((length - t) / 0.02, 0.0, 1.0)
    y = np.tanh(y * drive) / math.tanh(drive)
    return _norm_peak(y, 0.95)


def synth_hat(rng, *, length: float = 0.07, decay: float = 0.032, lo: float = 6200.0,
              hi: float = 14000.0, metallic: float = 0.25, tone: float = 0.0) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    nz = band_noise(n, rng, lo, hi) * np.exp(-t / decay)
    if metallic > 0:
        m = np.zeros(n)
        for f in (7100.0, 8350.0, 9420.0, 11200.0, 12600.0, 13900.0):
            m += np.sin(TWO_PI * f * t + rng.uniform(0, TWO_PI)) * (0.5 + 0.5 * rng.random())
        m *= np.exp(-t / (decay * 0.8))
        nz = nz * (1.0 - 0.35 * metallic) + m * 0.35 * metallic
    nz *= np.clip(t / 0.0006, 0.0, 1.0)
    nz *= np.clip((length - t) / 0.008, 0.0, 1.0)
    return _norm_peak(nz, 0.92)


def synth_shaker(rng, *, length: float = 0.10, decay: float = 0.042) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    nz = band_noise(n, rng, 3200.0, 10000.0) * (0.65 + 0.35 * np.sin(TWO_PI * 38.0 * t)) * np.exp(-t / decay)
    nz *= np.clip(t / 0.012, 0.0, 1.0) ** 0.7
    nz *= np.clip((length - t) / 0.012, 0.0, 1.0)
    return _norm_peak(nz, 0.85)


def synth_tambourine(rng, *, length: float = 0.14, decay: float = 0.06) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    nz = band_noise(n, rng, 5200.0, 13500.0) * np.exp(-t / decay)
    m = np.zeros(n)
    for f in (6100.0, 7350.0, 8800.0, 10200.0):
        m += np.sin(TWO_PI * f * t + rng.uniform(0, TWO_PI))
    nz += 0.22 * m * np.exp(-t / (decay * 0.7))
    nz *= np.clip(t / 0.001, 0.0, 1.0) * np.clip((length - t) / 0.01, 0.0, 1.0)
    return _norm_peak(nz, 0.88)


def synth_rim(rng, *, length: float = 0.075) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    y = (np.sin(TWO_PI * 1720.0 * t) * np.exp(-t / 0.009)
         + 0.6 * np.sin(TWO_PI * 880.0 * t) * np.exp(-t / 0.012)
         + 0.5 * band_noise(n, rng, 1800.0, 6000.0) * np.exp(-t / 0.004))
    y *= np.clip((length - t) / 0.01, 0.0, 1.0)
    return _norm_peak(y, 0.9)


def synth_tom(rng, *, tune: float = 105.0, length: float = 0.34, decay: float = 0.16,
              drive: float = 1.5) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = tune * (1.0 + 0.9 * np.exp(-t / 0.045))
    ph = TWO_PI * np.cumsum(f) / SR
    env = np.exp(-t / decay) * np.clip((length - t) / 0.03, 0.0, 1.0)
    y = np.sin(ph) * env + 0.25 * np.sin(2.0 * ph) * env
    y += 0.35 * band_noise(n, rng, 250.0, 2200.0) * np.exp(-t / 0.018)
    y = np.tanh(y * drive) / math.tanh(drive)
    return _norm_peak(y, 0.95)


def synth_crash(rng, *, length: float = 1.8, decay: float = 0.55, lo: float = 3200.0,
                hi: float = 14000.0, metallic: float = 0.5) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    env = np.exp(-t / decay) * np.clip((length - t) / 0.15, 0.0, 1.0)
    env *= np.clip(t / 0.004, 0.0, 1.0)
    chans = []
    for _ in range(2):
        nz = band_noise(n, rng, lo, hi) * env
        m = np.zeros(n)
        for f in (4100.0, 5230.0, 6420.0, 7780.0, 9140.0, 10800.0, 12300.0):
            m += np.sin(TWO_PI * f * t + rng.uniform(0, TWO_PI)) * np.exp(-t / (decay * 0.75))
        y = nz * 0.8 + metallic * m * 0.16
        y = np.tanh(y * 1.3) / math.tanh(1.3)
        chans.append(y)
    y = np.stack(chans)
    # normalize by the louder channel
    return y * (0.9 / (float(np.max(np.abs(y))) + 1e-12))


def synth_ride(rng, *, length: float = 0.6, decay: float = 0.22) -> np.ndarray:
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    env = np.exp(-t / decay) * np.clip(t / 0.002, 0.0, 1.0) * np.clip((length - t) / 0.05, 0.0, 1.0)
    y = band_noise(n, rng, 5200.0, 12000.0) * env * 0.55
    for f in (4300.0, 5630.0, 6890.0, 8180.0, 9700.0):
        y += np.sin(TWO_PI * f * t + rng.uniform(0, TWO_PI)) * np.exp(-t / (decay * 0.9)) * 0.09
    y *= np.clip(t / 0.0015, 0.0, 1.0)
    return _norm_peak(y, 0.8)


def synth_impact(rng, *, length: float = 0.7, tune: float = 42.0, drive: float = 2.2) -> np.ndarray:
    """Low cinematic boom for section starts."""
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = tune * (1.0 + 1.4 * np.exp(-t / 0.06))
    ph = TWO_PI * np.cumsum(f) / SR
    env = np.exp(-t / 0.22) * np.clip((length - t) / 0.05, 0.0, 1.0)
    y = np.sin(ph) * env + 0.3 * np.sin(2.0 * ph) * env
    y += 0.5 * band_noise(n, rng, 60.0, 800.0) * np.exp(-t / 0.09)
    y = np.tanh(y * drive) / math.tanh(drive)
    return _norm_peak(y, 0.95)


def synth_anvil(rng, *, base: float = 349.2, length: float = 0.9, decay: float = 0.24,
                drive: float = 1.7) -> np.ndarray:
    """Dark forged-metal ring for boss-gate accents (inharmonic partials + strike)."""
    n = int(length * SR)
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n)
    for ratio, amp, dec in ((1.0, 1.0, 1.0), (2.37, 0.55, 0.7), (3.16, 0.42, 0.5),
                            (4.41, 0.3, 0.36), (5.83, 0.22, 0.26), (7.2, 0.14, 0.18)):
        y += amp * np.sin(TWO_PI * base * ratio * t + rng.uniform(0, TWO_PI)) * np.exp(-t / (decay * dec))
    y += 0.8 * band_noise(n, rng, 700.0, 5200.0) * np.exp(-t / 0.018)
    y *= np.clip(t / 0.0015, 0.0, 1.0) * np.clip((length - t) / 0.08, 0.0, 1.0)
    y = np.tanh(y * drive) / math.tanh(drive)
    return _norm_peak(y, 0.92)


# ---------------------------------------------------------------------------
# Tonal instruments
# ---------------------------------------------------------------------------

def pad_note(song: Song, rng, t: float, dur: float, midi: float, *,
             gain: float = 0.1, fc: float = 1100.0, q: float = 0.8,
             attack: float = 0.3, release: float = 0.55, detune: float = 7.0,
             voices: int = 3, wave: str = "saw", pan: float = 0.0,
             spread: float = 0.65, stem: str = "pad", rev: float = 0.3,
             dly: float = 0.0, tremolo: float = 0.0, trem_rate: float = 0.18,
             low_gain: float = 1.0) -> None:
    f = midi_hz(midi)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    env = env_pad(n, dur, attack, release)
    if tremolo > 0:
        env *= 1.0 - tremolo * 0.5 + tremolo * 0.5 * np.sin(TWO_PI * trem_rate * tt + rng.uniform(0, TWO_PI))
    L = np.zeros(n)
    R = np.zeros(n)
    for v in range(voices):
        if voices > 1:
            cents = detune * ((v / (voices - 1)) * 2.0 - 1.0)
            vp = spread * ((v / (voices - 1)) * 2.0 - 1.0)
        else:
            cents = 0.0
            vp = 0.0
        fv = f * 2.0 ** (cents / 1200.0)
        sig = blep_osc(fv, n, kind=wave, phase0=rng.uniform(0, TWO_PI))
        gl = math.cos((vp + 1.0) * math.pi / 4.0)
        gr = math.sin((vp + 1.0) * math.pi / 4.0)
        L += sig * gl
        R += sig * gr
    L = fft_apply(L, lp_gain(fc, q), pad=True)
    R = fft_apply(R, lp_gain(fc, q), pad=True)
    g = gain * low_gain / max(1, voices) ** 0.5
    song.add(stem, np.stack([L * env * g, R * env * g]), t, pan=pan, rev=rev, dly=dly)


def pad_chord(song: Song, rng, t: float, dur: float, midis: list[float], *,
              gain: float = 0.1, fc: float = 1100.0, q: float = 0.8,
              attack: float = 0.3, release: float = 0.55, detune: float = 7.0,
              voices: int = 3, wave: str = "saw", rev: float = 0.3, dly: float = 0.0,
              spread: float = 0.65, tremolo: float = 0.0, trem_rate: float = 0.18,
              stem: str = "pad", per_note_gain: float | None = None) -> None:
    g = per_note_gain if per_note_gain is not None else gain / max(1, len(midis)) ** 0.72
    for j, m in enumerate(midis):
        vp = spread * 0.35 * (((j / max(1, len(midis) - 1)) * 2.0 - 1.0) if len(midis) > 1 else 0.0)
        pad_note(song, rng, t, dur, m, gain=g, fc=fc, q=q, attack=attack, release=release,
                 detune=detune, voices=voices, wave=wave, pan=vp, spread=spread,
                 stem=stem, rev=rev, dly=dly, tremolo=tremolo, trem_rate=trem_rate)


def ep_note(song: Song, rng, t: float, dur: float, midi: float, *, vel: float = 1.0,
            gain: float = 1.0, pan: float = 0.0, rev: float = 0.2, dly: float = 0.0,
            release: float = 0.22, bright: float = 1.0, stem: str = "ep",
            sustain: float = 0.34, decay: float = 1.5, index: float = 1.9,
            tine: float = 1.0, attack: float = 0.004, detune: float = 0.0) -> None:
    """Warm 2-op FM electric piano with a short metallic 'tine' partial."""
    f = midi_hz(midi) * 2.0 ** (detune / 1200.0)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    ph = TWO_PI * f * tt
    idx = (index + 1.4 * vel) * bright * np.exp(-tt / 0.26) + 0.38
    y = np.sin(ph + idx * np.sin(ph + 0.32 * np.sin(tt * 0.9)))
    y += 0.11 * bright * tine * np.sin(2.0 * ph + 0.2) * np.exp(-tt / 0.11)
    y += 0.085 * bright * tine * np.sin(4.03 * ph + 0.5) * np.exp(-tt / 0.045)
    y += 0.05 * bright * tine * np.sin(7.02 * ph + 0.1) * np.exp(-tt / 0.02)
    env = env_gate(n, dur, attack=attack, release=release, decay=decay, sustain=sustain)
    y *= env * vel
    y = np.tanh(y * 1.25) / 1.25
    song.add(stem, y * 0.82 * gain, t, pan=pan, rev=rev, dly=dly)


def bell_note(song: Song, rng, t: float, dur: float, midi: float, *, vel: float = 1.0,
              gain: float = 1.0, pan: float = 0.0, rev: float = 0.25, dly: float = 0.0,
              decay: float = 0.55, bright: float = 0.55, stem: str = "vibes",
              release: float = 0.2) -> None:
    """Vibraphone / celeste-ish bell: inharmonic additive partials with decay."""
    f = midi_hz(midi)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    parts = [(1.0, 1.0, 1.0), (2.0, 0.28, 0.55), (4.02, 0.34 * bright, 0.32),
             (6.3, 0.12 * bright, 0.2), (9.1, 0.07 * bright, 0.13)]
    y = np.zeros(n)
    for ratio, amp, dec in parts:
        y += amp * np.sin(TWO_PI * f * ratio * tt + rng.uniform(0, TWO_PI)) * np.exp(-tt / (decay * dec))
    env = env_gate(n, dur, attack=0.003, release=release)
    y *= env * vel
    song.add(stem, y * 0.55 * gain, t, pan=pan, rev=rev, dly=dly)


def pluck_note(song: Song, rng, t: float, dur: float, midi: float, *, vel: float = 1.0,
               gain: float = 1.0, pan: float = 0.0, rev: float = 0.15, dly: float = 0.2,
               kind: str = "saw", duty: float = 0.5, fc: float = 2400.0,
               fc_decay: float = 0.055, amp_decay: float = 0.12, sustain: float = 0.0,
               release: float = 0.07, drive: float = 1.15, attack: float = 0.003,
               q: float = 1.1, stem: str = "arp", octave: int = 0,
               max_harm: int = 36, pan2: float = 0.0) -> None:
    f = midi_hz(midi + 12 * octave)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    fc_t = max(160.0, fc - 300.0) + (fc - max(160.0, fc - 300.0)) * np.exp(-tt / fc_decay)
    fc_t = np.maximum(fc_t, 180.0)
    y = additive_tone(f, n, kind=kind, fc=fc_t, q=q, duty=duty, max_harm=max_harm,
                      phase0=rng.uniform(0, 0.5))
    env = env_gate(n, dur, attack=attack, release=release, decay=amp_decay, sustain=sustain)
    y *= env * vel
    y = np.tanh(y * drive) / math.tanh(drive)
    song.add(stem, y * 0.5 * gain, t, pan=pan, rev=rev, dly=dly)


def lead_note(song: Song, rng, t: float, dur: float, midi: float, *, vel: float = 1.0,
              gain: float = 1.0, pan: float = 0.0, rev: float = 0.18, dly: float = 0.28,
              kind: str = "pulse", duty: float = 0.34, fc: float = 2300.0,
              fc_peak: float = 4200.0, fc_tau: float = 0.12, q: float = 1.1,
              drive: float = 1.25, vib_rate: float = 5.2, vib_depth: float = 0.0055,
              vib_delay: float = 0.09, glide_from: float | None = None,
              glide_time: float = 0.045, attack: float = 0.008, release: float = 0.08,
              decay: float = 0.45, sustain: float = 0.72, stem: str = "lead",
              max_harm: int = 38, octave: int = 0) -> None:
    f = midi_hz(midi + 12 * octave)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    if glide_from is not None:
        f_start = midi_hz(glide_from + 12 * octave)
        freq = f + (f_start - f) * np.exp(-tt / glide_time)
    else:
        freq = np.full(n, f)
    vib = 1.0 + vib_depth * np.sin(TWO_PI * vib_rate * tt + rng.uniform(0, TWO_PI)) * np.clip((tt - vib_delay) / 0.14, 0.0, 1.0)
    freq = freq * vib
    fc_t = fc + (fc_peak - fc) * np.exp(-tt / fc_tau)
    y = additive_tone(freq, n, kind=kind, fc=fc_t, q=q, duty=duty, max_harm=max_harm,
                      phase0=rng.uniform(0, TWO_PI))
    env = env_gate(n, dur, attack=attack, release=release, decay=decay, sustain=sustain)
    y *= env * vel
    y = np.tanh(y * drive) / math.tanh(drive)
    song.add(stem, y * 0.45 * gain, t, pan=pan, rev=rev, dly=dly)


def bass_sub(song: Song, rng, t: float, midi: float, dur: float, vel: float = 1.0, *,
             gain: float = 1.0, attack: float = 0.012, release: float = 0.07,
             decay: float = 0.7, sustain: float = 0.82, drive: float = 1.25,
             harm2: float = 0.1, harm3: float = 0.025, stem: str = "sub") -> None:
    f = midi_hz(midi)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    ph = TWO_PI * f * tt
    y = np.sin(ph) + harm2 * np.sin(2.0 * ph) + harm3 * np.sin(3.0 * ph)
    y *= env_gate(n, dur, attack=attack, release=release, decay=decay, sustain=sustain)
    y = np.tanh(y * drive) / math.tanh(drive)
    song.add(stem, y * 0.62 * gain * vel, t)


def bass_mid(song: Song, rng, t: float, midi: float, dur: float, vel: float = 1.0, *,
             gain: float = 1.0, glide_from: float | None = None, glide_time: float = 0.045,
             fc_base: float = 220.0, fc_peak: float = 1100.0, fc_tau: float = 0.055,
             q: float = 0.9, kind: str = "saw", duty: float = 0.5,
             drive: float = 1.6, release: float = 0.045, decay: float = 0.35,
             sustain: float = 0.72, attack: float = 0.004, pan: float = 0.0,
             rev: float = 0.0, dly: float = 0.0, max_harm: int = 36,
             octave: int = 0, stem: str = "bass_mid", glide_attack: bool = False) -> None:
    f_target = midi_hz(midi + 12 * octave)
    n = int((dur + release) * SR) + 1
    tt = np.arange(n, dtype=np.float64) / SR
    if glide_from is not None:
        f_start = midi_hz(glide_from + 12 * octave)
        if glide_attack:
            # start at target, slide to it over the first part (portamento-ish)
            freq = f_start + (f_target - f_start) * np.clip(tt / max(glide_time, 1e-4), 0.0, 1.0)
        else:
            freq = f_target + (f_start - f_target) * np.exp(-tt / glide_time)
    else:
        freq = f_target
    fc_t = fc_base + (fc_peak - fc_base) * np.exp(-tt / fc_tau)
    y = additive_tone(freq, n, kind=kind, fc=fc_t, q=q, duty=duty, max_harm=max_harm,
                      phase0=rng.uniform(0, 0.3))
    env = env_gate(n, dur, attack=attack, release=release, decay=decay, sustain=sustain)
    y *= env * vel
    y = np.tanh(y * drive) / math.tanh(drive)
    song.add(stem, y * 0.62 * gain, t, pan=pan, rev=rev, dly=dly)


# ---------------------------------------------------------------------------
# Bass line sequencing
# ---------------------------------------------------------------------------

DEG = {"1": 0, "b2": 1, "2": 2, "3": None, "4": 5, "b5": 6, "5": None, "b6": 8,
       "6": 9, "b7": 10, "7": None, "8": 12, "b9": 13, "9": 14, "#9": 15, "11": 17}


def deg_semitones(quality: tuple[int, int, int], token: str) -> int:
    third, fifth, seventh = quality
    if token == "3":
        return third
    if token == "5":
        return fifth
    if token == "7":
        return seventh
    if token in DEG and DEG[token] is not None:
        return DEG[token]
    raise ValueError(f"unknown bass token {token!r}")


def play_bass_line(song: Song, rng, bar: int, root_midi: int, quality: tuple[int, int, int],
                   pattern, *, sub_kw: dict, mid_kw: dict, next_root: int | None = None,
                   sub_gain: float = 1.0, mid_gain: float = 1.0, sub: bool = True,
                   gate: float = 0.92, mid_overrides: dict | None = None) -> None:
    """pattern: list of (step16, token, dur16, velocity[, opts]).
    token 'ap' = chromatic approach to the next chord root.
    opts: {'slide': True} glides from the previous note, {'glide': semitones}
    starts from root+glide, {'mid': {...}} overrides bass_mid kwargs."""
    prev_midi = None
    for entry in pattern:
        step, token, dur_steps, vel = entry[:4]
        opts = entry[4] if len(entry) > 4 else {}
        if token == "ap":
            semi = 0 if next_root is None else (next_root - root_midi) - 1
            midi = root_midi + semi
        else:
            midi = root_midi + deg_semitones(quality, token)
        midi += 12 * opts.get("oct", 0)
        tt = song.t(bar * 16 + step)
        dur = dur_steps * song.step_s * opts.get("gate", gate)
        glide_from = None
        if opts.get("slide") and prev_midi is not None:
            glide_from = prev_midi
        elif "glide" in opts:
            glide_from = midi + int(opts["glide"])
        if sub:
            sub_midi = midi - 12 if midi >= 45 else midi
            while sub_midi > 50:
                sub_midi -= 12
            while sub_midi < 26:
                sub_midi += 12
            kw = dict(sub_kw)
            kw.update(opts.get("sub", {}))
            bass_sub(song, rng, tt, sub_midi, dur, vel * opts.get("subvel", 1.0),
                     gain=sub_gain, **kw)
        kw = dict(mid_kw)
        if mid_overrides:
            kw.update(mid_overrides)
        kw.update(opts.get("mid", {}))
        bass_mid(song, rng, tt, midi, dur, vel, glide_from=glide_from, gain=mid_gain, **kw)
        prev_midi = midi


# ---------------------------------------------------------------------------
# FX helpers
# ---------------------------------------------------------------------------

def riser(song: Song, rng, t_end: float, dur: float = 1.6, f0: float = 350.0,
          f1: float = 7000.0, *, gain: float = 0.12, q: float = 2.0,
          rev: float = 0.35, stem: str = "fx", kind: str = "band") -> None:
    n = int(dur * SR)
    tt = np.arange(n, dtype=np.float64) / SR
    y = sweep_noise(rng, dur, f0, f1, q=q, kind=kind, attack=0.02, release=0.04, stereo=True)
    y *= ((tt / dur) ** 2.4)[None, :]
    song.add(stem, y, t_end - dur, gain=gain, rev=rev)


def downlifter(song: Song, rng, t0: float, dur: float = 1.2, f0: float = 6000.0,
               f1: float = 300.0, *, gain: float = 0.1, q: float = 1.8,
               rev: float = 0.4, stem: str = "fx") -> None:
    n = int(dur * SR)
    tt = np.arange(n, dtype=np.float64) / SR
    y = sweep_noise(rng, dur, f0, f1, q=q, kind="band", attack=0.01, release=0.05, stereo=True)
    y *= (np.exp(-tt / (dur * 0.35)))[None, :]
    song.add(stem, y, t0, gain=gain, rev=rev)


def reverse_swell(song: Song, rng, t_end: float, dur: float = 1.2, lo: float = 2500.0,
                  hi: float = 12000.0, *, gain: float = 0.1, rev: float = 0.4,
                  stem: str = "fx") -> None:
    n = int(dur * SR)
    tt = np.arange(n, dtype=np.float64) / SR
    env = (tt / dur) ** 3.0
    chans = []
    for _ in range(2):
        y = band_noise(n, rng, lo, hi)
        y *= env * np.clip((dur - tt) / 0.02, 0.0, 1.0)
        chans.append(y)
    song.add(stem, np.stack(chans) * 0.5, t_end - dur, gain=gain, rev=rev)


# ---------------------------------------------------------------------------
# Mix processing: reverb, delay, sidechain, limiter, loudness
# ---------------------------------------------------------------------------

def make_reverb_ir(rng, *, duration: float = 2.2, decay: float = 0.55,
                   predelay: float = 0.018, lo: float = 170.0,
                   hi: float = 5200.0) -> np.ndarray:
    n = int(duration * SR)
    t = np.arange(n, dtype=np.float64) / SR
    ir = np.zeros((2, n))
    for ch in range(2):
        nz = rng.standard_normal(n)
        nz = fft_apply(nz, lp_gain(hi), pad=False)
        env = np.exp(-t / decay)
        # add a little early-reflection cluster for definition
        early = np.zeros(n)
        for _ in range(7):
            pos = int(rng.uniform(0.008, 0.055) * SR)
            if pos < n:
                early[pos] += rng.uniform(-1.0, 1.0) * 0.6
        early = fft_apply(early, lp_gain(hi * 1.5), pad=False)
        ir[ch] = nz * env + early * np.exp(-t / 0.12) * 0.8
    ir = fft_apply(ir, hp_gain(lo), pad=False)
    # fade in / out
    fi = int(0.004 * SR)
    ir[:, :fi] *= np.linspace(0, 1, fi)
    fo = int(0.05 * SR)
    ir[:, -fo:] *= np.linspace(1, 0, fo)
    # unit energy per channel so send level maps roughly to wet level
    ir /= np.sqrt(np.sum(ir * ir, axis=1, keepdims=True)) + 1e-12
    pd = int(predelay * SR)
    return np.concatenate([np.zeros((2, pd)), ir], axis=1)


def convolve_stereo(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    n = x.shape[1]
    nfft = 1 << int(math.ceil(math.log2(n + ir.shape[1])))
    out = np.zeros((2, n))
    for ch in range(2):
        X = np.fft.rfft(x[ch], nfft)
        H = np.fft.rfft(ir[ch], nfft)
        out[ch] = np.fft.irfft(X * H, nfft)[:n]
    return out


def pingpong_delay(send: np.ndarray, delay_sec: float, feedback: float = 0.35,
                   taps: int = 6, damp: float = 4200.0) -> np.ndarray:
    mono = 0.5 * (send[0] + send[1])
    mono = fft_apply(mono, lp_gain(damp), pad=True)
    out = np.zeros_like(send)
    d = int(round(delay_sec * SR))
    g = 1.0
    for k in range(1, taps + 1):
        if k > 1:
            g *= feedback
        sh = k * d
        if sh >= out.shape[1]:
            break
        seg = mono[:out.shape[1] - sh] * g
        if k % 2 == 1:
            out[0, sh:] += seg * 0.95
            out[1, sh:] += seg * 0.32
        else:
            out[1, sh:] += seg * 0.95
            out[0, sh:] += seg * 0.32
    return out


def sidechain_env(kick_times: list[float], n: int, *, depth: float, release: float = 0.12,
                  attack: float = 0.004, sr: int = SR) -> np.ndarray:
    gain = np.ones(n, dtype=np.float64)
    win = int(0.5 * sr)
    for kt in kick_times:
        i0 = int(round(kt * sr))
        if i0 >= n:
            continue
        i0 = max(i0, 0)
        m = min(n - i0, win)
        if m <= 0:
            continue
        tt = np.arange(m, dtype=np.float64) / sr
        e = np.where(tt < attack, tt / attack, np.exp(-(tt - attack) / release))
        gain[i0:i0 + m] = np.minimum(gain[i0:i0 + m], 1.0 - depth * e)
    return gain


def apply_sidechain(song: Song, stem_name: str, depth: float, release: float,
                    extra_tail_kicks: bool = True) -> None:
    buf = song.stems.get(stem_name)
    if buf is None:
        return
    kicks = sorted(song.kicks)
    if extra_tail_kicks:
        ks = kicks + [k + song.loop_s for k in kicks if k + song.loop_s < song.loop_s + (song.N - song.L) / SR]
    else:
        ks = kicks
    env = sidechain_env(ks, song.N, depth=depth, release=release)
    buf *= env[None, :].astype(np.float32)


def mono_below(x: np.ndarray, fc: float = 120.0, sr: int = SR) -> np.ndarray:
    """Collapse stereo to mono below `fc` (circular FFT, for the loop)."""
    n = x.shape[1]
    FL = np.fft.rfft(x[0])
    FR = np.fft.rfft(x[1])
    f = np.fft.rfftfreq(n, 1.0 / sr)
    mid = 0.5 * (FL + FR)
    side = 0.5 * (FL - FR)
    r = f / fc
    hp = (r * r) / np.sqrt((1.0 - r * r) ** 2 + (r / 0.7071) ** 2 + 1e-18)
    side *= hp
    return np.stack([np.fft.irfft(mid + side, n), np.fft.irfft(mid - side, n)])


def limiter(x: np.ndarray, ceiling: float, sr: int = SR, lookahead: float = 0.006,
            release: float = 0.12, block: float = 0.001):
    """Look-ahead peak limiter. Returns (y, stats)."""
    x = np.asarray(x, dtype=np.float64)
    n = x.shape[1]
    bs = max(1, int(round(sr * block)))
    nb = (n + bs - 1) // bs
    padded = np.zeros((2, nb * bs))
    padded[:, :n] = x
    peaks = np.abs(padded).reshape(2, nb, bs).max(axis=(0, 2))
    req = np.minimum(1.0, (ceiling * 0.985) / np.maximum(peaks, 1e-12))
    la = max(1, int(round(lookahead / block)))
    h = req.copy()
    for d in range(1, 2 * la + 1):
        h[:-d] = np.minimum(h[:-d], req[d:])
    kernel = np.ones(2 * la + 1) / (2 * la + 1)
    hpad = np.concatenate([np.full(la, 1.0), h, np.full(la, 1.0)])
    smooth = np.convolve(hpad, kernel, mode="valid")
    target = np.minimum(h, smooth)
    g = np.empty(nb)
    prev = 1.0
    rel = math.exp(-block / release)
    for i in range(nb):
        tgt = target[i]
        if tgt < prev:
            prev = tgt
        else:
            prev = tgt + (prev - tgt) * rel
        g[i] = prev
    centers = np.arange(nb) * bs + (bs - 1) / 2.0
    gs = np.interp(np.arange(n), centers, g)
    y = x * gs[None, :]
    peak_after = float(np.max(np.abs(y))) if n else 0.0
    if peak_after > ceiling:
        y *= ceiling / peak_after
        peak_after = ceiling
    stats = {
        "min_gain_reduction_db": float(20.0 * math.log10(max(float(np.min(g)), 1e-9))),
        "blocks_limited_gt_1db_pct": float(100.0 * np.mean(g < 0.891)),
        "blocks_limited_any_pct": float(100.0 * np.mean(g < 0.999)),
        "peak_after_db": float(20.0 * math.log10(max(peak_after, 1e-12))),
        "ceiling_db": float(20.0 * math.log10(ceiling)),
    }
    return y, stats


def write_wav(path: Path, x: np.ndarray, *, dither: bool = False, seed: int = 1,
              sr: int = SR) -> None:
    y = np.clip(np.asarray(x, dtype=np.float64), -1.0, 1.0).T
    if dither:
        rg = np.random.default_rng(seed)
        d = (rg.random(y.shape) + rg.random(y.shape) - 1.0) / 32768.0
        y = y + d
    pcm = np.round(y * 32767.0).clip(-32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def decode_audio(path: Path, channels: int = 2, sr: int = SR) -> np.ndarray:
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
         "-ac", str(channels), "-ar", str(sr), "-"],
        capture_output=True, check=True)
    a = np.frombuffer(p.stdout, dtype="<f4").reshape(-1, channels).T.astype(np.float64)
    return a


def measure_loudness(path: Path):
    """Return (integrated LUFS, true peak dBFS) measured with ffmpeg ebur128."""
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True)
    text = p.stderr
    lufs_m = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", text)
    tp_m = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", text)
    lra_m = re.findall(r"LRA:\s+(-?[\d.]+)\s+LU", text)
    return (float(lufs_m[-1]) if lufs_m else None,
            float(tp_m[-1]) if tp_m else None,
            float(lra_m[-1]) if lra_m else None)


def band_energy(x: np.ndarray, sr: int = SR, nfft: int = 32768, hop: int = 16384) -> dict:
    win = np.hanning(nfft)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    p = np.zeros(len(f))
    for ch in range(x.shape[0]):
        sig = x[ch]
        for start in range(0, len(sig) - nfft + 1, hop):
            seg = sig[start:start + nfft] * win
            p += np.abs(np.fft.rfft(seg)) ** 2
    total = float(p.sum()) + 1e-18

    def share(lo, hi):
        return float(p[(f >= lo) & (f < hi)].sum() / total)

    return {
        "lt40": share(0, 40),
        "b40_120": share(40, 120),
        "b120_150": share(120, 150),
        "lt150": share(0, 150),
        "b150_600": share(150, 600),
        "b600_2k": share(600, 2000),
        "b150_2k": share(150, 2000),
        "b2k_6k": share(2000, 6000),
        "gt2k": share(2000, sr / 2),
        "gt6k": share(6000, sr / 2),
        "low_mid_ratio_db": float(10.0 * math.log10((share(0, 150) + 1e-12) / (share(150, 2000) + 1e-12))),
    }


def loop_metrics(x: np.ndarray, sr: int = SR) -> dict:
    L = x.shape[1]
    n5 = int(0.005 * sr)
    n50 = int(0.050 * sr)
    d_seam = float(np.max(np.abs(x[:, 0] - x[:, -1])))
    d_first = float(np.max(np.abs(np.diff(x[:, :n5], axis=1))))
    d_last = float(np.max(np.abs(np.diff(x[:, -n5:], axis=1))))
    d_all = np.abs(np.diff(x, axis=1))
    p999 = float(np.percentile(d_all, 99.9))
    p9999 = float(np.percentile(d_all, 99.99))

    def rms_db(seg):
        return float(20.0 * math.log10(max(1e-9, math.sqrt(float(np.mean(seg * seg))))))

    return {
        "samples": int(L),
        "first_sample": [float(x[0, 0]), float(x[1, 0])],
        "last_sample": [float(x[0, -1]), float(x[1, -1])],
        "seam_jump": d_seam,
        "seam_jump_db": float(20.0 * math.log10(max(d_seam, 1e-9))),
        "first_5ms_max_step": d_first,
        "last_5ms_max_step": d_last,
        "p999_abs_diff": p999,
        "p9999_abs_diff": p9999,
        "seam_vs_p999": float(d_seam / (p999 + 1e-12)),
        "rms_first_50ms_db": rms_db(x[:, :n50]),
        "rms_last_50ms_db": rms_db(x[:, -n50:]),
        "rms_first_200ms_db": rms_db(x[:, :int(0.2 * sr)]),
        "rms_last_200ms_db": rms_db(x[:, -int(0.2 * sr):]),
    }


def finish(song: Song, *, out_name: str, target_lufs: float = -14.0,
           rev_ir: np.ndarray | None = None, rev_gain_db: float = 0.0,
           delay_sec: float = 0.3, delay_fb: float = 0.35, delay_taps: int = 6,
           delay_damp: float = 4200.0, delay_gain_db: float = 0.0,
           q: int = 6, ceiling_db: float = -1.5, show_stems: bool = False,
           title: str = "", comments: str = "") -> dict:
    t_start = time.time()
    # ---- sum stems ----
    mix = np.zeros((2, song.N), dtype=np.float64)
    if show_stems:
        print("    stems (pre-master):")
    for name, buf in song.stems.items():
        g = db_to_lin(song.stem_gain_db.get(name, 0.0))
        if show_stems:
            b = buf.astype(np.float64) * g
            rms = 20.0 * math.log10(max(1e-9, math.sqrt(float(np.mean(b * b)))))
            pk = 20.0 * math.log10(max(1e-9, float(np.max(np.abs(b)))))
            print(f"      {name:10s} gain {song.stem_gain_db.get(name, 0.0):+6.1f} dB  rms {rms:6.1f}  peak {pk:6.1f}")
        mix += buf.astype(np.float64) * g
    if rev_ir is not None and float(np.max(np.abs(song.rev))) > 0:
        wet = convolve_stereo(song.rev, rev_ir) * db_to_lin(rev_gain_db)
        if show_stems:
            print(f"      {'reverb':10s} rms {20*math.log10(max(1e-9, math.sqrt(float(np.mean(wet*wet))))):6.1f}")
        mix += wet
    if float(np.max(np.abs(song.dly))) > 0:
        wet = pingpong_delay(song.dly, delay_sec, delay_fb, delay_taps, delay_damp) * db_to_lin(delay_gain_db)
        if show_stems:
            print(f"      {'delay':10s} rms {20*math.log10(max(1e-9, math.sqrt(float(np.mean(wet*wet))))):6.1f}")
        mix += wet

    # ---- wrap the loop (tails from the final bar fold into the start) ----
    L = song.L
    loop = mix[:, :L].copy()
    loop[:, :song.tail] += mix[:, L:L + song.tail]

    # ---- circular master chain ----
    loop = fft_apply(loop, hp_gain(24.0), pad=False)
    loop = fft_apply(loop, hp_gain(24.0), pad=False)
    loop = mono_below(loop, 118.0)

    # ---- loudness-targeted limiting ----
    ceiling = db_to_lin(ceiling_db)
    m = float(np.max(np.abs(loop))) + 1e-12
    base = loop * (ceiling * 0.90 / m)
    dry_rms = 20.0 * math.log10(max(1e-9, math.sqrt(float(np.mean(loop * loop)))))
    gain = 1.0
    lufs = None
    stats = {}
    cand = None
    tmpdir = tempfile.TemporaryDirectory()
    tmp = Path(tmpdir.name)
    meas_wav = tmp / "measure.wav"
    for it in range(7):
        cand, stats = limiter(base * gain, ceiling)
        write_wav(meas_wav, cand, dither=False)
        lufs, tp, lra = measure_loudness(meas_wav)
        delta = target_lufs - lufs
        if abs(delta) <= 0.12:
            break
        gain *= db_to_lin(delta)
    # final limiter pass with converged gain
    final, stats = limiter(base * gain, ceiling)

    # ---- encode & check decoded true peak ----
    wav_path = tmp / f"{out_name}.wav"
    ogg_path = tmp / f"{out_name}.ogg"
    attempts = []
    for attempt in range(4):
        write_wav(wav_path, final, dither=True, seed=0xB0A7 + attempt)
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav_path),
               "-c:a", "libvorbis", "-q:a", str(q), "-ar", "44100", "-ac", "2",
               "-map_metadata", "-1"]
        if title:
            cmd += ["-metadata", f"title={title}"]
        if comments:
            cmd += ["-metadata", f"comment={comments}"]
        cmd += [str(ogg_path)]
        subprocess.run(cmd, check=True)
        d_lufs, d_tp, d_lra = measure_loudness(ogg_path)
        attempts.append({"sample_peak_db": stats["peak_after_db"], "ogg_true_peak_db": d_tp, "ogg_lufs": d_lufs})
        if d_tp is not None and d_tp > -1.0:
            # back off slightly and re-encode
            final = final * db_to_lin(-(d_tp + 0.2))
            stats["peak_after_db"] = float(20.0 * math.log10(max(1e-12, float(np.max(np.abs(final))))))
            continue
        break

    # ---- verify decoded length & metrics ----
    dec = decode_audio(ogg_path)
    lufs_o, tp_o, lra_o = measure_loudness(ogg_path)
    lufs_w, tp_w, _ = measure_loudness(wav_path)
    bands = band_energy(dec)
    seam = loop_metrics(dec)
    peak = float(np.max(np.abs(dec)))
    rms = math.sqrt(float(np.mean(dec * dec)))
    metrics = {
        "track": out_name,
        "bpm": song.bpm,
        "bars": song.bars,
        "key": song.meta.get("key", ""),
        "swing16": song.swing16,
        "loop_seconds": song.loop_s,
        "decoded_samples": int(dec.shape[1]),
        "expected_samples": int(L),
        "decoded_exact": bool(dec.shape[1] == L),
        "lufs_integrated": lufs_o,
        "lra_lu": lra_o,
        "true_peak_dbfs": tp_o,
        "sample_peak_dbfs": float(20.0 * math.log10(max(peak, 1e-12))),
        "rms_dbfs": float(20.0 * math.log10(max(rms, 1e-12))),
        "crest_db": float(20.0 * math.log10(max(peak, 1e-12) / max(rms, 1e-12))),
        "lufs_before_encode": lufs_w,
        "premaster_rms_dbfs": float(dry_rms),
        "master_gain_db": float(20.0 * math.log10(max(1e-12, (ceiling * 0.90 / m) * gain))),
        "limiter": stats,
        "loudness_iterations": it + 1,
        "encode_attempts": attempts,
        "band_energy": bands,
        "loop": seam,
        "file_size_bytes": int(ogg_path.stat().st_size),
        "render_seconds": round(time.time() - t_start, 1),
    }
    # move into place
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUT_DIR / f"{out_name}.ogg"
    target.write_bytes(ogg_path.read_bytes())
    tmpdir.cleanup()
    print(f"  -> {target.relative_to(ROOT)}  {metrics['loop_seconds']:.2f}s  "
          f"{lufs_o} LUFS  TP {tp_o} dBFS  {metrics['file_size_bytes']/1024:.0f} KB  "
          f"low<150Hz {100*bands['lt150']:.1f}%  40-120Hz {100*bands['b40_120']:.1f}%  "
          f"seam {seam['seam_jump']:.4f} ({seam['seam_vs_p999']:.2f}x p99.9)  "
          f"[{metrics['render_seconds']}s]")
    if show_stems:
        print(f"      master: premaster rms {dry_rms:.1f} dBFS, gain {metrics['master_gain_db']:+.1f} dB, "
              f"limiter min {stats['min_gain_reduction_db']:+.1f} dB, "
              f"limited>1dB {stats['blocks_limited_gt_1db_pct']:.1f}% of blocks")
    return metrics


# ---------------------------------------------------------------------------
# Shared helpers for arrangements
# ---------------------------------------------------------------------------

def bus_autopan(song: Song, stem: str, rate: float = 5.0, depth: float = 0.2) -> None:
    """Classic suitcase-EP / vibes auto-pan + amplitude tremolo on a whole stem."""
    buf = song.stems.get(stem)
    if buf is None:
        return
    t = np.arange(song.N, dtype=np.float64) / SR
    s = np.sin(TWO_PI * rate * t)
    gl = (1.0 - depth * 0.5 + depth * 0.5 * s).astype(np.float32)
    gr = (1.0 - depth * 0.5 - depth * 0.5 * s).astype(np.float32)
    buf[0] *= gl
    buf[1] *= gr


def approach(pattern, vel: float = 0.82, step: int = 14, subvel: float = 0.8, slide: bool = False):
    """Replace the tail of a bass pattern with a chromatic approach to the next root."""
    out = [e for e in pattern if e[0] < step]
    opts = {"subvel": subvel}
    if slide:
        opts["slide"] = True
    out.append((step, "ap", 16.0 - step, vel, opts))
    return out


def chords_by_bar(seq: list[str]) -> list[tuple[int, int, str]]:
    """[(start_bar, n_bars, chord)] run-length encoding of a bar->chord list."""
    out = []
    i = 0
    while i < len(seq):
        j = i + 1
        while j < len(seq) and seq[j] == seq[i]:
            j += 1
        out.append((i, j - i, seq[i]))
        i = j
    return out


def human(rng: random.Random, amt: float) -> float:
    return rng.uniform(-amt, amt) if amt else 0.0


# ===========================================================================
# TITLE - "The Fence's Price" - 100 BPM, D minor, 24 bars = 57.6s
# ===========================================================================

TITLE_CH = {
    "Dm9": dict(root="D2", q=(3, 7, 10), pad=["D3", "A3", "C4", "E4", "F4"], ep=["A3", "C4", "E4", "F4"]),
    "Bbmaj7": dict(root="Bb1", q=(4, 7, 11), pad=["Bb2", "F3", "C4", "D4", "A4"], ep=["D4", "F4", "A4", "C5"]),
    "Gm9": dict(root="G1", q=(3, 7, 10), pad=["G2", "D3", "F3", "Bb3", "D4"], ep=["Bb3", "D4", "F4", "A4"]),
    "A7#9": dict(root="A1", q=(4, 7, 10), pad=["A2", "E3", "G3", "C4", "C#4"], ep=["G3", "C#4", "E4", "C5"]),
    "Fmaj9": dict(root="F1", q=(4, 7, 11), pad=["F2", "C3", "E3", "G3", "A3"], ep=["A3", "C4", "E4", "G4"]),
    "C6/9": dict(root="C2", q=(4, 7, 14), pad=["C3", "G3", "A3", "D4", "E4"], ep=["A3", "D4", "E4", "G4"]),
}

TITLE_BARS = [
    "Dm9", "Dm9", "Bbmaj7", "A7#9",
    "Dm9", "Dm9", "Bbmaj7", "Bbmaj7", "Gm9", "Gm9", "A7#9", "A7#9",
    "Fmaj9", "Fmaj9", "C6/9", "C6/9", "Dm9", "Dm9", "Bbmaj7", "A7#9",
    "Dm9", "Dm9", "Bbmaj7", "A7#9",
]

# Bass patterns: (step16, token, dur16, velocity[, opts]).
TITLE_PA1 = [
    (0, "1", 2.5, 1.0), (3, "1", 0.7, 0.55), (6, "8", 1.4, 0.88, {"slide": True}),
    (8, "1", 1.8, 0.95), (11, "5", 0.8, 0.70), (12, "8", 1.4, 0.85),
    (14, "7", 1.1, 0.78), (15, "5", 0.8, 0.68),
]
TITLE_PA2 = [
    (0, "1", 2.5, 1.0), (3, "1", 0.7, 0.55), (6, "8", 1.4, 0.90, {"slide": True}),
    (8, "1", 1.6, 0.90), (10, "5", 0.9, 0.75), (11, "8", 1.2, 0.85),
    (14, "7", 1.2, 0.80), (15, "5", 0.8, 0.68),
]
TITLE_PB = [
    (0, "1", 3.0, 1.0), (4, "8", 1.4, 0.85, {"slide": True}), (6, "7", 1.2, 0.80),
    (8, "1", 2.0, 0.95), (11, "5", 0.9, 0.75), (12, "8", 1.4, 0.88),
    (14, "7", 1.0, 0.78), (15, "5", 0.8, 0.68),
]

# Vibraphone lead: (bar, step16, note, dur16, velocity). Sparse, singable motif.
TITLE_MELODY = [
    # A1 / A2 statement (bars 0-11)
    (0, 0, "D5", 3, 0.92), (0, 4, "F5", 2, 0.85), (0, 6, "E5", 2, 0.8), (0, 8, "D5", 4, 0.9), (0, 14, "A4", 2, 0.78),
    (1, 0, "C5", 2, 0.82), (1, 2, "D5", 6, 0.95), (1, 10, "F5", 2, 0.82), (1, 12, "E5", 2, 0.8), (1, 14, "D5", 2, 0.8),
    (2, 0, "D5", 3, 0.9), (2, 4, "F5", 2, 0.85), (2, 6, "G5", 6, 0.98), (2, 14, "F5", 2, 0.8),
    (3, 0, "E5", 4, 0.9), (3, 6, "C#5", 2, 0.82), (3, 8, "A4", 4, 0.85), (3, 12, "C#5", 2, 0.8), (3, 14, "E5", 2, 0.84),
    (4, 0, "D5", 3, 0.92), (4, 4, "F5", 2, 0.85), (4, 6, "E5", 2, 0.8), (4, 8, "D5", 4, 0.9), (4, 14, "A4", 2, 0.78),
    (5, 0, "C5", 2, 0.82), (5, 2, "D5", 6, 0.95), (5, 10, "F5", 2, 0.82), (5, 12, "E5", 2, 0.8), (5, 14, "D5", 2, 0.8),
    (6, 0, "D5", 3, 0.9), (6, 4, "F5", 2, 0.85), (6, 6, "G5", 6, 0.98), (6, 14, "F5", 2, 0.8),
    (7, 0, "D5", 4, 0.88), (7, 6, "F5", 2, 0.82), (7, 8, "E5", 2, 0.82), (7, 10, "D5", 4, 0.86), (7, 14, "C5", 2, 0.78),
    (8, 0, "Bb4", 3, 0.88), (8, 4, "D5", 2, 0.84), (8, 6, "F5", 2, 0.86), (8, 8, "G5", 4, 0.95), (8, 14, "F5", 2, 0.8),
    (9, 0, "D5", 4, 0.88), (9, 6, "F5", 2, 0.84), (9, 8, "D5", 4, 0.86), (9, 12, "C5", 2, 0.8), (9, 14, "Bb4", 2, 0.78),
    (10, 0, "C#5", 3, 0.9), (10, 4, "E5", 2, 0.85), (10, 6, "G5", 4, 0.96), (10, 12, "E5", 2, 0.82), (10, 14, "C#5", 2, 0.8),
    (11, 0, "A4", 4, 0.86), (11, 6, "C#5", 2, 0.82), (11, 8, "E5", 4, 0.9), (11, 14, "G5", 2, 0.86),
    # B section (bars 12-19)
    (12, 0, "A4", 4, 0.86), (12, 6, "C5", 2, 0.82), (12, 8, "E5", 4, 0.9), (12, 14, "G5", 2, 0.84),
    (13, 0, "E5", 4, 0.88), (13, 6, "C5", 2, 0.8), (13, 8, "A4", 4, 0.84), (13, 14, "C5", 2, 0.8),
    (14, 0, "G4", 2, 0.78), (14, 2, "A4", 2, 0.8), (14, 4, "C5", 2, 0.82), (14, 6, "E5", 4, 0.9), (14, 12, "D5", 2, 0.82), (14, 14, "C5", 2, 0.8),
    (15, 0, "A4", 6, 0.86), (15, 8, "G4", 2, 0.78), (15, 10, "A4", 2, 0.82), (15, 12, "C5", 4, 0.86),
    (16, 0, "D5", 3, 0.9), (16, 4, "F5", 2, 0.85), (16, 6, "E5", 2, 0.8), (16, 8, "D5", 4, 0.88), (16, 14, "A4", 2, 0.78),
    (17, 0, "C5", 2, 0.82), (17, 2, "D5", 6, 0.94), (17, 10, "A4", 2, 0.8), (17, 12, "C5", 2, 0.82), (17, 14, "E5", 2, 0.84),
    (18, 0, "D5", 4, 0.88), (18, 6, "F5", 2, 0.84), (18, 8, "G5", 4, 0.94), (18, 14, "F5", 2, 0.82),
    (19, 0, "E5", 4, 0.86), (19, 6, "C#5", 2, 0.82), (19, 8, "A4", 4, 0.84), (19, 12, "C#5", 2, 0.82), (19, 14, "E5", 2, 0.86),
    # A3 (bars 20-23)
    (20, 0, "D5", 3, 0.94), (20, 4, "F5", 2, 0.86), (20, 6, "E5", 2, 0.82), (20, 8, "D5", 4, 0.92), (20, 14, "A4", 2, 0.8),
    (21, 0, "C5", 2, 0.84), (21, 2, "D5", 6, 0.96), (21, 10, "F5", 2, 0.84), (21, 12, "E5", 2, 0.82), (21, 14, "D5", 2, 0.82),
    (22, 0, "D5", 3, 0.92), (22, 4, "F5", 2, 0.86), (22, 6, "G5", 4, 0.97), (22, 12, "F5", 2, 0.84), (22, 14, "D5", 2, 0.82),
    (23, 0, "E5", 2, 0.86), (23, 2, "C#5", 2, 0.84), (23, 4, "A4", 4, 0.86), (23, 10, "C#5", 2, 0.82), (23, 12, "E5", 2, 0.86), (23, 14, "G5", 2, 0.88),
]


def render_title(show_stems: bool = False) -> dict:
    song = Song("title", 100.0, 24, tail=7.0, swing16=0.56, seed=0x71A1, target_lufs=-14.0)
    song.meta["key"] = "D minor (Dorian/Aeolian, A7#9 colour)"
    rng = song.rng
    npr = song.np
    chords = TITLE_BARS
    C = TITLE_CH

    kick = lambda t, vel, tune=52.0, length=0.44, **kw: (
        song.add("kick", synth_kick(npr, tune=tune, length=length, pitch_sweep=3.4,
                                    pitch_tau=0.04, amp_tau=0.17, click=0.26, drive=1.7, **kw), t, gain=vel),
        song.kicks.append(t))
    def snare(t, vel, **kw):
        params = dict(tone=176.0, length=0.30, tone_tau=0.06, noise_tau=0.12,
                      bright=0.70, drive=1.45)
        params.update(kw)
        song.add("snare", synth_snare(npr, **params), t, gain=vel)

    def hat(t, vel, decay=0.026, length=0.065):
        song.add("hats", synth_hat(npr, length=length, decay=decay, lo=6600.0, hi=14000.0,
                                   metallic=0.28), t, gain=vel, pan=-0.12)

    # ---------------- drums ----------------
    K_A = [(0, 1.0), (6, 0.72), (10, 0.78)]
    K_A2 = [(0, 1.0), (3, 0.55), (6, 0.72), (10, 0.8), (14, 0.5)]
    K_B = [(0, 1.0), (4, 0.55), (6, 0.8), (8, 0.6), (10, 0.82), (14, 0.55)]
    K_A3 = [(0, 1.0), (6, 0.75), (10, 0.82), (14, 0.6)]
    kicks_for_bar = {}
    for b in range(24):
        if b < 4:
            kicks_for_bar[b] = K_A if b % 2 == 0 else K_A2
        elif b < 12:
            kicks_for_bar[b] = K_A if b % 2 == 0 else K_A2
        elif b < 18:
            kicks_for_bar[b] = K_B if b % 2 == 0 else K_A2
        elif b < 20:
            kicks_for_bar[b] = K_A2
        else:
            kicks_for_bar[b] = K_A3 if b % 2 == 0 else K_A2
    for b in range(24):
        for step, vel in kicks_for_bar[b]:
            t = song.bar(b, step) + human(rng, 0.0008)
            kick(t, vel * rng.uniform(0.94, 1.0), tune=52.0 + rng.uniform(-0.5, 0.5))

    FILLS = {
        3: [(14, "snare", 0.34), (15, "snare", 0.30)],
        7: [(13, "snare", 0.26), (14, "snare", 0.32), (15, "snare", 0.36)],
        11: [(12, "tom_hi", 0.55), (13, "tom_mid", 0.62), (14, "tom_lo", 0.7), (15, "snare", 0.55)],
        15: [(14, "snare", 0.32), (15, "snare", 0.36)],
        19: [(12, "snare", 0.5), (13, "tom_hi", 0.58), (14, "tom_mid", 0.64), (15, "snare", 0.58)],
        23: [(8, "snare", 0.36), (10, "snare", 0.44), (11, "snare", 0.4), (12, "tom_hi", 0.62),
             (13, "tom_mid", 0.7), (14, "tom_lo", 0.78), (15, "snare", 0.72)],
    }
    for b in range(24):
        section = "B" if 12 <= b < 20 else ("A3" if b >= 20 else "A")
        # snare backbeat: 2 and 4 (the "B" section gets a clap layer)
        for step, vel in ((4, 0.92), (12, 0.98)):
            t = song.bar(b, step) + human(rng, 0.0015)
            if section == "B":
                snare(t, vel * rng.uniform(0.94, 1.0), clap=True, clap_mix=0.42, bright=0.66, noise_tau=0.135)
            else:
                snare(t, vel * rng.uniform(0.94, 1.0), bright=0.68 if section == "A" else 0.74)
        # ghost notes
        if b not in FILLS and rng.random() < 0.8:
            for step, vel in ((7, 0.2), (15, 0.18)):
                if rng.random() < 0.55:
                    snare(song.bar(b, step) + human(rng, 0.003), vel * rng.uniform(0.8, 1.15),
                          bright=0.55, noise_tau=0.075, tone_tau=0.04)
        # fills
        for step, kind, vel in FILLS.get(b, []):
            tt = song.bar(b, step) + human(rng, 0.0015)
            if kind == "snare":
                snare(tt, vel * rng.uniform(0.93, 1.0), bright=0.72, noise_tau=0.085, tone_tau=0.045)
            elif kind == "tom_hi":
                song.add("perc", synth_tom(npr, tune=152.0, length=0.28, decay=0.13), tt, gain=vel * 0.8, pan=0.18, rev=0.16)
            elif kind == "tom_mid":
                song.add("perc", synth_tom(npr, tune=122.0, length=0.32, decay=0.15), tt, gain=vel * 0.85, pan=-0.05, rev=0.16)
            else:
                song.add("perc", synth_tom(npr, tune=94.0, length=0.38, decay=0.18), tt, gain=vel * 0.9, pan=-0.22, rev=0.16)
        # hats: swung 16ths with accents, a touch of dust
        for step in range(16):
            if section == "A" and step % 2 == 1 and rng.random() < 0.10:
                continue
            if step % 4 == 0:
                vel = 0.64
            elif step % 2 == 0:
                vel = 0.48
            else:
                vel = 0.34
            if section == "A3":
                vel *= 1.08
            t = song.bar(b, step) + human(rng, 0.0025)
            hat(t, vel * rng.uniform(0.82, 1.1) * 0.9, decay=0.028 if step % 4 else 0.034)
        # open hat / tambourine in the B section
        if section == "B":
            for step in (2, 6, 10, 14):
                song.add("hats", synth_hat(npr, length=0.22, decay=0.095, lo=6000.0, hi=13500.0,
                                           metallic=0.35), song.bar(b, step) + human(rng, 0.0015),
                         gain=0.42 * rng.uniform(0.88, 1.05), pan=0.2, rev=0.14)
            for step in (4, 12):
                song.add("perc", synth_tambourine(npr, length=0.14, decay=0.06),
                         song.bar(b, step) + human(rng, 0.002), gain=0.5 * rng.uniform(0.9, 1.05),
                         pan=0.3, rev=0.16)
        else:
            if b % 2 == 1:
                song.add("hats", synth_hat(npr, length=0.22, decay=0.09, lo=6200.0, hi=13500.0,
                                           metallic=0.32), song.bar(b, 14) + human(rng, 0.0015),
                         gain=0.34, pan=0.18, rev=0.14)
        # shaker bed
        for step in range(16):
            vel = 0.24 + (0.15 if step % 4 == 2 else 0.0) + (0.05 if step % 2 == 0 else 0.0)
            song.add("perc", synth_shaker(npr, length=0.09, decay=0.036),
                     song.bar(b, step) + human(rng, 0.003), gain=vel * rng.uniform(0.82, 1.1) * 0.6,
                     pan=-0.32, rev=0.1)
        # rim clicks give the dusty break its character
        for step in ((7, 15) if section != "B" else (7, 15)):
            if b not in FILLS and rng.random() < (0.5 if section == "A" else 0.65):
                song.add("perc", synth_rim(npr, length=0.07), song.bar(b, step) + human(rng, 0.002),
                         gain=0.42 * rng.uniform(0.8, 1.05), pan=0.28, rev=0.18)
    # crashes / swells at section changes
    for b, g in ((0, 0.5), (12, 0.62), (20, 0.6)):
        song.add("crash", synth_crash(npr, length=1.8, decay=0.5), song.bar(b, 0) + 0.002,
                 gain=g * 0.55, rev=0.35)
    reverse_swell(song, npr, song.t(12 * 16), dur=1.5, gain=0.10, rev=0.3)
    riser(song, npr, song.t(12 * 16), dur=1.8, f0=320.0, f1=4800.0, gain=0.085, rev=0.3)
    reverse_swell(song, npr, song.loop_s, dur=1.3, gain=0.085, rev=0.3)
    riser(song, npr, song.loop_s, dur=1.3, f0=380.0, f1=5200.0, gain=0.065, rev=0.3)
    for b, g in ((0, 0.55), (12, 0.38), (20, 0.42)):
        song.add("fx", synth_impact(npr, length=0.7, tune=43.65, drive=2.0), song.bar(b, 0), gain=g * 0.55, rev=0.18)

    # ---------------- bass ----------------
    sub_kw = dict(attack=0.014, release=0.085, decay=0.9, sustain=0.84, drive=1.2, harm2=0.12, harm3=0.03)
    mid_kw = dict(fc_base=190.0, fc_peak=850.0, fc_tau=0.075, q=0.85, kind="saw", drive=1.38,
                  release=0.065, decay=0.5, sustain=0.78, attack=0.006, max_harm=34)
    for b in range(24):
        nxt = song_chord_root(chords, b, C)
        root = note(C[chords[b]]["root"])
        q = C[chords[b]]["q"]
        if 12 <= b < 18:
            pat = TITLE_PB
        elif b in (18, 19):
            pat = TITLE_PA2
        else:
            pat = TITLE_PA1 if b % 2 == 0 else TITLE_PA2
        if chords[b] != chords[(b + 1) % 24]:
            pat = approach(pat, vel=0.82, subvel=0.8)
        play_bass_line(song, npr, b, root, q, pat, sub_kw=sub_kw, mid_kw=mid_kw, next_root=nxt)

    # ---------------- pads ----------------
    for start, nb, name in chords_by_bar(chords):
        ch = C[name]
        dur = nb * song.bar_s - 0.07
        t = song.bar(start)
        if 12 <= start < 20:
            fc, gain = 1280.0, 0.95
        elif start >= 20:
            fc, gain = 1020.0, 0.9
        else:
            fc, gain = 930.0, 0.82
        pad_chord(song, npr, t, dur, [note(n) for n in ch["pad"]], gain=gain, fc=fc, q=0.8,
                  attack=0.26, release=0.6, detune=8.0, voices=3, wave="saw", rev=0.3,
                  spread=0.6, tremolo=0.12, trem_rate=0.17)
        if 12 <= start < 20:
            pad_chord(song, npr, t, dur, [note(n) + 12 for n in ch["ep"][:3]], gain=0.38, fc=2300.0,
                      q=0.7, attack=0.45, release=0.7, detune=5.0, voices=2, wave="saw",
                      rev=0.42, spread=0.8, stem="pad_high")

    # ---------------- electric piano comping ----------------
    def ep_comp(bar, step, dur_steps, vel, chord_name):
        ch = C[chord_name]
        t0 = song.bar(bar, step)
        for j, nm in enumerate(ch["ep"]):
            tt = t0 + human(rng, 0.004) + j * 0.007
            pan = -0.3 + 0.6 * (j / max(1, len(ch["ep"]) - 1))
            ep_note(song, npr, tt, dur_steps * song.step_s * 0.92, note(nm), vel=vel * rng.uniform(0.9, 1.05),
                    pan=pan, rev=0.22, dly=0.07, bright=0.95, sustain=0.3, decay=1.3)

    for b in range(24):
        ch = chords[b]
        if 12 <= b < 20:
            ep_comp(b, 0, 15, 0.74, ch)
            ep_comp(b, 10, 5, 0.4, ch)
        elif b >= 20:
            ep_comp(b, 0, 6, 0.84, ch)
            ep_comp(b, 6, 4, 0.56, ch)
            ep_comp(b, 11, 4, 0.62, ch)
        else:
            if b % 2 == 0:
                ep_comp(b, 0, 6.5, 0.82, ch)
                ep_comp(b, 10, 4.5, 0.55, ch)
            else:
                ep_comp(b, 0, 6.5, 0.64, ch)
                ep_comp(b, 10, 4.5, 0.44, ch)
    bus_autopan(song, "ep", rate=5.2, depth=0.22)

    # ---------------- vibraphone lead ----------------
    for bar, step, nm, dur_steps, vel in TITLE_MELODY:
        tt = song.bar(bar, step) + human(rng, 0.004)
        dur = dur_steps * song.step_s * 0.94
        bell_note(song, npr, tt, dur, note(nm), vel=vel * rng.uniform(0.93, 1.04), pan=-0.1,
                  rev=0.24, dly=0.32, decay=0.6, bright=0.56)
        if dur_steps >= 4:
            # soft EP shadow an octave below warms the long notes
            ep_note(song, npr, tt, dur * 0.9, note(nm) - 12, vel=vel * 0.38, pan=0.12,
                    rev=0.2, dly=0.12, bright=0.8, sustain=0.3, decay=1.2)
    bus_autopan(song, "vibes", rate=4.8, depth=0.18)

    # ---------------- sparkle arp ----------------
    for b in range(8, 24):
        ch = C[chords[b]]
        oct_notes = [note(n) + 12 for n in ch["ep"]]
        if 12 <= b < 20:
            idxs = [0, 1, 2, 3, 2, 1, 3, 2]
            vels = [0.58, 0.38, 0.5, 0.36, 0.58, 0.38, 0.52, 0.38]
            g = 0.72
        elif b >= 20:
            idxs = [0, 1, 2, 3, 2, 1, 3, 2]
            vels = [0.5, 0.34, 0.44, 0.32, 0.5, 0.34, 0.46, 0.34]
            g = 0.62
        else:
            idxs = [0, 2, 1, 3, 2, 1, 3, 1]
            vels = [0.42, 0.3, 0.38, 0.28, 0.42, 0.3, 0.4, 0.3]
            g = 0.5
        for k, step in enumerate((0, 2, 4, 6, 8, 10, 12, 14)):
            m = oct_notes[idxs[k]]
            pluck_note(song, npr, song.bar(b, step) + human(rng, 0.004), 0.55 * song.step_s, m,
                       vel=vels[k] * rng.uniform(0.9, 1.05), gain=g, pan=(-0.38 if k % 2 else 0.38),
                       rev=0.28, dly=0.42, kind="triangle", fc=3600.0, fc_decay=0.07,
                       amp_decay=0.16, sustain=0.0, release=0.12, drive=1.0, q=0.9,
                       stem="arp", max_harm=22)
    bus_autopan(song, "arp", rate=0.33, depth=0.3)

    # ---------------- dusty vinyl texture ----------------
    n = song.N
    tt = np.arange(n, dtype=np.float64) / SR
    dL = band_noise(n, npr, 280.0, 3600.0) * (0.62 + 0.38 * np.sin(TWO_PI * 0.11 * tt))
    dR = band_noise(n, npr, 280.0, 3600.0) * (0.62 + 0.38 * np.sin(TWO_PI * 0.13 * tt + 1.1))
    for _ in range(int(song.loop_s * 4.5)):
        pos = int(npr.integers(0, n - 2400))
        ln = int(npr.integers(50, 180))
        pop = npr.standard_normal(ln) * np.exp(-np.arange(ln) / (ln * 0.22))
        amp = float(npr.uniform(0.25, 0.75))
        dL[pos:pos + ln] += pop * amp * float(npr.uniform(0.5, 1.0))
        dR[pos:pos + ln] += pop * amp * float(npr.uniform(0.5, 1.0))
    song.add("dust", np.stack([dL, dR]) * 0.5, 0.0, gain=1.0)

    # ---------------- sidechain + mix ----------------
    for stem, depth, rel in (("sub", 0.3, 0.1), ("bass_mid", 0.28, 0.1), ("pad", 0.2, 0.14),
                             ("pad_high", 0.16, 0.14), ("ep", 0.16, 0.12), ("arp", 0.12, 0.1)):
        apply_sidechain(song, stem, depth, rel)
    song.stem_gain_db.update({
        "kick": -3.0, "snare": -3.5, "hats": 1.0, "perc": -1.0, "crash": -3.0,
        "sub": -4.5, "bass_mid": -7.5, "pad": -11.5, "pad_high": -11.0,
        "ep": -8.0, "vibes": -5.0, "arp": 4.0, "fx": 0.0, "dust": -30.0,
    })
    ir = make_reverb_ir(npr, duration=2.3, decay=0.62, lo=180.0, hi=5000.0)
    return finish(song, out_name="title", target_lufs=-14.0, rev_ir=ir, rev_gain_db=-4.5,
                  delay_sec=3.0 * song.step_s, delay_fb=0.36, delay_taps=6,
                  delay_gain_db=0.0, q=6, ceiling_db=-1.8, show_stems=show_stems,
                  title="The Fence's Price (Paw & Bone title theme)",
                  comments="Original procedural synthesis; see scripts/make_music.py")


def song_chord_root(chords: list[str], bar: int, table: dict) -> int:
    return note(table[chords[(bar + 1) % len(chords)]]["root"])


# ===========================================================================
# FIGHT - "Scrap & Snarl" - 124 BPM, G minor, 24 bars = 46.45s
# ===========================================================================

FIGHT_CH = {
    "Gm7": dict(root="G1", q=(3, 7, 10), pad=["G2", "D3", "G3", "Bb3", "D4", "F4"], comp=["G3", "Bb3", "D4", "F4"]),
    "Ebmaj7": dict(root="Eb2", q=(4, 7, 11), pad=["Eb2", "Bb2", "Eb3", "G3", "Bb3", "D4"], comp=["G3", "Bb3", "D4", "F4"]),
    "Bbmaj7": dict(root="Bb1", q=(4, 7, 11), pad=["Bb2", "F3", "A3", "C4", "D4"], comp=["F3", "A3", "C4", "D4"]),
    "Cm7": dict(root="C2", q=(3, 7, 10), pad=["C3", "G3", "Bb3", "C4", "Eb4"], comp=["G3", "Bb3", "C4", "Eb4"]),
    "D7": dict(root="D2", q=(4, 7, 10), pad=["D3", "A3", "C4", "D4", "F#4"], comp=["F#3", "A3", "C4", "D4"]),
    "F7": dict(root="F1", q=(4, 7, 10), pad=["F2", "C3", "F3", "A3", "C4", "Eb4"], comp=["A3", "C4", "Eb4", "F4"]),
}

FIGHT_BARS = [
    "Gm7", "Gm7", "Ebmaj7", "Ebmaj7", "Cm7", "Cm7", "D7", "D7",
    "Ebmaj7", "Ebmaj7", "Bbmaj7", "Bbmaj7", "Cm7", "Cm7", "D7", "D7",
    "Gm7", "Gm7", "Ebmaj7", "Ebmaj7", "F7", "F7", "D7", "D7",
]

FIGHT_PF1 = [
    (0, "1", 1.6, 1.0), (2, "1", 0.6, 0.55), (3, "8", 1.0, 0.88, {"slide": True}),
    (4, "5", 0.8, 0.72), (6, "7", 1.0, 0.86), (7, "8", 0.8, 0.82),
    (8, "1", 1.5, 0.95), (10, "1", 0.6, 0.55), (11, "3", 0.9, 0.84),
    (12, "4", 0.8, 0.76), (13, "5", 0.8, 0.82), (14, "8", 1.4, 0.90), (15, "7", 0.8, 0.76),
]
FIGHT_PF2 = [
    (0, "1", 1.6, 1.0), (2, "1", 0.6, 0.55), (3, "8", 1.0, 0.88, {"slide": True}),
    (5, "5", 0.8, 0.74), (6, "7", 1.0, 0.86), (7, "8", 0.8, 0.82),
    (8, "1", 1.2, 0.92), (9, "1", 0.6, 0.55), (10, "3", 0.9, 0.84),
    (11, "4", 0.8, 0.76), (12, "5", 0.8, 0.82), (13, "8", 0.8, 0.86),
    (14, "7", 1.0, 0.86), (15, "5", 0.8, 0.78),
]
FIGHT_PFB = [
    (0, "1", 1.5, 1.0), (2, "8", 1.0, 0.88, {"slide": True}), (4, "1", 1.0, 0.90),
    (6, "8", 1.0, 0.86), (8, "1", 1.5, 0.95), (10, "8", 1.0, 0.86),
    (11, "5", 0.8, 0.76), (12, "7", 1.0, 0.86), (14, "8", 1.2, 0.90), (15, "5", 0.8, 0.76),
]
FIGHT_PFA = [
    (0, "1", 1.5, 1.0), (2, "1", 0.6, 0.55), (3, "8", 1.0, 0.88, {"slide": True}),
    (4, "5", 0.8, 0.74), (6, "7", 1.0, 0.86), (7, "8", 0.8, 0.82),
    (8, "1", 1.2, 0.92), (9, "1", 0.6, 0.55), (10, "3", 0.9, 0.84),
    (11, "4", 0.8, 0.76), (12, "5", 0.8, 0.82), (13, "8", 0.8, 0.86),
    (14, "7", 1.0, 0.86), (15, "8", 0.8, 0.84),
]

# Lead hook: (bar, step16, note, dur16, velocity)
FIGHT_MELODY = [
    # A (bars 0-7)
    (0, 0, "D5", 2, 0.9), (0, 2, "D5", 2, 0.82), (0, 4, "G5", 2, 0.92), (0, 6, "F5", 2, 0.86),
    (0, 8, "D5", 2, 0.88), (0, 10, "C5", 2, 0.82), (0, 12, "D5", 4, 0.9),
    (1, 0, "Bb4", 2, 0.84), (1, 2, "D5", 2, 0.86), (1, 4, "F5", 2, 0.9), (1, 6, "D5", 2, 0.84),
    (1, 8, "C5", 2, 0.84), (1, 10, "Bb4", 2, 0.8), (1, 12, "C5", 4, 0.86),
    (2, 0, "Eb5", 2, 0.9), (2, 2, "Eb5", 2, 0.82), (2, 4, "G5", 2, 0.92), (2, 6, "Bb5", 2, 0.94),
    (2, 8, "G5", 2, 0.88), (2, 10, "F5", 2, 0.84), (2, 12, "Eb5", 4, 0.88),
    (3, 0, "G5", 2, 0.9), (3, 2, "Bb5", 2, 0.92), (3, 4, "G5", 2, 0.86), (3, 6, "F5", 2, 0.84),
    (3, 8, "Eb5", 2, 0.86), (3, 10, "D5", 2, 0.82), (3, 12, "Eb5", 4, 0.88),
    (4, 0, "C5", 2, 0.88), (4, 2, "Eb5", 2, 0.86), (4, 4, "G5", 2, 0.92), (4, 6, "Eb5", 2, 0.84),
    (4, 8, "D5", 2, 0.86), (4, 10, "C5", 2, 0.84), (4, 12, "Eb5", 4, 0.88),
    (5, 0, "G5", 2, 0.9), (5, 2, "G5", 2, 0.84), (5, 4, "C6", 2, 0.94), (5, 6, "Bb5", 2, 0.9),
    (5, 8, "G5", 2, 0.88), (5, 10, "Eb5", 2, 0.84), (5, 12, "D5", 4, 0.88),
    (6, 0, "D5", 2, 0.9), (6, 2, "F#5", 2, 0.9), (6, 4, "A5", 2, 0.94), (6, 6, "F#5", 2, 0.86),
    (6, 8, "D5", 2, 0.88), (6, 10, "C5", 2, 0.84), (6, 12, "D5", 4, 0.9),
    (7, 0, "A4", 2, 0.86), (7, 2, "C5", 2, 0.86), (7, 4, "D5", 2, 0.88), (7, 6, "F#5", 2, 0.9),
    (7, 8, "A5", 4, 0.95), (7, 12, "G5", 2, 0.86), (7, 14, "F#5", 2, 0.84),
    # B (bars 8-15)
    (8, 0, "G5", 2, 0.9), (8, 2, "G5", 2, 0.84), (8, 4, "Bb5", 2, 0.92), (8, 6, "G5", 2, 0.86),
    (8, 8, "F5", 2, 0.86), (8, 10, "Eb5", 2, 0.84), (8, 12, "F5", 4, 0.88),
    (9, 0, "G5", 2, 0.9), (9, 2, "Bb5", 2, 0.92), (9, 4, "C6", 2, 0.95), (9, 6, "Bb5", 2, 0.9),
    (9, 8, "G5", 2, 0.88), (9, 10, "F5", 2, 0.84), (9, 12, "G5", 4, 0.9),
    (10, 0, "F5", 2, 0.88), (10, 2, "F5", 2, 0.82), (10, 4, "Bb5", 2, 0.92), (10, 6, "A5", 2, 0.88),
    (10, 8, "F5", 2, 0.86), (10, 10, "D5", 2, 0.84), (10, 12, "F5", 4, 0.88),
    (11, 0, "Bb4", 2, 0.84), (11, 2, "D5", 2, 0.86), (11, 4, "F5", 2, 0.9), (11, 6, "A5", 2, 0.92),
    (11, 8, "G5", 2, 0.88), (11, 10, "F5", 2, 0.84), (11, 12, "D5", 4, 0.86),
    (12, 0, "C5", 2, 0.86), (12, 2, "Eb5", 2, 0.86), (12, 4, "G5", 2, 0.92), (12, 6, "Eb5", 2, 0.84),
    (12, 8, "D5", 2, 0.86), (12, 10, "C5", 2, 0.84), (12, 12, "Eb5", 4, 0.88),
    (13, 0, "G5", 2, 0.9), (13, 2, "G5", 2, 0.84), (13, 4, "C6", 2, 0.94), (13, 6, "Bb5", 2, 0.9),
    (13, 8, "G5", 2, 0.88), (13, 10, "Eb5", 2, 0.84), (13, 12, "D5", 4, 0.88),
    (14, 0, "D5", 2, 0.9), (14, 2, "F#5", 2, 0.9), (14, 4, "A5", 2, 0.94), (14, 6, "F#5", 2, 0.86),
    (14, 8, "D5", 2, 0.88), (14, 10, "C5", 2, 0.84), (14, 12, "D5", 4, 0.9),
    (15, 0, "A4", 2, 0.86), (15, 2, "C5", 2, 0.86), (15, 4, "D5", 2, 0.88), (15, 6, "F#5", 2, 0.9),
    (15, 8, "A5", 4, 0.95), (15, 12, "G5", 2, 0.86), (15, 14, "F#5", 2, 0.84),
    # A' (bars 16-23)
    (16, 0, "D5", 2, 0.92), (16, 2, "D5", 2, 0.84), (16, 4, "G5", 2, 0.93), (16, 6, "F5", 2, 0.88),
    (16, 8, "D5", 2, 0.9), (16, 10, "C5", 2, 0.84), (16, 12, "D5", 4, 0.92),
    (17, 0, "Bb4", 2, 0.86), (17, 2, "D5", 2, 0.88), (17, 4, "F5", 2, 0.92), (17, 6, "D5", 2, 0.86),
    (17, 8, "C5", 2, 0.86), (17, 10, "Bb4", 2, 0.82), (17, 12, "C5", 4, 0.88),
    (18, 0, "Eb5", 2, 0.92), (18, 2, "Eb5", 2, 0.84), (18, 4, "G5", 2, 0.94), (18, 6, "Bb5", 2, 0.95),
    (18, 8, "G5", 2, 0.9), (18, 10, "F5", 2, 0.86), (18, 12, "Eb5", 4, 0.9),
    (19, 0, "G5", 2, 0.92), (19, 2, "Bb5", 2, 0.94), (19, 4, "G5", 2, 0.88), (19, 6, "F5", 2, 0.86),
    (19, 8, "Eb5", 2, 0.88), (19, 10, "D5", 2, 0.84), (19, 12, "Eb5", 4, 0.9),
    (20, 0, "F5", 2, 0.9), (20, 2, "F5", 2, 0.84), (20, 4, "A5", 2, 0.94), (20, 6, "G5", 2, 0.88),
    (20, 8, "F5", 2, 0.88), (20, 10, "Eb5", 2, 0.84), (20, 12, "F5", 4, 0.9),
    (21, 0, "C5", 2, 0.86), (21, 2, "F5", 2, 0.88), (21, 4, "A5", 2, 0.92), (21, 6, "G5", 2, 0.88),
    (21, 8, "F5", 2, 0.88), (21, 10, "Eb5", 2, 0.84), (21, 12, "C5", 4, 0.88),
    (22, 0, "D5", 2, 0.92), (22, 2, "D5", 2, 0.84), (22, 4, "F#5", 2, 0.92), (22, 6, "A5", 2, 0.94),
    (22, 8, "F#5", 2, 0.88), (22, 10, "D5", 2, 0.86), (22, 12, "C5", 4, 0.9),
    (23, 0, "D5", 2, 0.92), (23, 2, "F#5", 2, 0.92), (23, 4, "A5", 4, 0.96),
    (23, 8, "G5", 2, 0.9), (23, 10, "F#5", 2, 0.86), (23, 12, "D5", 2, 0.88), (23, 14, "A4", 2, 0.86),
]


def render_fight(show_stems: bool = False) -> dict:
    song = Song("fight", 124.0, 24, tail=6.5, swing16=0.52, seed=0xF167, target_lufs=-14.0)
    song.meta["key"] = "G minor (Dorian/harmonic-minor colour, D7 leading tone)"
    rng = song.rng
    npr = song.np
    chords = FIGHT_BARS
    C = FIGHT_CH

    def kick(t, vel, tune=49.0, length=0.40, **kw):
        params = dict(tune=tune, length=length, pitch_sweep=3.8, pitch_tau=0.032,
                      amp_tau=0.14, click=0.34, drive=1.95)
        params.update(kw)
        song.add("kick", synth_kick(npr, **params), t, gain=vel)
        song.kicks.append(t)

    def snare(t, vel, **kw):
        params = dict(tone=192.0, length=0.28, tone_tau=0.05, noise_tau=0.105,
                      bright=0.82, drive=1.55, clap=True, clap_mix=0.42)
        params.update(kw)
        song.add("snare", synth_snare(npr, **params), t, gain=vel)

    def hat(t, vel, decay=0.026, length=0.065, pan=-0.1):
        song.add("hats", synth_hat(npr, length=length, decay=decay, lo=6600.0, hi=14000.0,
                                   metallic=0.34), t, gain=vel, pan=pan)

    # ---------------- drums ----------------
    K_A = [(0, 1.0), (6, 0.68), (8, 0.94), (12, 0.9)]
    K_AF = [(0, 1.0), (6, 0.68), (8, 0.94), (12, 0.9), (14, 0.52)]
    K_B = [(0, 1.0), (4, 0.88), (8, 0.94), (10, 0.55), (12, 0.9)]
    K_AP = [(0, 1.0), (4, 0.85), (6, 0.66), (8, 0.92), (11, 0.7), (12, 0.9), (14, 0.56)]
    FILL_BARS = {7, 15, 23}
    kicks_for_bar = {}
    for b in range(24):
        if b == 23:
            kicks_for_bar[b] = [(0, 1.0), (6, 0.7), (8, 0.95)]
        elif b == 7:
            kicks_for_bar[b] = [(0, 1.0), (6, 0.68), (8, 0.94)]
        elif b == 15:
            kicks_for_bar[b] = [(0, 1.0), (4, 0.88), (8, 0.94)]
        elif b < 8:
            kicks_for_bar[b] = K_A if b % 2 == 0 else K_AF
        elif b < 16:
            kicks_for_bar[b] = K_B if b % 2 == 0 else K_AF
        else:
            kicks_for_bar[b] = K_AP if b % 2 == 0 else K_AF
    for b in range(24):
        for step, vel in kicks_for_bar[b]:
            t = song.bar(b, step) + human(rng, 0.0008)
            kick(t, vel * rng.uniform(0.95, 1.0), tune=49.0 + rng.uniform(-0.4, 0.4))

    FILLS = {
        7: [(12, "snare", 0.5), (13, "snare", 0.46), (14, "tom_hi", 0.66), (15, "tom_mid", 0.72)],
        11: [(14, "snare", 0.3), (15, "snare", 0.34)],
        15: [(8, "snare", 0.4), (10, "snare", 0.48), (11, "tom_hi", 0.56), (12, "tom_hi", 0.64),
             (13, "tom_mid", 0.72), (14, "tom_lo", 0.8), (15, "snare", 0.74)],
        23: [(8, "snare", 0.38), (9, "snare", 0.42), (10, "snare", 0.48), (11, "snare", 0.52),
             (12, "tom_hi", 0.68), (13, "tom_mid", 0.76), (14, "tom_lo", 0.84), (15, "snare", 0.82)],
    }
    for b in range(24):
        section = "B" if 8 <= b < 16 else ("A2" if b >= 16 else "A")
        for step, vel in ((4, 0.95), (12, 1.0)):
            t = song.bar(b, step) + human(rng, 0.0012)
            snare(t, vel * rng.uniform(0.94, 1.0), clap_mix=0.46 if section == "B" else 0.4)
        if b not in FILLS:
            for step, vel in ((7, 0.22), (15, 0.2), (10, 0.16)):
                if rng.random() < 0.5:
                    snare(song.bar(b, step) + human(rng, 0.0025), vel * rng.uniform(0.8, 1.15),
                          bright=0.6, noise_tau=0.07, tone_tau=0.04, clap=False, clap_mix=0.0)
        for step, kind, vel in FILLS.get(b, []):
            tt = song.bar(b, step) + human(rng, 0.0015)
            if kind == "snare":
                snare(tt, vel * rng.uniform(0.93, 1.0), bright=0.78, noise_tau=0.08, tone_tau=0.045,
                      clap=False, clap_mix=0.0)
            elif kind == "tom_hi":
                song.add("perc", synth_tom(npr, tune=155.0, length=0.26, decay=0.115), tt, gain=vel * 0.82, pan=0.2, rev=0.14)
            elif kind == "tom_mid":
                song.add("perc", synth_tom(npr, tune=124.0, length=0.3, decay=0.135), tt, gain=vel * 0.86, pan=-0.04, rev=0.14)
            else:
                song.add("perc", synth_tom(npr, tune=96.0, length=0.36, decay=0.165), tt, gain=vel * 0.92, pan=-0.24, rev=0.14)
        # driving 16th hats
        for step in range(16):
            if section == "A" and step % 2 == 1 and rng.random() < 0.12:
                continue
            vel = 0.64 if step % 4 == 0 else (0.48 if step % 2 == 0 else 0.33)
            if section == "A2":
                vel *= 1.08
            hat(song.bar(b, step) + human(rng, 0.0022), vel * rng.uniform(0.85, 1.08) * 0.92,
                decay=0.03 if step % 4 == 0 else 0.024)
        # open hats in B and A'
        if section != "A":
            for step in (2, 6, 10, 14):
                song.add("hats", synth_hat(npr, length=0.2, decay=0.085, lo=6100.0, hi=13500.0,
                                           metallic=0.36), song.bar(b, step) + human(rng, 0.0015),
                         gain=0.44 * rng.uniform(0.88, 1.05), pan=0.22, rev=0.12)
        if section == "B":
            for step in (0, 2, 4, 6, 8, 10, 12, 14):
                song.add("hats", synth_ride(npr, length=0.4, decay=0.14), song.bar(b, step) + human(rng, 0.002),
                         gain=0.34 * rng.uniform(0.85, 1.05), pan=0.3, rev=0.16)
        # shaker + tambourine
        for step in range(16):
            vel = 0.24 + (0.15 if step % 4 == 2 else 0.0) + (0.05 if step % 2 == 0 else 0.0)
            song.add("perc", synth_shaker(npr, length=0.09, decay=0.034), song.bar(b, step) + human(rng, 0.003),
                     gain=vel * rng.uniform(0.82, 1.1) * 0.62, pan=-0.32, rev=0.08)
        if section != "A":
            for step in (4, 12):
                song.add("perc", synth_tambourine(npr, length=0.14, decay=0.055),
                         song.bar(b, step) + human(rng, 0.002), gain=0.46 * rng.uniform(0.9, 1.05),
                         pan=0.3, rev=0.14)
        # rim accents
        for step in ((2, 10) if section == "A" else (7, 15)):
            if b not in FILLS and rng.random() < 0.5:
                song.add("perc", synth_rim(npr, length=0.07), song.bar(b, step) + human(rng, 0.002),
                         gain=0.4 * rng.uniform(0.8, 1.05), pan=0.28, rev=0.16)
    for b, g in ((0, 0.62), (8, 0.7), (16, 0.68)):
        song.add("crash", synth_crash(npr, length=1.7, decay=0.48), song.bar(b, 0) + 0.002, gain=g * 0.55, rev=0.3)
    reverse_swell(song, npr, song.t(8 * 16), dur=1.2, gain=0.11, rev=0.28)
    riser(song, npr, song.t(8 * 16), dur=1.5, f0=400.0, f1=6000.0, gain=0.1, rev=0.28)
    reverse_swell(song, npr, song.t(16 * 16), dur=1.2, gain=0.11, rev=0.28)
    riser(song, npr, song.t(16 * 16), dur=1.5, f0=450.0, f1=7000.0, gain=0.1, rev=0.28)
    reverse_swell(song, npr, song.loop_s, dur=1.1, gain=0.12, rev=0.28)
    riser(song, npr, song.loop_s, dur=1.2, f0=500.0, f1=7500.0, gain=0.11, rev=0.28)
    for b, g in ((0, 0.6), (8, 0.45), (16, 0.5)):
        song.add("fx", synth_impact(npr, length=0.65, tune=49.0, drive=2.1), song.bar(b, 0), gain=g * 0.55, rev=0.16)
    downlifter(song, npr, song.bar(8, 0), dur=0.9, f0=6500.0, f1=500.0, gain=0.09, rev=0.3)
    downlifter(song, npr, song.bar(16, 0), dur=0.9, f0=6500.0, f1=500.0, gain=0.09, rev=0.3)

    # ---------------- bass ----------------
    sub_kw = dict(attack=0.008, release=0.06, decay=0.45, sustain=0.82, drive=1.32, harm2=0.14, harm3=0.035)
    mid_kw = dict(fc_base=210.0, fc_peak=1280.0, fc_tau=0.06, q=0.95, kind="saw", drive=1.68,
                  release=0.05, decay=0.32, sustain=0.7, attack=0.004, max_harm=38)
    for b in range(24):
        nxt = song_chord_root(chords, b, C)
        root = note(C[chords[b]]["root"])
        q = C[chords[b]]["q"]
        if 8 <= b < 14:
            pat = FIGHT_PFB
        elif b == 14:
            pat = FIGHT_PFB
        elif b == 15:
            pat = approach(FIGHT_PFB, vel=0.84, subvel=0.82)
        elif b >= 16:
            pat = FIGHT_PFA if b % 2 == 0 else FIGHT_PF2
        else:
            pat = FIGHT_PF1 if b % 2 == 0 else FIGHT_PF2
        if b != 15 and chords[b] != chords[(b + 1) % 24] and b not in (14,):
            pat = approach(pat, vel=0.84, subvel=0.82)
        play_bass_line(song, npr, b, root, q, pat, sub_kw=sub_kw, mid_kw=mid_kw, next_root=nxt)

    # ---------------- pads ----------------
    for start, nb, name in chords_by_bar(chords):
        ch = C[name]
        dur = nb * song.bar_s - 0.06
        t = song.bar(start)
        sec_b = 8 <= start < 16
        fc = 1400.0 if sec_b else (1180.0 if start >= 16 else 1000.0)
        gain = 0.95 if sec_b else (0.9 if start >= 16 else 0.82)
        pad_chord(song, npr, t, dur, [note(n) for n in ch["pad"]], gain=gain, fc=fc, q=0.8,
                  attack=0.1, release=0.32, detune=9.0, voices=3, wave="saw", rev=0.22,
                  spread=0.62, tremolo=0.14, trem_rate=0.3)
        if sec_b:
            pad_chord(song, npr, t, dur, [note(n) + 12 for n in ch["comp"][:3]], gain=0.36, fc=2500.0,
                      q=0.7, attack=0.18, release=0.4, detune=6.0, voices=2, wave="saw",
                      rev=0.34, spread=0.82, stem="pad_high")

    # ---------------- funky chord stabs ----------------
    def stab(bar, step, dur_steps, vel, chord_name):
        ch = C[chord_name]
        t0 = song.bar(bar, step)
        for j, nm in enumerate(ch["comp"]):
            tt = t0 + human(rng, 0.003) + j * 0.004
            pan = -0.32 + 0.64 * (j / max(1, len(ch["comp"]) - 1))
            pluck_note(song, npr, tt, dur_steps * song.step_s * 0.7, note(nm), vel=vel * rng.uniform(0.9, 1.05),
                       gain=1.0, pan=pan, rev=0.14, dly=0.1, kind="pulse", duty=0.28,
                       fc=2000.0, fc_decay=0.045, amp_decay=0.075, sustain=0.08, release=0.06,
                       drive=1.25, q=1.2, stem="stabs", max_harm=32)

    for b in range(24):
        ch = chords[b]
        section = "B" if 8 <= b < 16 else ("A2" if b >= 16 else "A")
        if section == "A":
            stab(b, 6, 1.4, 0.58, ch)
            stab(b, 14, 1.2, 0.5, ch)
        elif section == "B":
            stab(b, 2, 1.0, 0.46, ch)
            stab(b, 6, 1.2, 0.58, ch)
            stab(b, 10, 1.0, 0.46, ch)
            stab(b, 14, 1.2, 0.56, ch)
        else:
            stab(b, 2, 1.0, 0.52, ch)
            stab(b, 6, 1.4, 0.62, ch)
            stab(b, 10, 1.0, 0.5, ch)
            stab(b, 14, 1.2, 0.6, ch)

    # ---------------- arpeggio bed ----------------
    for b in range(24):
        ch = C[chords[b]]
        notes = [note(n) + 12 for n in ch["comp"]]
        section = "B" if 8 <= b < 16 else ("A2" if b >= 16 else "A")
        idxs = [0, 2, 1, 3, 2, 0, 3, 1, 0, 2, 1, 3, 2, 1, 0, 2]
        if section == "A":
            g, base_vel = 0.52, 0.34
        elif section == "B":
            g, base_vel = 0.72, 0.42
        else:
            g, base_vel = 0.64, 0.4
        for step in range(16):
            m = notes[idxs[step]]
            acc = 1.25 if step % 4 == 0 else (1.0 if step % 2 == 0 else 0.8)
            pluck_note(song, npr, song.bar(b, step) + human(rng, 0.003), 0.5 * song.step_s, m,
                       vel=base_vel * acc * rng.uniform(0.88, 1.08), gain=g,
                       pan=(-0.42 if step % 2 else 0.42), rev=0.14, dly=0.3,
                       kind="saw", fc=2900.0, fc_decay=0.045, amp_decay=0.1, sustain=0.0,
                       release=0.06, drive=1.2, q=1.3, stem="arp", max_harm=30)

    # ---------------- lead hook ----------------
    for bar, step, nm, dur_steps, vel in FIGHT_MELODY:
        tt = song.bar(bar, step) + human(rng, 0.0025)
        dur = dur_steps * song.step_s * 0.9
        lead_note(song, npr, tt, dur, note(nm), vel=vel * rng.uniform(0.94, 1.03),
                  gain=1.0, pan=0.05, rev=0.16, dly=0.28, kind="pulse", duty=0.36,
                  fc=2500.0, fc_peak=5200.0, fc_tau=0.1, q=1.15, drive=1.3,
                  vib_rate=5.4, vib_depth=0.0055, sustain=0.72, decay=0.4)
        # soft square sub-octave gives the lead body without harshness
        lead_note(song, npr, tt, dur, note(nm), vel=vel * 0.5, gain=0.42, pan=-0.05,
                  rev=0.1, dly=0.16, kind="square", fc=1300.0, fc_peak=2400.0,
                  fc_tau=0.1, q=0.9, drive=1.1, vib_rate=5.4, vib_depth=0.0055,
                  sustain=0.7, decay=0.4, octave=-1)

    # ---------------- sidechain + mix ----------------
    for stem in ("sub", "bass_mid"):
        apply_sidechain(song, stem, 0.56, 0.115)
    for stem, depth, rel in (("pad", 0.42, 0.13), ("pad_high", 0.36, 0.13), ("stabs", 0.3, 0.11),
                             ("arp", 0.26, 0.1), ("lead", 0.1, 0.1), ("fx", 0.2, 0.1)):
        apply_sidechain(song, stem, depth, rel)
    song.stem_gain_db.update({
        "kick": -4.5, "snare": -4.0, "hats": -0.5, "perc": -1.5, "crash": -5.0,
        "sub": -6.0, "bass_mid": -7.0, "pad": -9.5, "pad_high": -9.0,
        "stabs": -5.0, "arp": -1.5, "lead": -6.0, "fx": -4.5,
    })
    ir = make_reverb_ir(npr, duration=1.9, decay=0.48, lo=190.0, hi=5600.0)
    return finish(song, out_name="fight", target_lufs=-14.0, rev_ir=ir, rev_gain_db=-0.5,
                  delay_sec=3.0 * song.step_s, delay_fb=0.36, delay_taps=6,
                  delay_gain_db=0.0, q=6, ceiling_db=-1.8, show_stems=show_stems,
                  title="Scrap & Snarl (Paw & Bone combat loop)",
                  comments="Original procedural synthesis; see scripts/make_music.py")


# ===========================================================================
# BOSS - "The Guild's Due" - 142 BPM, F phrygian, 24 bars = 40.56s
# ===========================================================================

BOSS_CH = {
    "Fm": dict(root="F1", q=(3, 7, 10), pad=["F2", "C3", "F3", "Ab3", "C4", "Eb4"],
               comp=["F3", "Ab3", "C4", "Eb4"], p="b2"),
    "Gb": dict(root="Gb1", q=(4, 7, 11), pad=["Gb2", "Db3", "Gb3", "Bb3", "Db4", "F4"],
               comp=["Gb3", "Bb3", "Db4", "F4"], p="2"),
    "Db": dict(root="Db2", q=(4, 7, 11), pad=["Db2", "Ab2", "Db3", "F3", "Ab3", "C4"],
               comp=["F3", "Ab3", "C4", "Db4"], p="2"),
    "Eb": dict(root="Eb2", q=(4, 7, 10), pad=["Eb2", "Bb2", "Eb3", "G3", "Bb3", "Db4"],
               comp=["G3", "Bb3", "Db4", "Eb4"], p="2"),
    "Ab": dict(root="Ab1", q=(4, 7, 11), pad=["Ab2", "Eb3", "Ab3", "C4", "Eb4", "G4"],
               comp=["Ab3", "C4", "Eb4", "G4"], p="2"),
    "Bbm": dict(root="Bb1", q=(3, 7, 10), pad=["Bb2", "F3", "Bb3", "Db4", "F4"],
                comp=["Bb3", "Db4", "F4", "Ab4"], p="2"),
}

BOSS_BARS = [
    "Fm", "Fm", "Gb", "Gb", "Db", "Db", "Eb", "Eb",
    "Fm", "Fm", "Ab", "Ab", "Bbm", "Bbm", "Gb", "Gb",
    "Fm", "Fm", "Gb", "Gb", "Db", "Db", "Eb", "Eb",
]


def _boss_pat(passing: str, kind: str):
    """Distorted 16th-note bass ostinato; `passing` is the chord's colour tone."""
    if kind == "a":
        return [
            (0, "1", 1.0, 1.0), (1, "1", 0.55, 0.62), (2, "8", 0.8, 0.9), (3, "1", 0.7, 0.82),
            (4, "1", 1.0, 1.0), (5, passing, 0.7, 0.86), (6, "1", 0.8, 0.9), (7, "1", 0.55, 0.68),
            (8, "1", 1.0, 1.0), (9, "1", 0.55, 0.62), (10, "8", 0.8, 0.9), (11, "1", 0.7, 0.82),
            (12, "1", 1.0, 1.0), (13, "7", 0.7, 0.86), (14, passing, 0.8, 0.9), (15, "1", 0.6, 0.74),
        ]
    if kind == "b":
        return [
            (0, "1", 0.55, 1.0), (1, "1", 0.55, 0.7), (2, "1", 0.55, 0.82), (3, "8", 0.6, 0.9),
            (4, "1", 0.55, 1.0), (5, "1", 0.55, 0.7), (6, "1", 0.55, 0.82), (7, passing, 0.6, 0.86),
            (8, "1", 0.55, 1.0), (9, "1", 0.55, 0.7), (10, "8", 0.6, 0.9), (11, "1", 0.6, 0.8),
            (12, "1", 0.55, 1.0), (13, "1", 0.55, 0.7), (14, "7", 0.6, 0.86), (15, passing, 0.6, 0.86),
        ]
    return [
        (0, "1", 1.0, 1.0), (1, "1", 0.55, 0.62), (2, "8", 0.8, 0.9), (3, "1", 0.7, 0.82),
        (4, "1", 1.0, 1.0), (5, passing, 0.7, 0.86), (6, "1", 0.8, 0.9), (7, "1", 0.55, 0.68),
        (8, "1", 1.0, 1.0), (9, "1", 0.55, 0.62), (10, "8", 0.8, 0.9), (11, "1", 0.7, 0.82),
        (12, "1", 0.8, 1.0), (13, "3", 0.6, 0.86), (14, passing, 0.8, 0.9), (15, "7", 0.7, 0.86),
    ]


# Lead: (bar, step16, note, dur16, velocity). Tense phrygian lines with a heroic lift in B.
BOSS_MELODY = [
    # A pickup (bars 4-7: Fm, Fm, Gb, Gb)
    (4, 0, "F5", 2, 0.9), (4, 2, "Gb5", 2, 0.84), (4, 4, "F5", 2, 0.9), (4, 6, "C5", 2, 0.84),
    (4, 8, "Db5", 2, 0.88), (4, 10, "C5", 2, 0.84), (4, 12, "Bb4", 2, 0.84), (4, 14, "C5", 2, 0.86),
    (5, 0, "F5", 3, 0.92), (5, 4, "Gb5", 2, 0.84), (5, 6, "F5", 2, 0.88), (5, 8, "Eb5", 2, 0.86),
    (5, 10, "C5", 2, 0.82), (5, 12, "Db5", 2, 0.86), (5, 14, "C5", 2, 0.84),
    (6, 0, "Bb4", 2, 0.86), (6, 2, "Db5", 2, 0.88), (6, 4, "F5", 2, 0.92), (6, 6, "Db5", 2, 0.86),
    (6, 8, "Bb4", 2, 0.86), (6, 10, "Db5", 2, 0.88), (6, 12, "F5", 2, 0.9), (6, 14, "Gb5", 2, 0.9),
    (7, 0, "F5", 3, 0.92), (7, 4, "Eb5", 2, 0.84), (7, 6, "Db5", 2, 0.86), (7, 8, "Bb4", 2, 0.84),
    (7, 10, "Db5", 2, 0.86), (7, 12, "F5", 2, 0.9), (7, 14, "Eb5", 2, 0.86),
    # B (bars 8-15: Fm, Fm, Ab, Ab, Bbm, Bbm, Gb, Gb)
    (8, 0, "F5", 2, 0.92), (8, 2, "Ab5", 2, 0.9), (8, 4, "F5", 2, 0.9), (8, 6, "Eb5", 2, 0.86),
    (8, 8, "C5", 2, 0.86), (8, 10, "Db5", 2, 0.88), (8, 12, "C5", 2, 0.86), (8, 14, "Ab4", 2, 0.84),
    (9, 0, "F5", 2, 0.92), (9, 2, "Ab5", 2, 0.92), (9, 4, "Bb5", 2, 0.95), (9, 6, "Ab5", 2, 0.9),
    (9, 8, "F5", 2, 0.88), (9, 10, "Eb5", 2, 0.86), (9, 12, "F5", 4, 0.92),
    (10, 0, "Ab5", 2, 0.92), (10, 2, "Ab5", 2, 0.86), (10, 4, "C6", 2, 0.95), (10, 6, "Ab5", 2, 0.9),
    (10, 8, "G5", 2, 0.88), (10, 10, "Eb5", 2, 0.86), (10, 12, "Ab5", 4, 0.92),
    (11, 0, "Eb5", 2, 0.88), (11, 2, "Ab5", 2, 0.9), (11, 4, "C6", 2, 0.95), (11, 6, "Bb5", 2, 0.92),
    (11, 8, "Ab5", 2, 0.9), (11, 10, "G5", 2, 0.88), (11, 12, "Eb5", 4, 0.88),
    (12, 0, "Bb4", 2, 0.88), (12, 2, "Db5", 2, 0.9), (12, 4, "F5", 2, 0.92), (12, 6, "Db5", 2, 0.86),
    (12, 8, "Bb4", 2, 0.86), (12, 10, "Db5", 2, 0.88), (12, 12, "F5", 4, 0.92),
    (13, 0, "Db5", 2, 0.9), (13, 2, "F5", 2, 0.92), (13, 4, "Ab5", 2, 0.95), (13, 6, "F5", 2, 0.9),
    (13, 8, "Db5", 2, 0.88), (13, 10, "Bb4", 2, 0.86), (13, 12, "Db5", 4, 0.9),
    (14, 0, "Bb4", 2, 0.88), (14, 2, "Db5", 2, 0.9), (14, 4, "F5", 2, 0.92), (14, 6, "Gb5", 2, 0.94),
    (14, 8, "F5", 2, 0.9), (14, 10, "Db5", 2, 0.86), (14, 12, "Bb4", 2, 0.86), (14, 14, "Db5", 2, 0.88),
    (15, 0, "F5", 4, 0.94), (15, 4, "Gb5", 2, 0.9), (15, 6, "F5", 2, 0.9), (15, 8, "Db5", 2, 0.88),
    (15, 10, "F5", 2, 0.9), (15, 12, "Eb5", 2, 0.88), (15, 14, "F5", 2, 0.92),
    # A' (bars 16-23: Fm, Fm, Gb, Gb, Db, Db, Eb, Eb)
    (16, 0, "F5", 2, 0.94), (16, 2, "Gb5", 2, 0.86), (16, 4, "F5", 2, 0.92), (16, 6, "C5", 2, 0.86),
    (16, 8, "Db5", 2, 0.9), (16, 10, "C5", 2, 0.86), (16, 12, "Bb4", 2, 0.86), (16, 14, "C5", 2, 0.88),
    (17, 0, "F5", 3, 0.94), (17, 4, "Gb5", 2, 0.86), (17, 6, "F5", 2, 0.9), (17, 8, "Eb5", 2, 0.88),
    (17, 10, "C5", 2, 0.84), (17, 12, "Db5", 2, 0.88), (17, 14, "C5", 2, 0.86),
    (18, 0, "Bb4", 2, 0.88), (18, 2, "Db5", 2, 0.9), (18, 4, "F5", 2, 0.94), (18, 6, "Db5", 2, 0.88),
    (18, 8, "Bb4", 2, 0.88), (18, 10, "Db5", 2, 0.9), (18, 12, "F5", 2, 0.92), (18, 14, "Gb5", 2, 0.92),
    (19, 0, "F5", 3, 0.94), (19, 4, "Eb5", 2, 0.86), (19, 6, "Db5", 2, 0.88), (19, 8, "Bb4", 2, 0.86),
    (19, 10, "Db5", 2, 0.88), (19, 12, "F5", 2, 0.92), (19, 14, "Eb5", 2, 0.88),
    (20, 0, "Ab4", 2, 0.88), (20, 2, "Db5", 2, 0.9), (20, 4, "F5", 2, 0.92), (20, 6, "Ab5", 2, 0.94),
    (20, 8, "F5", 2, 0.9), (20, 10, "Db5", 2, 0.88), (20, 12, "Ab4", 2, 0.86), (20, 14, "Db5", 2, 0.88),
    (21, 0, "Ab5", 2, 0.94), (21, 2, "F5", 2, 0.9), (21, 4, "Db5", 2, 0.88), (21, 6, "F5", 2, 0.9),
    (21, 8, "Ab5", 2, 0.94), (21, 10, "F5", 2, 0.9), (21, 12, "Db5", 4, 0.9),
    (22, 0, "Bb4", 2, 0.9), (22, 2, "Eb5", 2, 0.9), (22, 4, "G5", 2, 0.92), (22, 6, "Bb5", 2, 0.94),
    (22, 8, "G5", 2, 0.9), (22, 10, "Eb5", 2, 0.88), (22, 12, "Bb4", 2, 0.86), (22, 14, "Eb5", 2, 0.88),
    (23, 0, "Bb5", 2, 0.94), (23, 2, "G5", 2, 0.9), (23, 4, "Eb5", 2, 0.9), (23, 6, "F5", 2, 0.92),
    (23, 8, "G5", 2, 0.92), (23, 10, "Bb5", 2, 0.94), (23, 12, "F5", 4, 0.96),
]


def render_boss(show_stems: bool = False) -> dict:
    song = Song("boss", 142.0, 24, tail=6.0, swing16=0.5, seed=0xB055, target_lufs=-14.0)
    song.meta["key"] = "F phrygian (bII Gb, bVI Db, bVII Eb)"
    rng = song.rng
    npr = song.np
    chords = BOSS_BARS
    C = BOSS_CH

    def kick(t, vel, tune=43.65, length=0.46, **kw):
        params = dict(tune=tune, length=length, pitch_sweep=3.2, pitch_tau=0.045,
                      amp_tau=0.19, click=0.4, drive=2.2)
        params.update(kw)
        song.add("kick", synth_kick(npr, **params), t, gain=vel)
        song.kicks.append(t)

    def snare(t, vel, **kw):
        params = dict(tone=164.0, length=0.33, tone_tau=0.062, noise_tau=0.13,
                      bright=0.8, drive=1.85, clap=False, clap_mix=0.0)
        params.update(kw)
        song.add("snare", synth_snare(npr, **params), t, gain=vel)

    def hat(t, vel, decay=0.026, length=0.06, pan=-0.08):
        song.add("hats", synth_hat(npr, length=length, decay=decay, lo=6500.0, hi=14000.0,
                                   metallic=0.36), t, gain=vel, pan=pan)

    # ---------------- drums ----------------
    K_A = [(0, 1.0), (3, 0.62), (4, 0.92), (8, 1.0), (10, 0.6), (12, 0.92), (14, 0.6)]
    K_A2 = [(0, 1.0), (2, 0.6), (4, 0.9), (8, 1.0), (11, 0.66), (12, 0.92), (14, 0.62)]
    K_B = [(0, 1.0), (4, 0.94), (6, 0.58), (8, 1.0), (12, 0.94), (14, 0.6)]
    K_BP = [(0, 1.0), (2, 0.62), (4, 0.94), (8, 1.0), (10, 0.62), (12, 0.94), (14, 0.62)]
    K_AP = [(0, 1.0), (3, 0.64), (4, 0.94), (8, 1.0), (10, 0.62), (12, 0.94), (13, 0.6), (14, 0.66)]
    FILL_BARS = {7, 15, 23}
    kicks_for_bar = {}
    for b in range(24):
        if b == 7:
            kicks_for_bar[b] = [(0, 1.0), (4, 0.92), (8, 0.96)]
        elif b == 15:
            kicks_for_bar[b] = [(0, 1.0), (4, 0.94), (8, 1.0)]
        elif b == 23:
            kicks_for_bar[b] = [(0, 1.0), (4, 0.94), (8, 1.0)]
        elif b < 8:
            kicks_for_bar[b] = K_A if b % 2 == 0 else K_A2
        elif b < 16:
            kicks_for_bar[b] = K_B if b % 2 == 0 else K_BP
        else:
            kicks_for_bar[b] = K_AP if b % 2 == 0 else K_A2
    for b in range(24):
        for step, vel in kicks_for_bar[b]:
            t = song.bar(b, step) + human(rng, 0.0007)
            kick(t, vel * rng.uniform(0.95, 1.0), tune=43.65 + rng.uniform(-0.5, 0.5))

    FILLS = {
        3: [(14, "snare", 0.3), (15, "snare", 0.34)],
        7: [(12, "snare", 0.42), (13, "snare", 0.46), (14, "tom_hi", 0.66), (15, "tom_mid", 0.74)],
        11: [(12, "snare", 0.42), (13, "snare", 0.46), (14, "snare", 0.5), (15, "tom_lo", 0.66)],
        15: [(8, "snare", 0.42), (9, "snare", 0.44), (10, "snare", 0.48), (11, "snare", 0.5),
             (12, "tom_hi", 0.7), (13, "tom_mid", 0.76), (14, "tom_lo", 0.84), (15, "snare", 0.78)],
        19: [(14, "tom_hi", 0.62), (15, "tom_mid", 0.68)],
        23: [(8, "snare", 0.42), (9, "snare", 0.46), (10, "snare", 0.5), (11, "snare", 0.54),
             (12, "tom_hi", 0.72), (13, "tom_mid", 0.8), (14, "tom_lo", 0.88), (15, "snare", 0.86)],
    }
    for b in range(24):
        section = "B" if 8 <= b < 16 else ("A2" if b >= 16 else "A")
        for step, vel in ((4, 0.96), (12, 1.0)):
            t = song.bar(b, step) + human(rng, 0.0012)
            if section == "B":
                snare(t, vel * rng.uniform(0.94, 1.0), clap=True, clap_mix=0.36, tone_tau=0.07)
            else:
                snare(t, vel * rng.uniform(0.94, 1.0), bright=0.84 if section == "A2" else 0.78)
        if b not in FILLS:
            for step, vel in ((7, 0.2), (15, 0.18), (10, 0.16), (2, 0.14)):
                if rng.random() < 0.44:
                    snare(song.bar(b, step) + human(rng, 0.0025), vel * rng.uniform(0.8, 1.15),
                          bright=0.58, noise_tau=0.065, tone_tau=0.038, clap=False, clap_mix=0.0)
        for step, kind, vel in FILLS.get(b, []):
            tt = song.bar(b, step) + human(rng, 0.0014)
            if kind == "snare":
                snare(tt, vel * rng.uniform(0.93, 1.0), bright=0.78, noise_tau=0.08, tone_tau=0.045,
                      clap=False, clap_mix=0.0)
            elif kind == "tom_hi":
                song.add("perc", synth_tom(npr, tune=139.0, length=0.28, decay=0.12), tt, gain=vel * 0.84, pan=0.22, rev=0.14)
            elif kind == "tom_mid":
                song.add("perc", synth_tom(npr, tune=110.0, length=0.32, decay=0.145), tt, gain=vel * 0.88, pan=-0.04, rev=0.14)
            else:
                song.add("perc", synth_tom(npr, tune=84.0, length=0.38, decay=0.175), tt, gain=vel * 0.94, pan=-0.24, rev=0.14)
        # driving 16th hats with a heavier accent pattern
        for step in range(16):
            if section == "A" and step % 2 == 1 and rng.random() < 0.10:
                continue
            vel = 0.68 if step % 4 == 0 else (0.5 if step % 2 == 0 else 0.36)
            if section == "A2":
                vel *= 1.08
            hat(song.bar(b, step) + human(rng, 0.002), vel * rng.uniform(0.85, 1.08) * 0.9,
                decay=0.03 if step % 4 == 0 else 0.023)
        if section != "A":
            for step in (2, 6, 10, 14):
                song.add("hats", synth_hat(npr, length=0.22, decay=0.09, lo=6000.0, hi=13500.0,
                                           metallic=0.38), song.bar(b, step) + human(rng, 0.0015),
                         gain=0.46 * rng.uniform(0.88, 1.05), pan=0.22, rev=0.14)
        if section == "B":
            for step in (0, 4, 8, 12):
                song.add("hats", synth_ride(npr, length=0.42, decay=0.15), song.bar(b, step) + human(rng, 0.002),
                         gain=0.36 * rng.uniform(0.85, 1.05), pan=0.3, rev=0.16)
        # fewer shaker, more tambourine/tom drive
        for step in range(0, 16, 2):
            song.add("perc", synth_shaker(npr, length=0.09, decay=0.034), song.bar(b, step) + human(rng, 0.003),
                     gain=0.36 * rng.uniform(0.85, 1.1), pan=-0.32, rev=0.08)
        if section != "A":
            for step in (4, 12):
                song.add("perc", synth_tambourine(npr, length=0.14, decay=0.055),
                         song.bar(b, step) + human(rng, 0.002), gain=0.46 * rng.uniform(0.9, 1.05),
                         pan=0.3, rev=0.14)
        # extra tom pickups every other bar for weight
        if b % 2 == 1 and b not in FILLS:
            for step, tune, vel, pan in ((14, 110.0, 0.55, -0.1), (15, 84.0, 0.62, -0.2)):
                song.add("perc", synth_tom(npr, tune=tune, length=0.32, decay=0.15),
                         song.bar(b, step) + human(rng, 0.0015), gain=vel * 0.8, pan=pan, rev=0.16)
        else:
            for step in (7, 15):
                if b not in FILLS and rng.random() < 0.45:
                    song.add("perc", synth_rim(npr, length=0.07), song.bar(b, step) + human(rng, 0.002),
                             gain=0.4 * rng.uniform(0.8, 1.05), pan=0.28, rev=0.16)

    for b, g in ((0, 0.78), (8, 0.82), (16, 0.8)):
        song.add("crash", synth_crash(npr, length=1.9, decay=0.52, lo=2800.0, hi=13000.0, metallic=0.62),
                 song.bar(b, 0) + 0.002, gain=g * 0.58, rev=0.34)
        song.add("perc", synth_anvil(npr, base=349.2, length=0.9, decay=0.24),
                 song.bar(b, 0), gain=0.62, pan=-0.12, rev=0.34)
    for b, g in ((4, 0.55), (12, 0.58), (20, 0.6)):
        song.add("perc", synth_anvil(npr, base=349.2 * 1.5, length=0.7, decay=0.18),
                 song.bar(b, 0), gain=g * 0.6, pan=0.18, rev=0.3)
    reverse_swell(song, npr, song.t(8 * 16), dur=1.0, gain=0.12, rev=0.3)
    riser(song, npr, song.t(8 * 16), dur=1.4, f0=350.0, f1=6500.0, gain=0.11, rev=0.3)
    reverse_swell(song, npr, song.t(16 * 16), dur=1.0, gain=0.12, rev=0.3)
    riser(song, npr, song.t(16 * 16), dur=1.4, f0=400.0, f1=7500.0, gain=0.11, rev=0.3)
    reverse_swell(song, npr, song.loop_s, dur=1.0, gain=0.13, rev=0.3)
    riser(song, npr, song.loop_s, dur=1.1, f0=450.0, f1=8000.0, gain=0.12, rev=0.3)
    for b, g in ((0, 0.7), (8, 0.5), (16, 0.55)):
        song.add("fx", synth_impact(npr, length=0.75, tune=43.65, drive=2.4), song.bar(b, 0), gain=g * 0.6, rev=0.2)
    downlifter(song, npr, song.bar(8, 0), dur=0.85, f0=7000.0, f1=450.0, gain=0.1, rev=0.3)
    downlifter(song, npr, song.bar(16, 0), dur=0.85, f0=7000.0, f1=450.0, gain=0.1, rev=0.3)

    # ---------------- distorted bass (two stacked layers + clean sub) ----------------
    sub_kw = dict(attack=0.006, release=0.055, decay=0.4, sustain=0.85, drive=1.45, harm2=0.16, harm3=0.05)
    mid_kw = dict(fc_base=330.0, fc_peak=2100.0, fc_tau=0.045, q=1.25, kind="saw", drive=3.4,
                  release=0.045, decay=0.28, sustain=0.72, attack=0.003, max_harm=44)
    mid_kw2 = dict(fc_base=240.0, fc_peak=1500.0, fc_tau=0.05, q=1.15, kind="square", duty=0.5,
                   drive=2.2, release=0.045, decay=0.26, sustain=0.68, attack=0.003, max_harm=36)
    for b in range(24):
        nxt = song_chord_root(chords, b, C)
        root = note(C[chords[b]]["root"])
        q = C[chords[b]]["q"]
        passing = C[chords[b]]["p"]
        if 8 <= b < 14:
            pat = _boss_pat(passing, "b")
        elif b == 14:
            pat = _boss_pat(passing, "b")
        elif b == 15:
            pat = approach(_boss_pat(passing, "b"), vel=0.86, subvel=0.84)
        elif b >= 16:
            pat = _boss_pat(passing, "c") if b % 2 == 0 else _boss_pat(passing, "a")
        else:
            pat = _boss_pat(passing, "a") if b % 2 == 0 else _boss_pat(passing, "a")
        if b not in (14, 15) and chords[b] != chords[(b + 1) % 24]:
            pat = approach(pat, vel=0.86, subvel=0.84)
        play_bass_line(song, npr, b, root, q, pat, sub_kw=sub_kw, mid_kw=mid_kw, next_root=nxt)
        play_bass_line(song, npr, b, root, q, pat, sub_kw=sub_kw, mid_kw=mid_kw2, next_root=nxt,
                       sub=False, mid_gain=0.42)

    # ---------------- power-chord riff (guitar-ish chug) ----------------
    def riff_bar(b):
        root = note(C[chords[b]]["root"])
        section = "B" if 8 <= b < 16 else ("A2" if b >= 16 else "A")
        if section == "A" and b < 4:
            return  # let the groove establish before the riff enters
        steps = [0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14, 15]
        vels = [1.0, 0.72, 0.86, 1.0, 0.72, 0.82, 1.0, 0.72, 0.86, 1.0, 0.72, 0.86, 0.8]
        if section == "B":
            vels = [1.0, 0.74, 0.88, 1.0, 0.74, 0.84, 1.0, 0.74, 0.88, 1.0, 0.74, 0.88, 0.82]
        for step, vel in zip(steps, vels):
            tt = song.bar(b, step) + human(rng, 0.0018)
            dur = 0.8 * song.step_s
            for semis, pan, g in ((0, -0.22, 0.5), (7, 0.22, 0.34), (12, 0.0, 0.22)):
                bass_mid(song, npr, tt, root + semis, dur, vel * rng.uniform(0.92, 1.04),
                         gain=g, pan=pan, rev=0.09, stem="riff", octave=1,
                         fc_base=360.0, fc_peak=1750.0, fc_tau=0.05, q=1.15, kind="saw",
                         drive=2.5, release=0.035, decay=0.17, sustain=0.58, attack=0.004,
                         max_harm=40)

    for b in range(24):
        riff_bar(b)

    # ---------------- pads / dark strings ----------------
    for start, nb, name in chords_by_bar(chords):
        ch = C[name]
        dur = nb * song.bar_s - 0.05
        t = song.bar(start)
        sec_b = 8 <= start < 16
        fc = 900.0 if not sec_b else 1150.0
        gain = 0.95 if sec_b else 0.85
        pad_chord(song, npr, t, dur, [note(n) for n in ch["pad"]], gain=gain, fc=fc, q=0.85,
                  attack=0.14, release=0.32, detune=10.0, voices=3, wave="saw", rev=0.26,
                  spread=0.68, tremolo=0.16, trem_rate=0.26)
        pad_chord(song, npr, t, dur, [note(n) + 12 for n in ch["comp"][:3]], gain=0.4, fc=2050.0,
                  q=0.72, attack=0.3, release=0.45, detune=7.0, voices=2, wave="saw",
                  rev=0.36, spread=0.82, stem="pad_high")

    # ---------------- brass / organ downbeat stabs ----------------
    def brass_hit(bar, step, semis_list, vel, dur_steps=2.0):
        root = note(C[chords[bar]]["root"])
        t0 = song.bar(bar, step)
        for semis, g, pan in semis_list:
            tt = t0 + human(rng, 0.003)
            bass_mid(song, npr, tt, root + semis, dur_steps * song.step_s * 0.85, vel * rng.uniform(0.94, 1.04),
                     gain=g, pan=pan, rev=0.16, stem="brass", octave=1,
                     fc_base=520.0, fc_peak=2300.0, fc_tau=0.09, q=1.2, kind="saw",
                     drive=2.0, release=0.09, decay=0.4, sustain=0.55, attack=0.008, max_harm=40)

    for b, vel in ((0, 0.9), (4, 0.8), (8, 0.95), (12, 0.85), (16, 0.95), (20, 0.85)):
        brass_hit(b, 0, ((0, 0.6, -0.25), (7, 0.42, 0.25), (12, 0.32, 0.0)), vel, 2.4)

    # ---------------- lead ----------------
    for bar, step, nm, dur_steps, vel in BOSS_MELODY:
        tt = song.bar(bar, step) + human(rng, 0.0022)
        dur = dur_steps * song.step_s * 0.9
        lead_note(song, npr, tt, dur, note(nm), vel=vel * rng.uniform(0.94, 1.03),
                  gain=1.0, pan=0.06, rev=0.14, dly=0.22, kind="saw", fc=1600.0,
                  fc_peak=3400.0, fc_tau=0.11, q=1.3, drive=1.75, vib_rate=5.8,
                  vib_depth=0.006, sustain=0.72, decay=0.36)
        lead_note(song, npr, tt, dur, note(nm), vel=vel * 0.55, gain=0.45, pan=-0.1,
                  rev=0.1, dly=0.14, kind="square", fc=1100.0, fc_peak=2200.0,
                  fc_tau=0.1, q=1.0, drive=1.2, vib_rate=5.8, vib_depth=0.006,
                  sustain=0.7, decay=0.36, octave=-1)

    # ---------------- sidechain + mix ----------------
    for stem in ("sub", "bass_mid"):
        apply_sidechain(song, stem, 0.5, 0.115)
    for stem, depth, rel in (("riff", 0.34, 0.12), ("brass", 0.36, 0.12), ("pad", 0.36, 0.13),
                             ("pad_high", 0.32, 0.13), ("lead", 0.1, 0.1)):
        apply_sidechain(song, stem, depth, rel)
    song.stem_gain_db.update({
        "kick": -9.0, "snare": -5.5, "hats": 0.0, "perc": -4.5, "crash": -6.5,
        "sub": -5.2, "bass_mid": -10.0, "riff": -4.0, "brass": -3.0,
        "pad": -7.5, "pad_high": -10.0, "lead": -5.5, "fx": -4.5,
    })
    ir = make_reverb_ir(npr, duration=2.2, decay=0.55, lo=190.0, hi=5400.0)
    return finish(song, out_name="boss", target_lufs=-14.0, rev_ir=ir, rev_gain_db=-4.0,
                  delay_sec=3.0 * song.step_s, delay_fb=0.34, delay_taps=5,
                  delay_gain_db=0.0, q=6, ceiling_db=-1.8, show_stems=show_stems,
                  title="The Guild's Due (Paw & Bone boss loop)",
                  comments="Original procedural synthesis; see scripts/make_music.py")


# ===========================================================================
# APPRAISER - "Sly Business" - 104 BPM, A minor jazz-funk, 24 bars = 55.38s
# ===========================================================================

APP_CH = {
    "Am9": dict(root="A1", q=(3, 7, 10), pad=["A2", "E3", "G3", "C4", "E4"], ep=["G3", "C4", "E4", "B4"]),
    "Dm9": dict(root="D2", q=(3, 7, 10), pad=["D3", "A3", "C4", "E4", "F4"], ep=["F3", "A3", "C4", "E4"]),
    "G13": dict(root="G1", q=(4, 7, 10), pad=["G2", "D3", "F3", "B3", "E4"], ep=["F3", "B3", "E4", "A4"]),
    "Cmaj9": dict(root="C2", q=(4, 7, 11), pad=["C3", "G3", "B3", "D4", "E4"], ep=["G3", "B3", "D4", "E4"]),
    "Fmaj9": dict(root="F1", q=(4, 7, 11), pad=["F2", "C3", "E3", "A3", "C4"], ep=["A3", "C4", "E4", "G4"]),
    "Bm7b5": dict(root="B1", q=(3, 6, 10), pad=["B2", "F3", "A3", "D4"], ep=["A3", "C4", "D4", "F4"]),
    "E7#9": dict(root="E1", q=(4, 7, 10), pad=["E2", "B2", "D3", "G3", "B3"], ep=["G3", "D4", "E4", "G#4"]),
}

APP_BARS = [
    "Am9", "Dm9", "G13", "Cmaj9", "Fmaj9", "Bm7b5", "E7#9", "Am9",
    "Fmaj9", "Fmaj9", "Dm9", "Dm9", "E7#9", "E7#9", "Am9", "Am9",
    "Am9", "Dm9", "G13", "Cmaj9", "Fmaj9", "Bm7b5", "E7#9", "E7#9",
]

APP_PA1 = [
    (0, "1", 2.4, 1.0), (3, "1", 0.7, 0.55), (4, "8", 1.1, 0.88, {"slide": True}),
    (7, "5", 0.9, 0.74), (8, "1", 1.4, 0.92), (10, "7", 0.9, 0.84),
    (12, "8", 1.1, 0.86), (14, "5", 0.8, 0.72),
]
APP_PA2 = [
    (0, "1", 2.2, 1.0), (2, "1", 0.7, 0.55), (3, "8", 1.0, 0.86, {"slide": True}),
    (5, "5", 0.8, 0.74), (6, "7", 1.0, 0.82), (7, "8", 0.8, 0.82),
    (8, "1", 1.5, 0.94), (10, "3", 0.8, 0.80), (11, "4", 0.8, 0.76),
    (12, "5", 0.8, 0.84), (14, "8", 0.9, 0.86),
]
APP_PB = [
    (0, "1", 2.6, 1.0), (3, "5", 0.9, 0.78), (4, "8", 1.3, 0.88, {"slide": True}),
    (7, "7", 0.8, 0.78), (8, "1", 1.2, 0.90), (9, "3", 0.8, 0.82),
    (10, "5", 1.0, 0.86), (12, "7", 1.0, 0.86), (14, "8", 0.9, 0.86),
]

# Vibraphone melody for A and A' (bars 0-7 and 16-23).
APP_MELODY_A = [
    (0, 0, "E5", 3, 0.88), (0, 4, "G5", 2, 0.82), (0, 6, "A5", 4, 0.92), (0, 12, "G5", 2, 0.84), (0, 14, "E5", 2, 0.8),
    (1, 0, "F5", 3, 0.86), (1, 4, "A5", 2, 0.84), (1, 6, "C6", 4, 0.94), (1, 12, "A5", 2, 0.84), (1, 14, "F5", 2, 0.8),
    (2, 0, "D5", 3, 0.86), (2, 4, "F5", 2, 0.82), (2, 6, "A5", 4, 0.92), (2, 12, "F5", 2, 0.84), (2, 14, "D5", 2, 0.8),
    (3, 0, "E5", 3, 0.86), (3, 4, "G5", 2, 0.84), (3, 6, "B5", 4, 0.94), (3, 12, "G5", 2, 0.84), (3, 14, "E5", 2, 0.8),
    (4, 0, "C6", 3, 0.92), (4, 4, "A5", 2, 0.84), (4, 6, "G5", 4, 0.88), (4, 10, "E5", 2, 0.8), (4, 12, "G5", 2, 0.84), (4, 14, "A5", 2, 0.86),
    (5, 0, "F5", 3, 0.86), (5, 4, "A5", 2, 0.84), (5, 6, "D6", 3, 0.94), (5, 10, "A5", 2, 0.84), (5, 12, "F5", 2, 0.82), (5, 14, "D5", 2, 0.8),
    (6, 0, "E5", 3, 0.88), (6, 4, "G#5", 2, 0.86), (6, 6, "B5", 4, 0.94), (6, 12, "G5", 2, 0.86), (6, 14, "E5", 2, 0.82),
    (7, 0, "A5", 4, 0.92), (7, 6, "E5", 2, 0.82), (7, 8, "G5", 2, 0.84), (7, 10, "A5", 2, 0.86), (7, 12, "C6", 2, 0.9), (7, 14, "B5", 2, 0.86),
]

# Muted-brass lead for B (bars 8-15).
APP_MELODY_B = [
    (8, 0, "A4", 4, 0.86), (8, 6, "C5", 2, 0.8), (8, 8, "E5", 3, 0.9), (8, 12, "G5", 2, 0.84), (8, 14, "E5", 2, 0.8),
    (9, 0, "C5", 4, 0.84), (9, 6, "A4", 2, 0.78), (9, 8, "C5", 4, 0.86), (9, 14, "E5", 2, 0.82),
    (10, 0, "D5", 3, 0.88), (10, 4, "F5", 2, 0.84), (10, 6, "A5", 4, 0.92), (10, 12, "F5", 2, 0.84), (10, 14, "E5", 2, 0.82),
    (11, 0, "D5", 4, 0.86), (11, 6, "E5", 2, 0.8), (11, 8, "F5", 4, 0.88), (11, 12, "D5", 2, 0.82), (11, 14, "C5", 2, 0.8),
    (12, 0, "B4", 3, 0.86), (12, 4, "D5", 2, 0.82), (12, 6, "G#5", 4, 0.92), (12, 12, "E5", 2, 0.84), (12, 14, "D5", 2, 0.8),
    (13, 0, "G5", 3, 0.9), (13, 4, "E5", 2, 0.82), (13, 6, "D5", 4, 0.86), (13, 12, "G5", 2, 0.84), (13, 14, "E5", 2, 0.82),
    (14, 0, "A4", 4, 0.86), (14, 6, "C5", 2, 0.8), (14, 8, "E5", 4, 0.9), (14, 12, "G5", 2, 0.86), (14, 14, "A5", 2, 0.88),
    (15, 0, "E5", 4, 0.86), (15, 6, "G5", 2, 0.82), (15, 8, "A5", 4, 0.92), (15, 12, "G5", 2, 0.84), (15, 14, "E5", 2, 0.82),
]


def render_appraiser(show_stems: bool = False) -> dict:
    song = Song("appraiser", 104.0, 24, tail=7.0, swing16=0.58, seed=0xA991, target_lufs=-14.0)
    song.meta["key"] = "A minor jazz-funk (ii-V circle, 13th / #9 colours)"
    rng = song.rng
    npr = song.np
    chords = APP_BARS
    C = APP_CH

    def kick(t, vel, tune=51.0, length=0.40, **kw):
        params = dict(tune=tune, length=length, pitch_sweep=3.3, pitch_tau=0.038,
                      amp_tau=0.15, click=0.24, drive=1.65)
        params.update(kw)
        song.add("kick", synth_kick(npr, **params), t, gain=vel)
        song.kicks.append(t)

    def snare(t, vel, **kw):
        params = dict(tone=190.0, length=0.28, tone_tau=0.055, noise_tau=0.105,
                      bright=0.64, drive=1.35, clap=False, clap_mix=0.0)
        params.update(kw)
        song.add("snare", synth_snare(npr, **params), t, gain=vel)

    def hat(t, vel, decay=0.028, length=0.07, pan=-0.14):
        song.add("hats", synth_hat(npr, length=length, decay=decay, lo=6000.0, hi=13500.0,
                                   metallic=0.24), t, gain=vel, pan=pan)

    # ---------------- drums (shuffled lounge break) ----------------
    K_A = [(0, 1.0), (6, 0.68), (10, 0.74)]
    K_A2 = [(0, 1.0), (6, 0.68), (10, 0.74), (14, 0.45)]
    K_B = [(0, 1.0), (4, 0.5), (6, 0.74), (10, 0.78), (14, 0.5)]
    K_AP = [(0, 1.0), (3, 0.5), (6, 0.7), (10, 0.8), (14, 0.52)]
    FILL_BARS = {7, 15, 23}
    kicks_for_bar = {}
    for b in range(24):
        if b == 7:
            kicks_for_bar[b] = [(0, 1.0), (6, 0.66), (10, 0.72)]
        elif b == 15:
            kicks_for_bar[b] = [(0, 1.0), (6, 0.68), (10, 0.74)]
        elif b == 23:
            kicks_for_bar[b] = [(0, 1.0), (6, 0.68), (10, 0.74)]
        elif b < 8:
            kicks_for_bar[b] = K_A if b % 2 == 0 else K_A2
        elif b < 16:
            kicks_for_bar[b] = K_B if b < 14 else K_A2
        else:
            kicks_for_bar[b] = K_AP if b % 2 == 0 else K_A2
    for b in range(24):
        for step, vel in kicks_for_bar[b]:
            t = song.bar(b, step) + human(rng, 0.0008)
            kick(t, vel * rng.uniform(0.94, 1.0), tune=51.0 + rng.uniform(-0.5, 0.5))

    FILLS = {
        7: [(12, "rim", 0.42), (13, "snare", 0.42), (14, "snare", 0.46), (15, "tom_mid", 0.62)],
        15: [(12, "snare", 0.44), (13, "tom_hi", 0.56), (14, "tom_mid", 0.64), (15, "snare", 0.62)],
        23: [(10, "snare", 0.34), (11, "snare", 0.38), (12, "tom_hi", 0.58), (13, "tom_mid", 0.64),
             (14, "tom_lo", 0.7), (15, "snare", 0.7)],
    }
    for b in range(24):
        section = "B" if 8 <= b < 16 else ("A2" if b >= 16 else "A")
        for step, vel in ((4, 0.9), (12, 0.95)):
            t = song.bar(b, step) + human(rng, 0.0018)
            if section == "A2":
                snare(t, vel * rng.uniform(0.93, 1.0), clap=True, clap_mix=0.3, bright=0.68)
            elif section == "B":
                snare(t, vel * rng.uniform(0.93, 1.0), bright=0.58, tone=186.0)
            else:
                snare(t, vel * rng.uniform(0.93, 1.0), bright=0.62)
        # light rimshot/snap doubling on the backbeat in the lounge sections
        if section in ("B", "A2") and b not in FILLS:
            for step in (4, 12):
                if rng.random() < 0.65:
                    song.add("perc", synth_rim(npr, length=0.07), song.bar(b, step) + human(rng, 0.003),
                             gain=0.38 * rng.uniform(0.85, 1.05), pan=0.24, rev=0.2)
        if b not in FILLS:
            for step, vel in ((7, 0.24), (15, 0.22), (9, 0.16)):
                if rng.random() < 0.55:
                    snare(song.bar(b, step) + human(rng, 0.003), vel * rng.uniform(0.8, 1.2),
                          bright=0.5, noise_tau=0.07, tone_tau=0.04)
        for step, kind, vel in FILLS.get(b, []):
            tt = song.bar(b, step) + human(rng, 0.0018)
            if kind == "snare":
                snare(tt, vel * rng.uniform(0.93, 1.0), bright=0.66, noise_tau=0.08, tone_tau=0.045)
            elif kind == "rim":
                song.add("perc", synth_rim(npr, length=0.075), tt, gain=vel * 0.8, pan=0.24, rev=0.22)
            elif kind == "tom_hi":
                song.add("perc", synth_tom(npr, tune=150.0, length=0.27, decay=0.12), tt, gain=vel * 0.76, pan=0.2, rev=0.18)
            elif kind == "tom_mid":
                song.add("perc", synth_tom(npr, tune=118.0, length=0.31, decay=0.14), tt, gain=vel * 0.82, pan=-0.04, rev=0.18)
            else:
                song.add("perc", synth_tom(npr, tune=90.0, length=0.37, decay=0.17), tt, gain=vel * 0.86, pan=-0.22, rev=0.18)
        # shuffled 16th hats
        for step in range(16):
            if section == "A" and step % 2 == 1 and rng.random() < 0.14:
                continue
            vel = 0.58 if step % 4 == 0 else (0.44 if step % 2 == 0 else 0.32)
            if section == "A2":
                vel *= 1.06
            hat(song.bar(b, step) + human(rng, 0.003), vel * rng.uniform(0.82, 1.1) * 0.88,
                decay=0.032 if step % 4 == 0 else 0.026)
        if section != "A":
            for step in (2, 6, 10, 14):
                if rng.random() < 0.8:
                    song.add("hats", synth_hat(npr, length=0.2, decay=0.085, lo=5900.0, hi=13000.0,
                                               metallic=0.3), song.bar(b, step) + human(rng, 0.0018),
                             gain=0.4 * rng.uniform(0.85, 1.05), pan=0.22, rev=0.16)
        if section == "B":
            for step in (0, 2, 4, 6, 8, 10, 12, 14):
                song.add("hats", synth_ride(npr, length=0.45, decay=0.16), song.bar(b, step) + human(rng, 0.0025),
                         gain=0.36 * rng.uniform(0.82, 1.05), pan=0.3, rev=0.2)
        # shaker swings with the 16ths
        for step in range(16):
            vel = 0.22 + (0.14 if step % 4 == 2 else 0.0) + (0.05 if step % 2 == 0 else 0.0)
            song.add("perc", synth_shaker(npr, length=0.09, decay=0.036), song.bar(b, step) + human(rng, 0.0035),
                     gain=vel * rng.uniform(0.82, 1.1) * 0.6, pan=-0.34, rev=0.1)
        if section == "A2":
            for step in (4, 12):
                song.add("perc", synth_tambourine(npr, length=0.14, decay=0.055),
                         song.bar(b, step) + human(rng, 0.002), gain=0.42 * rng.uniform(0.9, 1.05),
                         pan=0.3, rev=0.16)
        # hand-percussion pickup: soft conga-like toms on the offbeat in B / A'
        if section != "A" and b not in FILLS:
            for step, tune, vel, pan in ((3, 132.0, 0.36, -0.3), (11, 112.0, 0.4, 0.28)):
                if rng.random() < 0.6:
                    song.add("perc", synth_tom(npr, tune=tune, length=0.24, decay=0.09),
                             song.bar(b, step) + human(rng, 0.003), gain=vel * 0.62, pan=pan, rev=0.22)
    for b, g in ((0, 0.42), (8, 0.46), (16, 0.5)):
        song.add("crash", synth_crash(npr, length=1.6, decay=0.45, lo=3600.0, hi=14000.0, metallic=0.35),
                 song.bar(b, 0) + 0.002, gain=g * 0.5, rev=0.36)
    reverse_swell(song, npr, song.t(8 * 16), dur=1.4, gain=0.08, rev=0.35)
    riser(song, npr, song.t(8 * 16), dur=1.6, f0=350.0, f1=4200.0, gain=0.07, rev=0.35)
    reverse_swell(song, npr, song.t(16 * 16), dur=1.2, gain=0.08, rev=0.35)
    riser(song, npr, song.t(16 * 16), dur=1.4, f0=400.0, f1=4800.0, gain=0.075, rev=0.35)
    reverse_swell(song, npr, song.loop_s, dur=1.2, gain=0.085, rev=0.35)
    riser(song, npr, song.loop_s, dur=1.2, f0=450.0, f1=5000.0, gain=0.065, rev=0.35)
    for b, g in ((0, 0.4), (8, 0.28), (16, 0.32)):
        song.add("fx", synth_impact(npr, length=0.65, tune=43.65, drive=1.8), song.bar(b, 0), gain=g * 0.5, rev=0.2)

    # ---------------- slippery bass ----------------
    sub_kw = dict(attack=0.012, release=0.075, decay=0.7, sustain=0.84, drive=1.2, harm2=0.1, harm3=0.02)
    mid_kw = dict(fc_base=160.0, fc_peak=720.0, fc_tau=0.085, q=0.82, kind="saw", drive=1.34,
                  release=0.055, decay=0.55, sustain=0.8, attack=0.006, max_harm=32,
                  glide_time=0.05)
    for b in range(24):
        nxt = song_chord_root(chords, b, C)
        root = note(C[chords[b]]["root"])
        q = C[chords[b]]["q"]
        if 8 <= b < 16:
            pat = APP_PB if b % 2 == 0 else APP_PA2
        elif b >= 16:
            pat = APP_PA1 if b % 2 == 0 else APP_PA2
        else:
            pat = APP_PA1 if b % 2 == 0 else APP_PA2
        pat = approach(pat, vel=0.8, step=15, subvel=0.78, slide=(b % 2 == 1))
        play_bass_line(song, npr, b, root, q, pat, sub_kw=sub_kw, mid_kw=mid_kw, next_root=nxt)

    # ---------------- pads ----------------
    for start, nb, name in chords_by_bar(chords):
        ch = C[name]
        dur = nb * song.bar_s - 0.06
        t = song.bar(start)
        sec_b = 8 <= start < 16
        fc = 980.0 if sec_b else 880.0
        gain = 0.8 if sec_b else (0.76 if start >= 16 else 0.72)
        pad_chord(song, npr, t, dur, [note(n) for n in ch["pad"]], gain=gain, fc=fc, q=0.8,
                  attack=0.22, release=0.55, detune=7.0, voices=3, wave="saw", rev=0.3,
                  spread=0.6, tremolo=0.12, trem_rate=0.16)
        if sec_b:
            pad_chord(song, npr, t, dur, [note(n) + 12 for n in ch["ep"][:3]], gain=0.34, fc=2100.0,
                      q=0.72, attack=0.35, release=0.6, detune=5.0, voices=2, wave="saw",
                      rev=0.38, spread=0.8, stem="pad_high")

    # ---------------- Rhodes comping ----------------
    def ep_comp(bar, step, dur_steps, vel, chord_name):
        ch = C[chord_name]
        t0 = song.bar(bar, step)
        for j, nm in enumerate(ch["ep"]):
            tt = t0 + human(rng, 0.004) + j * 0.008
            pan = -0.32 + 0.64 * (j / max(1, len(ch["ep"]) - 1))
            ep_note(song, npr, tt, dur_steps * song.step_s * 0.92, note(nm), vel=vel * rng.uniform(0.9, 1.05),
                    pan=pan, rev=0.24, dly=0.08, bright=0.9, sustain=0.32, decay=1.5, index=1.75)

    for b in range(24):
        ch = chords[b]
        if 8 <= b < 16:
            ep_comp(b, 0, 14.5, 0.72, ch)
            if b % 2 == 1:
                ep_comp(b, 10, 4.5, 0.36, ch)
        elif b >= 16:
            ep_comp(b, 0, 5.5, 0.82, ch)
            ep_comp(b, 6, 3.0, 0.56, ch)
            ep_comp(b, 10, 4.0, 0.62, ch)
        else:
            if b % 2 == 0:
                ep_comp(b, 0, 6.0, 0.78, ch)
                ep_comp(b, 10, 4.0, 0.56, ch)
            else:
                ep_comp(b, 0, 5.0, 0.76, ch)
                ep_comp(b, 6, 2.5, 0.5, ch)
                ep_comp(b, 10, 4.5, 0.58, ch)
    bus_autopan(song, "ep", rate=4.6, depth=0.28)

    # ---------------- vibraphone lead (A and A') ----------------
    for offset, bars in ((0, range(0, 8)), (16, range(16, 24))):
        for bar, step, nm, dur_steps, vel in APP_MELODY_A:
            real_bar = bar + offset
            if real_bar not in bars:
                continue
            tt = song.bar(real_bar, step) + human(rng, 0.004)
            dur = dur_steps * song.step_s * 0.94
            bell_note(song, npr, tt, dur, note(nm), vel=vel * rng.uniform(0.93, 1.04),
                      pan=-0.12 if offset == 0 else 0.12, rev=0.26, dly=0.34, decay=0.62, bright=0.58)
            if dur_steps >= 4:
                ep_note(song, npr, tt, dur * 0.9, note(nm) - 12, vel=vel * 0.34, pan=0.14,
                        rev=0.22, dly=0.12, bright=0.78, sustain=0.32, decay=1.4, index=1.6)
    bus_autopan(song, "vibes", rate=4.4, depth=0.18)

    # ---------------- muted brass lead (B) ----------------
    prev_midi = None
    for bar, step, nm, dur_steps, vel in APP_MELODY_B:
        tt = song.bar(bar, step) + human(rng, 0.003)
        dur = dur_steps * song.step_s * 0.93
        m = note(nm)
        lead_note(song, npr, tt, dur, m, vel=vel * rng.uniform(0.94, 1.03),
                  gain=1.0, pan=0.08, rev=0.24, dly=0.2, kind="saw", fc=1250.0,
                  fc_peak=2500.0, fc_tau=0.16, q=1.05, drive=1.2, vib_rate=4.8,
                  vib_depth=0.0055, vib_delay=0.12, glide_from=prev_midi, glide_time=0.055,
                  attack=0.022, release=0.13, decay=0.6, sustain=0.72, stem="brass_lead")
        prev_midi = m

    # ---------------- sparkle arp + glock ----------------
    for b in range(8, 24):
        ch = C[chords[b]]
        notes = [note(n) for n in ch["ep"]]
        sec_b = b < 16
        if sec_b:
            steps = (0, 2, 4, 6, 8, 10, 12, 14)
            idxs = [0, 1, 2, 3, 2, 3, 1, 2]
            vels = [0.5, 0.34, 0.44, 0.34, 0.5, 0.36, 0.46, 0.36]
            g = 0.62
        else:
            steps = (0, 2, 4, 6, 8, 10, 12, 14)
            idxs = [0, 2, 1, 3, 2, 1, 3, 2]
            vels = [0.46, 0.32, 0.4, 0.3, 0.46, 0.32, 0.42, 0.32]
            g = 0.56
        for k, step in enumerate(steps):
            m = notes[idxs[k]] + 12
            bell_note(song, npr, song.bar(b, step) + human(rng, 0.004), 0.8 * song.step_s, m,
                      vel=vels[k] * rng.uniform(0.9, 1.06), gain=g, pan=(-0.4 if k % 2 else 0.4),
                      rev=0.34, dly=0.42, decay=0.35, bright=0.5, stem="arp")
    for b in (3, 7, 11, 15, 19, 23):
        ch = C[chords[b]]
        m = note(ch["ep"][2]) + 24
        bell_note(song, npr, song.bar(b, 14) + human(rng, 0.003), 1.5, m, vel=0.42,
                  gain=0.9, pan=(0.3 if b % 8 == 3 else -0.3), rev=0.42, dly=0.5,
                  decay=0.32, bright=0.62, stem="arp")

    # ---------------- dusty vinyl texture ----------------
    n = song.N
    tt = np.arange(n, dtype=np.float64) / SR
    dL = band_noise(n, npr, 260.0, 3400.0) * (0.62 + 0.38 * np.sin(TWO_PI * 0.1 * tt))
    dR = band_noise(n, npr, 260.0, 3400.0) * (0.62 + 0.38 * np.sin(TWO_PI * 0.12 * tt + 1.2))
    for _ in range(int(song.loop_s * 6.0)):
        pos = int(npr.integers(0, n - 2400))
        ln = int(npr.integers(50, 200))
        pop = npr.standard_normal(ln) * np.exp(-np.arange(ln) / (ln * 0.2))
        amp = float(npr.uniform(0.25, 0.8))
        dL[pos:pos + ln] += pop * amp * float(npr.uniform(0.5, 1.0))
        dR[pos:pos + ln] += pop * amp * float(npr.uniform(0.5, 1.0))
    song.add("dust", np.stack([dL, dR]) * 0.5, 0.0, gain=1.0)

    # ---------------- sidechain + mix ----------------
    for stem, depth, rel in (("sub", 0.26, 0.11), ("bass_mid", 0.24, 0.11), ("pad", 0.18, 0.14),
                             ("pad_high", 0.14, 0.14), ("ep", 0.13, 0.12), ("arp", 0.08, 0.1)):
        apply_sidechain(song, stem, depth, rel)
    song.stem_gain_db.update({
        "kick": -3.0, "snare": -2.5, "hats": 2.0, "perc": 1.0, "crash": 0.0,
        "sub": -6.0, "bass_mid": -7.5, "pad": -9.5, "pad_high": -9.0,
        "ep": -8.0, "vibes": -1.0, "brass_lead": -5.0, "arp": 2.0, "fx": 0.0, "dust": -30.0,
    })
    ir = make_reverb_ir(npr, duration=2.4, decay=0.66, lo=180.0, hi=5200.0)
    return finish(song, out_name="appraiser", target_lufs=-14.0, rev_ir=ir, rev_gain_db=-8.0,
                  delay_sec=3.0 * song.step_s, delay_fb=0.38, delay_taps=6,
                  delay_gain_db=0.0, q=6, ceiling_db=-1.8, show_stems=show_stems,
                  title="Sly Business (The Fence's camp theme)",
                  comments="Original procedural synthesis; see scripts/make_music.py")


TRACKS = {
    "title": render_title,
    "fight": render_fight,
    "boss": render_boss,
    "appraiser": render_appraiser,
}


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the Paw & Bone original soundtrack.")
    ap.add_argument("--only", action="append", choices=sorted(TRACKS), help="render only this track (repeatable)")
    ap.add_argument("--stems", action="store_true", help="print per-stem levels and limiter stats")
    args = ap.parse_args()
    names = args.only or list(TRACKS)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    metrics_path = QA_DIR / "music_metrics.json"
    existing = {}
    if metrics_path.exists():
        try:
            existing = json.loads(metrics_path.read_text())
        except Exception:
            existing = {}
    all_metrics = dict(existing.get("tracks", {})) if isinstance(existing, dict) else {}
    for name in names:
        print(f"[{name}] rendering ...")
        m = TRACKS[name](show_stems=args.stems)
        all_metrics[name] = m
    payload = {
        "generated_by": "scripts/make_music.py",
        "sample_rate": SR,
        "tracks": all_metrics,
    }
    metrics_path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"metrics -> {metrics_path}")


if __name__ == "__main__":
    main()
