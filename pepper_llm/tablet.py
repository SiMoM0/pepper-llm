"""Mirror the monitor on Pepper's tablet. The page is injected with ALTabletService.executeJS,
so the tablet never has to reach this PC (no extra ports). JS is ES5: the tablet's WebView is old."""
import json
import logging
import time

log = logging.getLogger(__name__)

_INIT = r"""
if(!window.pm){
 document.head.innerHTML='<meta name="viewport" content="width=device-width">';
 document.body.style.cssText='margin:0;background:#14171c;color:#f2f4f7;font-family:sans-serif;overflow:hidden';
 document.body.innerHTML=
  '<div style="display:flex;align-items:center;padding:18px 28px;background:#1d2128">'+
   '<span id="pst" style="font-size:30px;font-weight:bold;padding:6px 22px;border-radius:30px;background:#333a45">avvio</span>'+
   '<div style="flex:1;margin-left:28px;height:18px;background:#333a45;border-radius:9px;position:relative;overflow:hidden">'+
    '<div id="plv" style="height:100%;width:0;background:#4caf6e"></div>'+
    '<div id="pth" style="position:absolute;top:0;bottom:0;width:3px;background:#e0533d"></div></div></div>'+
  '<div style="padding:22px 34px">'+
   '<div style="font-size:22px;color:#8fd6a5;letter-spacing:1px">HO CAPITO</div>'+
   '<div id="phd" style="font-size:40px;margin:6px 0 26px;min-height:50px"></div>'+
   '<div style="font-size:22px;color:#8fb4f0;letter-spacing:1px">RISPONDO</div>'+
   '<div id="prp" style="font-size:40px;margin:6px 0 26px;min-height:50px"></div>'+
   '<div id="plog" style="font-size:20px;color:#8a93a3;border-top:1px solid #333a45;padding-top:12px"></div></div>';
 var C={ascolto:'#2e7d4a',trascrivo:'#a87a12',penso:'#a87a12',parlo:'#2f5fb3',errore:'#b3362a'};
 var MAX=4000;function pct(v){return Math.min(100,100*Math.log(1+v)/Math.log(1+MAX))+'%';}
 function el(i){return document.getElementById(i);}
 window.pm={
  state:function(t){var s=el('pst');s.textContent=t;s.style.background=C[t]||'#333a45';},
  level:function(r,t){el('plv').style.width=pct(r);el('pth').style.left=pct(t);el('plv').style.background=r>t?'#4caf6e':'#6b7482';},
  heard:function(t){var o=el('phd').textContent;if(o){var d=document.createElement('div');d.textContent='Tu: '+o;el('plog').insertBefore(d,el('plog').firstChild);}
   el('phd').textContent=t;el('prp').textContent='';},
  reply:function(t){el('prp').textContent=t;var d=document.createElement('div');d.textContent='Pepper: '+t;
   el('plog').insertBefore(d,el('plog').firstChild);while(el('plog').childNodes.length>6)el('plog').removeChild(el('plog').lastChild);},
  error:function(t){el('prp').textContent='Errore: '+t;}
 };
}
"""


class Tablet:
    def __init__(self, session):
        self.ts = session.service("ALTabletService")
        self.ts.showWebview()
        time.sleep(1)  # webview needs a moment before it runs JS
        self._last_level = 0.0
        self._js("")

    def _js(self, call):
        # _INIT is idempotent: re-injects the page if the webview was reloaded meanwhile
        self.ts.executeJS(_INIT + call, _async=True)

    def on_event(self, type_, data):
        """Sink for monitor.emit events."""
        if type_ == "level":
            if time.time() - self._last_level < 0.2:  # ~5 updates/s is plenty on the tablet
                return
            self._last_level = time.time()
            self._js(f"pm.level({data['rms']:.0f},{data['thr']:.0f});")
        elif type_ in ("state", "heard", "reply", "error"):
            self._js(f"pm.{type_}({json.dumps(data['text'])});")

    def close(self):
        try:
            self.ts.hideWebview()
        except RuntimeError as e:
            log.warning("hideWebview: %s", e)
