"""Terminal prototype: type text, the LLM answers. Commands: /reset, /esci.
--pepper: Pepper speaks each reply (Italian voice via Piper)."""
import logging
import sys

from pepper_llm import llm_client
from pepper_llm.conversation import Conversation

logging.basicConfig(filename="chat.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def main():
    conv = Conversation()
    pepper = None
    if "--pepper" in sys.argv:
        from pepper_llm import tts
        from pepper_llm.pepper_io import Pepper
        pepper = Pepper()
    print("Chat con Pepper-LLM. /reset per azzerare il contesto, /esci per uscire.")
    while True:
        try:
            text = input("\ntu> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text == "/esci":
            break
        if text == "/reset":
            conv.reset()
            print("(contesto azzerato)")
            continue
        if not text:
            continue
        try:
            reply = conv.ask(text, llm_client.chat)
            print("pepper>", reply)
            if pepper:
                pepper.play_pcm(tts.synthesize_stream(reply))
        except (llm_client.LLMError, RuntimeError) as e:  # RuntimeError: qi/NAOqi failures
            logging.error("%s", e)
            print("[errore]", e)
    if pepper:
        pepper.close()
    print("\nCiao!")


if __name__ == "__main__":
    main()
