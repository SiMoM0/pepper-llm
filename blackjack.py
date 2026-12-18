"""Blackjack on Pepper's tablet (1-4 players, Pepper is the dealer). Pepper mocks busts, insults
moves that break basic strategy, and compliments 20, 21 and blackjack.
Nothing is installed on the robot (see pepper_llm/tablet_game.py).

Usage:  .venv/bin/python blackjack.py [--no-llm]
  Starts the LLM server on the workstation if needed (and stops it on exit), so Pepper improvises;
  with --no-llm, or if the GPU is busy, it uses canned lines. Ctrl+C to quit."""
import logging
import os
import sys

from pepper_llm import config
from pepper_llm.tablet_game import TabletGame

logging.basicConfig(filename="chat.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
GAME_JS = os.path.join(config.ROOT, "game", "blackjack.js")
ACTION_IT = {"hit": "chiedere carta", "stand": "stare", "double": "raddoppiare"}


def recommended(total, soft, dealer, can_double):
    """Basic strategy, 6 decks, dealer stands on soft 17, no split. dealer: upcard value 2..11 (ace = 11)."""
    d = dealer
    if soft:
        if total >= 19:
            return "stand"
        if total == 18:
            if 3 <= d <= 6:
                return "double" if can_double else "stand"
            return "stand" if d in (2, 7, 8) else "hit"
        if total == 17:
            return "double" if can_double and 3 <= d <= 6 else "hit"
        if total in (15, 16):
            return "double" if can_double and 4 <= d <= 6 else "hit"
        if total in (13, 14):
            return "double" if can_double and 5 <= d <= 6 else "hit"
        return "hit"
    if total >= 17:
        return "stand"
    if total >= 13:
        return "stand" if d <= 6 else "hit"
    if total == 12:
        return "stand" if 4 <= d <= 6 else "hit"
    if total == 11:
        return "double" if can_double and d <= 10 else "hit"
    if total == 10:
        return "double" if can_double and d <= 9 else "hit"
    if total == 9:
        return "double" if can_double and 3 <= d <= 6 else "hit"
    return "hit"


def is_grave(action, total, soft):
    """Blunders anyone should avoid, as opposed to subtle strategy deviations."""
    return ((action in ("hit", "double") and not soft and total >= 17)
            or (action == "stand" and total <= 11)
            or (action == "stand" and soft and total <= 16))


CANNED = {
    "grave": ["Ma che cazzo fai? Questa è una mossa da rincoglionito.", "Madonna, no. Hai appena buttato i soldi nel cesso.",
              "Ma sei serio? Neanche un bambino giocherebbe così."],
    "wrong": ["Mossa sbagliata, genio. Studiati la strategia.", "Mh, non era la mossa giusta. Skill issue.",
              "Ecco, così si perde. Bravo."],
    "bust": ["Sballato! Ahahah, che disastro.", "Oltre ventuno, complimenti campione.", "Sballato. Te la sei cercata."],
    "bj": ["Blackjack! Ok, questa te la concedo, sei un grande.", "Blackjack, madonna che fortuna sfacciata!"],
    "21": ["Ventuno! Bella mano, fra.", "Ventuno secco, rispetto."],
    "20": ["Venti, niente male. Vediamo se ti basta.", "Venti, bella mano."],
    "refill": ["Hai già finito i soldi? Che pena.", "Ricarica, ricarica, tanto li perdi di nuovo."],
    "dealer_bust": ["Ho sballato io, porca miseria. Godetevela finché dura.", "Sballato il banco. Non abituatevi."],
    "dealer_wins": ["Il banco vince sempre, sfigati.", "Tutto mio. Grazie per i soldi."],
    "dealer_loses": ["Ok, mi avete battuto. Culo, solo culo.", "Avete vinto voi, ma non vi gasate troppo."],
    "mixed": ["Qualcuno vince, qualcuno piange. Il solito.", "Mezzo tavolo mi paga, l'altra metà ha avuto culo."],
}
ASK = {
    "grave": "insultalo pesantemente per la mossa stupida",
    "wrong": "prendilo in giro perché ha sbagliato mossa",
    "bust": "prendilo in giro perché ha sballato",
    "bj": "fagli i complimenti sinceri e entusiasti per il blackjack, senza insultarlo",
    "21": "fagli i complimenti sinceri perché ha fatto ventuno, senza insultarlo",
    "20": "fagli un complimento sincero perché ha fatto venti, senza insultarlo",
    "refill": "prendilo in giro perché ha finito i crediti",
    "dealer_bust": "tu sei il banco e hai sballato: lamentati in modo comico",
    "dealer_wins": "tu sei il banco e hai vinto: vantati e sfotti chi ha perso",
    "dealer_loses": "tu sei il banco e hai perso: ammettilo a denti stretti, da rosicone",
    "mixed": "tu sei il banco: sfotti chi ha perso e rosica con chi ha vinto",
}


def reaction(ev):
    """(kind, facts) for an event worth a comment, else None."""
    who = str(ev.get("player", "Il giocatore"))[:20]  # typed on the tablet: keep it short in the prompt
    t = ev.get("type")
    if t == "decision":
        rec = recommended(ev["total"], ev["soft"], ev["dealer"], ev["can_double"])
        if ev["action"] == rec:
            return None
        kind = "grave" if is_grave(ev["action"], ev["total"], ev["soft"]) else "wrong"
        hand = f"{'soft ' if ev['soft'] else ''}{ev['total']}"
        dealer = "un asso" if ev["dealer"] == 11 else f"un {ev['dealer']}"
        return kind, (f"A blackjack {who} ha deciso di {ACTION_IT[ev['action']]} con {hand} contro {dealer} del banco, "
                      f"mentre la mossa giusta era {ACTION_IT[rec]}.")
    if t == "hand_end":
        if ev.get("bust"):
            return "bust", f"A blackjack {who} ha sballato con {ev['total']}."
        if ev.get("blackjack"):
            return "bj", f"A blackjack {who} ha fatto blackjack."
        if ev.get("total") in (20, 21):
            return str(ev["total"]), f"A blackjack {who} si è fermato a {ev['total']}."
    if t == "round":
        res = ev.get("results", [])
        won = [r["player"] for r in res if r["net"] > 0]
        lost = [r["player"] for r in res if r["net"] < 0]
        if not won and not lost:
            return None
        names = lambda xs: ", ".join(xs) or "nessuno"
        facts = (f"A blackjack tu (Pepper) fai il banco e hai chiuso con {ev['dealer_total']}"
                 f"{' (blackjack)' if ev.get('dealer_bj') else ''}. Hanno vinto: {names(won)}. Hanno perso: {names(lost)}.")
        if ev.get("dealer_bust"):
            return "dealer_bust", facts.replace("hai chiuso con", "hai sballato con")
        if not won:
            return "dealer_wins", facts
        return ("dealer_loses" if not lost else "mixed"), facts
    if t == "refill":
        return "refill", f"A blackjack {who} ha finito i crediti e ha ricaricato."
    return None


def main():
    game = TabletGame(GAME_JS, use_llm="--no-llm" not in sys.argv)

    def on_event(ev):
        r = reaction(ev)
        if r:
            kind, facts = r
            # the round verdict waits for the previous comment instead of being dropped
            game.react(ASK[kind], facts, CANNED[kind], wait=10 if ev.get("type") == "round" else 0)

    print("Blackjack è sul tablet di Pepper. Ctrl+C per chiudere.")
    game.run(on_event)


if __name__ == "__main__":
    main()
