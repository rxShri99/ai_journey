(() => {
  'use strict';
  const SPEC = window.VYBE_SPEC;
  const L = SPEC.labels;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const MODES = ['duel', 'lineup', 'pricetag'];
  const mode = MODES.includes(params.get('format')) ? params.get('format') : SPEC.format_key;
  const BOUNDS = { easy: [4, Infinity], medium: [1.6, 6], hard: [1.25, 2.2] };
  const GAP = { easy: 2.2, medium: 1.5, hard: 1.25 };
  const FAIR = 1.25;
  const difficulty = BOUNDS[params.get('difficulty')] ? params.get('difficulty') : SPEC.difficulty;
  const total = Math.max(3, Math.min(20, parseInt(params.get('n'), 10) || SPEC.question_count));
  const HOLD_MS = 6500;
  const ORDINALS = ['1st', '2nd', '3rd'];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const question = params.get('format') ? L['q_' + mode] || L.question : L.question;

  const root = document.documentElement.style;
  for (const [k, v] of Object.entries(SPEC.palette)) root.setProperty('--' + k, v);
  if (SPEC.display && SPEC.display.family) {
    root.setProperty('--serif', `"${SPEC.display.family}", Georgia, serif`);
    root.setProperty('--ital', `"${SPEC.display.italic}", Georgia, serif`);
    root.setProperty('--ds', SPEC.display.scale);
    root.setProperty('--dw', SPEC.display.weight);
  }
  document.querySelector('meta[name=theme-color]').content = SPEC.palette.bg;
  document.title = SPEC.title;

  const byId = Object.fromEntries(SPEC.items.map((i) => [i.id, i]));
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const ratio = (a, b) => Math.max(a.value, b.value) / Math.min(a.value, b.value);
  const apart = (list, gap) => list.every((a, i) => list.slice(i + 1).every((b) => ratio(a, b) >= gap));
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };

  function duelRounds(first) {
    const items = SPEC.items, [lo, hi] = BOUNDS[difficulty];
    const all = [];
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) all.push([items[i], items[j]]);
    const fair = shuffle(all.filter(([a, b]) => ratio(a, b) >= FAIR));
    const inBand = fair.filter(([a, b]) => ratio(a, b) >= lo && ratio(a, b) <= hi);
    const cap = Math.ceil((2 * total) / items.length) + 1;
    const used = {}, rounds = [], seen = new Set();
    const take = (pair, force) => {
      const [a, b] = pair, key = a.id + '|' + b.id;
      if (rounds.length >= total || seen.has(key)) return;
      if (!force && ((used[a.id] || 0) >= cap || (used[b.id] || 0) >= cap)) return;
      seen.add(key); used[a.id] = (used[a.id] || 0) + 1; used[b.id] = (used[b.id] || 0) + 1;
      rounds.push({ items: Math.random() < 0.5 ? [a, b] : [b, a] });
    };
    if (first) { const a = byId[first[0]], b = byId[first[1]]; if (a && b) { take([a, b], true); rounds[0] = { items: [a, b] }; } }
    inBand.forEach((p) => take(p));
    inBand.forEach((p) => take(p, true));
    fair.forEach((p) => take(p, true));
    return rounds;
  }

  function lineupRounds() {
    const items = SPEC.items, rounds = [], seen = new Set(), used = {};
    const cap = Math.ceil((3 * total) / items.length) + 1;
    for (const gap of [GAP[difficulty], FAIR]) {
      for (let tries = 0; tries < 600 && rounds.length < total; tries++) {
        const trio = shuffle([...items]).slice(0, 3);
        const key = trio.map((i) => i.id).sort().join('|');
        if (seen.has(key) || !apart(trio, gap) || trio.some((i) => (used[i.id] || 0) >= cap)) continue;
        seen.add(key); trio.forEach((i) => { used[i.id] = (used[i.id] || 0) + 1; });
        rounds.push({ items: trio });
      }
    }
    return rounds;
  }

  function pricetagRounds() {
    const rounds = [];
    for (const item of shuffle([...SPEC.items])) {
      if (rounds.length >= total) break;
      let picked = [];
      for (const gap of [GAP[difficulty], FAIR]) {
        picked = [];
        for (const other of shuffle(SPEC.items.filter((o) => o.id !== item.id))) {
          if (apart([item, ...picked, other], gap)) picked.push(other);
          if (picked.length === 3) break;
        }
        if (picked.length === 3) break;
      }
      if (picked.length === 3) rounds.push({ items: [item], options: shuffle([item, ...picked]) });
    }
    return rounds;
  }

  const state = { rounds: [], index: 0, score: 0, streak: 0, best: 0, marks: [], open: false, timer: 0, left: 0, started: 0, order: [] };

  function show(id) {
    for (const s of ['intro', 'play', 'result']) $(s).hidden = s !== id;
  }

  function stone(item, tag) {
    const node = el(tag || 'button', 'stone');
    if (node.tagName === 'BUTTON') node.type = 'button';
    node.dataset.id = item.id;
    node.append(el('span', 'lies', L.lies), el('span', 'name', item.name), el('span', 'years', item.years), el('span', 'epitaph', item.epitaph));
    const sum = el('span', 'sum');
    sum.append(el('small', '', L.sum), el('span', 'amount', '?'));
    node.append(sum);
    node.setAttribute('aria-label', [item.name, item.years, item.epitaph].filter(Boolean).join('. '));
    return node;
  }

  function fmt(v) {
    if (SPEC.unit_label === 'US$ millions') return v >= 1000 ? '$' + (v / 1000).toFixed(2) + 'B' : '$' + Math.round(v) + 'M';
    return Math.round(v).toLocaleString();
  }

  function reveal(node, item) {
    const target = node.querySelector('.amount');
    node.setAttribute('aria-label', `${item.name}: ${item.display}`);
    if (reduced) { target.textContent = item.display; return; }
    const t0 = performance.now(), dur = 900;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      target.textContent = p < 1 ? fmt(item.value * e) : item.display;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  function renderRound() {
    const round = state.rounds[state.index], plot = $('plot');
    state.open = false; state.order = [];
    plot.className = 'plot mode-' + mode;
    plot.textContent = '';
    $('verdict').hidden = true;
    $('count').textContent = `${String(state.index + 1).padStart(2, '0')} / ${String(state.rounds.length).padStart(2, '0')}`;
    $('score').textContent = state.score;
    $('streak').textContent = state.streak > 1 ? `${L.streak} ×${state.streak}` : '';
    if (mode === 'pricetag') {
      plot.append(stone(round.items[0], 'div'));
      const options = el('div', 'options');
      round.options.forEach((item) => {
        const b = el('button', 'opt', item.display);
        b.type = 'button'; b.dataset.id = item.id;
        b.addEventListener('click', () => guess(item, b));
        options.append(b);
      });
      plot.append(options);
      return;
    }
    round.items.forEach((item, i) => {
      const node = stone(item);
      node.addEventListener('click', () => (mode === 'duel' ? choose(i) : rank(item, node)));
      plot.append(node);
    });
  }

  const stones = () => [...$('plot').querySelectorAll('.stone')];

  function choose(side) {
    if (state.open || mode !== 'duel') return;
    const [a, b] = state.rounds[state.index].items;
    const picked = side === 0 ? a : b;
    const winner = a.value > b.value ? a : b, loser = winner === a ? b : a;
    stones().forEach((node, i) => {
      const item = i === 0 ? a : b;
      node.disabled = true;
      node.classList.add(item === winner ? 'win' : 'lose');
      if (item === picked) node.classList.add('picked');
      reveal(node, item);
    });
    settle(picked === winner, [winner, loser], `${winner.name} ${L.wins}`, `${winner.name}: ${winner.explanation} ${loser.name}: ${loser.explanation}`);
  }

  function rank(item, node) {
    if (state.open) return;
    const at = state.order.indexOf(item);
    if (at >= 0) state.order.length = at; else state.order.push(item);
    stones().forEach((n) => {
      const pos = state.order.findIndex((i) => i.id === n.dataset.id);
      let badge = n.querySelector('.badge');
      if (pos < 0) { if (badge) badge.remove(); n.classList.remove('picked'); return; }
      if (!badge) { badge = el('span', 'badge'); n.prepend(badge); }
      badge.textContent = ORDINALS[pos];
      n.classList.add('picked');
    });
    if (state.order.length === 3) {
      state.open = true;
      setTimeout(resolveLineup, reduced ? 0 : 420);
    }
  }

  function resolveLineup() {
    const items = state.rounds[state.index].items;
    const truth = [...items].sort((x, y) => y.value - x.value);
    let right = true;
    stones().forEach((n) => {
      const item = byId[n.dataset.id], place = truth.indexOf(item), ok = state.order[place] === item;
      right = right && ok;
      n.disabled = true;
      n.classList.remove('picked');
      n.classList.add(ok ? 'win' : 'lose');
      if (!ok) n.classList.add('picked');
      n.querySelector('.badge').textContent = ORDINALS[place];
      reveal(n, item);
    });
    state.open = false;
    settle(right, truth, '', `${L.order} ${truth.map((i) => `${i.name} (${i.display})`).join(', ')}.`);
  }

  function guess(item, button) {
    if (state.open) return;
    const answer = state.rounds[state.index].items[0];
    $('plot').querySelectorAll('.opt').forEach((b) => {
      b.disabled = true;
      b.classList.add(b.dataset.id === answer.id ? 'win' : 'lose');
    });
    button.classList.add('picked');
    const node = stones()[0];
    node.classList.add(item === answer ? 'win' : 'picked');
    if (item !== answer) node.classList.add('lose');
    reveal(node, answer);
    settle(item === answer, [answer], answer.display, `${answer.name}: ${answer.explanation}`);
  }

  function settle(right, involved, wrongTag, why) {
    state.open = true;
    $('plot').classList.add('open');
    let gained = 0;
    if (right) { state.streak += 1; gained = 100 + 20 * (state.streak - 1); state.score += gained; }
    else state.streak = 0;
    state.best = Math.max(state.best, state.streak);
    state.marks.push(right);
    $('score').textContent = state.score;
    const streakEl = $('streak');
    streakEl.textContent = state.streak > 1 ? `${L.streak} ×${state.streak}` : '';
    if (right && state.streak > 1 && !reduced) { streakEl.classList.add('pop'); setTimeout(() => streakEl.classList.remove('pop'), 320); }

    const call = $('call');
    call.className = 'call ' + (right ? 'good' : 'bad');
    call.textContent = right ? L.right : L.wrong;
    call.appendChild(el('b', '', right ? `+${gained}` : wrongTag));
    $('why').textContent = why;
    const src = $('src');
    src.textContent = L.source + ' ';
    const seen = new Set();
    involved.filter((i) => !seen.has(i.source_url) && seen.add(i.source_url)).forEach((item, i) => {
      if (i) src.appendChild(document.createTextNode(' · '));
      const link = el('a', '', item.source_title || item.name);
      link.href = item.source_url; link.target = '_blank'; link.rel = 'noopener';
      src.appendChild(link);
    });
    $('nextLabel').textContent = state.index === state.rounds.length - 1 ? L.finish : L.next;
    $('verdict').hidden = false;
    armFuse(HOLD_MS);
  }

  function armFuse(ms) {
    const fuse = $('fuse');
    clearTimeout(state.timer);
    state.left = ms; state.started = performance.now();
    fuse.classList.remove('lit', 'held');
    fuse.style.setProperty('--hold', ms + 'ms');
    void fuse.offsetWidth;
    fuse.classList.add('lit');
    state.timer = setTimeout(advance, ms);
  }
  function holdFuse() {
    if (!state.open || !state.timer) return;
    clearTimeout(state.timer); state.timer = 0;
    state.left -= performance.now() - state.started;
    $('fuse').classList.add('held');
  }
  function resumeFuse() {
    if (!state.open || state.timer || $('verdict').hidden) return;
    state.started = performance.now();
    $('fuse').classList.remove('held');
    state.timer = setTimeout(advance, Math.max(400, state.left));
  }

  function advance() {
    if (!state.open || $('verdict').hidden) return;
    clearTimeout(state.timer); state.timer = 0;
    state.open = false;
    if (state.index >= state.rounds.length - 1) return finish();
    stones().forEach((node) => node.classList.add('leave'));
    $('verdict').hidden = true;
    setTimeout(() => { state.index += 1; renderRound(); }, reduced ? 0 : 320);
  }

  function finish() {
    const correct = state.marks.filter(Boolean).length;
    const scale = state.rounds.length / SPEC.question_count;
    const rank = [...SPEC.ranks].reverse().find((r) => correct >= Math.round(r.min * scale)) || SPEC.ranks[0];
    $('rank').textContent = rank.title;
    $('rankline').textContent = rank.line;
    $('tCorrect').textContent = `${correct}/${state.rounds.length}`;
    $('tStreak').textContent = state.best;
    $('tScore').textContent = state.score;
    const marks = $('marks');
    marks.textContent = '';
    state.marks.forEach((hit, i) => { const m = el('i', hit ? 'hit' : ''); m.style.animationDelay = i * 45 + 'ms'; marks.appendChild(m); });
    const list = $('sourceList');
    list.textContent = '';
    const met = new Map();
    state.rounds.forEach((r) => r.items.forEach((item) => met.set(item.id, item)));
    [...met.values()].sort((x, y) => y.value - x.value).forEach((item) => {
      const li = el('li'), link = el('a', '', item.source_title || item.source_url);
      link.href = item.source_url; link.target = '_blank'; link.rel = 'noopener';
      li.append(`${item.name} · ${item.display} · `, link);
      list.appendChild(li);
    });
    state.result = { correct, rank: rank.title };
    $('share').textContent = L.share;
    show('result');
    fit($('rank'));
  }

  async function share() {
    const { correct, rank } = state.result;
    const grid = state.marks.map((m) => (m ? '▮' : '▯')).join('');
    const text = `${SPEC.title}: ${rank}\n${grid} ${correct}/${state.rounds.length}, ${L.streak} ${state.best}\n${question}`;
    const url = location.href.split('#')[0].split('?')[0];
    const btn = $('share');
    try {
      if (navigator.share) await navigator.share({ title: SPEC.title, text, url });
      else { await navigator.clipboard.writeText(`${text}\n${url}`); btn.textContent = L.copied; }
    } catch (e) {
      if (e && e.name === 'AbortError') return;
      btn.textContent = L.shareFail;
    }
  }

  /** Shrinks a headline until no word overflows its column. */
  function fit(node) {
    node.style.fontSize = '';
    let size = parseFloat(getComputedStyle(node).fontSize);
    while (node.scrollWidth > node.clientWidth + 1 && size > 26) { size -= 3; node.style.fontSize = size + 'px'; }
  }

  function start(opening) {
    clearTimeout(state.timer);
    Object.assign(state, { index: 0, score: 0, streak: 0, best: 0, marks: [], open: false, timer: 0 });
    state.rounds = mode === 'lineup' ? lineupRounds() : mode === 'pricetag' ? pricetagRounds() : duelRounds(opening && opening.pair);
    $('question').textContent = question;
    show('play');
    renderRound();
    if (mode === 'duel' && opening && opening.pick) {
      const side = state.rounds[0].items.findIndex((i) => i.id === opening.pick);
      if (side >= 0) setTimeout(() => choose(side), reduced ? 0 : 750);
    }
  }

  function boot(opening) {
    if (opening && (opening.pair || opening.start)) return start(opening);
    $('kicker').textContent = L.kicker;
    $('title').textContent = SPEC.title;
    $('hook').textContent = SPEC.hook;
    $('begin').textContent = L.begin;
    $('fine').textContent = `${total} ${L.rounds} · ${L.cited}`;
    show('intro');
    const title = $('title');
    title.style.overflowWrap = 'normal';
    fit(title);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => fit(title));
  }

  $('begin').addEventListener('click', () => start(null));
  $('next').addEventListener('click', advance);
  $('again').addEventListener('click', () => start(null));
  $('share').addEventListener('click', share);
  document.addEventListener('keydown', (e) => {
    if ($('play').hidden || mode !== 'duel') return;
    if (e.key === 'ArrowLeft') choose(0);
    else if (e.key === 'ArrowRight') choose(1);
  });
  document.addEventListener('visibilitychange', () => (document.hidden ? holdFuse() : resumeFuse()));

  const hashState = () => { try { return JSON.parse(decodeURIComponent(location.hash.slice(1))); } catch { return null; } };
  const sdk = window.differ;
  let booted = false;
  const once = (st) => { if (booted && !st) return; booted = true; boot(st || hashState()); };
  if (sdk && sdk.on) {
    sdk.on('open', once);
    sdk.on('hide', holdFuse);
    sdk.on('show', resumeFuse);
    if (!sdk.inFeed) once(null);
  } else once(null);
})();
