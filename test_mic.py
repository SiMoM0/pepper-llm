"""Offline self-check of utterance detection (no robot): .venv/bin/python test_mic.py"""
import queue

import numpy as np

from pepper_llm import config
from pepper_llm.mic import Mic

N = 1365  # samples per NAOqi callback at 16 kHz


def frame(amp):
    return (np.random.default_rng(0).standard_normal(N) * amp).astype("<i2")


m = Mic.__new__(Mic)  # skip __init__: no robot session
m.q, m.paused, m.on_level = queue.Queue(), False, lambda *a: None
for _ in range(20):
    m.q.put(frame(50))
assert 300 <= m.calibrate(1.0) < 400  # noise ~50 rms -> threshold = max(150, VAD_MIN_RMS=300)

m.q = queue.Queue()
seq = [50] * 5 + [2000] * 2 + [50] * 12      # 0.17 s click: must be ignored
seq += [50] * 3 + [2000] * 15 + [50] * 12    # ~1.3 s speech then silence
for a in seq:
    m.q.put(frame(a))
audio = m.utterance()
secs = len(audio) / 16000
assert 1.2 < secs < 2.5, secs           # speech + pre-roll + trailing silence, click dropped
assert audio.dtype == np.float32 and np.abs(audio).max() <= 1
print("ok")

# commands from the web panel come back as tuples, and survive resume() while audio is dropped
m.q = queue.Queue()
m.q.put(frame(50)); m.command("text", "ciao")
m.paused = True
config.MIC_TAIL_S = 0
m.resume()
assert m.utterance() == ("text", "ciao")
config.VAD_FACTOR = 6.0
assert m.threshold == max(m.noise * 6.0, config.VAD_MIN_RMS)  # slider applies live
print("commands ok")
