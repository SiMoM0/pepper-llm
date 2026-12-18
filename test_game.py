"""Offline self-check of Bomba Bot reactions (no robot, no LLM): .venv/bin/python test_game.py"""
import game

assert game.classify({"type": "round", "win": 0, "bet": 2}) == "lose"
assert game.classify({"type": "round", "win": 1.2, "bet": 2}) == "meh"
assert game.classify({"type": "round", "win": 6, "bet": 2}) == "win"
assert game.classify({"type": "round", "win": 20, "bet": 2}) == "big"
assert game.classify({"type": "refill"}) == "broke"
assert set(game.CANNED) == set(game.ASK)
assert "3 sconfitte" in game.facts("lose", {"bet": 1, "win": 0, "credits": 50}, 3)
print("ok")
