"""Ollama chat client. Swap this module to change LLM backend; callers only use chat()."""
import json
import logging
import re
import urllib.error
import urllib.request

from . import config

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


def chat(messages, options=None):
    """messages: list of {"role", "content"} dicts; options override sampling. Returns the reply text (trimmed)."""
    body = json.dumps({
        "model": config.MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"num_predict": config.MAX_TOKENS, **config.SAMPLING, **(options or {})},
    }).encode()
    req = urllib.request.Request(f"{config.OLLAMA_URL}/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=config.TIMEOUT_S) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        raise LLMError(f"Ollama HTTP {e.code}: {e.read()[:300]!r}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise LLMError(f"Ollama non raggiungibile su {config.OLLAMA_URL} ({e}). Tunnel SSH e server attivi?") from e

    text = (data.get("message") or {}).get("content", "").strip()
    if not text:
        raise LLMError(f"Risposta vuota: {str(data)[:300]}")
    log.info("LLM: %d token in %.1fs", data.get("eval_count", 0), data.get("total_duration", 0) / 1e9)
    return trim(text)


def trim(text, max_sentences=None, max_chars=None):
    """Keep at most N whole sentences (the model ignores length rules); never cut mid-sentence if avoidable."""
    max_sentences = max_sentences or config.MAX_SENTENCES
    max_chars = max_chars or config.MAX_REPLY_CHARS
    sentences = re.findall(r"[^.!?…]+(?:[.!?…]+|$)", " ".join(text.split()))
    out = ""
    for s in sentences[:max_sentences]:
        if out and len(out) + len(s) > max_chars:
            break
        out += s
    return out.strip()[:max_chars]
