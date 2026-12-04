#!/usr/bin/env python3
"""tone-check.py SESSION — measure a test recording made while a known tone played.

Prints both tracks' lengths and rates, how long the tone in others.wav lasted, its frequency,
and the longest near-silent run inside it (a cut). Run it with the installed venv's Python:

    ~/.local/share/clara/venv/bin/python scripts/tone-check.py <calls>/.raw/<session>

Only for test sessions: it reads audio, so never point it at a real call.
"""
from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np

LOUD = 0.01      # above this, the tone is playing
SILENT = 1e-4    # below this, inside the tone, a sample counts toward a cut


def read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        dtype = {2: np.int16, 4: np.int32}[w.getsampwidth()]
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype).astype(float) / np.iinfo(dtype).max
        return raw.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


def longest_run(mask: np.ndarray) -> int:
    edges = np.diff(np.concatenate(([0], mask.astype(int), [0])))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return int((ends - starts).max()) if len(starts) else 0


def main(session: Path) -> int:
    me, me_rate = read(session / "me.wav")
    others, rate = read(session / "others.wav")
    print(f"me.wav     {len(me) / me_rate:6.2f} s at {me_rate} Hz")
    print(f"others.wav {len(others) / rate:6.2f} s at {rate} Hz  (difference {len(others) / rate - len(me) / me_rate:+.2f} s)")
    loud = np.flatnonzero(np.abs(others) > LOUD)
    if not len(loud):
        print("tone       none found in others.wav")
        return 1
    tone = others[loud[0]:loud[-1]]
    peak = np.fft.rfftfreq(len(tone), 1 / rate)[np.argmax(np.abs(np.fft.rfft(tone)))]
    cut = longest_run(np.abs(tone) < SILENT) / rate * 1000
    print(f"tone       {len(tone) / rate:6.2f} s at {peak:.0f} Hz, longest cut {cut:.2f} ms")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1])))
