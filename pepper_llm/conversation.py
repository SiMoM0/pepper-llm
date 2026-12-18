"""In-memory conversation context, trimmed to the last N turns. Resets each session."""
from . import config


class Conversation:
    def __init__(self, system_prompt=config.SYSTEM_PROMPT, max_turns=config.MAX_TURNS):
        self.system = {"role": "system", "content": system_prompt}
        self.max_turns = max_turns
        self.history = []

    def ask(self, user_text, llm):
        """Validate input, call llm(messages), record the turn only if the call succeeded."""
        user_text = " ".join(user_text.split())[:config.MAX_INPUT_CHARS]
        if not user_text:
            raise ValueError("input vuoto")
        msg = {"role": "user", "content": user_text}
        reply = llm([self.system, *self.history, msg])
        self.history += [msg, {"role": "assistant", "content": reply}]
        self.history = self.history[-2 * self.max_turns:]
        return reply

    def reset(self):
        self.history = []
