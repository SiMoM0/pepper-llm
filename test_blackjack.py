"""Offline self-check of blackjack strategy and reactions: .venv/bin/python test_blackjack.py"""
from blackjack import ASK, CANNED, is_grave, reaction, recommended

# spot checks against the standard basic-strategy chart (6 decks, S17)
assert recommended(16, False, 10, True) == "hit"
assert recommended(16, False, 6, True) == "stand"
assert recommended(12, False, 3, True) == "hit" and recommended(12, False, 4, True) == "stand"
assert recommended(11, False, 10, True) == "double" and recommended(11, False, 11, True) == "hit"
assert recommended(11, False, 6, False) == "hit"                 # can't double after 3 cards
assert recommended(18, True, 9, True) == "hit" and recommended(18, True, 7, True) == "stand"
assert recommended(18, True, 4, True) == "double" and recommended(18, True, 4, False) == "stand"
assert recommended(17, False, 11, True) == "stand" and recommended(8, False, 6, True) == "hit"

assert is_grave("hit", 18, False) and is_grave("stand", 10, False) and not is_grave("hit", 16, False)

d = {"type": "decision", "player": "Giocatore 2", "total": 18, "soft": False, "dealer": 6, "can_double": True}
assert reaction(dict(d, action="stand")) is None
kind, facts = reaction(dict(d, action="hit"))
assert kind == "grave" and "Giocatore 2" in facts and "stare" in facts
assert reaction(dict(d, total=16, dealer=10, action="stand"))[0] == "wrong"
assert reaction({"type": "hand_end", "player": "G", "total": 24, "bust": True})[0] == "bust"
assert reaction({"type": "hand_end", "player": "G", "total": 21, "blackjack": True, "bust": False})[0] == "bj"
assert reaction({"type": "hand_end", "player": "G", "total": 20, "blackjack": False, "bust": False})[0] == "20"
assert reaction({"type": "hand_end", "player": "G", "total": 19, "blackjack": False, "bust": False}) is None
assert set(ASK) == set(CANNED)
rnd = lambda nets, **kw: dict({"type": "round", "dealer_total": 19, "dealer_bust": False, "dealer_bj": False,
                               "results": [{"player": f"G{i}", "net": n} for i, n in enumerate(nets)]}, **kw)
assert reaction(rnd([-10, -5]))[0] == "dealer_wins"
assert reaction(rnd([10, 5]))[0] == "dealer_loses"
assert reaction(rnd([10, -5]))[0] == "mixed"
assert reaction(rnd([10], dealer_bust=True, dealer_total=24))[0] == "dealer_bust"
assert reaction(rnd([0, 0])) is None
print("ok")
