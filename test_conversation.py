"""Offline self-check (no LLM needed): python3 test_conversation.py"""
from pepper_llm.conversation import Conversation

seen = []
fake = lambda msgs: (seen.append(msgs), f"r{len(seen)}")[1]

c = Conversation(system_prompt="S", max_turns=2)
for i in range(3):
    c.ask(f"  domanda   {i} ", fake)
assert seen[0] == [{"role": "system", "content": "S"}, {"role": "user", "content": "domanda 0"}]
assert [m["content"] for m in c.history] == ["domanda 1", "r2", "domanda 2", "r3"]  # trimmed to 2 turns

def boom(msgs):
    raise RuntimeError("x")
try:
    c.ask("fallisce", boom)
except RuntimeError:
    pass
assert len(c.history) == 4  # failed call not recorded

try:
    c.ask("   ", fake)
    assert False
except ValueError:
    pass
print("ok")

from pepper_llm.llm_client import trim
assert trim("Uno. Due? Tre! Quattro.", 3, 600) == "Uno. Due? Tre!"
assert trim("Ma che cazzo...\n\nNo, aspetta.", 3, 600) == "Ma che cazzo... No, aspetta."
assert trim("Frase troncata senza punto", 3, 600) == "Frase troncata senza punto"
assert trim("Prima frase lunga. Seconda frase.", 3, 20) == "Prima frase lunga."
print("trim ok")
