"""Voice loop: Pepper listens -> Whisper (it) -> LLM -> XTTS/Piper -> Pepper speaks.
Monitor + settings panel on http://127.0.0.1:8765, mirrored on Pepper's tablet (--no-tablet to disable). Ctrl+C to stop."""
import logging
import os
import sys
import time
import wave

import numpy as np

from pepper_llm import config, llm_client, monitor, stt, tts
from pepper_llm.controls import Controls
from pepper_llm.conversation import Conversation
from pepper_llm.mic import Mic
from pepper_llm.pepper_io import Pepper
from pepper_llm.tablet import Tablet

logging.basicConfig(filename="chat.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def save_wav(audio, text):
    """Keep the utterance and its transcript side by side, to compare STT models on real audio."""
    os.makedirs("recordings", exist_ok=True)
    base = time.strftime("recordings/%Y%m%d-%H%M%S")
    with wave.open(base + ".wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((audio * 32767).astype("<i2").tobytes())
    with open(base + ".txt", "w") as f:
        f.write(text + "\n")


def main():
    monitor.start()
    print(f"Monitor: http://127.0.0.1:{config.MONITOR_PORT}  (Ctrl+C per uscire)")
    emit = monitor.emit
    emit("state", text="avvio")
    stt.transcribe(np.zeros(16000, np.float32))  # load Whisper and the TTS before listening
    tts.load()
    conv = Conversation()
    pepper = Pepper()
    tablet = None
    if "--no-tablet" not in sys.argv:
        tablet = Tablet(pepper.session)
        monitor.add_sink(tablet.on_event)
    mic = Mic(pepper.session, on_level=lambda rms, thr: emit("level", rms=rms, thr=thr))
    monitor.set_controls(Controls(conv, mic, emit))

    def calibrate():
        emit("state", text="calibro")
        thr = mic.calibrate()
        emit("info", text=f"soglia microfono {thr:.0f}")
        return thr

    def speak(text):
        emit("state", text="parlo")
        pepper.play_pcm(tts.synthesize_stream(text))

    try:
        print(f"Soglia microfono: {calibrate():.0f}. Parla a Pepper.")
        while True:
            emit("state", text="in pausa" if mic.muted else "ascolto")
            item = mic.utterance()
            if isinstance(item, tuple) and item == ("calibrate",):  # item is audio (ndarray) or a panel command
                emit("note", text=f"microfono ricalibrato, soglia {calibrate():.0f}")
                continue
            mic.pause()
            try:
                if isinstance(item, tuple):  # typed in the web panel
                    kind, text = item
                    if kind == "speak":
                        emit("reply", text=text)
                        speak(text)
                        continue
                    emit("heard", text=text, typed=True)
                else:
                    emit("state", text="trascrivo")
                    t = time.time()
                    text = stt.transcribe(item)
                    if config.SAVE_AUDIO:
                        save_wav(item, text)
                    emit("heard", text=text or "(nulla di comprensibile)", secs=round(time.time() - t, 1))
                print("capito>", text or "(nulla)")
                if text:
                    emit("state", text="penso")
                    t = time.time()
                    reply = conv.ask(text, llm_client.chat)
                    emit("reply", text=reply, secs=round(time.time() - t, 1))
                    print("pepper>", reply)
                    speak(reply)
            except RuntimeError as e:  # LLMError and qi/NAOqi failures
                logging.error("%s", e)
                emit("error", text=str(e))
                print("[errore]", e)
            finally:
                mic.resume()
    except KeyboardInterrupt:
        pass
    finally:
        emit("state", text="fermo")
        if tablet:
            tablet.close()
        mic.close()
        pepper.close()
        print("\nCiao!")


if __name__ == "__main__":
    main()
