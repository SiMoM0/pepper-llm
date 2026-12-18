"""Offline self-check of the settings panel (no robot, no LLM): .venv/bin/python test_controls.py"""
import json
import queue
import time
import urllib.error
import urllib.request

from pepper_llm import config, monitor
from pepper_llm.controls import Controls
from pepper_llm.conversation import Conversation


class FakeMic:
    muted = False
    def __init__(self): self.q = queue.Queue()
    def command(self, *c): self.q.put(c)


conv, mic, events = Conversation(), FakeMic(), []
c = Controls(conv, mic, lambda *a, **k: events.append((a, k)))

assert c.set("volume", 7) == 1.0                    # clamped to max
assert c.set("volume", 0.333) == 0.35               # snapped to step
assert c.set("sentences", 3.4) == 3 and config.MAX_SENTENCES == 3
assert c.set("turns", 0) == 1 and conv.max_turns == 1
for bad in [("volume", "alto"), ("volume", True), ("nope", 1), ("style", "inesistente")]:
    try:
        c.set(*bad); assert False, bad
    except ValueError:
        pass
c.set("style", "normale")
assert conv.system["content"].startswith(open("prompts/normale.md").read().strip()[:40])
c.set("style", "irriverente")

assert c.action("text", "  ciao   Pepper ") == "inviato" and mic.q.get() == ("text", "ciao Pepper")
try:
    c.action("text", "   "); assert False
except ValueError:
    pass
c.action("mute"); assert mic.muted
c.action("unmute"); assert not mic.muted
conv.history = [1, 2]; c.action("reset"); assert conv.history == []

# HTTP: our page may POST JSON; other origins / form posts are refused
config.MONITOR_PORT = 8799
monitor.set_controls(c); srv = monitor.start(); time.sleep(0.2)
U = "http://127.0.0.1:8799"
def post(path, body, ctype="application/json", origin=None):
    h = {"Content-Type": ctype}
    if origin: h["Origin"] = origin
    req = urllib.request.Request(U + path, data=json.dumps(body).encode(), headers=h)
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.load(r)
    except urllib.error.HTTPError as e: return e.code, json.load(e)
assert post("/settings", {"key": "volume", "value": 0.5}) == (200, {"value": 0.5})
assert post("/settings", {"key": "volume", "value": 0.5}, origin=U)[0] == 200
assert post("/settings", {"key": "volume", "value": 1}, origin="http://evil.example")[0] == 403
assert post("/settings", {"key": "volume", "value": 1}, ctype="text/plain")[0] == 403
assert post("/settings", {"key": "volume", "value": "x"})[0] == 400
assert post("/action", {"action": "boom"})[0] == 400
s = json.load(urllib.request.urlopen(U + "/settings"))
assert {x["key"] for x in s["controls"]} >= {"volume", "mic", "style", "temperature"}
srv.shutdown()
print("ok")
