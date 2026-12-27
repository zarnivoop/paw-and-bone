#!/usr/bin/env python3
"""Paw & Bone - original sound-effect generator (pure synthesis, no samples).

Writes 14 short, bass-forward 44.1 kHz stereo 16-bit WAV files into
web/assets/audio/:

    replacements: shoot, hit, pickup, shock, explosion, fireball, coin,
                  boss-roar, win
    additions:    wipe, ui-move, ui-confirm, ui-back, blessing

Every sound is layered from oscillators / shaped noise / synthetic room
reverb, mixed, high-passed, faded and normalised to -1.0 dBFS sample peak.
Deterministic (fixed seeds). Uses numpy + stdlib; no external audio libs.

Usage (from the repo root):

    python3 scripts/make_sfx.py                 # render all
    python3 scripts/make_sfx.py --only win      # render one (repeatable)
    python3 scripts/make_sfx.py --list          # list names

Metrics are written to art-research/audio/qa/sfx_metrics.json.
"""
from __future__ import annotations

import argparse
import json
import math
import random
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

_PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
       "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def hz(name: str) -> float:
    """Note name -> frequency (C4 = middle C)."""
    pc = name[:-1]
    octave = int(name[-1])
    midi = 12 * (octave + 1) + _PC[pc]
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def t_arr(n: int) -> np.ndarray:
    return np.arange(n, dtype=np.float64) / SR


def db_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


# ---------------------------------------------------------------------------
# Spectral filters / noise (same tiny toolkit as make_music.py)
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


def fft_apply(x: np.ndarray, gain_fn, pad: bool = True) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        return np.stack([fft_apply(x[0], gain_fn, pad), fft_apply(x[1], gain_fn, pad)])
    n = len(x)
    if n == 0:
        return x.copy()
    if pad:
        nfft = 1 << int(math.ceil(math.log2(n + SR // 4)))
        xp = np.zeros(nfft)
        xp[:n] = x
    else:
        nfft = n
        xp = x
    X = np.fft.rfft(xp)
    f = np.fft.rfftfreq(nfft, 1.0 / SR)
    X *= gain_fn(f)
    return np.fft.irfft(X, nfft)[:n]


def band_noise(n: int, rng: np.random.Generator, lo: float, hi: float, order: int = 2) -> np.ndarray:
    x = rng.standard_normal(n)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f = np.maximum(f, 1e-3)
    lp = 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
    hp = (f / lo) ** order / np.sqrt(1.0 + (f / lo) ** (2 * order))
    y = np.fft.irfft(np.fft.rfft(x) * lp * hp, n)
    return y / (math.sqrt(float(np.mean(y * y))) + 1e-12)


def stft_sweep_noise(rng, dur: float, f_start: float, f_end: float, *, q: float = 1.6,
                     kind: str = "band", attack: float = 0.01, release: float = 0.03,
                     stereo: bool = True, nfft: int = 1024) -> np.ndarray:
    n = int(dur * SR)
    t = t_arr(n)
    win = np.hanning(nfft + 1)[:-1]
    hop = nfft // 4
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    nfram = 1 + (n + nfft - 1) // hop

    def render(noise):
        xp = np.concatenate([np.zeros(nfft), noise, np.zeros(nfft)])
        out = np.zeros(len(xp))
        norm = np.zeros(len(xp))
        for i in range(nfram):
            s = i * hop
            frame = xp[s:s + nfft] * win
            tt = (s + nfft / 2 - nfft) / SR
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
    return y * env


def additive(freq, n: int, *, kind: str = "saw", fc=1000.0, q: float = 0.7071,
             duty: float = 0.5, phase0: float = 0.0, max_harm: int = 40) -> np.ndarray:
    """Band-limited additive oscillator with a resonant lowpass per harmonic."""
    if np.isscalar(freq):
        t = t_arr(n)
        phi = TWO_PI * float(freq) * t + phase0
        fmax = float(freq)
        f_arr = None
    else:
        f_arr = np.asarray(freq, dtype=np.float64)
        phi = phase0 + TWO_PI * np.cumsum(f_arr) / SR
        fmax = float(np.max(f_arr))
    fc_arr = None if np.isscalar(fc) else np.asarray(fc, dtype=np.float64)
    fc_max = float(fc) if np.isscalar(fc) else float(np.max(fc))
    kmax = min(max_harm, max(1, int(0.42 * SR / max(fmax, 15.0))))
    kmax = min(kmax, max(5, int(6.0 * fc_max / max(fmax, 15.0)) + 2))
    y = np.zeros(n)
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
        else:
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


def make_ir(rng, *, duration: float = 0.8, decay: float = 0.22, predelay: float = 0.008,
            lo: float = 160.0, hi: float = 5500.0) -> np.ndarray:
    n = int(duration * SR)
    t = t_arr(n)
    ir = np.zeros((2, n))
    for ch in range(2):
        nz = fft_apply(rng.standard_normal(n), lp_gain(hi), pad=False)
        ir[ch] = nz * np.exp(-t / decay)
    ir = fft_apply(ir, hp_gain(lo), pad=False)
    fi = int(0.003 * SR)
    ir[:, :fi] *= np.linspace(0, 1, fi)
    fo = int(0.04 * SR)
    ir[:, -fo:] *= np.linspace(1, 0, fo)
    ir /= np.sqrt(np.sum(ir * ir, axis=1, keepdims=True)) + 1e-12
    pd = int(predelay * SR)
    return np.concatenate([np.zeros((2, pd)), ir], axis=1)


def convolve(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    n = x.shape[1]
    nfft = 1 << int(math.ceil(math.log2(n + ir.shape[1])))
    out = np.zeros((2, n))
    for ch in range(2):
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch], nfft) * np.fft.rfft(ir[ch], nfft), nfft)[:n]
    return out


# ---------------------------------------------------------------------------
# SFX track helper
# ---------------------------------------------------------------------------

class Sfx:
    def __init__(self, name: str, dur: float, seed: int):
        self.name = name
        self.n = int(round(dur * SR))
        self.dur = self.n / SR
        self.rng = np.random.default_rng(seed)
        self.buf = np.zeros((2, self.n))
        self.send = np.zeros((2, self.n))
        self.notes = []

    def add(self, sig, *, t: float = 0.0, gain: float = 1.0, pan: float = 0.0, rev: float = 0.0):
        sig = np.asarray(sig, dtype=np.float64)
        if sig.ndim == 1:
            gl = math.cos((pan + 1.0) * math.pi / 4.0)
            gr = math.sin((pan + 1.0) * math.pi / 4.0)
            L = sig * gl
            R = sig * gr
        else:
            L, R = sig[0], sig[1]
            if pan > 0:
                L = L * (1.0 - pan)
            elif pan < 0:
                R = R * (1.0 + pan)
        i = int(round(t * SR))
        if i < 0:
            L, R = L[-i:], R[-i:]
            i = 0
        m = min(len(L), self.n - i)
        if m <= 0:
            return
        self.buf[0, i:i + m] += L[:m] * gain
        self.buf[1, i:i + m] += R[:m] * gain
        if rev:
            self.send[0, i:i + m] += L[:m] * gain * rev
            self.send[1, i:i + m] += R[:m] * gain * rev

    def reverb(self, ir: np.ndarray, wet: float = 0.35):
        self.buf += convolve(self.send, ir) * wet

    def finish(self, *, peak_db: float = -1.0, hp: float = 27.0, fade_in: float = 0.0008,
               fade_out: float = 0.02, lp: float | None = None, drive: float | None = None,
               trim_to: float | None = None) -> np.ndarray:
        x = self.buf.copy()
        if hp:
            x = fft_apply(x, hp_gain(hp), pad=True)
        if lp:
            x = fft_apply(x, lp_gain(lp), pad=True)
        x -= x.mean(axis=1, keepdims=True)
        for ch in range(2):
            m = np.max(np.abs(x[ch]))
            if m > 0:
                x[ch] /= m
        if drive:
            x = np.tanh(x * drive) / math.tanh(drive)
        n = x.shape[1]
        if trim_to is not None:
            n_new = min(n, int(round(trim_to * SR)))
            x = x[:, :n_new]
            n = n_new
        nfi = max(1, int(round(fade_in * SR)))
        x[:, :nfi] *= np.linspace(0.0, 1.0, nfi) ** 1.0
        nfo = max(1, int(round(fade_out * SR)))
        x[:, -nfo:] *= np.linspace(1.0, 0.0, nfo) ** 2
        x[:, -1] = 0.0
        pk = float(np.max(np.abs(x))) + 1e-12
        x = x * (db_lin(peak_db) / pk)
        self.buf = x
        return x


def _env(n: int, attack: float, decay: float, *, power: float = 1.0) -> np.ndarray:
    t = t_arr(n)
    e = np.clip(t / max(attack, 1e-6), 0.0, 1.0) ** power
    return e * np.exp(-np.maximum(t - attack, 0.0) / decay)


def _swell(n: int, attack: float, release: float, *, power: float = 1.0) -> np.ndarray:
    t = t_arr(n)
    dur = n / SR
    e = np.clip(t / max(attack, 1e-6), 0.0, 1.0) ** power
    r = np.clip((dur - t) / max(release, 1e-6), 0.0, 1.0)
    return e * (0.5 - 0.5 * np.cos(math.pi * r))


def _sine_sweep(f0: float, f1: float, n: int, *, tau: float = 0.05, decay: float = 0.15,
                attack: float = 0.0015, harm2: float = 0.0, harm3: float = 0.0,
                wobble_hz: float = 0.0, wobble_amt: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    t = t_arr(n)
    f = f1 + (f0 - f1) * np.exp(-t / tau)
    if wobble_hz:
        f = f * (1.0 + wobble_amt * np.sin(TWO_PI * wobble_hz * t))
    ph = TWO_PI * np.cumsum(f) / SR
    y = np.sin(ph) + harm2 * np.sin(2.0 * ph) + harm3 * np.sin(3.0 * ph)
    env = np.clip(t / attack, 0.0, 1.0) * np.exp(-t / decay)
    return y * env, f


def _tone(note_name: str, dur: float, *, kind: str = "saw", fc: float = 2500.0, q: float = 0.9,
          duty: float = 0.5, attack: float = 0.004, decay: float = 0.18, sustain: float = 0.0,
          release: float = 0.04, drive: float = 1.0, fade_pow: float = 1.0) -> np.ndarray:
    f = hz(note_name)
    n = int((dur + release) * SR)
    t = t_arr(n)
    y = additive(f, n, kind=kind, fc=fc, q=q, duty=duty, max_harm=40, phase0=0.0)
    env = np.clip(t / attack, 0.0, 1.0)
    if decay > 0:
        env *= sustain + (1.0 - sustain) * np.exp(-np.maximum(t - attack, 0.0) / decay)
    r = np.clip((dur + release - t) / release, 0.0, 1.0)
    env *= (0.5 - 0.5 * np.cos(math.pi * r)) ** fade_pow
    y *= env
    if drive != 1.0:
        y = np.tanh(y * drive) / math.tanh(drive)
    return y


def _pluck(note_name: str, dur: float, *, fc: float = 3200.0, decay: float = 0.12,
           amp: float = 1.0, pan: float = 0.0, rev: float = 0.25, dly: float = 0.0,
           kind: str = "triangle", octave: int = 0, attack: float = 0.003,
           release: float = 0.06, drive: float = 1.05) -> np.ndarray:
    """Envelope-only pluck helper usable with Sfx.add."""
    f = hz(note_name) * (2.0 ** octave)
    n = int((dur + release) * SR)
    t = t_arr(n)
    fc_t = max(140.0, fc - 500.0) + 500.0 * np.exp(-t / 0.035)
    y = additive(f, n, kind=kind, fc=fc_t, q=1.1, max_harm=32)
    env = np.clip(t / attack, 0.0, 1.0) * np.exp(-np.maximum(t - attack, 0.0) / decay)
    r = np.clip((dur + release - t) / release, 0.0, 1.0)
    env *= 0.5 - 0.5 * np.cos(math.pi * r)
    y = np.tanh(y * env * 1.2 * amp) / 1.2
    if drive != 1.05:
        y = np.tanh(y * drive) / math.tanh(drive)
    return y


def _bell(note_name: str, dur: float, *, decay: float = 0.4, bright: float = 0.5,
          octave: int = 0, attack: float = 0.002, release: float = 0.08) -> np.ndarray:
    f = hz(note_name) * (2.0 ** octave)
    n = int((dur + release) * SR)
    t = t_arr(n)
    y = np.zeros(n)
    rng = np.random.default_rng(7)
    for ratio, amp, dec in ((1.0, 1.0, 1.0), (2.0, 0.26, 0.55), (4.02, 0.3 * bright, 0.32),
                            (6.3, 0.1 * bright, 0.2), (9.1, 0.06 * bright, 0.13)):
        y += amp * np.sin(TWO_PI * f * ratio * t + rng.uniform(0, TWO_PI)) * np.exp(-t / (decay * dec))
    env = np.clip(t / attack, 0.0, 1.0)
    r = np.clip((dur + release - t) / release, 0.0, 1.0)
    env *= 0.5 - 0.5 * np.cos(math.pi * r)
    return y * env


def _kick(n: int, *, tune: float = 52.0, f0_ratio: float = 3.2, pitch_tau: float = 0.03,
          amp_tau: float = 0.14, click: float = 0.28, drive: float = 1.8,
          rng: np.random.Generator | None = None) -> np.ndarray:
    t = t_arr(n)
    f = tune * (1.0 + (f0_ratio - 1.0) * np.exp(-t / pitch_tau))
    ph = TWO_PI * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / amp_tau) * np.clip(t / 0.001, 0.0, 1.0)
    y += 0.16 * np.sin(2.0 * ph) * np.exp(-t / (amp_tau * 0.7))
    if click > 0 and rng is not None:
        y += band_noise(n, rng, 1500.0, 6500.0) * np.exp(-t / 0.004) * click
    y = np.tanh(y * drive) / math.tanh(drive)
    return y * np.clip((n / SR - t) / 0.02, 0.0, 1.0)


# ===========================================================================
# Individual sound effects
# ===========================================================================

def sfx_shoot() -> np.ndarray:
    """Tight, dry-ish bassy shot: sub thump + short pulse 'pew' + click + air."""
    s = Sfx("shoot", 0.17, seed=101)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # sub body 165 -> 68 Hz
    sub, _ = _sine_sweep(165.0, 68.0, n, tau=0.022, decay=0.042, attack=0.0012, harm2=0.16, harm3=0.04)
    sub = np.tanh(sub * 1.8) / 1.8
    s.add(sub, gain=0.62)
    # short mid 'pew' (pulse sweep down)
    n2 = int(0.085 * SR)
    t2 = t_arr(n2)
    f2 = 175.0 + (440.0 - 175.0) * np.exp(-t2 / 0.028)
    fc2 = 480.0 + 1700.0 * np.exp(-t2 / 0.02)
    pew = additive(f2, n2, kind="pulse", duty=0.36, fc=fc2, q=1.15, max_harm=24)
    pew *= np.exp(-t2 / 0.036) * np.clip(t2 / 0.001, 0.0, 1.0) * np.clip((0.085 - t2) / 0.012, 0.0, 1.0)
    pew = np.tanh(pew * 1.6) / 1.6
    s.add(pew, gain=0.66)
    # click transient
    click = band_noise(n, rng, 2400.0, 7000.0) * np.exp(-t / 0.0032) * np.clip(t / 0.0004, 0.0, 1.0)
    s.add(click, gain=0.3)
    s.add(np.sin(TWO_PI * 1850.0 * t) * np.exp(-t / 0.0022), gain=0.2)
    # air puff, slightly wide
    for pan in (-0.32, 0.32):
        air = band_noise(n, rng, 650.0, 3000.0) * np.exp(-t / 0.028) * np.clip(t / 0.004, 0.0, 1.0)
        s.add(air, gain=0.16, pan=pan)
    return s.finish(hp=34.0, fade_out=0.012, drive=1.15)


def sfx_hit() -> np.ndarray:
    """Weighty low-mid hurt thud with a short crunch; mono-safe low end."""
    s = Sfx("hit", 0.30, seed=102)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    sub, _ = _sine_sweep(160.0, 60.0, n, tau=0.038, decay=0.082, attack=0.0015,
                         harm2=0.24, harm3=0.08)
    sub = np.tanh(sub * 2.1) / 2.1
    s.add(sub, gain=0.78)
    # low-mid knock
    knock = band_noise(n, rng, 85.0, 430.0) * _env(n, 0.0015, 0.042)
    s.add(knock, gain=0.62)
    # mid body: triangle drop 230 -> 112
    n2 = int(0.2 * SR)
    t2 = t_arr(n2)
    f2 = 112.0 + (235.0 - 112.0) * np.exp(-t2 / 0.028)
    mid = additive(f2, n2, kind="triangle", fc=1000.0, q=0.8, max_harm=16)
    mid *= np.exp(-t2 / 0.052) * np.clip(t2 / 0.001, 0.0, 1.0) * np.clip((0.2 - t2) / 0.02, 0.0, 1.0)
    s.add(np.tanh(mid * 1.5) / 1.5, gain=0.68)
    # crunch transient
    crunch = band_noise(n, rng, 900.0, 3800.0) * np.exp(-t / 0.022) * np.clip(t / 0.001, 0.0, 1.0)
    s.add(crunch, gain=0.55)
    # small room
    ir = make_ir(rng, duration=0.4, decay=0.1, lo=240.0, hi=3500.0)
    s.reverb(ir, wet=0.55)
    return s.finish(hp=28.0, fade_out=0.035, drive=1.1)


def sfx_pickup() -> np.ndarray:
    """Satisfying A-major pluck arpeggio over a warm low body + shimmer."""
    s = Sfx("pickup", 0.50, seed=103)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # low body: A2 (110 Hz) pluck + A1 sub (55 Hz)
    body = (np.sin(TWO_PI * 110.0 * t) + 0.35 * np.sin(TWO_PI * 220.0 * t + 0.3)) * _env(n, 0.003, 0.11)
    body += 0.55 * np.sin(TWO_PI * 55.0 * t) * _env(n, 0.006, 0.17)
    body = np.tanh(body * 1.25) / 1.25
    s.add(body, gain=1.15)
    # ascending arpeggio A4 C#5 E5 A5, slightly panned
    for k, (nm, tt, g) in enumerate((("A4", 0.000, 0.62), ("C#5", 0.045, 0.6), ("E5", 0.090, 0.64),
                                     ("A5", 0.140, 0.7))):
        y = _pluck(nm, 0.34, fc=3600.0, decay=0.17 - 0.02 * k, amp=g, octave=0)
        s.add(y, t=tt, gain=0.8, pan=(-0.28 if k % 2 else 0.28), rev=0.28)
    # shimmer bells
    for k, (nm, tt, g) in enumerate((("A5", 0.10, 0.32), ("E6", 0.17, 0.3), ("A6", 0.235, 0.28),
                                     ("C#7", 0.30, 0.22))):
        y = _bell(nm, 0.3, decay=0.24, bright=0.55)
        s.add(y, t=tt, gain=0.34 * g / 0.3 * 0.7, pan=(0.34 if k % 2 else -0.34), rev=0.34)
    # soft air sparkle
    air = band_noise(n, rng, 5200.0, 12000.0) * _swell(n, 0.16, 0.2) * (0.6 + 0.4 * np.sin(TWO_PI * 9.0 * t))
    s.add(air, gain=0.045)
    ir = make_ir(rng, duration=0.7, decay=0.2, lo=200.0, hi=6000.0)
    s.reverb(ir, wet=0.5)
    return s.finish(hp=28.0, fade_out=0.07, drive=1.05)


def sfx_shock() -> np.ndarray:
    """Deep sub-heavy shockwave with double 'bark' pulse, zap buzz and space."""
    s = Sfx("shock", 0.44, seed=104)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # sub drops (double pulse)
    for tt0, f0, f1, dec, amp, tau in ((0.0, 105.0, 37.0, 0.17, 1.0, 0.07),
                                       (0.105, 86.0, 39.0, 0.13, 0.55, 0.06)):
        m = s.n - int(tt0 * SR)
        sub, _ = _sine_sweep(f0, f1, m, tau=tau, decay=dec, attack=0.002, harm2=0.18, harm3=0.06)
        sub = np.tanh(sub * 1.9) / 1.9
        s.add(sub, t=tt0, gain=amp)
    # electric zap: AM'd band noise + growl pulse
    m = n
    am = 0.5 + 0.5 * np.sign(np.sin(TWO_PI * 43.0 * t)) * np.exp(-t / 0.12)
    zap = band_noise(m, rng, 650.0, 5200.0) * am * np.exp(-t / 0.075) * np.clip(t / 0.002, 0.0, 1.0)
    s.add(zap, gain=0.28, pan=0.1)
    fz = 128.0 + 40.0 * np.exp(-t / 0.05)
    growl = additive(fz, m, kind="square", fc=900.0 + 1400.0 * np.exp(-t / 0.05), q=1.4, max_harm=30)
    growl *= (0.55 + 0.45 * np.sin(TWO_PI * 32.0 * t)) * np.exp(-t / 0.09) * np.clip(t / 0.002, 0.0, 1.0)
    s.add(np.tanh(growl * 1.8) / 1.8, gain=0.22, pan=-0.12)
    # sweeping air / tails
    air = stft_sweep_noise(rng, 0.36, 4200.0, 260.0, q=1.5, kind="band", attack=0.012, release=0.08, stereo=True)
    air *= np.exp(-t_arr(len(air[0])) / 0.14)[None, :]
    s.add(air, gain=0.42, rev=0.3)
    # low wash
    wash = band_noise(n, rng, 60.0, 240.0) * _env(n, 0.01, 0.16)
    s.add(wash, gain=0.35)
    ir = make_ir(rng, duration=1.1, decay=0.3, lo=170.0, hi=4800.0)
    s.reverb(ir, wet=0.6)
    return s.finish(hp=26.0, fade_out=0.08, drive=1.08)


def sfx_explosion() -> np.ndarray:
    """Big low boom + low noise bloom + mid crack + crackling debris tail."""
    s = Sfx("explosion", 0.70, seed=105)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # main boom
    boom, _ = _sine_sweep(96.0, 31.0, n, tau=0.07, decay=0.26, attack=0.002,
                          harm2=0.26, harm3=0.12)
    boom = np.tanh(boom * 2.3) / 2.3
    s.add(boom, gain=1.0)
    # low noise bloom
    low = band_noise(n, rng, 38.0, 420.0) * _env(n, 0.004, 0.15)
    s.add(low, gain=0.9)
    # mid punch / crack
    mid = band_noise(n, rng, 260.0, 2400.0) * _env(n, 0.002, 0.06)
    s.add(mid, gain=0.55)
    # a second, smaller thump for a "double" detonation body
    m2 = n - int(0.075 * SR)
    sub2, _ = _sine_sweep(74.0, 34.0, m2, tau=0.05, decay=0.16, attack=0.003, harm2=0.2)
    s.add(np.tanh(sub2 * 1.8) / 1.8, t=0.075, gain=0.55)
    # crackling debris grains
    for _ in range(36):
        tt0 = 0.025 + 0.62 * (rng.random() ** 1.7)
        if tt0 > 0.6:
            continue
        ln = int(rng.uniform(0.004, 0.028) * SR)
        tex = (ln / SR) * 0.3
        grain = band_noise(ln, rng, rng.uniform(650.0, 1800.0), rng.uniform(2500.0, 7500.0))
        grain *= np.exp(-t_arr(ln) / max(tex, 1e-4))
        amp = (1.0 - tt0 / 0.72) ** 1.6 * rng.uniform(0.16, 0.5)
        s.add(grain, t=tt0, gain=amp * 0.55, pan=float(rng.uniform(-0.65, 0.65)))
    # sizzle / dust
    sizz = band_noise(n, rng, 1800.0, 6500.0) * np.exp(-t / 0.2) * np.clip(t / 0.02, 0.0, 1.0) * (0.7 + 0.3 * np.sin(TWO_PI * 13.0 * t))
    s.add(sizz, gain=0.13, pan=0.0)
    ir = make_ir(rng, duration=0.9, decay=0.24, lo=150.0, hi=5000.0)
    s.reverb(ir, wet=0.5)
    return s.finish(hp=26.0, fade_out=0.1, drive=1.08)


def sfx_fireball() -> np.ndarray:
    """Dark low whoosh with a swell, low air rumble and a little sizzle."""
    s = Sfx("fireball", 0.38, seed=106)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # main dark whoosh sweeping down
    wh = stft_sweep_noise(rng, 0.36, 300.0, 85.0, q=1.35, kind="band", attack=0.02, release=0.06, stereo=True)
    m = wh.shape[1]
    tm = t_arr(m)
    wh *= (np.clip(tm / 0.035, 0.0, 1.0) ** 0.7 * np.exp(-np.maximum(tm - 0.07, 0.0) / 0.13) *
           np.clip((0.36 - tm) / 0.06, 0.0, 1.0))[None, :]
    s.add(wh, gain=1.0)
    # upper air layer
    wh2 = stft_sweep_noise(rng, 0.34, 1100.0, 320.0, q=1.8, kind="band", attack=0.02, release=0.05, stereo=True)
    tm2 = t_arr(wh2.shape[1])
    wh2 *= (np.clip(tm2 / 0.03, 0.0, 1.0) * np.exp(-tm2 / 0.09))[None, :]
    s.add(wh2, gain=0.36)
    # low air rumble
    low, _ = _sine_sweep(92.0, 55.0, n, tau=0.09, decay=0.16, attack=0.025, harm2=0.2, harm3=0.06)
    s.add(np.tanh(low * 1.5) / 1.5, gain=0.85)
    # sizzle with fluttering AM
    siz = band_noise(n, rng, 4200.0, 10000.0) * (0.5 + 0.5 * np.sin(TWO_PI * 47.0 * t + 0.6) ** 2)
    siz *= np.clip(t / 0.03, 0.0, 1.0) * np.exp(-np.maximum(t - 0.05, 0.0) / 0.12)
    s.add(siz, gain=0.13, pan=0.18)
    ir = make_ir(rng, duration=0.55, decay=0.14, lo=200.0, hi=4000.0)
    s.reverb(ir, wet=0.5)
    return s.finish(hp=28.0, fade_out=0.06, drive=1.06)


def sfx_coin() -> np.ndarray:
    """Classic bright two-note coin with a warm bassy clink body."""
    s = Sfx("coin", 0.29, seed=107)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # clink body: low thump + wood/metal knock
    sub, _ = _sine_sweep(210.0, 96.0, n, tau=0.02, decay=0.042, attack=0.001, harm2=0.22)
    s.add(np.tanh(sub * 1.6) / 1.6, gain=1.0)
    knock = band_noise(n, rng, 320.0, 1600.0) * np.exp(-t / 0.012) * np.clip(t / 0.0008, 0.0, 1.0)
    s.add(knock, gain=0.5)
    # bright coin notes B5 -> E6
    for nm, tt0, g in (("B5", 0.0, 0.78), ("E6", 0.065, 0.9)):
        f = hz(nm)
        m = n - int(tt0 * SR)
        tm = t_arr(m)
        env = np.clip(tm / 0.0012, 0.0, 1.0) * np.exp(-tm / 0.075)
        tone = (np.sin(TWO_PI * f * tm) + 0.48 * np.sin(TWO_PI * 2.0 * f * tm) +
                0.24 * np.sin(TWO_PI * 2.76 * f * tm) + 0.13 * np.sin(TWO_PI * 4.07 * f * tm))
        s.add(tone * env, t=tt0, gain=0.42 * g, pan=(-0.12 if nm == "B5" else 0.12), rev=0.28)
        # metallic shimmer high partials
        sh = np.sin(TWO_PI * f * 5.2 * tm) * np.exp(-tm / 0.035) + 0.6 * np.sin(TWO_PI * f * 6.9 * tm) * np.exp(-tm / 0.025)
        s.add(sh * np.clip(tm / 0.001, 0.0, 1.0), t=tt0, gain=0.1, pan=0.25, rev=0.3)
    # tiny click
    click = band_noise(n, rng, 3000.0, 9000.0) * np.exp(-t / 0.0022) * np.clip(t / 0.0003, 0.0, 1.0)
    s.add(click, gain=0.11)
    ir = make_ir(rng, duration=0.45, decay=0.12, lo=300.0, hi=7000.0)
    s.reverb(ir, wet=0.45)
    return s.finish(hp=32.0, fade_out=0.04, drive=1.05)


def sfx_boss_roar() -> np.ndarray:
    """Multi-layer monster roar: sub rumble, growl formants, breath, second snarl."""
    s = Sfx("boss_roar", 1.05, seed=108)
    n = s.n
    t = t_arr(n)
    dur = s.dur
    rng = s.rng
    # global roar shape: quick swell, big middle, release; secondary accent ~0.56s
    env = np.clip(t / 0.07, 0.0, 1.0) ** 0.65 * np.clip((dur - t) / 0.34, 0.0, 1.0) ** 1.4
    env *= 0.8 + 0.2 * np.exp(-((t - 0.3) / 0.22) ** 2)
    accent = 1.0 + 0.28 * np.exp(-((t - 0.58) / 0.075) ** 2)
    # --- sub rumble: 60 -> 40 Hz with 8-12 Hz wobble
    sub, _ = _sine_sweep(62.0, 39.0, n, tau=0.4, decay=4.0, attack=0.05, harm2=0.22, harm3=0.08,
                         wobble_hz=9.0, wobble_amt=0.08)
    sub *= env * accent
    sub = np.tanh(sub * 2.0) / 2.0
    s.add(sub, gain=1.05)
    # --- growl low layer: saw 70-100 Hz through moving formant, AM roughness
    for detune, pan, g, fmul, am_hz in ((0.0, -0.22, 0.66, 1.0, 24.0), (0.006, 0.22, 0.58, 1.0, 27.0)):
        fg = (72.0 + 26.0 * np.exp(-t / 0.45) + 5.0 * np.sin(TWO_PI * 6.5 * t)) * (1.0 + detune)
        formant = 330.0 + 520.0 * np.exp(-((t - 0.26) / 0.26) ** 2)
        gsig = additive(fg, n, kind="saw", fc=formant, q=1.55, max_harm=64)
        rough = 0.52 + 0.48 * np.sin(TWO_PI * am_hz * t + 0.4) ** 2
        gsig *= rough * env * accent
        gsig = np.tanh(gsig * 2.8) / 2.8
        s.add(gsig, gain=g, pan=pan)
    # --- growl mid layer: 150 Hz, brighter formant + stronger buzz
    fg2 = 152.0 + 34.0 * np.exp(-t / 0.4) + 7.0 * np.sin(TWO_PI * 7.5 * t)
    form2 = 760.0 + 700.0 * np.exp(-((t - 0.22) / 0.22) ** 2)
    g2 = additive(fg2, n, kind="pulse", duty=0.32, fc=form2, q=1.9, max_harm=48)
    g2 *= (0.42 + 0.58 * np.sin(TWO_PI * 34.0 * t) ** 2) * env * accent
    g2 = np.tanh(g2 * 2.4) / 2.4
    s.add(g2, gain=0.34, pan=0.08)
    # --- high snarl rasp
    g3 = additive(230.0 + 40.0 * np.exp(-t / 0.35), n, kind="saw", fc=1500.0, q=1.6, max_harm=40)
    g3 *= (0.35 + 0.65 * np.sin(TWO_PI * 41.0 * t + 0.3) ** 2) * env * accent
    s.add(np.tanh(g3 * 1.8) / 1.8, gain=0.2, pan=-0.3)
    # --- breath / grit noise
    for pan in (-0.35, 0.35):
        br = band_noise(n, rng, 170.0, 2500.0) * (0.6 + 0.4 * np.sin(TWO_PI * 17.0 * t + 1.1) ** 2)
        br *= env * accent * np.clip(t / 0.05, 0.0, 1.0)
        s.add(br, gain=0.4, pan=pan)
    hiss = band_noise(n, rng, 2600.0, 6800.0) * env * (0.5 + 0.5 * np.sin(TWO_PI * 29.0 * t) ** 2)
    s.add(hiss, gain=0.11, pan=0.1)
    # --- low impact at the start for chest thump
    n_imp = int(0.35 * SR)
    imp, _ = _sine_sweep(80.0, 36.0, n_imp, tau=0.05, decay=0.13, attack=0.003, harm2=0.25)
    s.add(np.tanh(imp * 2.0) / 2.0, gain=0.5)
    ir = make_ir(rng, duration=1.2, decay=0.34, lo=150.0, hi=4500.0)
    s.reverb(ir, wet=0.5)
    return s.finish(hp=24.0, fade_out=0.12, drive=1.1)


def sfx_win() -> np.ndarray:
    """Happy D-major IV-V-I fanfare with a bass foundation, drums, bells, ring-out."""
    dur = 2.55
    s = Sfx("win", dur, seed=109)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    chords = [(0.00, "D", ["D3", "A3", "D4", "F#4", "A4"]),
              (0.52, "G", ["G3", "B3", "D4", "G4", "B4"]),
              (1.04, "A", ["A3", "C#4", "E4", "A4", "C#5"]),
              (1.56, "D", ["D3", "A3", "D4", "F#4", "A4", "D5"])]
    bass_notes = [(0.00, "D2", 0.50), (0.52, "G1", 0.50), (1.04, "A1", 0.50), (1.56, "D2", 1.0)]
    # ---- bass foundation (sub sine + warm saw pluck) ----
    for tt0, nm, length in bass_notes:
        m = int(length * SR)
        tm = t_arr(m)
        f = hz(nm)
        # sub one octave below for roots >= 60 Hz (G1/A1/D2 -> add sub at same or below)
        sub_f = f / 2.0 if f >= 58.0 else f
        sub = (np.sin(TWO_PI * f * tm) + 0.45 * np.sin(TWO_PI * sub_f * tm) + 0.22 * np.sin(TWO_PI * 2.0 * f * tm))
        sub *= np.clip(tm / 0.008, 0.0, 1.0) * (0.72 + 0.28 * np.exp(-tm / 0.35)) * np.clip((length - tm) / 0.06, 0.0, 1.0)
        s.add(np.tanh(sub * 1.35) / 1.35, t=tt0, gain=0.95)
        # octave bounce
        if length > 0.6:
            m2 = int(0.28 * SR)
            t2 = t_arr(m2)
            b2 = np.sin(TWO_PI * 2 * f * t2) * np.clip(t2 / 0.006, 0.0, 1.0) * np.exp(-t2 / 0.16) * np.clip((0.28 - t2) / 0.04, 0.0, 1.0)
            s.add(b2, t=tt0 + 0.26, gain=0.4)
            b3 = np.sin(TWO_PI * 2 * f * t2) * np.clip(t2 / 0.006, 0.0, 1.0) * np.exp(-t2 / 0.16) * np.clip((0.28 - t2) / 0.04, 0.0, 1.0)
            s.add(b3, t=tt0 + 0.78, gain=0.36) if tt0 == 0.52 else None
        # pluck / saw bass for mid definition
        y = _pluck(nm, min(length, 0.38), fc=950.0, decay=0.2, amp=0.55, kind="saw", octave=1)
        s.add(y, t=tt0, gain=0.5, rev=0.1)
    # ---- bright chord stabs (saw stack) ----
    for i, (tt0, rootname, notes) in enumerate(chords):
        m = int(0.42 * SR) if i < 3 else int(0.9 * SR)
        tm = t_arr(m)
        for j, nm in enumerate(notes):
            f = hz(nm)
            sig = additive(f, m, kind="saw", fc=2300.0 + 600.0 * np.exp(-tm / 0.08), q=0.9, max_harm=28)
            env = np.clip(tm / 0.006, 0.0, 1.0) * (0.35 + 0.65 * np.exp(-tm / 0.26)) * np.clip((m / SR - tm) / 0.06, 0.0, 1.0)
            pan = -0.3 + 0.6 * (j / max(1, len(notes) - 1))
            s.add(np.tanh(sig * env * 1.3) / 1.3, t=tt0, gain=0.19, pan=pan, rev=0.3)
        # soft EP / bell chord an octave up for sparkle
        for j, nm in enumerate(notes[-2:]):
            s.add(_bell(nm, 0.5, decay=0.35, bright=0.45, octave=1), t=tt0, gain=0.12, pan=(0.25 if j else -0.25), rev=0.35)
    # ---- melody: rising fanfare then resolution ----
    melody = [
        (0.00, "F#5", 0.16, 0.82), (0.18, "A5", 0.16, 0.86), (0.36, "D6", 0.14, 0.9),
        (0.52, "G5", 0.16, 0.84), (0.70, "B5", 0.16, 0.88), (0.88, "D6", 0.14, 0.92),
        (1.04, "E5", 0.16, 0.86), (1.22, "A5", 0.16, 0.9), (1.40, "C#6", 0.14, 0.94),
        (1.56, "D6", 0.62, 1.0), (2.18, "A5", 0.3, 0.7),
    ]
    for tt0, nm, length, vel in melody:
        f = hz(nm)
        m = int((length + 0.1) * SR)
        tm = t_arr(m)
        # pulse lead with slight vibrato
        vib = 1.0 + 0.004 * np.sin(TWO_PI * 5.6 * tm) * np.clip((tm - 0.1) / 0.15, 0.0, 1.0)
        ph = TWO_PI * np.cumsum(f * vib) / SR
        y = additive(f * vib, m, kind="pulse", duty=0.35, fc=2600.0 + 1800.0 * np.exp(-tm / 0.12), q=1.1, max_harm=34)
        env = np.clip(tm / 0.006, 0.0, 1.0) * (0.62 + 0.38 * np.exp(-tm / 0.3))
        env *= np.clip((length + 0.1 - tm) / 0.1, 0.0, 1.0) ** 1.2
        y = np.tanh(y * env * 1.35) / 1.35
        s.add(y, t=tt0, gain=0.33 * vel, pan=0.06, rev=0.24)
        s.add(_bell(nm, min(length, 0.45), decay=0.35, bright=0.5, octave=0), t=tt0, gain=0.12 * vel, pan=-0.18, rev=0.32)
        s.add(_bell(nm, min(length, 0.45), decay=0.3, bright=0.45, octave=1), t=tt0, gain=0.06 * vel, pan=0.25, rev=0.34)
    # ---- drums: kicks, snare roll into the I, tambourine, crash ----
    for tt0 in (0.0, 0.26, 0.52, 0.78, 1.04, 1.30, 1.56):
        k = _kick(int(0.36 * SR), tune=55.0, f0_ratio=3.0, pitch_tau=0.028, amp_tau=0.13,
                  click=0.22, drive=1.7, rng=rng)
        s.add(k, t=tt0, gain=0.62 if tt0 < 1.5 else 0.8)
    # snare roll build (1.30 -> 1.56) and light backbeat
    for j, tt0 in enumerate(np.linspace(1.28, 1.54, 7)):
        m = int(0.11 * SR)
        tm = t_arr(m)
        sn = band_noise(m, rng, 1100.0, 8500.0) * np.exp(-tm / 0.05) * np.clip(tm / 0.001, 0.0, 1.0)
        sn += 0.5 * np.sin(TWO_PI * (190.0 + 20.0 * j) * tm) * np.exp(-tm / 0.045)
        s.add(np.tanh(sn * 1.4) / 1.4, t=float(tt0), gain=0.3 + 0.05 * j, rev=0.2)
    for tt0 in (0.52, 1.04):
        m = int(0.22 * SR)
        tm = t_arr(m)
        sn = band_noise(m, rng, 1100.0, 8500.0) * np.exp(-tm / 0.08) * np.clip(tm / 0.001, 0.0, 1.0)
        sn += 0.6 * np.sin(TWO_PI * 190.0 * tm) * np.exp(-tm / 0.055)
        s.add(np.tanh(sn * 1.4) / 1.4, t=tt0, gain=0.4, rev=0.24)
    for step in range(0, 26):
        tt0 = step * 0.1
        if tt0 > 2.2:
            break
        m = int(0.1 * SR)
        tm = t_arr(m)
        shk = band_noise(m, rng, 5000.0, 12000.0) * np.exp(-tm / 0.035) * np.clip(tm / 0.003, 0.0, 1.0)
        s.add(shk, t=tt0, gain=0.11 * (1.0 if step % 2 == 0 else 0.7), pan=0.3, rev=0.1)
    # crash + sparkle at resolution
    m = int(1.2 * SR)
    tm = t_arr(m)
    for pan in (-0.3, 0.3):
        cr = band_noise(m, rng, 3200.0, 13000.0) * np.exp(-tm / 0.45) * np.clip(tm / 0.003, 0.0, 1.0)
        s.add(cr, t=1.56, gain=0.2, pan=pan, rev=0.35)
    for j, (nm, tt0, g) in enumerate((("D6", 1.56, 0.5), ("F#6", 1.64, 0.46), ("A6", 1.72, 0.46),
                                      ("D7", 1.82, 0.4), ("A6", 1.98, 0.3))):
        s.add(_bell(nm, 0.7, decay=0.42, bright=0.6), t=tt0, gain=0.22 * g / 0.5, pan=(0.35 if j % 2 else -0.35), rev=0.4)
    # shimmer swell
    sh = band_noise(n, rng, 5200.0, 12000.0) * _swell(n, 0.9, 0.9) * (0.6 + 0.4 * np.sin(TWO_PI * 3.0 * t))
    s.add(sh, t=1.4, gain=0.04)
    ir = make_ir(rng, duration=1.5, decay=0.45, lo=200.0, hi=6000.0)
    s.reverb(ir, wet=0.45)
    return s.finish(hp=26.0, fade_out=0.38, drive=1.06)


def sfx_wipe() -> np.ndarray:
    """Defeat sting: dark descending bass (Dm-C-Bb-A-Dm) + sad gliding synth fall."""
    dur = 2.05
    s = Sfx("wipe", dur, seed=110)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    chords = [(0.00, "Dm", "D2", ["D3", "F3", "A3"]),
              (0.40, "C", "C2", ["C3", "E3", "G3"]),
              (0.80, "Bb", "Bb1", ["Bb2", "D3", "F3"]),
              (1.20, "A", "A1", ["A2", "C#3", "E3"]),
              (1.60, "Dm", "D2", ["D3", "F3", "A3", "D4"])]
    # bass hits, descending: sub drop + saw bite
    for tt0, name, root, notes in chords:
        length = 0.42 if tt0 < 1.5 else 0.46
        m = int((length + 0.1) * SR)
        tm = t_arr(m)
        f = hz(root)
        # root, with a sub-octave when root >= 58 Hz
        sub_f = f / 2.0 if f >= 58.0 else f
        y = (np.sin(TWO_PI * f * tm) + 0.5 * np.sin(TWO_PI * sub_f * tm) + 0.22 * np.sin(TWO_PI * 2 * f * tm))
        y *= np.clip(tm / 0.006, 0.0, 1.0) * (0.6 + 0.4 * np.exp(-tm / 0.16)) * np.clip((length + 0.1 - tm) / 0.08, 0.0, 1.0)
        s.add(np.tanh(y * 1.7) / 1.7, t=tt0, gain=0.95)
        # pluck saw
        pl = _pluck(root, min(length, 0.3), fc=700.0, decay=0.17, amp=0.55, kind="saw", octave=1)
        s.add(pl, t=tt0, gain=0.46)
        # dark pad chord
        m2 = int((length + 0.16) * SR)
        tm2 = t_arr(m2)
        for j, nm in enumerate(notes):
            f2 = hz(nm)
            sig = additive(f2, m2, kind="saw", fc=720.0 + 300.0 * np.exp(-tm2 / 0.2), q=0.85, max_harm=26)
            env = np.clip(tm2 / 0.035, 0.0, 1.0) * (0.45 + 0.55 * np.exp(-tm2 / 0.4)) * np.clip((length + 0.16 - tm2) / 0.14, 0.0, 1.0)
            s.add(sig * env, t=tt0, gain=0.13, pan=-0.25 + 0.5 * (j / max(1, len(notes) - 1)), rev=0.35)
        # timpani-ish low hit
        m3 = int(0.45 * SR)
        tm3 = t_arr(m3)
        tom = _kick(m3, tune=hz("D2") if root == "D2" else hz(root) * 1.5, f0_ratio=1.9, pitch_tau=0.07,
                    amp_tau=0.17, click=0.05, drive=1.4, rng=rng)
        s.add(tom, t=tt0, gain=0.42 if tt0 < 1.5 else 0.56, rev=0.25)
    # sad synth fall: A4 G4 F4 E4 D4 (gliding portamento, breathing vibrato)
    melody = [(0.00, "A4", 0.36), (0.40, "G4", 0.36), (0.80, "F4", 0.36), (1.20, "E4", 0.36), (1.60, "D4", 0.5)]
    prev = None
    for i, (tt0, nm, length) in enumerate(melody):
        m = int((length + 0.22) * SR)
        tm = t_arr(m)
        target = hz(nm)
        if prev is not None:
            freq = target + (prev - target) * np.exp(-tm / 0.07)
        else:
            freq = np.full(m, target)
        if i == len(melody) - 1:
            # final note slowly sags downward as it fades
            freq = freq * 2.0 ** (-(1.2 / 12.0) * np.clip((tm - 0.15) / 0.5, 0.0, 1.0))
        vib = 1.0 + 0.006 * np.sin(TWO_PI * 4.8 * tm) * np.clip((tm - 0.08) / 0.2, 0.0, 1.0)
        freq = freq * vib
        sig = additive(freq, m, kind="saw", fc=1150.0 + 800.0 * np.exp(-tm / 0.18), q=1.05, max_harm=36)
        env = np.clip(tm / 0.03, 0.0, 1.0) * (0.55 + 0.45 * np.exp(-tm / 0.4)) * np.clip((length + 0.22 - tm) / 0.22, 0.0, 1.0) ** 1.3
        s.add(np.tanh(sig * env * 1.5) / 1.5, t=tt0, gain=0.32, pan=0.08, rev=0.3)
        s.add(_bell(nm, length, decay=0.32, bright=0.35, octave=-1), t=tt0, gain=0.1, pan=-0.2, rev=0.35)
        prev = target
    # low tom roll into the final Dm
    for j, tt0 in enumerate((1.30, 1.38, 1.45, 1.51)):
        m = int(0.3 * SR)
        tom = _kick(m, tune=hz("D2") * (1.0 + 0.08 * j), f0_ratio=1.8, pitch_tau=0.06,
                    amp_tau=0.12, click=0.04, drive=1.4, rng=rng)
        s.add(tom, t=tt0, gain=0.24 + 0.05 * j, rev=0.24)
    # dark noise swell
    ns = band_noise(n, rng, 200.0, 1800.0) * _swell(n, 1.1, 0.6) * (0.6 + 0.4 * np.sin(TWO_PI * 1.4 * t) ** 2)
    s.add(ns, gain=0.07)
    ir = make_ir(rng, duration=1.6, decay=0.5, lo=160.0, hi=4500.0)
    s.reverb(ir, wet=0.55)
    return s.finish(hp=25.0, fade_out=0.32, drive=1.06)


def sfx_ui_move() -> np.ndarray:
    """Soft tactile menu tick with low body."""
    s = Sfx("ui_move", 0.09, seed=111)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # low body blip
    body, _ = _sine_sweep(210.0, 135.0, n, tau=0.014, decay=0.019, attack=0.001, harm2=0.24, harm3=0.06)
    s.add(np.tanh(body * 1.4) / 1.4, gain=0.85)
    # soft wood click
    click = band_noise(n, rng, 1100.0, 3600.0) * np.exp(-t / 0.0034) * np.clip(t / 0.0005, 0.0, 1.0)
    s.add(click, gain=0.3)
    # tiny tonal tick
    s.add(np.sin(TWO_PI * 560.0 * t) * np.exp(-t / 0.011) * np.clip(t / 0.001, 0.0, 1.0), gain=0.2)
    ir = make_ir(rng, duration=0.16, decay=0.035, lo=300.0, hi=4000.0)
    s.reverb(ir, wet=0.3)
    return s.finish(hp=45.0, fade_out=0.018, drive=1.08)


def sfx_ui_confirm() -> np.ndarray:
    """Satisfying two-step rising confirm (E5 -> A5) with low body and sparkle."""
    s = Sfx("ui_confirm", 0.24, seed=112)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # low body: A2 + E3
    body = (np.sin(TWO_PI * 110.0 * t) + 0.4 * np.sin(TWO_PI * 164.8 * t + 0.4)) * _env(n, 0.003, 0.06)
    s.add(np.tanh(body * 1.4) / 1.4, gain=0.72)
    # two rising plucks
    for k, (nm, tt0, g) in enumerate((("E5", 0.0, 0.68), ("A5", 0.06, 0.8))):
        y = _pluck(nm, 0.16, fc=3800.0, decay=0.085, amp=g, kind="triangle")
        s.add(y, t=tt0, gain=0.95, pan=(-0.15 if k == 0 else 0.15), rev=0.25)
        s.add(np.sin(TWO_PI * hz(nm) * 2 * t_arr(len(y))) * np.exp(-t_arr(len(y)) / 0.045) * np.clip(t_arr(len(y)) / 0.002, 0, 1),
              t=tt0, gain=0.1, pan=0.1, rev=0.2)
    # sparkle bell
    s.add(_bell("A6", 0.18, decay=0.12, bright=0.5), t=0.075, gain=0.2, pan=0.3, rev=0.35)
    # click
    click = band_noise(n, rng, 2200.0, 6500.0) * np.exp(-t / 0.0028) * np.clip(t / 0.0004, 0.0, 1.0)
    s.add(click, gain=0.12)
    ir = make_ir(rng, duration=0.35, decay=0.09, lo=280.0, hi=6000.0)
    s.reverb(ir, wet=0.42)
    return s.finish(hp=35.0, fade_out=0.035, drive=1.06)


def sfx_ui_back() -> np.ndarray:
    """Soft descending cancel (D5 -> A4), rounded and low-bodied."""
    s = Sfx("ui_back", 0.20, seed=113)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    body = (np.sin(TWO_PI * 98.0 * t) + 0.4 * np.sin(TWO_PI * 146.8 * t + 0.3)) * _env(n, 0.004, 0.055)
    s.add(np.tanh(body * 1.3) / 1.3, gain=0.66)
    for k, (nm, tt0, g) in enumerate((("D5", 0.0, 0.66), ("A4", 0.065, 0.72))):
        y = _pluck(nm, 0.12, fc=2400.0, decay=0.075, amp=g, kind="triangle")
        s.add(y, t=tt0, gain=0.88, pan=(0.12 if k == 0 else -0.12), rev=0.26)
    # soft thud, no click
    thud, _ = _sine_sweep(150.0, 85.0, int(0.15 * SR), tau=0.018, decay=0.042, attack=0.002, harm2=0.18)
    s.add(np.tanh(thud * 1.2) / 1.2, gain=0.3)
    ir = make_ir(rng, duration=0.3, decay=0.075, lo=250.0, hi=4500.0)
    s.reverb(ir, wet=0.42)
    return s.finish(hp=38.0, fade_out=0.03, drive=1.04)


def sfx_blessing() -> np.ndarray:
    """Warm F-major add9 altar blessing: bass foundation, pad, rising chimes, shimmer."""
    dur = 0.84
    s = Sfx("blessing", dur, seed=114)
    n = s.n
    t = t_arr(n)
    rng = s.rng
    # bass foundation: F1 (43.65) + F2 (87.3) with soft swell
    bass = (np.sin(TWO_PI * 43.65 * t) + 0.6 * np.sin(TWO_PI * 87.31 * t) + 0.22 * np.sin(TWO_PI * 130.81 * t))
    bass *= np.clip(t / 0.02, 0.0, 1.0) * (0.65 + 0.35 * np.exp(-t / 0.35)) * np.clip((dur - t) / 0.28, 0.0, 1.0)
    s.add(np.tanh(bass * 1.3) / 1.3, gain=0.82)
    # warm pad: F3 C4 F4 A4 C5 G5-ish (F add9 colour)
    pad_notes = ["F3", "C4", "F4", "A4", "C5", "G5"]
    for j, nm in enumerate(pad_notes):
        f = hz(nm)
        m = n
        tm = t_arr(m)
        sig = additive(f, m, kind="saw", fc=1500.0 + 450.0 * np.exp(-tm / 0.25), q=0.8, max_harm=28)
        env = np.clip(tm / 0.09, 0.0, 1.0) * (0.55 + 0.45 * np.exp(-tm / 0.45)) * np.clip((dur - tm) / 0.3, 0.0, 1.0) ** 1.2
        s.add(sig * env, gain=0.1 + 0.02 * (j % 2), pan=-0.3 + 0.6 * (j / (len(pad_notes) - 1)), rev=0.35)
    # soft choir-like sine layer
    for nm, pan in (("A4", -0.2), ("C5", 0.2), ("F5", 0.0)):
        f = hz(nm)
        sig = (np.sin(TWO_PI * f * t) + 0.3 * np.sin(TWO_PI * 2 * f * t + 0.5)) * np.clip(t / 0.12, 0.0, 1.0) * np.clip((dur - t) / 0.3, 0.0, 1.0)
        s.add(sig, gain=0.12, pan=pan, rev=0.35)
    # rising chimes A5 C6 F6 G6 C7
    for j, (nm, tt0, g) in enumerate((("A5", 0.04, 0.42), ("C6", 0.11, 0.44), ("F6", 0.18, 0.46),
                                      ("G6", 0.26, 0.44), ("C7", 0.34, 0.4), ("A6", 0.44, 0.34))):
        s.add(_bell(nm, 0.45, decay=0.34, bright=0.55), t=tt0, gain=0.24 * g / 0.42, pan=(0.34 if j % 2 else -0.34), rev=0.42)
    # shimmer air
    sh = band_noise(n, rng, 4800.0, 12000.0) * _swell(n, 0.2, 0.35) * (0.6 + 0.4 * np.sin(TWO_PI * 8.0 * t))
    s.add(sh, gain=0.05)
    ir = make_ir(rng, duration=1.0, decay=0.3, lo=190.0, hi=6200.0)
    s.reverb(ir, wet=0.55)
    return s.finish(hp=27.0, fade_out=0.16, drive=1.05)


SFX_FUNCS = {
    "shoot": sfx_shoot, "hit": sfx_hit, "pickup": sfx_pickup, "shock": sfx_shock,
    "explosion": sfx_explosion, "fireball": sfx_fireball, "coin": sfx_coin,
    "boss-roar": sfx_boss_roar, "win": sfx_win, "wipe": sfx_wipe,
    "ui-move": sfx_ui_move, "ui-confirm": sfx_ui_confirm, "ui-back": sfx_ui_back,
    "blessing": sfx_blessing,
}
SFX_ROLES = {
    "shoot": "player shot", "hit": "hurt thud", "pickup": "pickup / utility",
    "shock": "shockwave / ability bark", "explosion": "explosion", "fireball": "dark whoosh",
    "coin": "coin", "boss-roar": "boss phase roar", "win": "victory sting",
    "wipe": "defeat sting", "ui-move": "menu move", "ui-confirm": "menu confirm",
    "ui-back": "menu back", "blessing": "altar blessing",
}


# ---------------------------------------------------------------------------
# WAV writer + in-script metrics
# ---------------------------------------------------------------------------

def write_wav(path: Path, x: np.ndarray, seed: int = 1) -> None:
    y = np.clip(x, -1.0, 1.0).T
    rg = np.random.default_rng(seed)
    d = (rg.random(y.shape) + rg.random(y.shape) - 1.0) / 32768.0
    y = y + d * 0.5
    pcm = np.round(y * 32767.0).clip(-32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def band_shares(x: np.ndarray) -> dict:
    n = x.shape[1]
    nfft = 1 << int(min(14, math.floor(math.log2(max(n, 2048)))))
    win = np.hanning(nfft)
    f = np.fft.rfftfreq(nfft, 1.0 / SR)
    p = np.zeros(len(f))
    hop = max(nfft // 2, 256)
    for start in range(0, max(1, n - nfft + 1), hop):
        seg = x[:, start:start + nfft] * win
        p += np.abs(np.fft.rfft(seg[0])) ** 2 + np.abs(np.fft.rfft(seg[1])) ** 2
    if n < nfft:
        seg = np.zeros((2, nfft))
        seg[:, :n] = x * win[:n]
        p = np.abs(np.fft.rfft(seg[0])) ** 2 + np.abs(np.fft.rfft(seg[1])) ** 2
    total = float(p.sum()) + 1e-18

    def share(lo, hi):
        return 100.0 * float(p[(f >= lo) & (f < hi)].sum() / total)

    return {"lt150": round(share(0, 150), 1), "b40_120": round(share(40, 120), 1),
            "b150_2k": round(share(150, 2000), 1), "gt2k": round(share(2000, SR / 2), 1)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate Paw & Bone SFX.")
    ap.add_argument("--only", action="append", choices=sorted(SFX_FUNCS), help="render only this SFX (repeatable)")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        for k, v in SFX_ROLES.items():
            print(f"{k:10s} {v}")
        return
    names = args.only or list(SFX_FUNCS)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    metrics_path = QA_DIR / "sfx_metrics.json"
    existing = {}
    if metrics_path.exists():
        try:
            existing = json.loads(metrics_path.read_text())
        except Exception:
            existing = {}
    all_m = dict(existing.get("sfx", {})) if isinstance(existing, dict) else {}
    print(f"{'name':10s} {'dur':>6s} {'peak':>7s} {'rms':>7s} {'crest':>6s} {'<150Hz':>7s} {'40-120':>7s} {'>2k':>6s}")
    for name in names:
        t0 = time.time()
        x = SFX_FUNCS[name]()
        # refine normalisation after 16-bit rounding (ensure peak sits at -1.0 dBFS +- 0.05)
        pk = float(np.max(np.abs(x)))
        x = x * (db_lin(-1.0) / pk)
        path = OUT_DIR / f"{name}.wav"
        write_wav(path, x, seed=2000 + len(name))
        # verify from the written file
        with wave.open(str(path), "rb") as w:
            raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, 2).T.astype(np.float64) / 32768.0
        peak = float(np.max(np.abs(raw)))
        rms = math.sqrt(float(np.mean(raw * raw)))
        bands = band_shares(raw)
        m = {
            "file": f"web/assets/audio/{name}.wav", "role": SFX_ROLES[name],
            "duration_s": round(raw.shape[1] / SR, 4),
            "sample_peak_dbfs": round(20 * math.log10(peak), 2),
            "rms_dbfs": round(20 * math.log10(max(rms, 1e-9)), 2),
            "crest_db": round(20 * math.log10(peak / max(rms, 1e-9)), 2),
            "band_energy_pct": bands,
            "file_size_bytes": int(path.stat().st_size),
            "render_seconds": round(time.time() - t0, 2),
        }
        all_m[name] = m
        print(f"{name:10s} {m['duration_s']:6.3f} {m['sample_peak_dbfs']:7.2f} {m['rms_dbfs']:7.1f} {m['crest_db']:6.1f} "
              f"{bands['lt150']:6.1f}% {bands['b40_120']:6.1f}% {bands['gt2k']:5.1f}%  [{m['render_seconds']}s]")
    payload = {"generated_by": "scripts/make_sfx.py", "sample_rate": SR, "channels": 2, "bit_depth": 16, "sfx": all_m}
    metrics_path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"metrics -> {metrics_path}")


if __name__ == "__main__":
    main()
