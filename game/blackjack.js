/* Blackjack for Pepper's tablet: 1-4 players hot-seat, Pepper is the dealer. ES5 only (old WebView).
   Rules: 6-deck shoe, dealer stands on all 17s, blackjack pays 3:2, double on the first two cards,
   dealer peeks for blackjack, no split/insurance.
   Injected with ALTabletService.executeJS by blackjack.py; events go out with ALTabletBinding.raiseEvent.
   In Node (tests) only the pure logic is exported. */
(function () {
  var SUITS = ['\u2660', '\u2665', '\u2666', '\u2663'], RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];
  var DECKS = 6, START = 100, CHIPS = [5, 10, 25, 50];

  function newShoe() {
    var s = [], d, i, j;
    for (d = 0; d < DECKS; d++) for (i = 0; i < 4; i++) for (j = 0; j < 13; j++) s.push({ r: RANKS[j], s: SUITS[i] });
    for (i = s.length - 1; i > 0; i--) { j = Math.floor(Math.random() * (i + 1)); var t = s[i]; s[i] = s[j]; s[j] = t; }
    return s;
  }
  function cardVal(c) { return c.r === 'A' ? 11 : (c.r === 'J' || c.r === 'Q' || c.r === 'K') ? 10 : +c.r; }
  function value(cards) {
    var t = 0, aces = 0, i;
    for (i = 0; i < cards.length; i++) { t += cardVal(cards[i]); if (cards[i].r === 'A') aces++; }
    while (t > 21 && aces) { t -= 10; aces--; }
    return { total: t, soft: aces > 0 };
  }
  function isBJ(cards) { return cards.length === 2 && value(cards).total === 21; }
  function dealerPlay(cards, draw) { while (value(cards).total < 17) cards.push(draw()); return cards; }
  // net win for a hand whose stake is `bet` (already doubled if the player doubled)
  function settle(cards, bet, dealer) {
    var pv = value(cards).total, dv = value(dealer).total, pbj = isBJ(cards), dbj = isBJ(dealer);
    if (pv > 21) return -bet;
    if (pbj && dbj) return 0;
    if (pbj) return 1.5 * bet;
    if (dbj) return -bet;
    if (dv > 21 || pv > dv) return bet;
    return pv < dv ? -bet : 0;
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { value: value, isBJ: isBJ, dealerPlay: dealerPlay, settle: settle, newShoe: newShoe, cardVal: cardVal };
    return;
  }

  /* ---------------- UI (tablet) ---------------- */
  var shoe = newShoe(), players = [], dealer = [], phase = 'setup', active = -1, holeHidden = true;
  function draw() { if (shoe.length < DECKS * 52 * 0.25) shoe = newShoe(); var c = shoe.pop(); c.isNew = true; return c; }
  function send(o) { try { ALTabletBinding.raiseEvent(JSON.stringify(o)); } catch (e) {} }
  function el(id) { return document.getElementById(id); }

  /* sounds, synthesized */
  var AC = null;
  function ac() { if (!AC) { var C = window.AudioContext || window.webkitAudioContext; if (C) AC = new C(); } return AC; }
  function tone(f, t0, dur, type, vol, f2) {
    var a = ac(); if (!a) return;
    var t = a.currentTime + t0, o = a.createOscillator(), g = a.createGain();
    o.type = type || 'sine'; o.frequency.setValueAtTime(f, t);
    if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol || 0.2, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(a.destination); o.start(t); o.stop(t + dur + 0.05);
  }
  function noise(t0, dur, vol, freq) {
    var a = ac(); if (!a) return;
    var n = Math.floor(a.sampleRate * dur), buf = a.createBuffer(1, n, a.sampleRate), d = buf.getChannelData(0), i;
    for (i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n);
    var src = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain(), t = a.currentTime + t0;
    src.buffer = buf; f.type = 'highpass'; f.frequency.value = freq; g.gain.value = vol;
    src.connect(f); f.connect(g); g.connect(a.destination); src.start(t);
  }
  var SFX = {
    card: function () { noise(0, 0.12, 0.35, 1800); },
    chip: function () { tone(1800, 0, 0.05, 'square', 0.07); tone(2400, 0.05, 0.05, 'square', 0.06); },
    win: function () { var n = [523, 659, 784], i; for (i = 0; i < 3; i++) tone(n[i], i * 0.09, 0.25, 'triangle', 0.18); },
    lose: function () { tone(300, 0, 0.3, 'sawtooth', 0.08, 200); },
    bust: function () { tone(140, 0, 0.45, 'sawtooth', 0.16, 70); noise(0, 0.3, 0.2, 400); },
    bj: function () { var n = [523, 659, 784, 1047, 1319], i; for (i = 0; i < 5; i++) { tone(n[i], i * 0.1, 0.3, 'square', 0.09); tone(n[i] / 2, i * 0.1, 0.3, 'triangle', 0.12); } }
  };

  var W = window.innerWidth, CW = Math.floor(Math.min(W / 16, 62)), CH = Math.floor(CW * 1.42);
  document.head.innerHTML = '<meta name="viewport" content="width=device-width,user-scalable=no"><style>' +
    'body{margin:0;height:100vh;overflow:hidden;font-family:sans-serif;color:#f4f1e8;-webkit-user-select:none;' +
      'background:radial-gradient(ellipse at 50% 30%,#1f7a4d,#0c3b24 75%)}' +
    '#dealer{height:' + (CH + 70) + 'px;text-align:center;padding-top:10px}' +
    '.lbl{font-size:16px;letter-spacing:2px;color:#cfe8d6}' +
    '.hand{position:relative;height:' + (CH + 6) + 'px;margin:6px auto 0}' +
    '.card{position:absolute;top:0;width:' + CW + 'px;height:' + CH + 'px;border-radius:7px;background:#fdfdf8;color:#1b1b1b;' +
      'box-sizing:border-box;border:1px solid #bbb;font-size:' + Math.floor(CW * 0.36) + 'px;font-weight:bold;line-height:1.05;padding:4px 5px;-webkit-transform:translateZ(0)}' +
    '.card b{display:block;text-align:center;font-size:' + Math.floor(CW * 0.55) + 'px;margin-top:2px}' +
    '.card.red{color:#c62828}' +
    '.card.back{background:repeating-linear-gradient(45deg,#7b1f2b,#7b1f2b 6px,#a32a3a 6px,#a32a3a 12px);border:3px solid #fdfdf8}' +
    '.deal{-webkit-animation:deal .35s ease-out both;animation:deal .35s ease-out both}' +
    '@-webkit-keyframes deal{from{-webkit-transform:translate(260px,-260px) rotate(25deg);opacity:0}to{-webkit-transform:none;opacity:1}}' +
    '@keyframes deal{from{transform:translate(260px,-260px) rotate(25deg);opacity:0}to{transform:none;opacity:1}}' +
    '.tot{display:inline-block;margin-top:4px;min-width:34px;padding:1px 10px;border-radius:12px;background:rgba(0,0,0,.45);font-size:18px;font-weight:bold}' +
    '#seats{display:-webkit-flex;display:flex;-webkit-justify-content:center;justify-content:center;padding:0 8px}' +
    '.seat{width:' + Math.floor((W - 40) / 4) + 'px;margin:0 4px;border-radius:14px;padding:8px 6px;text-align:center;background:rgba(0,0,0,.18);border:2px solid transparent}' +
    '.seat.act{border-color:#ffd54a;background:rgba(255,213,74,.12)}' +
    '.seat .nm{font-size:18px;font-weight:bold} .seat .cr{font-size:14px;color:#cfe8d6}' +
    '.bet{display:inline-block;margin-top:4px;padding:2px 10px;border-radius:12px;background:#ffd54a;color:#222;font-weight:bold;font-size:16px}' +
    '.res{font-size:20px;font-weight:bold;height:24px;margin-top:3px}' +
    '.chips span{display:inline-block;width:38px;height:38px;line-height:38px;border-radius:19px;margin:3px 2px;font-size:14px;font-weight:bold;' +
      'border:3px dashed rgba(255,255,255,.8);color:#fff}' +
    '#bar{position:fixed;left:0;right:0;bottom:62px;text-align:center}' +
    '.btn{display:inline-block;margin:0 8px;padding:14px 26px;border-radius:30px;font-size:24px;font-weight:bold;background:#f4f1e8;color:#0c3b24}' +
    '.btn.off{opacity:.35}' +
    '#setup{position:fixed;left:0;top:0;right:0;bottom:0;background:rgba(5,25,15,.92);text-align:center;padding-top:90px;z-index:5}' +
    '#setup h1{font-size:64px;margin:0 0 10px;letter-spacing:4px;color:#ffd54a}' +
    '#setup .n{display:inline-block;width:110px;height:110px;line-height:110px;margin:16px;border-radius:55px;font-size:52px;font-weight:bold;background:#f4f1e8;color:#0c3b24}' +
    '#setup input{font-size:28px;width:300px;padding:8px 12px;margin:6px;border-radius:10px;border:2px solid #ffd54a;background:#f4f1e8;color:#0c3b24;text-align:center}' +
    '#setup .n.on{background:#ffd54a}' +
    '#exit{position:fixed;top:10px;right:12px;padding:8px 16px;border-radius:20px;font-size:18px;font-weight:bold;background:rgba(0,0,0,.4);color:#f4f1e8;display:none}' +
    '#say{position:fixed;left:24px;right:24px;bottom:8px;font-size:24px;text-align:center;color:#fff;z-index:10;' +
      'background:rgba(10,20,40,.9);border-radius:14px;padding:9px 14px;opacity:0;-webkit-transition:opacity .4s;transition:opacity .4s}' +
    '</style>';
  document.body.innerHTML = '<div id="dealer"><div class="lbl">BANCO · PEPPER</div><div class="hand" id="dh"></div><div class="tot" id="dt"></div></div>' +
    '<div id="seats"></div><div id="bar"></div><div id="say"></div>' +
    '<div id="setup"><h1>BLACKJACK</h1><div style="font-size:26px">Quanti giocatori?</div>' +
    '<span class="n" data-n="1">1</span><span class="n" data-n="2">2</span><span class="n" data-n="3">3</span><span class="n" data-n="4">4</span>' +
    '<div id="names"></div></div><div id="exit" data-a="exit">ESCI</div>';

  var CHIP_COL = { 5: '#c62828', 10: '#1565c0', 25: '#2e7d32', 50: '#6a1b9a' };

  function cardsHtml(cards, hideSecond) {
    var h = '', i, step = Math.min(CW * 0.42, 22);
    for (i = 0; i < cards.length; i++) {
      var c = cards[i], cls = 'card' + (c.isNew ? ' deal' : '');
      if (hideSecond && i === 1) cls += ' back';
      else if (c.s === '\u2665' || c.s === '\u2666') cls += ' red';
      h += '<div class="' + cls + '" style="left:' + Math.round(i * step) + 'px">' + (hideSecond && i === 1 ? '' : c.r + '<b>' + c.s + '</b>') + '</div>';
      c.isNew = false;
    }
    return { html: h, width: Math.round((cards.length - 1) * step + CW) };
  }

  function render() {
    var d = cardsHtml(dealer, holeHidden);
    el('dh').innerHTML = d.html; el('dh').style.width = d.width + 'px';
    el('dt').innerHTML = dealer.length ? (holeHidden ? cardVal(dealer[0]) : value(dealer).total) : '';
    el('dt').style.visibility = dealer.length ? 'visible' : 'hidden';
    var h = '', i;
    for (i = 0; i < players.length; i++) {
      var p = players[i], ph = cardsHtml(p.cards, false), v = value(p.cards);
      h += '<div class="seat' + (i === active ? ' act' : '') + '"><div class="nm">' + esc(p.name) + '</div>' +
        '<div class="cr">crediti ' + p.credits + '</div>' +
        '<div class="hand" style="width:' + ph.width + 'px">' + ph.html + '</div>' +
        (p.cards.length ? '<div class="tot">' + (v.soft && v.total < 21 ? (v.total - 10) + '/' : '') + v.total + '</div>' : '') +
        '<div><span class="bet" style="visibility:' + (p.bet ? 'visible' : 'hidden') + '">' + p.bet + '</span></div>' +
        '<div class="res">' + (p.res || '') + '</div>';
      if (phase === 'bet') {
        h += '<div class="chips">';
        for (var k = 0; k < CHIPS.length; k++) h += '<span data-p="' + i + '" data-c="' + CHIPS[k] + '" style="background:' + CHIP_COL[CHIPS[k]] + '">' + CHIPS[k] + '</span>';
        h += '<span data-p="' + i + '" data-c="0" style="background:#555">X</span></div>';
        if (p.credits + p.bet < 5) h += '<div class="btn" data-refill="' + i + '" style="font-size:16px;padding:6px 12px">Ricarica</div>';
      }
      h += '</div>';
    }
    el('seats').innerHTML = h;
    var b = '';
    if (phase === 'bet') b = '<span class="btn' + (allBet() ? '' : ' off') + '" data-a="deal">DISTRIBUISCI</span>';
    else if (phase === 'play') {
      var ap = players[active];
      b = '<span class="btn" data-a="hit">CARTA</span><span class="btn" data-a="stand">STAI</span>' +
        '<span class="btn' + (canDouble(ap) ? '' : ' off') + '" data-a="double">RADDOPPIA</span>';
    } else if (phase === 'done') b = '<span class="btn" data-a="next">NUOVA MANO</span>';
    el('exit').style.display = phase === 'bet' || phase === 'done' ? 'block' : 'none';  // not mid-hand
    el('bar').innerHTML = b;
  }

  function allBet() { for (var i = 0; i < players.length; i++) if (!players[i].bet) return false; return players.length > 0; }
  function canDouble(p) { return p && p.cards.length === 2 && p.credits >= p.bet; }

  function esc(t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }

  var names = ['Giocatore 1', 'Giocatore 2', 'Giocatore 3', 'Giocatore 4'], chosen = 0;
  function pick(n) {                       // setup step 2: name fields for n players
    chosen = n;
    var spans = el('setup').getElementsByTagName('span'), h = '', i;
    for (i = 0; i < spans.length; i++) spans[i].className = 'n' + (+spans[i].getAttribute('data-n') === n ? ' on' : '');
    for (i = 0; i < n; i++) h += '<div><input id="nm' + i + '" maxlength="14" value="' + esc(names[i]) + '"></div>';
    el('names').innerHTML = h + '<div class="btn" data-a="go" style="margin-top:14px">INIZIA</div>';
  }

  function start() {
    players = [];
    for (var i = 0; i < chosen; i++) {
      var v = el('nm' + i).value.replace(/\s+/g, ' ').replace(/^ | $/g, '');
      names[i] = v || 'Giocatore ' + (i + 1);
      players.push({ name: names[i], credits: START, bet: 0, lastBet: 10, cards: [], res: '' });
    }
    if (document.activeElement) document.activeElement.blur();  // close the on-screen keyboard
    el('setup').style.display = 'none';
    send({ type: 'start', players: chosen });
    newHand();
  }

  function exitGame() {
    phase = 'setup'; players = []; dealer = []; active = -1;
    el('seats').innerHTML = ''; el('bar').innerHTML = ''; el('dh').innerHTML = ''; el('dt').innerHTML = '';
    el('exit').style.display = 'none'; el('names').innerHTML = '';
    var spans = el('setup').getElementsByTagName('span');
    for (var i = 0; i < spans.length; i++) spans[i].className = 'n';
    el('setup').style.display = 'block';
    send({ type: 'exit' });
  }

  function newHand() {
    phase = 'bet'; dealer = []; holeHidden = true; active = -1;
    for (var i = 0; i < players.length; i++) {
      var p = players[i]; p.cards = []; p.res = ''; p.done = false; p.doubled = false;
      p.bet = Math.min(p.lastBet, p.credits - p.credits % 5);  // reuse last bet if affordable
      p.credits -= p.bet;
    }
    render();
  }

  function later(fn, ms) { setTimeout(fn, ms); }

  function deal() {
    if (!allBet()) return;
    phase = 'dealing'; render();
    var seq = [], i;
    for (i = 0; i < players.length; i++) seq.push(i);
    seq.push(-1);
    for (i = 0; i < players.length; i++) seq.push(i);
    seq.push(-1);
    (function next(k) {
      if (k >= seq.length) return afterDeal();
      if (seq[k] < 0) dealer.push(draw()); else players[seq[k]].cards.push(draw());
      SFX.card(); render();
      later(function () { next(k + 1); }, 320);
    })(0);
  }

  function upcard() { return cardVal(dealer[0]); }

  function afterDeal() {
    for (var i = 0; i < players.length; i++) players[i].lastBet = players[i].bet;
    if (isBJ(dealer)) {                       // dealer peeks: round ends at once
      holeHidden = false; SFX.lose();
      return finish();
    }
    for (i = 0; i < players.length; i++) if (isBJ(players[i].cards)) {
      players[i].done = true; players[i].res = 'BLACKJACK!';
      send({ type: 'hand_end', player: players[i].name, total: 21, blackjack: true, bust: false, cards: 2 });
    }
    if (blackjacks()) SFX.bj();
    phase = 'play'; active = -1; nextPlayer();
  }

  function blackjacks() { for (var i = 0; i < players.length; i++) if (players[i].res === 'BLACKJACK!') return true; return false; }

  function nextPlayer() {
    do { active++; } while (active < players.length && players[active].done);
    if (active >= players.length) { active = -1; return dealerTurn(); }
    render();
  }

  function endHand(p, bust) {
    var v = value(p.cards);
    p.done = true;
    if (bust) { p.res = 'SBALLATO'; SFX.bust(); }
    send({ type: 'hand_end', player: p.name, total: v.total, blackjack: false, bust: bust, cards: p.cards.length, doubled: p.doubled });
    later(nextPlayer, bust ? 700 : 350);
    render();
  }

  function act(a) {
    var p = players[active];
    if (phase !== 'play' || !p) return;
    if (a === 'double' && !canDouble(p)) return;
    var v = value(p.cards);
    send({ type: 'decision', player: p.name, action: a, total: v.total, soft: v.soft, dealer: upcard(),
           can_double: canDouble(p), cards: p.cards.length });
    if (a === 'stand') return endHand(p, false);
    if (a === 'double') { p.credits -= p.bet; p.bet *= 2; p.doubled = true; }
    p.cards.push(draw()); SFX.card();
    var t = value(p.cards).total;
    phase = 'wait'; render();
    later(function () {
      phase = 'play';
      if (t > 21) endHand(p, true);
      else if (t === 21 || a === 'double') endHand(p, false);
      else render();
    }, 380);
  }

  function dealerTurn() {
    phase = 'dealer'; holeHidden = false; SFX.card(); render();
    var alive = false, i;
    for (i = 0; i < players.length; i++) if (value(players[i].cards).total <= 21 && !isBJ(players[i].cards)) alive = true;
    (function more() {
      if (alive && value(dealer).total < 17) {
        later(function () { dealer.push(draw()); SFX.card(); render(); more(); }, 650);
      } else later(finish, 600);
    })();
  }

  function finish() {
    holeHidden = false;
    var results = [], anyWin = false, i;
    for (i = 0; i < players.length; i++) {
      var p = players[i], net = settle(p.cards, p.bet, dealer);
      p.credits += p.bet + net;
      if (p.res !== 'SBALLATO') p.res = net > 0 ? (isBJ(p.cards) ? 'BLACKJACK +' + net : 'VINTO +' + net) : net < 0 ? 'PERSO' : 'PARI';
      if (net > 0) anyWin = true;
      results.push({ player: p.name, net: net, total: value(p.cards).total, credits: p.credits });
    }
    if (anyWin) SFX.win(); else SFX.lose();
    phase = 'done'; active = -1; render();
    send({ type: 'round', dealer_total: value(dealer).total, dealer_bust: value(dealer).total > 21, dealer_bj: isBJ(dealer), results: results });
  }

  document.body.onclick = function (e) {
    var t = e.target, g = function (k) { return t.getAttribute && t.getAttribute(k); };
    ac();
    if (g('data-n')) return pick(+g('data-n'));
    if (g('data-a')) {
      var a = g('data-a');
      if (a === 'go') return start();
      if (a === 'exit') return (phase === 'bet' || phase === 'done') && exitGame();
      if (a === 'deal') return deal();
      if (a === 'next') return newHand();
      return act(a);
    }
    if (g('data-c') !== null && g('data-c') !== undefined && phase === 'bet') {
      var p = players[+g('data-p')], c = +g('data-c');
      if (c === 0) { p.credits += p.bet; p.bet = 0; }
      else if (p.credits >= c) { p.credits -= c; p.bet += c; }
      SFX.chip(); return render();
    }
    if (g('data-refill') && phase === 'bet') {
      var q = players[+g('data-refill')]; q.credits = START - q.bet; SFX.chip();
      send({ type: 'refill', player: q.name }); return render();
    }
  };

  var sayTimer = null;
  window.bb = { say: function (text) {
    var s = el('say'); s.textContent = text; s.style.opacity = 1;
    clearTimeout(sayTimer); sayTimer = setTimeout(function () { s.style.opacity = 0; }, 6000);
  } };
  send({ type: 'ready' });
})();
