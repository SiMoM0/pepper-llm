"""Bomba Bot on Pepper's tablet: Pepper taunts you when you lose and hypes you when you win.
Nothing is installed on the robot (see pepper_llm/tablet_game.py).

Usage:  .venv/bin/python game.py [--no-llm]
  Starts the LLM server on the workstation if needed (and stops it on exit), so Pepper improvises;
  with --no-llm, or if the GPU is busy, it uses canned lines. Ctrl+C to quit."""
import logging
import os
import sys

from pepper_llm import config
from pepper_llm.tablet_game import TabletGame

logging.basicConfig(filename="chat.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
GAME_JS = os.path.join(config.ROOT, "game", "bombabot.js")

CANNED = {
    "lose": ["Ahahah, hai perso di nuovo. Che skill issue.", "Niente di niente, complimenti campione.",
             "Ma che cazzo stai facendo? Neanche un simbolo in fila.", "Perdi pure contro un tablet, fra.",
             "Un altro giro buttato. Continua così, mi diverto."],
    "meh": ["Hai vinto meno di quello che hai puntato. Tecnicamente hai perso, genio.",
            "Briciole. Che emozione, davvero."],
    "win": ["Dai, finalmente! Vai così!", "Bella! Adesso non ti fermare!", "Ecco, questo sì che è giocare!",
            "Grande! Ancora un giro, dai!"],
    "big": ["Madonna, che botta! Sei una macchina!", "Ma che colpo pazzesco! Vai, vai, vai!",
            "Questa è leggendaria, fra! Non ti fermare adesso!"],
    "broke": ["Hai finito i crediti. Che disastro, ricarica e riprova a farti umiliare.",
              "Zero crediti. Ti ho visto, sai."],
}
ASK = {
    "lose": "prendilo in giro in modo cattivo",
    "meh": "fagli notare con sarcasmo che ha vinto meno di quanto ha puntato",
    "win": "gasalo e incitalo a continuare",
    "big": "esalta il colpo in modo esagerato e incitalo a continuare",
    "broke": "prendilo in giro perché ha finito i crediti",
}


def classify(ev):
    if ev.get("type") == "refill":
        return "broke"
    win, bet = ev.get("win", 0), ev.get("bet", 1)
    if win == 0:
        return "lose"
    if win < bet:
        return "meh"
    return "big" if win >= 10 * bet else "win"


def facts(kind, ev, streak):
    if kind == "broke":
        return "Il giocatore ha finito i crediti e ha dovuto ricaricare."
    return (f"Sta giocando a Bomba Bot sul tuo tablet: ha puntato {ev.get('bet')} crediti e ne ha vinti "
            f"{ev.get('win')}; ora ha {ev.get('credits')} crediti" + (f", {streak} sconfitte di fila." if streak > 1 else "."))


def main():
    game = TabletGame(GAME_JS, use_llm="--no-llm" not in sys.argv)
    state = {"streak": 0}

    def on_event(ev):
        if ev.get("type") not in ("round", "refill"):
            return
        kind = classify(ev)
        state["streak"] = state["streak"] + 1 if kind in ("lose", "meh") else 0
        game.react(ASK[kind], facts(kind, ev, state["streak"]), CANNED[kind])

    print("Bomba Bot è sul tablet di Pepper. Ctrl+C per chiudere.")
    game.run(on_event)


if __name__ == "__main__":
    main()
