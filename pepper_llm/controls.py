"""Runtime settings and actions exposed on the web monitor. Values arriving from the page are untrusted:
every one is type-checked and clamped here. Changes are live and last until the program exits.
shortcut: not saved to disk; persist to a JSON file if you want them to survive a restart."""
from . import config, tts


class Controls:
    def __init__(self, conv, mic, emit):
        self.conv, self.mic, self.emit = conv, mic, emit
        s = config.SAMPLING
        self.spec = [
            # key, group, label, help, kind, (min, max, step) or options, getter, setter
            self._range("volume", "Voce", "Volume", "volume della voce di Pepper", 0.05, 1.0, 0.05,
                        lambda: config.TTS_GAIN, lambda v: setattr(config, "TTS_GAIN", v)),
            self._range("speed", "Voce", "Velocità", "1 = normale", 0.7, 1.5, 0.05,
                        lambda: config.TTS_SPEED, lambda v: setattr(config, "TTS_SPEED", v)),
            self._range("mic", "Ascolto", "Soglia microfono", "più alta = serve parlare più forte, meno rumori captati",
                        1.5, 8.0, 0.1, lambda: config.VAD_FACTOR, lambda v: setattr(config, "VAD_FACTOR", v)),
            self._range("silence", "Ascolto", "Attesa fine frase (s)", "silenzio dopo cui la frase è finita",
                        0.4, 2.5, 0.1, lambda: config.VAD_SILENCE_S, lambda v: setattr(config, "VAD_SILENCE_S", v)),
            self._range("beam", "Ascolto", "Precisione trascrizione", "1 = veloce, 5 = più precisa ma più lenta",
                        1, 5, 1, lambda: config.WHISPER_BEAM, lambda v: setattr(config, "WHISPER_BEAM", int(v))),
            self._select("style", "Risposte", "Stile", config.styles(), lambda: config.STYLE, self._set_style),
            self._range("temperature", "Risposte", "Temperatura", "più alta = risposte più imprevedibili e spinte",
                        0.2, 1.2, 0.05, lambda: s["temperature"], lambda v: s.__setitem__("temperature", v)),
            self._range("sentences", "Risposte", "Frasi massime", "lunghezza delle risposte",
                        1, 5, 1, lambda: config.MAX_SENTENCES, lambda v: setattr(config, "MAX_SENTENCES", int(v))),
            self._range("turns", "Risposte", "Memoria (scambi)", "quanti scambi recenti ricorda",
                        1, 20, 1, lambda: conv.max_turns, lambda v: setattr(conv, "max_turns", int(v))),
        ]
        if tts.speakers():
            self.spec.insert(2, self._select("speaker", "Voce", "Voce", tts.speakers(),
                                             lambda: config.XTTS_SPEAKER, tts.set_speaker))
        self.by_key = {c["key"]: c for c in self.spec}

    @staticmethod
    def _range(key, group, label, help_, lo, hi, step, get, set_):
        return dict(key=key, group=group, label=label, help=help_, kind="range",
                    min=lo, max=hi, step=step, get=get, set=set_)

    @staticmethod
    def _select(key, group, label, options, get, set_):
        return dict(key=key, group=group, label=label, help="", kind="select", options=options, get=get, set=set_)

    def _set_style(self, style):
        config.STYLE = style
        self.conv.system["content"] = config.build_prompt(style)

    def describe(self):
        out = [{k: v for k, v in c.items() if k not in ("get", "set")} | {"value": c["get"]()} for c in self.spec]
        return {"controls": out, "muted": self.mic.muted}

    def set(self, key, value):
        """Validate, clamp, apply; returns the value actually set. ValueError on bad input."""
        c = self.by_key.get(key)
        if c is None:
            raise ValueError(f"impostazione sconosciuta: {key!r}")
        if c["kind"] == "select":
            if value not in c["options"]:
                raise ValueError(f"valore non valido per {key}")
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} deve essere un numero")
            value = min(max(float(value), c["min"]), c["max"])
            value = round(round(value / c["step"]) * c["step"], 4)
        c["set"](value)
        return c["get"]()

    def action(self, name, text=""):
        if name == "reset":
            self.conv.reset()
            return "conversazione azzerata"
        if name == "calibrate":
            self.mic.command("calibrate")
            return "ricalibro: stai in silenzio 2 secondi"
        if name in ("mute", "unmute"):
            self.mic.muted = name == "mute"
            self.emit("state", text="in pausa" if self.mic.muted else "ascolto")
            return "ascolto in pausa" if self.mic.muted else "ascolto ripreso"
        if name in ("text", "speak"):
            text = " ".join(str(text).split())[:config.MAX_INPUT_CHARS]
            if not text:
                raise ValueError("testo vuoto")
            self.mic.command(name, text)
            return "inviato"
        raise ValueError(f"azione sconosciuta: {name!r}")
