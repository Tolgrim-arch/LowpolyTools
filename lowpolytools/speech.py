"""Mouth and blink tracks: lists of (seconds, name), each name held until the next entry.

The text gives the mouth shapes (Spanish and English spelling). With a recording, its loudness decides when the
mouth is open; it is not speech recognition, so the text should be what the recording says.
"""
from __future__ import annotations

import math
import re
import subprocess
import unicodedata
from array import array
from pathlib import Path

SHAPES = {"a": "aa", "á": "aa", "e": "ee", "é": "ee", "i": "ih", "í": "ih", "y": "ih", "o": "oh", "ó": "oh", "u": "ou",
          "ú": "ou", "ü": "ou", "w": "ou", "m": "closed", "b": "closed", "p": "closed", "f": "ih", "v": "ih", "s": "ih",
          "z": "ih", "l": "ee", "t": "ih", "d": "ih", "n": "ih", "ñ": "ih", "r": "ee", "c": "ih", "g": "ih", "j": "ih",
          "k": "ih", "q": "ou", "x": "ih"}
VOWELS = set("aáeéiíoóuúü")
FRAME = .02


def syllables(text: str) -> list[tuple[str, float]]:
    """(mouth, relative length). Punctuation becomes a pause."""
    out = []
    text = unicodedata.normalize("NFC", text.lower())
    text = re.sub(r"qu(?=[eiéí])", "k", re.sub(r"gu(?=[eiéí])", "g", text)).replace("ll", "y").replace("h", "")
    for ch in text:
        if ch in SHAPES:
            # Lips that meet are the shape viewers miss first, so m, b and p always last long enough to be seen.
            shape, length = SHAPES[ch], 1.5 if ch in VOWELS else 1.0 if ch in "mbp" else .7
        elif ch in ".!?…":
            shape, length = "closed", 5.0
        elif ch in ",;:":
            shape, length = "closed", 2.6
        elif ch.isspace():
            continue
        else:
            continue
        if out and out[-1][0] == shape:
            out[-1] = (shape, out[-1][1] + length * .6)
        else:
            out.append((shape, length))
    return out


def loudness(audio: Path) -> list[float]:
    """0 to 1 for every FRAME of the recording. Needs ffmpeg."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    samples, step = array("h", raw[:len(raw) // 2 * 2]), int(16000 * FRAME)
    levels = [math.sqrt(sum(s * s for s in samples[i:i + step]) / step) for i in range(0, len(samples) - step + 1, step)]
    if not levels:
        raise ValueError(f"{audio}: no audio")
    top = sorted(levels)[int(len(levels) * .95)] or 1
    return [min(v / top, 1) for v in levels]


def mouth_track(text: str = "", audio: Path | None = None, rate: float = 13.0, hold: float = .07) -> tuple[list, float]:
    """Returns (track, seconds). rate is letters per second when there is no recording."""
    units = syllables(text)
    if audio is None:
        if not units:
            raise ValueError("speech needs a text or a recording")
        t, track = .1, [(0.0, "closed")]
        for shape, length in units:
            track.append((t, shape))
            t += length / rate
        track.append((t, "closed"))
        return _hold(track, hold), t + .3

    levels = loudness(audio)
    total = len(levels) * FRAME
    voiced = [v > .12 for v in levels]
    spoken = sum(voiced)
    if not spoken:
        return [(0.0, "closed")], total
    spans = [(s, n) for s, n in units if n < 2.6] or [("aa", 1), ("ee", 1), ("oh", 1), ("ih", 1)] * max(1, spoken // 24)
    whole, edges, acc = sum(n for _, n in spans), [], 0.0
    for shape, n in spans:
        acc += n / whole
        edges.append((acc, shape))
    track, seen, k = [], 0, 0
    for i, on in enumerate(voiced):
        if on:
            while k < len(edges) - 1 and seen / spoken > edges[k][0]:
                k += 1
            seen += 1
            shape = edges[k][1]
            if shape in ("aa", "oh") and levels[i] < .3:
                shape = "ih"
        else:
            shape = "closed"
        if not track or track[-1][1] != shape:
            track.append((round(i * FRAME, 3), shape))
    return _hold(track, hold), total


def _hold(track: list, least: float) -> list:
    """Drop shapes too short to see, and repeats."""
    out = []
    for i, (t, shape) in enumerate(track):
        end = track[i + 1][0] if i + 1 < len(track) else math.inf
        if out and (end - t < least or out[-1][1] == shape):
            continue
        out.append((round(t, 3), shape))
    return out


def blink_track(seconds: float, eyes: str, every: float = 3.1) -> list:
    """The chosen eyes with a blink now and then. Not on eyes that are already closed."""
    track, t, k = [(0.0, eyes)], 1.4, 0
    while eyes not in ("blink", "happy") and t + .3 < seconds:
        track += [(round(t, 3), "blink"), (round(t + .13, 3), eyes)]
        k += 1
        t += every * (.7 + .6 * ((k * .618) % 1))
    return track


def at(track: list, t: float) -> str:
    name = track[0][1]
    for start, value in track:
        if start > t + 1e-6:
            break
        name = value
    return name
