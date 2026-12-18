"""Offline self-check of the TTS resamplers: .venv/bin/python test_tts.py"""
import numpy as np

from pepper_llm.tts import resample, upsample2

# streamed 2x upsampling must equal upsampling the whole signal at once (no seams between chunks)
x = np.sin(2 * np.pi * 300 * np.arange(2400) / 24000)
whole, _ = upsample2(x)
parts, prev = [], None
for c in np.array_split(x, 7):
    y, prev = upsample2(c, prev)
    parts.append(y)
assert np.allclose(np.concatenate(parts), whole)
assert len(whole) == 2 * len(x) - 1

y = resample(np.sin(2 * np.pi * 440 * np.arange(22050) / 22050), 22050)
assert len(y) == 48000 and abs(np.argmax(np.abs(np.fft.rfft(y))) - 440) <= 1
print("ok")

from pepper_llm.stt import drop_hallucinations
assert drop_hallucinations("Grazie per la visione!") == ""
assert drop_hallucinations("Sottotitoli a cura di QTSS") == ""
assert drop_hallucinations("Grazie a tutti.") == ""
assert drop_hallucinations("Grazie.") == "Grazie."
assert drop_hallucinations("Non capisci un cazzo!") == "Non capisci un cazzo!"
print("hallucinations ok")
