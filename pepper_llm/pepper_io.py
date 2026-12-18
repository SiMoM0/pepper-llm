"""Remote NAOqi 2.5 connection. Only plays audio and reads state; changes no robot settings."""
import logging
import time

import qi

from . import config

log = logging.getLogger(__name__)
FRAMES_PER_CALL = 16384  # ALAudioDevice limit per sendRemoteBufferToOutput call
BYTES_PER_FRAME = 4      # stereo int16


class Pepper:
    def __init__(self, url=config.PEPPER_URL):
        self.session = qi.Session()
        self.session.connect(url)  # raises RuntimeError if unreachable
        self.audio = self.session.service("ALAudioDevice")
        log.info("connesso a Pepper %s", url)

    def play_pcm(self, pcm):
        """pcm: 48 kHz interleaved stereo int16 bytes, or an iterable of such pieces (played back to back)."""
        pieces = [pcm] if isinstance(pcm, bytes) else pcm
        step, end = FRAMES_PER_CALL * BYTES_PER_FRAME, time.time()
        for piece in pieces:
            end = max(end, time.time()) + len(piece) / BYTES_PER_FRAME / 48000  # when the robot will finish
            for i in range(0, len(piece), step):
                chunk = piece[i:i + step]
                self.audio.sendRemoteBufferToOutput(len(chunk) // BYTES_PER_FRAME, chunk)
        # the call returns while the robot is still playing: wait, so the mic does not hear Pepper itself
        time.sleep(max(0.0, end - time.time()))

    def close(self):
        self.session.close()
