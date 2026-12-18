"""All settings come from environment variables; nothing secret lives here."""
import os

OLLAMA_URL = os.environ.get("PEPPER_OLLAMA_URL", "http://127.0.0.1:11500")  # via SSH tunnel
MODEL = os.environ.get("PEPPER_MODEL", "hf.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-i1-GGUF:i1-Q4_K_M")
TIMEOUT_S = float(os.environ.get("PEPPER_TIMEOUT_S", "60"))
MAX_TOKENS = int(os.environ.get("PEPPER_MAX_TOKENS", "80"))    # cap on generated tokens
MAX_REPLY_CHARS = int(os.environ.get("PEPPER_MAX_REPLY_CHARS", "600"))  # cap on what Pepper speaks
MAX_SENTENCES = int(os.environ.get("PEPPER_MAX_SENTENCES", "2"))  # spoken replies are cut to whole sentences
MAX_INPUT_CHARS = int(os.environ.get("PEPPER_MAX_INPUT_CHARS", "1000"))
MAX_TURNS = int(os.environ.get("PEPPER_MAX_TURNS", "10"))       # user+assistant pairs kept in context

# Sampling for Qwen3.5 without thinking. presence_penalty: too high (1.5) pushes rare words and convoluted sentences
SAMPLING = {
    "temperature": float(os.environ.get("PEPPER_TEMPERATURE", "0.7")),
    "top_p": 0.8, "top_k": 20,
    "presence_penalty": float(os.environ.get("PEPPER_PRESENCE_PENALTY", "0.8")),
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Personality lives in prompts/<STYLE>.md; the facts below are appended to every style.
STYLE = os.environ.get("PEPPER_STYLE", "irriverente")
_FACTS = """

# DATI DI FATTO (valgono sempre)

Ti trovi in un laboratorio di robotica all'Università di Padova. Il testo che ricevi viene da un riconoscimento vocale e può contenere errori: interpreta il senso, e se proprio non capisci chiedi di ripetere.
Il tuo corpo: alto circa 1,20 metri, base a ruote (niente gambe), due braccia, un tablet sul petto, occhi a LED (niente espressioni facciali). Per ora puoi solo parlare: non puoi muoverti né prendere oggetti. Non parlare del tuo corpo se nessuno te lo chiede e non inventarti capacità, ricordi o attività che non hai.
Scrivi solo testo da pronunciare: niente emoji, asterischi, markdown o descrizioni di azioni tra parentesi.

# LUNGHEZZA (la regola più importante)

Parli a voce con una persona davanti a te. Rispondi con UNA frase corta, al massimo due, come in una chiacchierata tra amici. Usa parole semplici di tutti i giorni: niente frasi lunghe, subordinate, metafore elaborate o paroloni. Meglio una battuta secca che un discorso."""


def styles():
    return sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, "prompts")) if f.endswith(".md"))


def build_prompt(style):
    with open(os.path.join(ROOT, "prompts", f"{style}.md"), encoding="utf-8") as f:
        return f.read().strip() + _FACTS


SYSTEM_PROMPT = build_prompt(STYLE)

PEPPER_URL = os.environ.get("PEPPER_URL", "tcp://147.162.98.73:9559")
TTS_ENGINE = os.environ.get("PEPPER_TTS_ENGINE", "xtts")         # xtts (PC GPU) | piper (CPU)
XTTS_SPEAKER = os.environ.get("PEPPER_XTTS_SPEAKER", "Ana Florence")
TTS_SPEED = float(os.environ.get("PEPPER_TTS_SPEED", "1.0"))      # XTTS speaking rate
PIPER_VOICE = os.environ.get("PEPPER_PIPER_VOICE", os.path.join(ROOT, "voices/it_IT-serena-high.onnx"))
TTS_GAIN = float(os.environ.get("PEPPER_TTS_GAIN", "0.5"))  # software volume, robot settings untouched
TTS_NOISE = float(os.environ.get("PEPPER_TTS_NOISE", "0.8"))      # intonation variability
TTS_NOISE_W = float(os.environ.get("PEPPER_TTS_NOISE_W", "0.9"))  # rhythm variability
TTS_LENGTH = float(os.environ.get("PEPPER_TTS_LENGTH", "1.0"))    # <1 faster, >1 slower

# Speech input
LISTEN_IP = os.environ.get("PEPPER_LISTEN_IP", "147.162.98.46")  # this PC on the lab LAN
LISTEN_PORT = int(os.environ.get("PEPPER_LISTEN_PORT", "9600"))  # firewall: allow only from Pepper
WHISPER_MODEL = os.environ.get("PEPPER_WHISPER_MODEL", "large-v3-turbo")
WHISPER_DEVICE = os.environ.get("PEPPER_WHISPER_DEVICE", "auto")  # auto: GPU if usable, else CPU
WHISPER_BEAM = int(os.environ.get("PEPPER_WHISPER_BEAM", "1"))     # 5 = a bit more accurate, slower
VAD_FACTOR = float(os.environ.get("PEPPER_VAD_FACTOR", "3.0"))    # speech = noise floor x factor
VAD_MIN_RMS = float(os.environ.get("PEPPER_VAD_MIN_RMS", "300"))
VAD_SILENCE_S = float(os.environ.get("PEPPER_VAD_SILENCE_S", "0.8"))
MIN_SPEECH_S = float(os.environ.get("PEPPER_MIN_SPEECH_S", "0.4"))
MAX_UTTERANCE_S = float(os.environ.get("PEPPER_MAX_UTTERANCE_S", "15"))
MIC_TAIL_S = float(os.environ.get("PEPPER_MIC_TAIL_S", "0.4"))
MONITOR_PORT = int(os.environ.get("PEPPER_MONITOR_PORT", "8765"))  # web monitor, localhost only
SAVE_AUDIO = os.environ.get("PEPPER_SAVE_AUDIO", "0") == "1"  # save each utterance to recordings/ (for STT tuning)
