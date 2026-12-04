#!/usr/bin/env python3
"""Record the mic and the call audio into SESSION/me.wav and SESSION/others.wav.

Usage: record.py SESSION MIC_DEVICE CAPTURE_DEVICE   (MIC_DEVICE "default" = system input)
       record.py --list           the input names it can open, one per line ("clara devices")
       record.py --check NAME…    exit 1 unless each NAME opens as is ("clara doctor")

Replaces ffmpeg's avfoundation input, which silently drops 5-10% of the BlackHole
audio in ~12 ms pieces and leaves the call track garbled. PortAudio reads every
sample. Tracks are written mono, 16-bit, at each device's own rate: the
transcriber resamples when it decodes them. Stops cleanly on SIGTERM or SIGINT.
"""
import queue
import signal
import sys
import wave

import numpy as np
import sounddevice as sd


def inputs() -> list[tuple[int, str]]:
    """Every input device PortAudio sees, as (index, name). The one list that `clara devices`
    shows, `clara doctor` checks and the recorder opens, so the three can't disagree."""
    return [(i, d["name"]) for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]


def input_index(name: str) -> int | None:
    """The device a config name opens: "default" or an exact name, never a partial one."""
    if name == "default":
        return sd.default.device[0]
    return next((i for i, n in inputs() if n == name), None)


def find_input(name: str) -> int:
    index = input_index(name)
    if index is None:
        sys.exit(f"input device not found: {name!r}")
    return index


def list_inputs() -> int:
    default = sd.default.device[0]
    for i, name in inputs():
        print(name + (" (default)" if i == default else ""))
    return 0


def check_inputs(names: list[str]) -> int:
    missing = [n for n in names if input_index(n) is None]
    for n in missing:
        print(f"not found: {n}")
    return 1 if missing else 0


def main() -> None:
    if sys.argv[1:2] == ["--list"]:
        sys.exit(list_inputs())
    if sys.argv[1:2] == ["--check"]:
        sys.exit(check_inputs(sys.argv[2:]))
    session, mic, capture = sys.argv[1:4]
    q: queue.Queue = queue.Queue()
    stop = []
    signal.signal(signal.SIGTERM, lambda *_: stop.append(1))
    signal.signal(signal.SIGINT, lambda *_: stop.append(1))

    tracks, streams = [], []
    for k, (fname, dev_name) in enumerate((("me.wav", mic), ("others.wav", capture))):
        dev = find_input(dev_name)
        info = sd.query_devices(dev)
        rate, ch = int(info["default_samplerate"]), min(2, info["max_input_channels"])
        w = wave.open(f"{session}/{fname}", "wb")
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        tracks.append(w)
        # Callbacks only queue the audio; the main thread writes it.
        cb = lambda data, frames, t, status, k=k: q.put((k, data.mean(axis=1), bool(status)))
        streams.append(sd.InputStream(device=dev, channels=ch, samplerate=rate, dtype="float32", callback=cb))
        print(f"{fname}: {info['name']} @ {rate} Hz", file=sys.stderr, flush=True)

    def write(k, data):
        # wave patches the header on every write, so a crashed recording stays readable
        tracks[k].writeframes((np.clip(data, -1, 1) * 32767).astype("<i2").tobytes())

    glitches = [0, 0]
    for s in streams:
        s.start()
    while not stop:
        try:
            k, data, flagged = q.get(timeout=0.2)
        except queue.Empty:
            continue
        glitches[k] += flagged
        write(k, data)
    for s in streams:
        s.stop(); s.close()
    while not q.empty():
        k, data, _ = q.get()
        write(k, data)
    for w in tracks:
        w.close()
    if any(glitches):
        print(f"overflow/underflow callbacks: me {glitches[0]}, others {glitches[1]}", file=sys.stderr)


if __name__ == "__main__":
    main()
