"""Live web monitor + settings panel on http://127.0.0.1:<MONITOR_PORT> (localhost only).
Events are pushed via Server-Sent Events; settings/actions arrive as JSON POSTs."""
import json
import logging
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config

log = logging.getLogger(__name__)
_clients = []
_sinks = []  # extra listeners, e.g. Pepper's tablet: fn(type_, data)
_lock = threading.Lock()
_last_level = 0.0
_controls = None  # pepper_llm.controls.Controls, set by the main program

PAGE = """<!doctype html><html lang="it"><meta charset="utf-8"><title>Pepper monitor</title>
<style>
 body{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d232b}
 header{display:flex;gap:16px;align-items:center;padding:12px 20px;background:#fff;border-bottom:1px solid #dde1e6;position:sticky;top:0;z-index:1}
 #state{font-weight:600;padding:4px 12px;border-radius:999px;background:#e8ebef}
 #state.ascolto{background:#dff3e4;color:#16632f} #state.trascrivo,#state.penso,#state.calibro{background:#fff2d6;color:#7a5200}
 #state.parlo{background:#dde9ff;color:#1b4aa8} #state.errore{background:#fde2e1;color:#9b1c17} #state.in.pausa{background:#e8ebef}
 .meter{position:relative;width:260px;height:12px;background:#e8ebef;border-radius:6px;overflow:hidden}
 #lvl{height:100%;width:0;background:#3a9a5b;transition:width .08s} #thr{position:absolute;top:0;bottom:0;width:2px;background:#c0392b}
 .wrap{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;max-width:1240px;margin:0 auto;padding:16px 20px}
 .row{background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:10px 14px;margin:0 0 8px}
 .row b{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:#5b6573}
 .heard{border-left:4px solid #3a9a5b} .reply{border-left:4px solid #1b4aa8} .error{border-left:4px solid #c0392b} .note{border-left:4px solid #9aa5b1}
 small{color:#5b6573}
 aside{position:sticky;top:64px;align-self:start;background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:14px 16px}
 aside h3{margin:14px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:#5b6573} aside h3:first-child{margin-top:0}
 .ctl{margin:8px 0} .ctl label{display:flex;justify-content:space-between;font-size:14px} .ctl output{font-variant-numeric:tabular-nums;color:#1b4aa8;font-weight:600}
 .ctl input[type=range],.ctl select{width:100%} .ctl small{display:block;font-size:12px}
 .btns{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
 button{font:inherit;font-size:13px;padding:6px 10px;border:1px solid #c5ccd5;border-radius:6px;background:#fff;cursor:pointer}
 button:hover{background:#f0f2f5} button.on{background:#fde2e1;border-color:#e3a19c}
 textarea{width:100%;box-sizing:border-box;font:inherit;font-size:14px;border:1px solid #c5ccd5;border-radius:6px;padding:6px;resize:vertical}
 #toast{font-size:12px;color:#16632f;min-height:16px;margin-top:8px}
</style>
<header><span id="state">connessione…</span><div class="meter" title="livello microfono (linea rossa = soglia)"><div id="lvl"></div><div id="thr"></div></div><small id="info"></small></header>
<div class="wrap"><main id="log"></main>
<aside>
 <h3>Scrivi a Pepper</h3>
 <textarea id="txt" rows="2" placeholder="Testo…"></textarea>
 <div class="btns"><button data-act="text" title="il modello risponde come se l'avessi detto a voce">Invia al modello</button>
  <button data-act="speak" title="Pepper pronuncia esattamente questo testo">Fai dire a Pepper</button></div>
 <h3>Azioni</h3>
 <div class="btns"><button id="mute">Pausa ascolto</button><button data-act="calibrate">Ricalibra microfono</button><button data-act="reset">Azzera conversazione</button></div>
 <div id="ctls"></div><div id="toast"></div>
</aside></div>
<script>
const $=id=>document.getElementById(id), LOG=$("log"), MAX=4000;
const pct=v=>Math.min(100,100*Math.log10(1+v)/Math.log10(1+MAX))+"%";
function row(cls,label,text,t){const d=document.createElement("div");d.className="row "+cls;
 d.innerHTML="<b></b><span></span> <small></small>";d.children[0].textContent=label;d.children[1].textContent=text;
 d.children[2].textContent=t||"";LOG.prepend(d);}
function toast(m,err){$("toast").textContent=m;$("toast").style.color=err?"#9b1c17":"#16632f";}
async function post(url,body){const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);return j;}
let muted=false;
function setMuted(m){muted=m;$("mute").textContent=m?"Riprendi ascolto":"Pausa ascolto";$("mute").classList.toggle("on",m);}
async function load(){const s=await (await fetch("/settings")).json();setMuted(s.muted);const box=$("ctls");box.innerHTML="";let g="";
 for(const c of s.controls){if(c.group!==g){g=c.group;const h=document.createElement("h3");h.textContent=g;box.append(h);}
  const d=document.createElement("div");d.className="ctl";const l=document.createElement("label");const name=document.createElement("span");name.textContent=c.label;
  const out=document.createElement("output");l.append(name,out);d.append(l);let inp;
  if(c.kind==="range"){inp=document.createElement("input");inp.type="range";inp.min=c.min;inp.max=c.max;inp.step=c.step;inp.value=c.value;out.textContent=c.value;
   inp.oninput=()=>out.textContent=inp.value;}
  else{inp=document.createElement("select");for(const o of c.options){const op=document.createElement("option");op.textContent=o;inp.append(op);}inp.value=c.value;}
  inp.onchange=async()=>{try{const v=c.kind==="range"?Number(inp.value):inp.value;const j=await post("/settings",{key:c.key,value:v});
   inp.value=j.value;out.textContent=c.kind==="range"?j.value:"";toast(c.label+": "+j.value);}catch(e){toast(e.message,true);}};
  d.append(inp);if(c.help){const h=document.createElement("small");h.textContent=c.help;d.append(h);}box.append(d);}}
document.querySelectorAll("[data-act]").forEach(b=>b.onclick=async()=>{const a=b.dataset.act;
 try{const j=await post("/action",{action:a,text:$("txt").value});toast(j.message);if(a==="text"||a==="speak")$("txt").value="";}catch(e){toast(e.message,true);}});
$("mute").onclick=async()=>{try{const j=await post("/action",{action:muted?"unmute":"mute"});setMuted(!muted);toast(j.message);}catch(e){toast(e.message,true);}};
$("txt").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();document.querySelector('[data-act="text"]').click();}};
const es=new EventSource("/events");
es.onmessage=m=>{const e=JSON.parse(m.data),t=new Date(e.t*1000).toLocaleTimeString();
 if(e.type==="level"){$("lvl").style.width=pct(e.rms);$("thr").style.left=pct(e.thr);$("lvl").style.background=e.rms>e.thr?"#3a9a5b":"#9aa5b1";}
 else if(e.type==="state"){$("state").textContent=e.text;$("state").className=e.text;}
 else if(e.type==="heard")row("heard",e.typed?"Hai scritto":"Pepper ha capito",e.text,t+(e.secs?` · trascritto in ${e.secs}s`:""));
 else if(e.type==="reply")row("reply","Pepper dirà",e.text,t+(e.secs?` · generato in ${e.secs}s`:""));
 else if(e.type==="error")row("error","Errore",e.text,t);
 else if(e.type==="note")row("note","Nota",e.text,t);
 else if(e.type==="info")$("info").textContent=e.text;};
es.onopen=()=>load().catch(e=>toast(e.message,true));
es.onerror=()=>{$("state").textContent="disconnesso";$("state").className="errore";};
</script></html>"""


def emit(type_, **data):
    """Send an event to every open page and sink. Level events are throttled to ~12/s."""
    global _last_level
    now = time.time()
    if type_ == "level":
        if now - _last_level < 0.08:
            return
        _last_level = now
    msg = json.dumps({"type": type_, "t": now, **data})
    with _lock:
        for q in _clients:
            q.put(msg)
    for sink in _sinks:
        try:
            sink(type_, data)
        except RuntimeError as e:  # a display failure must never stop the conversation
            log.warning("sink %s: %s", type_, e)


def add_sink(fn):
    _sinks.append(fn)


def set_controls(controls):
    global _controls
    _controls = controls


class _Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/settings":
            self._json(200, _controls.describe() if _controls else {"controls": [], "muted": False})
        elif self.path == "/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            q = queue.Queue()
            with _lock:
                _clients.append(q)
            try:
                while True:
                    try:
                        self.wfile.write(f"data: {q.get(timeout=15)}\n\n".encode())
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with _lock:
                    _clients.remove(q)
        else:
            self.send_error(404)

    def do_POST(self):
        # Only our own page may change things: JSON content type forces a CORS preflight that we never
        # answer, and the Origin check rejects other sites open in the same browser.
        origin = self.headers.get("Origin")
        allowed = {f"http://127.0.0.1:{config.MONITOR_PORT}", f"http://localhost:{config.MONITOR_PORT}"}
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json" or (origin and origin not in allowed):
            return self._json(403, {"error": "richiesta non consentita"})
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 10_000 or _controls is None:
            return self._json(400, {"error": "richiesta non valida"})
        try:
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("JSON non valido")
            if self.path == "/settings":
                value = _controls.set(data.get("key"), data.get("value"))
                log.info("impostazione %s = %s", data.get("key"), value)
                return self._json(200, {"value": value})
            if self.path == "/action":
                msg = _controls.action(data.get("action"), data.get("text", ""))
                log.info("azione %s", data.get("action"))
                return self._json(200, {"message": msg})
            return self._json(404, {"error": "non trovato"})
        except (ValueError, TypeError, KeyError) as e:
            return self._json(400, {"error": str(e)})

    def log_message(self, *args):
        pass


def start():
    srv = ThreadingHTTPServer(("127.0.0.1", config.MONITOR_PORT), _Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("monitor su http://127.0.0.1:%d", config.MONITOR_PORT)
    return srv
