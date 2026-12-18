/* Bomba Bot: original cascade game for Pepper's tablet. ES5 only (the tablet WebView is old).
   Injected with ALTabletService.executeJS by game.py; reports each round with ALTabletBinding.raiseEvent.
   In Node (tests) only the pure game logic is exported. */
(function () {
  var N = 5, MIN = 5, BOMB = 6, MAX_MULT = 8, START_CREDITS = 100, BETS = [1, 2, 5, 10];
  // Theme: change only this object to reskin the game (symbols: 6 regular + the bomb wild, last)
  var THEME = {
    title: 'BOMBA BOT',  // neon lab: plug, battery, bulb, floppy, antenna, microscope + bomb
    syms: ['\uD83D\uDD0C', '\uD83D\uDD0B', '\uD83D\uDCA1', '\uD83D\uDCBE', '\uD83D\uDCE1', '\uD83D\uDD2C', '\uD83D\uDCA3'],
    colors: ['#00e5ff', '#7cff4f', '#ffe94a', '#ff8a1f', '#9b5cff', '#ff2bd6', '#ff3355'],
    cellBg: '#15112a',
    bg: 'radial-gradient(circle at 25% 15%,#2b1650,#07060f 65%)',
    accent: '#00e5ff', glow: 'rgba(0,229,255,.55)'
  };
  var WEIGHTS = [24, 22, 20, 16, 12, 8, 3];          // last one is the bomb
  var PAY = [0.45, 0.5, 0.7, 0.9, 1.3, 2.2];            // x bet, for a 5-cluster; +same per extra cell

  function rnd() {
    var t = 0, i, r;
    for (i = 0; i < WEIGHTS.length; i++) t += WEIGHTS[i];
    r = Math.random() * t;
    for (i = 0; i < WEIGHTS.length; i++) { if (r < WEIGHTS[i]) return i; r -= WEIGHTS[i]; }
    return 0;
  }

  function newGrid() {
    var g = [], r, c;
    for (r = 0; r < N; r++) { g.push([]); for (c = 0; c < N; c++) g[r].push(rnd()); }
    return g;
  }

  // Orthogonally connected groups of one symbol (bombs count as any symbol), size >= MIN
  function clusters(g) {
    var out = [], s, r, c, k, D = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    for (s = 0; s < BOMB; s++) {
      var seen = {};
      for (r = 0; r < N; r++) for (c = 0; c < N; c++) {
        if (g[r][c] !== s || seen[r * N + c]) continue;
        var stack = [[r, c]], cells = [];
        seen[r * N + c] = 1;
        while (stack.length) {
          var p = stack.pop();
          cells.push(p);
          for (k = 0; k < 4; k++) {
            var rr = p[0] + D[k][0], cc = p[1] + D[k][1];
            if (rr < 0 || cc < 0 || rr >= N || cc >= N || seen[rr * N + cc]) continue;
            if (g[rr][cc] === s || g[rr][cc] === BOMB) { seen[rr * N + cc] = 1; stack.push([rr, cc]); }
          }
        }
        if (cells.length >= MIN) out.push({ s: s, cells: cells });
      }
    }
    return out;
  }

  // One cascade: pay clusters, explode bombs (3x3), drop survivors, refill. null if nothing wins.
  function step(g, bet, mult) {
    var cl = clusters(g), win = 0, rem = {}, i, j, r, c;
    if (!cl.length) return null;
    for (i = 0; i < cl.length; i++) {
      win += bet * PAY[cl[i].s] * (cl[i].cells.length - MIN + 1);
      for (j = 0; j < cl[i].cells.length; j++) rem[cl[i].cells[j][0] * N + cl[i].cells[j][1]] = 1;
    }
    var bombs = [];
    for (var key in rem) if (g[Math.floor(key / N)][key % N] === BOMB) bombs.push(+key);
    for (i = 0; i < bombs.length; i++) {
      var br = Math.floor(bombs[i] / N), bc = bombs[i] % N;
      for (r = br - 1; r <= br + 1; r++) for (c = bc - 1; c <= bc + 1; c++)
        if (r >= 0 && c >= 0 && r < N && c < N) rem[r * N + c] = 1;
    }
    var ng = [], fresh = {};
    for (r = 0; r < N; r++) ng.push([]);
    for (c = 0; c < N; c++) {
      var keep = [];
      for (r = N - 1; r >= 0; r--) if (!rem[r * N + c]) keep.push(g[r][c]);
      for (r = N - 1; r >= 0; r--) {
        var idx = N - 1 - r;
        ng[r][c] = idx < keep.length ? keep[idx] : rnd();
        // a cell is "fresh" (animated) if its content changed position or is new
        if (idx >= keep.length || r !== N - 1 - idx || rem[r * N + c]) fresh[r * N + c] = 1;
      }
    }
    for (r = 0; r < N; r++) for (c = 0; c < N; c++) if (ng[r][c] !== g[r][c]) fresh[r * N + c] = 1;
    return { win: Math.round(win * mult * 100) / 100, removed: rem, bombs: bombs.length, grid: ng, fresh: fresh };
  }

  // Whole round without animation (used by the Node simulation)
  function playRound(bet) {
    var g = newGrid(), mult = 1, total = 0, n = 0, st;
    while (n < 30 && (st = step(g, bet, mult))) { total += st.win; g = st.grid; mult = Math.min(mult * 2, MAX_MULT); n++; }
    return { win: Math.round(total * 100) / 100, cascades: n };
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { N: N, BOMB: BOMB, clusters: clusters, step: step, playRound: playRound };
    return;
  }

  /* ---------------- UI (tablet) ---------------- */
  var credits = START_CREDITS, bet = 1, busy = false, grid = newGrid();
  var W = window.innerWidth, H = window.innerHeight;
  var cell = Math.floor(Math.min((H - 70) / 5.6, (W - 400) / 5.6));
  var GAP = 6;

  function send(o) { try { ALTabletBinding.raiseEvent(JSON.stringify(o)); } catch (e) {} }
  function el(id) { return document.getElementById(id); }
  function fmt(x) { return (Math.round(x * 100) / 100).toFixed(2).replace('.', ','); }

  /* ---- sounds: synthesized with Web Audio, nothing to download ---- */
  var AC = null;
  function ac() {
    if (!AC) { var C = window.AudioContext || window.webkitAudioContext; if (C) AC = new C(); }
    return AC;
  }
  function tone(f, t0, dur, type, vol, f2) {
    var a = ac(); if (!a) return;
    var t = a.currentTime + t0, o = a.createOscillator(), g = a.createGain();
    o.type = type || 'sine';
    o.frequency.setValueAtTime(f, t);
    if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + dur);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol || 0.2, t + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(a.destination);
    o.start(t); o.stop(t + dur + 0.05);
  }
  function noise(t0, dur, vol, freq, freq2) {
    var a = ac(); if (!a) return;
    var n = Math.floor(a.sampleRate * dur), buf = a.createBuffer(1, n, a.sampleRate), d = buf.getChannelData(0), i;
    for (i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    var src = a.createBufferSource(), flt = a.createBiquadFilter(), g = a.createGain(), t = a.currentTime + t0;
    src.buffer = buf; flt.type = 'lowpass';
    flt.frequency.setValueAtTime(freq, t);
    if (freq2) flt.frequency.exponentialRampToValueAtTime(freq2, t + dur);
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(flt); flt.connect(g); g.connect(a.destination);
    src.start(t); src.stop(t + dur + 0.05);
  }
  var SFX = {
    spin: function () { noise(0, 0.35, 0.25, 600, 4000); tone(180, 0, 0.3, 'triangle', 0.12, 520); },
    land: function (col) { tone(140 + col * 18, 0, 0.09, 'triangle', 0.25, 70); },
    win: function (level) {                     // gets higher with every cascade
      var base = 523 * Math.pow(2, Math.min(level, 6) / 6), notes = [1, 1.26, 1.5, 2], i;
      for (i = 0; i < notes.length; i++) tone(base * notes[i], i * 0.07, 0.22, 'square', 0.09);
    },
    bomb: function () { noise(0, 0.7, 0.55, 1400, 120); tone(110, 0, 0.5, 'sawtooth', 0.2, 35); },
    big: function () {
      var seq = [523, 659, 784, 1047, 784, 1047, 1319], i;
      for (i = 0; i < seq.length; i++) { tone(seq[i], i * 0.12, 0.3, 'square', 0.1); tone(seq[i] / 2, i * 0.12, 0.3, 'triangle', 0.12); }
      noise(0.85, 0.5, 0.2, 6000, 2000);
    },
    lose: function () { tone(330, 0, 0.28, 'sawtooth', 0.1, 260); tone(250, 0.3, 0.45, 'sawtooth', 0.1, 150); },
    click: function () { tone(900, 0, 0.05, 'square', 0.08); }
  };

  /* ---- layout ---- */
  var gridW = 5 * (cell + 2 * GAP);
  document.head.innerHTML = '<meta name="viewport" content="width=device-width,user-scalable=no">' +
    '<style>' +
    'body{margin:0;background:' + THEME.bg + ';color:#f2f4f7;font-family:sans-serif;overflow:hidden;-webkit-user-select:none;height:100vh}' +
    '#wrap{display:-webkit-flex;display:flex;height:100vh;-webkit-align-items:center;align-items:center;-webkit-justify-content:center;justify-content:center}' +
    '#board{position:relative;padding:12px;border-radius:22px;background:rgba(0,0,0,.35);margin-right:30px;' +
      'box-shadow:0 0 0 3px ' + THEME.accent + ',0 0 40px ' + THEME.glow + '}' +
    '#grid{position:relative;width:' + gridW + 'px;height:' + gridW + 'px}' +
    '.c{position:absolute;width:' + cell + 'px;height:' + cell + 'px;border-radius:16px;font-size:' + Math.floor(cell * 0.58) + 'px;' +
      'display:-webkit-flex;display:flex;-webkit-align-items:center;align-items:center;-webkit-justify-content:center;justify-content:center;' +
      'box-sizing:border-box;border:3px solid;background:' + THEME.cellBg + ';-webkit-transform:translateZ(0);transform:translateZ(0)}' +
    '.drop{-webkit-animation:drop .5s cubic-bezier(.3,1.5,.6,1) both;animation:drop .5s cubic-bezier(.3,1.5,.6,1) both}' +
    '@-webkit-keyframes drop{0%{-webkit-transform:translateY(-' + (cell * 3) + 'px);opacity:0}60%{opacity:1}100%{-webkit-transform:none}}' +
    '@keyframes drop{0%{transform:translateY(-' + (cell * 3) + 'px);opacity:0}60%{opacity:1}100%{transform:none}}' +
    '.hit{-webkit-animation:hit .55s ease-in both;animation:hit .55s ease-in both;z-index:2}' +
    '@-webkit-keyframes hit{0%{-webkit-transform:scale(1)}35%{-webkit-transform:scale(1.3);background:#fff}100%{-webkit-transform:scale(0);opacity:0}}' +
    '@keyframes hit{0%{transform:scale(1)}35%{transform:scale(1.3);background:#fff}100%{transform:scale(0);opacity:0}}' +
    '.p{position:absolute;width:12px;height:12px;border-radius:6px;z-index:3;-webkit-transition:-webkit-transform .7s ease-out,opacity .7s;transition:transform .7s ease-out,opacity .7s}' +
    '.shake{-webkit-animation:shake .45s;animation:shake .45s}' +
    '@-webkit-keyframes shake{0%,100%{-webkit-transform:none}20%{-webkit-transform:translate(-10px,6px)}40%{-webkit-transform:translate(9px,-7px)}60%{-webkit-transform:translate(-7px,-4px)}80%{-webkit-transform:translate(6px,5px)}}' +
    '@keyframes shake{0%,100%{transform:none}20%{transform:translate(-10px,6px)}40%{transform:translate(9px,-7px)}60%{transform:translate(-7px,-4px)}80%{transform:translate(6px,5px)}}' +
    '#side{width:330px;text-align:center}' +
    '#title{font-size:42px;font-weight:bold;letter-spacing:3px;color:' + THEME.accent + ';text-shadow:0 0 18px ' + THEME.glow + '}' +
    '.lbl{font-size:15px;letter-spacing:2px;color:#9aa3b2;margin-top:14px}' +
    '#credits{font-size:48px;font-weight:bold}' +
    '#win{font-size:34px;height:42px;color:#7ee0a0;font-weight:bold}' +
    '#mult{display:inline-block;font-size:30px;font-weight:bold;color:#07060f;background:' + THEME.accent + ';border-radius:12px;padding:2px 14px;margin-top:6px;opacity:.25}' +
    '#mult.on{opacity:1}.pulse{-webkit-animation:pulse .5s;animation:pulse .5s}' +
    '@-webkit-keyframes pulse{50%{-webkit-transform:scale(1.4)}}@keyframes pulse{50%{transform:scale(1.4)}}' +
    '.bets span{display:inline-block;width:58px;padding:9px 0;margin:4px;border-radius:10px;background:rgba(255,255,255,.1);font-size:22px}' +
    '.bets span.on{background:' + THEME.accent + ';color:#101318;font-weight:bold}' +
    '#spin{margin:18px auto 0;width:150px;height:150px;line-height:150px;border-radius:75px;font-size:34px;font-weight:bold;' +
      'background:radial-gradient(circle at 35% 30%,#ff8a6a,#d23a26 60%,#8e1f12);box-shadow:0 8px 0 #6d160c,0 0 30px rgba(255,90,60,.5)}' +
    '#spin:active{-webkit-transform:translateY(5px);transform:translateY(5px);box-shadow:0 3px 0 #6d160c}' +
    '#spin.off{background:#4a505a;box-shadow:0 8px 0 #2b2f36;color:#8a93a3}' +
    '#refill{display:none;margin-top:12px;padding:12px;border-radius:12px;background:#2a5f9a;font-size:22px}' +
    '#big{position:fixed;left:0;top:0;right:0;bottom:0;display:none;-webkit-align-items:center;align-items:center;' +
      '-webkit-justify-content:center;justify-content:center;-webkit-flex-direction:column;flex-direction:column;background:rgba(0,0,0,.6);z-index:9}' +
    '#big div{font-size:84px;font-weight:bold;color:' + THEME.accent + ';text-shadow:0 0 30px ' + THEME.glow + ';-webkit-animation:bigin .6s cubic-bezier(.3,1.6,.6,1);animation:bigin .6s cubic-bezier(.3,1.6,.6,1)}' +
    '#big span{font-size:56px;font-weight:bold;margin-top:10px}' +
    '@-webkit-keyframes bigin{0%{-webkit-transform:scale(.2) rotate(-12deg);opacity:0}100%{-webkit-transform:none;opacity:1}}' +
    '@keyframes bigin{0%{transform:scale(.2) rotate(-12deg);opacity:0}100%{transform:none;opacity:1}}' +
    '#say{position:fixed;left:24px;right:24px;bottom:14px;font-size:26px;text-align:center;color:#fff;z-index:10;' +
      'background:rgba(20,30,50,.9);border:2px solid ' + THEME.accent + ';border-radius:14px;padding:10px 16px;opacity:0;-webkit-transition:opacity .4s;transition:opacity .4s}' +
    '</style>';
  document.body.innerHTML = '<div id="wrap"><div id="board"><div id="grid"></div></div><div id="side">' +
    '<div id="title">' + THEME.title + '</div>' +
    '<div class="lbl">CREDITI</div><div id="credits"></div>' +
    '<div id="win"></div><div id="mult">x1</div>' +
    '<div class="lbl">PUNTATA</div><div class="bets" id="bets"></div>' +
    '<div id="spin">GIRA</div><div id="refill">Ricarica 100 crediti</div></div></div>' +
    '<div id="big"><div>GRANDE VINCITA!</div><span id="bigv"></span></div><div id="say"></div>';

  var betsHtml = '';
  for (var b = 0; b < BETS.length; b++) betsHtml += '<span data-b="' + BETS[b] + '">' + BETS[b] + '</span>';
  el('bets').innerHTML = betsHtml;

  function pos(r, c) { return 'left:' + (c * (cell + 2 * GAP) + GAP) + 'px;top:' + (r * (cell + 2 * GAP) + GAP) + 'px;'; }

  // fresh === true: whole grid drops in, staggered by column; otherwise only changed cells
  function render(fresh) {
    var h = '', r, c, maxDelay = 0;
    for (r = 0; r < N; r++) for (c = 0; c < N; c++) {
      var s = grid[r][c], anim = fresh === true || (fresh && fresh[r * N + c]);
      var delay = anim ? (fresh === true ? c * 0.07 + (N - 1 - r) * 0.03 : (N - 1 - r) * 0.04) : 0;
      if (delay > maxDelay) maxDelay = delay;
      h += '<div class="c' + (anim ? ' drop' : '') + '" id="c' + (r * N + c) + '" style="' + pos(r, c) +
        'border-color:' + THEME.colors[s] + ';' + (anim ? '-webkit-animation-delay:' + delay + 's;animation-delay:' + delay + 's' : '') + '">' +
        THEME.syms[s] + '</div>';
    }
    el('grid').innerHTML = h;
    if (fresh === true) for (c = 0; c < N; c++) (function (c) { setTimeout(function () { SFX.land(c); }, (c * 0.07 + 0.3) * 1000); })(c);
    else if (fresh) setTimeout(function () { SFX.land(2); }, 300);
    return (maxDelay + 0.5) * 1000;
  }

  function particles(k) {
    var r = Math.floor(k / N), c = k % N, x = c * (cell + 2 * GAP) + GAP + cell / 2, y = r * (cell + 2 * GAP) + GAP + cell / 2, i;
    var color = THEME.colors[grid[r][c]] || '#fff';
    for (i = 0; i < 4; i++) (function () {
      var p = document.createElement('div'), a = Math.random() * 6.283, d = cell * (0.8 + Math.random());
      p.className = 'p'; p.style.left = (x - 6) + 'px'; p.style.top = (y - 6) + 'px';
      p.style.background = Math.random() < 0.4 ? '#fff6c0' : color;
      el('grid').appendChild(p);
      setTimeout(function () {
        var t = 'translate(' + Math.round(Math.cos(a) * d) + 'px,' + Math.round(Math.sin(a) * d) + 'px) scale(.3)';
        p.style.webkitTransform = t; p.style.transform = t; p.style.opacity = 0;
      }, 20);
      setTimeout(function () { if (p.parentNode) p.parentNode.removeChild(p); }, 800);
    })();
  }

  function restart(id, cls) {             // re-trigger a CSS animation
    var e = el(id); e.className = e.className.replace(' ' + cls, '').replace(cls, '');
    void e.offsetWidth; e.className += ' ' + cls;
  }

  var shown = 0;
  function countTo(v) {                    // win counter ticks up
    var from = shown, t0 = Date.now();
    (function tick() {
      var k = Math.min(1, (Date.now() - t0) / 450);
      shown = from + (v - from) * k;
      el('win').innerHTML = '+' + fmt(shown);
      if (k < 1) setTimeout(tick, 30);
    })();
  }

  function ui() {
    el('credits').innerHTML = fmt(credits);
    var spans = el('bets').getElementsByTagName('span');
    for (var i = 0; i < spans.length; i++) spans[i].className = +spans[i].getAttribute('data-b') === bet ? 'on' : '';
    el('spin').className = busy || credits < bet ? 'off' : '';
    el('refill').style.display = !busy && credits < BETS[0] ? 'block' : 'none';
  }

  function setMult(m) {
    el('mult').innerHTML = 'x' + m;
    el('mult').className = m > 1 ? 'on' : '';
    if (m > 1) restart('mult', 'pulse');
  }

  function spin() {
    if (busy || credits < bet) return;
    ac();  // first touch unlocks audio on some WebViews
    busy = true; credits -= bet; shown = 0;
    el('win').innerHTML = ''; setMult(1);
    SFX.spin();
    grid = newGrid(); ui();
    var mult = 1, total = 0, n = 0;
    function next() {
      var st = n < 30 ? step(grid, bet, mult) : null;
      if (!st) return end();
      var np = 0;
      for (var k in st.removed) { var e = el('c' + k); if (e) { e.className = 'c hit'; if (np++ < 10) particles(+k); } }
      if (st.bombs) { SFX.bomb(); restart('board', 'shake'); } else SFX.win(n);
      total += st.win; n++;
      countTo(total);
      setTimeout(function () {
        grid = st.grid;
        mult = Math.min(mult * 2, MAX_MULT); setMult(mult);
        setTimeout(next, render(st.fresh) + 150);
      }, 600);
    }
    function end() {
      total = Math.round(total * 100) / 100;
      credits = Math.round((credits + total) * 100) / 100;
      if (!total) { el('win').innerHTML = 'niente'; SFX.lose(); }
      var big = total >= 10 * bet;
      if (big) {
        el('bigv').innerHTML = '+' + fmt(total); el('big').style.display = '-webkit-flex'; el('big').style.display = 'flex';
        SFX.big();
        setTimeout(function () { el('big').style.display = 'none'; }, 2600);
      }
      busy = false; ui();
      send({ type: 'round', bet: bet, win: total, credits: credits, cascades: n });
    }
    setTimeout(next, render(true) + 150);
  }

  el('spin').onclick = spin;
  el('bets').onclick = function (e) {
    var v = e.target.getAttribute && e.target.getAttribute('data-b');
    if (v && !busy) { bet = +v; SFX.click(); ui(); }
  };
  el('refill').onclick = function () {
    credits = START_CREDITS; SFX.click(); ui(); send({ type: 'refill' });
  };
  el('big').onclick = function () { el('big').style.display = 'none'; };

  var sayTimer = null;
  window.bb = {
    say: function (text) {
      var s = el('say');
      s.textContent = text; s.style.opacity = 1;
      clearTimeout(sayTimer);
      sayTimer = setTimeout(function () { s.style.opacity = 0; }, 6000);
    }
  };

  render(true); ui();
  send({ type: 'ready' });
})();
