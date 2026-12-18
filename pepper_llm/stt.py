"""Italian speech-to-text with faster-whisper (PC GPU if available, else CPU)."""
import ctypes
import glob
import logging
import os
import sys

import numpy as np

from . import config

log = logging.getLogger(__name__)
_model = None


def _preload_cuda_libs():
    """cuBLAS/cuDNN come as pip wheels in the venv; load them so ctranslate2 finds them without LD_LIBRARY_PATH."""
    for lib in ("cublas/lib/libcublasLt.so.12", "cublas/lib/libcublas.so.12", "cudnn/lib/libcudnn*.so.9"):
        for path in sorted(glob.glob(os.path.join(sys.prefix, "lib/python3*/site-packages/nvidia", lib))):
            ctypes.CDLL(path, mode=ctypes.RTLD_GLOBAL)


def _load():
    from faster_whisper import WhisperModel
    if config.WHISPER_DEVICE in ("cuda", "auto"):
        try:
            _preload_cuda_libs()
            m = WhisperModel(config.WHISPER_MODEL, device="cuda", compute_type="float16")
            list(m.transcribe(np.zeros(16000, np.float32), language="it")[0])  # missing cuDNN fails only here
            return m
        except (OSError, RuntimeError, ValueError) as e:
            if config.WHISPER_DEVICE == "cuda":
                raise
            log.warning("Whisper su GPU non disponibile (%s), uso la CPU", e)
    return WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")


def transcribe(audio):
    """audio: float32 mono 16 kHz. Returns the text ("" if nothing intelligible)."""
    global _model
    _model = _model or _load()
    # vad_filter drops non-speech, which is where Whisper hallucinates ("Sottotitoli a cura di...")
    segments, _ = _model.transcribe(audio, language="it", beam_size=config.WHISPER_BEAM, vad_filter=True,
                                    condition_on_previous_text=False,
                                    initial_prompt="Conversazione in italiano con Pepper, un robot a Padova.")
    return drop_hallucinations(" ".join(s.text.strip() for s in segments).strip())


# Whisper invents these on noise (learned from YouTube subtitles); seen on Pepper's real recordings
_HALLUCINATIONS = ("grazie per la visione", "sottotitoli", "amara.org", "iscriviti al canale",
                   "grazie per l'ascolto", "grazie a tutti")


def drop_hallucinations(text):
    low = text.lower().strip(" .!?")
    return "" if any(low == h or low.startswith(h) for h in _HALLUCINATIONS) else text
