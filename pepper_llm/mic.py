"""Remote capture of Pepper's front mic (16 kHz mono int16) with energy-based utterance detection.

NAOqi calls processRemote() on a service registered in our session, so the robot must reach
this PC on LISTEN_PORT (firewall rule: allow only from Pepper's IP)."""
import logging
import queue
import time

import numpy as np

from . import config

log = logging.getLogger(__name__)
RATE = 16000
SERVICE = "PepperLLMListener"


class Mic:
    def __init__(self, session, on_level=lambda rms, thr: None):
        self.session, self.on_level = session, on_level
        self.q = queue.Queue()      # audio frames (ndarray) and commands from the web panel (tuples)
        self.paused = False         # while Pepper speaks
        self.muted = False          # listening paused from the web panel
        self.noise = 0.0
        session.listen(f"tcp://{config.LISTEN_IP}:{config.LISTEN_PORT}")
        self.sid = session.registerService(SERVICE, self)
        self.audio = session.service("ALAudioDevice")
        for attempt in range(20):  # NAOqi needs a moment before it can see a freshly registered service
            try:
                self.audio.setClientPreferences(SERVICE, RATE, 3, 0)  # 3 = front mic, mono
                break
            except RuntimeError:
                if attempt == 19:
                    session.unregisterService(self.sid)
                    raise RuntimeError(f"Pepper non raggiunge {config.LISTEN_IP}:{config.LISTEN_PORT}: "
                                       "regola firewall presente?")
                time.sleep(0.25)
        self.audio.subscribe(SERVICE)

    def processRemote(self, nb_channels, nb_samples, timestamp, buf):  # called by NAOqi
        if not (self.paused or self.muted):
            self.q.put(np.frombuffer(bytes(buf), dtype="<i2"))

    def pause(self):
        self.paused = True

    def resume(self):
        time.sleep(config.MIC_TAIL_S)  # let Pepper's own voice die out
        with self.q.mutex:  # drop audio heard meanwhile, keep queued commands
            kept = [x for x in self.q.queue if isinstance(x, tuple)]
            self.q.queue.clear()
            self.q.queue.extend(kept)
        self.paused = False

    def command(self, *cmd):
        """Queue a command for the main loop; utterance() returns it as a tuple."""
        self.q.put(cmd)

    @property
    def threshold(self):
        # computed live so the sensitivity slider takes effect immediately
        return max(self.noise * config.VAD_FACTOR, config.VAD_MIN_RMS)

    def calibrate(self, seconds=1.5):
        """Noise floor of the room -> speech threshold."""
        rms, got, commands = [], 0, []
        while got < seconds * RATE:
            f = self.q.get(timeout=5)
            if isinstance(f, tuple):
                commands.append(f)
                continue
            rms.append(self._rms(f))
            got += len(f)
        for c in commands:
            self.q.put(c)
        self.noise = float(np.median(rms))
        log.info("rumore %.0f -> soglia %.0f", self.noise, self.threshold)
        return self.threshold

    def utterance(self):
        """Block until one utterance is captured: float32 audio in [-1, 1], or a command tuple."""
        pre, speech, silent_s, started = [], [], 0.0, False
        while True:
            f = self.q.get()
            if isinstance(f, tuple):
                return f
            rms, dur = self._rms(f), len(f) / RATE
            self.on_level(rms, self.threshold)
            if not started:
                pre = (pre + [f])[-4:]  # ~0.3 s pre-roll so the first syllable is kept
                if rms > self.threshold:
                    started, speech = True, list(pre)
                continue
            speech.append(f)
            silent_s = silent_s + dur if rms < self.threshold else 0.0
            total = sum(len(x) for x in speech) / RATE
            if silent_s >= config.VAD_SILENCE_S or total >= config.MAX_UTTERANCE_S:
                if total - silent_s >= config.MIN_SPEECH_S:
                    return np.concatenate(speech).astype(np.float32) / 32768
                pre, speech, silent_s, started = [], [], 0.0, False  # too short: a click or noise

    @staticmethod
    def _rms(f):
        return float(np.sqrt(np.mean(f.astype(np.float32) ** 2)))

    def close(self):
        try:
            self.audio.unsubscribe(SERVICE)
        finally:
            self.session.unregisterService(self.sid)
