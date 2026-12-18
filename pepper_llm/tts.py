"""Italian TTS off-robot. Output: 48 kHz stereo int16 bytes, the format ALAudioDevice plays.
Engines: "xtts" (Coqui XTTS-v2 on the PC GPU, streaming) or "piper" (CPU, lighter)."""
import logging
import os

import numpy as np

from . import config

log = logging.getLogger(__name__)
OUT_RATE = 48000
_engine = None


def synthesize_stream(text):
    """Yields Pepper-ready PCM pieces as soon as they are generated."""
    global _engine
    _engine = _engine or (_Xtts() if config.TTS_ENGINE == "xtts" else _Piper())
    yield from _engine.stream(text)


def synthesize(text):
    return b"".join(synthesize_stream(text))


def load():
    """Load the engine up front (XTTS takes ~30 s) instead of on the first reply."""
    list(synthesize_stream("Ok."))


def speakers():
    """Voices selectable at runtime (XTTS only)."""
    return sorted(_engine.model.speaker_manager.speakers) if isinstance(_engine, _Xtts) else []


def set_speaker(name):
    _engine.latent, _engine.embedding = _engine.model.speaker_manager.speakers[name].values()
    config.XTTS_SPEAKER = name


class _Piper:
    def __init__(self):
        from piper_tts import PiperVoice, SynthesisConfig
        self.voice = PiperVoice.load(config.PIPER_VOICE)
        # more pitch/timing variation than Piper's defaults (0.667 / 0.8): livelier intonation
        self.cfg = SynthesisConfig(noise_scale=config.TTS_NOISE, noise_w_scale=config.TTS_NOISE_W,
                                   length_scale=config.TTS_LENGTH)

    def stream(self, text):
        for chunk in self.voice.synthesize(text, syn_config=self.cfg):  # one chunk per sentence
            yield to_pepper_pcm(chunk.audio_float_array, chunk.sample_rate)


class _Xtts:
    def __init__(self):
        os.environ.setdefault("COQUI_TOS_AGREED", "1")  # CPML (non-commercial) licence, accepted by the user
        import torch
        from TTS.api import TTS
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device).synthesizer.tts_model
        self.latent, self.embedding = self.model.speaker_manager.speakers[config.XTTS_SPEAKER].values()
        log.info("XTTS su %s, voce %s", device, config.XTTS_SPEAKER)

    def stream(self, text):
        prev = None
        for ch in self.model.inference_stream(text, "it", self.latent, self.embedding,
                                              speed=config.TTS_SPEED, enable_text_splitting=True):
            y, prev = upsample2(ch.detach().float().cpu().numpy(), prev)  # XTTS outputs 24 kHz
            yield _pcm(y)


def upsample2(x, prev=None):
    """24 -> 48 kHz for streamed chunks: linear interpolation that carries the previous chunk's
    last sample, so chunk boundaries stay continuous (no clicks). Returns (out, new_prev)."""
    if len(x) == 0:
        return x, prev
    if prev is None:
        xs, t = x, np.arange(0, len(x) - 1 + 1e-9, 0.5)
    else:
        xs, t = np.concatenate([[prev], x]), np.arange(0.5, len(x) + 1e-9, 0.5)
    return np.interp(t, np.arange(len(xs)), xs), x[-1]


def resample(audio, rate, out_rate=OUT_RATE):
    """Band-limited FFT resampling of a whole sentence (cleaner than linear interpolation, no scipy)."""
    n_out = int(round(len(audio) * out_rate / rate))
    spec = np.fft.rfft(audio)
    out = np.zeros(n_out // 2 + 1, dtype=complex)
    k = min(len(spec), len(out))
    out[:k] = spec[:k]
    return np.fft.irfft(out, n_out) * (n_out / len(audio))


def to_pepper_pcm(audio, rate):
    return _pcm(resample(np.asarray(audio, np.float32), rate))


def _pcm(audio48k):
    pcm = (np.clip(audio48k * config.TTS_GAIN, -1, 1) * 32767).astype("<i2")
    return np.repeat(pcm, 2).tobytes()  # mono -> interleaved stereo
