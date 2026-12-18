"""Shared runner for games shown on Pepper's tablet, with Pepper commenting out loud.
Nothing is installed on the robot: the game JS is injected into the tablet's browser with executeJS,
the page reports events with ALTabletBinding.raiseEvent (-> ALTabletService.onJSEvent), and the
webview is closed on exit."""
import collections
import difflib
import json
import logging
import os
import queue
import random
import subprocess
import threading
import urllib.request

from . import config, llm_client, tts
from .pepper_io import Pepper

log = logging.getLogger(__name__)
WS_SCRIPT = os.path.join(config.ROOT, "ws_ollama.sh")
# a random angle per comment: the small model otherwise falls back on the same few lines
ANGLES = ["con un paragone assurdo", "come un telecronista sportivo", "con una domanda retorica",
          "con una battuta secca", "con finta pietà", "con un riferimento a internet o ai meme",
          "con un'esagerazione", "come un nonno deluso", "con sarcasmo gelido", "con entusiasmo esagerato",
          "con una minaccia scherzosa", "parlando di te stesso come robot"]


def similar(a, b):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.55


def server_up():
    try:
        urllib.request.urlopen(f"{config.OLLAMA_URL}/api/version", timeout=2).read()
        return True
    except OSError:
        return False


def warm_up():
    """Load the model into VRAM now, so the first comment is not a canned line."""
    body = json.dumps({"model": config.MODEL}).encode()  # generate with no prompt = just load
    req = urllib.request.Request(f"{config.OLLAMA_URL}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=90).read()
    except OSError as e:
        log.warning("warm-up LLM fallito: %s", e)


class TabletGame:
    def __init__(self, js_file, use_llm=True):
        self.js_file, self.use_llm = js_file, use_llm
        self.started_server = False
        if use_llm and not server_up():
            # starts our private server on the workstation (refuses if the GPU is busy) + the tunnel
            print("Avvio il server del modello sulla workstation...")
            self.started_server = subprocess.run([WS_SCRIPT, "start"]).returncode == 0 and server_up()
            if not self.started_server:
                print("Server non disponibile: Pepper userà le frasi pronte.")
                subprocess.run([WS_SCRIPT, "stop"], stdout=subprocess.DEVNULL)
        if use_llm and server_up():
            threading.Thread(target=warm_up, daemon=True).start()
        config.TIMEOUT_S = 8  # a slow reaction is worse than a canned one
        self.recent = collections.deque(maxlen=8)  # last lines said, to avoid repeating them
        self.pepper = Pepper()
        self.ts = self.pepper.session.service("ALTabletService")
        self.events = queue.Queue()
        self._sig = self.ts.onJSEvent.connect(self.events.put)
        self._loader = threading.Thread(target=tts.load, daemon=True)  # XTTS takes ~30 s: load while playing
        self._loader.start()
        self._speaking = threading.Lock()

    def line(self, instruction, facts, canned):
        """One short spoken line: improvised by the LLM in the current style, or a canned one."""
        text = None
        avoid = (" Frasi già dette, NON ripeterle né copiarne l'inizio: " + " | ".join(self.recent)) if self.recent else ""
        for _ in range(2 if self.use_llm else 0):  # one retry if it repeats itself
            msg = [{"role": "system", "content": config.SYSTEM_PROMPT},
                   {"role": "user", "content": f"(Evento di gioco, non detto dall'utente.) {facts} "
                                               f"Reagisci a voce con UNA frase di massimo 15 parole, {random.choice(ANGLES)}: "
                                               f"{instruction}.{avoid}"}]
            try:
                text = llm_client.trim(llm_client.chat(msg, {"temperature": 1.0}), max_sentences=1)
            except llm_client.LLMError as e:
                log.warning("LLM non disponibile, frase pronta: %s", e)
                text = None
                break
            if not any(similar(text, r) for r in self.recent):
                break
            log.info("frase ripetuta, riprovo: %s", text)
            text = None
        if not text:
            text = random.choice([c for c in canned if c not in self.recent] or canned)
        self.recent.append(text)
        return text

    def react(self, instruction, facts, canned, wait=0):
        """Comment in the background; dropped if Pepper is still talking after `wait` seconds."""
        def go():
            if self._speaking.acquire(timeout=wait):  # released by _react
                self._react(instruction, facts, canned)
        threading.Thread(target=go, daemon=True).start()

    def _react(self, instruction, facts, canned):
        try:
            text = self.line(instruction, facts, canned)
            self.ts.executeJS(f"window.bb && bb.say({json.dumps(text)})")
            print(f"pepper> {text}")
            self._loader.join()
            self.pepper.play_pcm(tts.synthesize_stream(text))
        except RuntimeError as e:
            log.error("reazione: %s", e)
        finally:
            self._speaking.release()

    def run(self, handler):
        """Show the game and feed each JSON event to handler(ev) until Ctrl+C."""
        self.ts.showWebview()
        threading.Event().wait(1)  # webview needs a moment before it runs JS
        with open(self.js_file, encoding="utf-8") as f:
            self.ts.executeJS(f.read())
        try:
            while True:
                try:
                    ev = json.loads(self.events.get())
                except ValueError:
                    continue
                if isinstance(ev, dict):
                    log.info("evento gioco %s", ev)
                    handler(ev)
        except KeyboardInterrupt:
            pass
        finally:
            self.ts.onJSEvent.disconnect(self._sig)
            self.ts.hideWebview()
            self.pepper.close()
            if self.started_server:  # stop only what this game started; the GPU is shared
                subprocess.run([WS_SCRIPT, "stop"])
            print("\nGioco chiuso, tablet ripristinato.")
