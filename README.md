# Pepper LLM

Conversazione vocale in italiano con il robot SoftBank Pepper, usando un LLM locale
(Huihui-Qwen3.5-9B-Abliterated) servito da Ollama su una workstation remota. Include due giochi
per il tablet di Pepper (Bomba Bot e Blackjack) in cui Pepper commenta a voce.

**Sul robot non si installa niente.** Tutto gira sul PC, che controlla Pepper in remoto con l'SDK
NAOqi (`qi`):
- l'audio del microfono arriva al PC;
- la voce sintetizzata viene mandata agli altoparlanti di Pepper;
- le pagine del tablet vengono iniettate con `executeJS`.

```
 Pepper (NAOqi 2.5)                PC (Python 3.10, GPU)                  Workstation (GPU)
 ──────────────────                ─────────────────────                  ─────────────────
 microfono ──audio 16 kHz──────▶   Whisper (trascrizione)
                                   conversazione ──── tunnel SSH ──────▶  Ollama (127.0.0.1:11500)
 altoparlanti ◀──audio 48 kHz───   XTTS-v2 (voce)                         Qwen3.5-9B abliterated
 tablet ◀──executeJS / eventi──▶   monitor web http://127.0.0.1:8765
```

## Requisiti

| Macchina | Cosa serve |
|---|---|
| **PC** | Linux x86_64, Python 3.10, GPU NVIDIA con driver che supporta CUDA 12.6 (testato con RTX 3050 da 6 GB, che regge Whisper e XTTS insieme), circa 9 GB di disco per `.venv` e modelli. Senza GPU funziona su CPU, ma è lento. |
| **Pepper** | NAOqi 2.5, sulla stessa rete del PC. |
| **Workstation** | GPU NVIDIA con almeno 6 GB liberi, accesso SSH con chiave, circa 7 GB di disco. Non servono sudo né docker. |

## 1. Setup del PC

```bash
git clone git@github.com:SiMoM0/pepper-llm.git && cd pepper-llm
python3.10 -m venv .venv
.venv/bin/pip install -r requirements.txt
voices/download.sh        # solo se usi la voce Piper (alternativa più leggera a XTTS)
```

Al primo avvio vengono scaricati in `~/.cache` Whisper large-v3-turbo (circa 1,6 GB) e XTTS-v2
(circa 1,8 GB). XTTS-v2 è sotto licenza Coqui Public Model License, che ne vieta l'uso commerciale:
il codice la accetta da solo impostando `COQUI_TOS_AGREED=1`.

**Firewall.** Il microfono funziona così: Pepper si collega al PC sulla porta 9600 e gli manda
l'audio. Se sul PC c'è ufw, va aperta quella porta, solo per l'IP di Pepper:

```bash
sudo ufw allow from <IP_PEPPER> to any port 9600 proto tcp comment 'Pepper audio'
```

## 2. Setup della workstation (una volta sola)

Ollama si installa in una cartella privata (`~/pepper-llm`), senza sudo e senza servizi di sistema.
Il server ascolta solo su `127.0.0.1` e non è mai esposto in rete: il PC lo raggiunge attraverso un
tunnel SSH.

```bash
ssh utente@workstation 'set -e
mkdir -p ~/pepper-llm/ollama ~/pepper-llm/models ~/pepper-llm/logs
curl -fsSL https://github.com/ollama/ollama/releases/download/v0.40.24/ollama-linux-amd64.tar.zst \
  | zstd -dc | tar -x -C ~/pepper-llm/ollama --exclude="lib/ollama/cuda_v13*"'
```

Le librerie `cuda_v13` vengono escluse perché pesano parecchio e servono solo con driver molto
recenti.

Per scaricare il modello (5,3 GB), avvia il server e lancia `pull`:

```bash
./ws_ollama.sh start
ssh utente@workstation 'OLLAMA_HOST=127.0.0.1:11500 ~/pepper-llm/ollama/bin/ollama pull \
  hf.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-i1-GGUF:i1-Q4_K_M'
./ws_ollama.sh stop
```

Il server di `start` salva già i modelli in `~/pepper-llm/models`.

## 3. Configurazione

Tutte le impostazioni si cambiano con variabili d'ambiente (vedi `pepper_llm/config.py`).
Quelle da adattare alla tua rete:

| Variabile | Default | Cosa |
|---|---|---|
| `PEPPER_WS` | `pepper@147.162.98.98` | utente@host della workstation (per `ws_ollama.sh`) |
| `PEPPER_URL` | `tcp://147.162.98.73:9559` | indirizzo NAOqi di Pepper |
| `PEPPER_LISTEN_IP` | `147.162.98.46` | IP del PC sulla rete di Pepper, per ricevere l'audio del microfono |

Altre utili:

| Variabile | Default | Cosa |
|---|---|---|
| `PEPPER_STYLE` | `irriverente` | personalità: un file in `prompts/` (`irriverente`, `normale`) |
| `PEPPER_TTS_ENGINE` | `xtts` | voce: `xtts` (naturale, usa la GPU) o `piper` (leggera, CPU) |
| `PEPPER_XTTS_SPEAKER` | `Ana Florence` | voce XTTS integrata |
| `PEPPER_WHISPER_MODEL` | `large-v3-turbo` | modello di trascrizione |
| `PEPPER_SAVE_AUDIO` | `0` | `1` = salva in `recordings/` ciò che sente |

Volume, velocità della voce, sensibilità del microfono, temperatura, stile e voce si cambiano anche
dal vivo dal pannello web. Queste modifiche non vengono salvate.

## 4. Uso

**La workstation è condivisa: avvia il server solo quando ti serve e fermalo quando hai finito.**

```bash
./ws_ollama.sh start     # avvia Ollama sulla workstation + tunnel SSH (non parte se la GPU è già occupata da altri)
./ws_ollama.sh status
./ws_ollama.sh stop      # ferma solo il server e il tunnel avviati da questo script
```

| Comando | Cosa fa |
|---|---|
| `.venv/bin/python voice_chat.py` | Conversazione a voce con Pepper. Il monitor su http://127.0.0.1:8765 e sul tablet mostra cosa sente, cosa capisce e cosa risponde, con il pannello delle impostazioni. Con `--no-tablet` il tablet resta libero. Serve il server attivo. |
| `.venv/bin/python chat_cli.py` | Chat testuale nel terminale. Con `--pepper` Pepper pronuncia le risposte. Serve il server attivo. |
| `.venv/bin/python blackjack.py` | Blackjack da 1 a 4 giocatori sul tablet, con Pepper che fa il banco: ti prende in giro se sballi, ti insulta se sbagli mossa secondo la strategia base, si complimenta con 20, 21 e blackjack, e commenta l'esito per il banco. |
| `.venv/bin/python game.py` | Bomba Bot, slot a cascata sul tablet: Pepper ti sfotte quando perdi e ti gasa quando vinci. |

I due giochi avviano da soli il server, se non è già attivo, e lo fermano all'uscita. Con `--no-llm`
usano solo frasi già pronte e non toccano la workstation. Si chiude tutto con Ctrl+C, che ripristina
anche il tablet.

## Test (offline, senza robot né modello)

```bash
for t in test_*.py; do .venv/bin/python $t; done
node game/test_bombabot.js && node game/test_blackjack.js
```

## Struttura

```
pepper_llm/      config, client Ollama, conversazione, microfono (VAD), Whisper, TTS, audio verso Pepper,
                 monitor web, pannello impostazioni, pagina del tablet, runner dei giochi
prompts/         personalità (system prompt)
game/            giochi del tablet (ES5: il browser del tablet è Android 5.1)
voice_chat.py chat_cli.py game.py blackjack.py ws_ollama.sh
```

## Note di sicurezza

- Il modello non esegue comandi e non muove il robot: può solo parlare.
- Il monitor web accetta comandi solo da `127.0.0.1`, con controllo dell'Origin.
- Nel codice non ci sono credenziali: SSH usa le chiavi dell'utente.
- Il modello è "abliterated", cioè senza filtri di contenuto, e la personalità `irriverente` è
  volgare di proposito. Per un pubblico generico usa `PEPPER_STYLE=normale`.
