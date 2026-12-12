(() => {
  'use strict';
  const SPEC = window.VYBE_SPEC;
  const L = SPEC.labels;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const BOUNDS = { easy: [4, Infinity], medium: [1.6, 6], hard: [1.25, 2.2] };
  const difficulty = BOUNDS[params.get('difficulty')] ? params.get('difficulty') : SPEC.difficulty;
  const total = Math.max(3, Math.min(20, parseInt(params.get('n'), 10) || SPEC.question_count));
  const HOLD_MS = 6500;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  for (const [k, v] of Object.entries(SPEC.palette)) document.documentElement.style.setProperty('--' + k, v);
  document.querySelector('meta[name=theme-color]').content = SPEC.palette.bg;
  document.title = SPEC.title;

  const byId = Object.fromEntries(SPEC.items.map((i) => [i.id, i]));
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const ratio = (a, b) => Math.max(a.value, b.value) / Math.min(a.value, b.value);

  function buildRounds(first) {
    const items = SPEC.items, [lo, hi] = BOUNDS[difficulty];
    const all = [];
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) all.push([items[i], items[j]]);
    const fair = shuffle(all.filter(([a, b]) => ratio(a, b) >= 1.25));
    const inBand = fair.filter(([a, b]) => ratio(a, b) >= lo && ratio(a, b) <= hi);
    const cap = Math.ceil((2 * total) / items.length) + 1;
    const used = {}, rounds = [], seen = new Set();
    const take = (pair, force) => {
      const [a, b] = pair, key = a.id + '|' + b.id;
      if (rounds.length >= total || seen.has(key)) return;
      if (!force && ((used[a.id] || 0) >= cap || (used[b.id] || 0) >= cap)) return;
      seen.add(key); used[a.id] = (used[a.id] || 0) + 1; used[b.id] = (used[b.id] || 0) + 1;
      rounds.push(Math.random() < 0.5 ? [a, b] : [b, a]);
    };
    if (first) { const a = byId[first[0]], b = byId[first[1]]; if (a && b) { take([a, b], true); rounds[0] = [a, b]; } }
    inBand.forEach((p) => take(p));
    inBand.forEach((p) => take(p, true));
    fair.forEach((p) => take(p, true));
    return rounds;
  }

  const state = { rounds: [], index: 0, score: 0, streak: 0, best: 0, marks: [], open: false, timer: 0, left: 0, started: 0 };

  function show(id) {
    for (const s of ['intro', 'play', 'result']) $(s).hidden = s !== id;
  }

  function stoneHTML(item) {
    return `<span class="lies">${L.lies}</span><span class="name"></span><span class="years"></span>` +
      `<span class="epitaph"></span><span class="sum"><small>${L.sum}</small><span class="amount">?</span></span>`;
  }

  function fillStone(el, item) {
    el.className = 'stone';
    el.innerHTML = stoneHTML(item);
    el.querySelector('.name').textContent = item.name;
    el.querySelector('.years').textContent = item.years;
    el.querySelector('.epitaph').textContent = item.epitaph;
    el.setAttribute('aria-label', `${item.name}, ${item.years}. ${item.epitaph}`);
    el.disabled = false;
    el.style.animation = 'none'; void el.offsetWidth; el.style.animation = '';
  }

  function fmt(v) {
    const u = SPEC.unit_label;
    if (u === 'US$ millions') return v >= 1000 ? '$' + (v / 1000).toFixed(2) + 'B' : '$' + Math.round(v) + 'M';
    return Math.round(v).toLocaleString();
  }

  function countUp(el, item) {
    if (reduced) { el.textContent = item.display; return; }
    const t0 = performance.now(), dur = 900;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      el.textContent = p < 1 ? fmt(item.value * e) : item.display;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  function renderRound() {
    const [a, b] = state.rounds[state.index];
    state.open = false;
    $('plot').classList.remove('open');
    $('verdict').hidden = true;
    $('count').textContent = `${String(state.index + 1).padStart(2, '0')} / ${String(state.rounds.length).padStart(2, '0')}`;
    $('score').textContent = state.score;
    $('streak').textContent = state.streak > 1 ? `${L.streak} ×${state.streak}` : '';
    fillStone($('stoneA'), a);
    fillStone($('stoneB'), b);
  }

  function choose(side) {
    if (state.open) return;
    state.open = true;
    const [a, b] = state.rounds[state.index];
    const picked = side === 0 ? a : b, other = side === 0 ? b : a;
    const winner = a.value > b.value ? a : b, loser = winner === a ? b : a;
    const right = picked === winner;
    const els = [$('stoneA'), $('stoneB')];
    $('plot').classList.add('open');
    els.forEach((el, i) => {
      const item = i === 0 ? a : b;
      el.disabled = true;
      el.classList.add(item === winner ? 'win' : 'lose');
      if (item === picked) el.classList.add('picked');
      countUp(el.querySelector('.amount'), item);
      el.setAttribute('aria-label', `${item.name}: ${item.display}`);
    });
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
    const tag = document.createElement('b');
    tag.textContent = right ? `+${gained}` : `${winner.name} ${L.wins}`;
    call.appendChild(tag);
    $('why').textContent = `${winner.name}: ${winner.explanation} ${loser.name}: ${loser.explanation}`;
    const src = $('src');
    src.textContent = L.source + ' ';
    [winner, loser].forEach((item, i) => {
      const link = document.createElement('a');
      link.href = item.source_url; link.target = '_blank'; link.rel = 'noopener';
      link.textContent = item.source_title || item.name;
      src.appendChild(link);
      if (i === 0) src.appendChild(document.createTextNode(' · '));
    });
    const last = state.index === state.rounds.length - 1;
    $('nextLabel').textContent = last ? L.finish : L.next;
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
    if (!state.open) return;
    clearTimeout(state.timer); state.timer = 0;
    state.open = false;
    if (state.index >= state.rounds.length - 1) return finish();
    const els = [$('stoneA'), $('stoneB')];
    els.forEach((el) => el.classList.add('leave'));
    $('verdict').hidden = true;
    setTimeout(() => { state.index += 1; renderRound(); }, reduced ? 0 : 320);
  }

  function finish() {
    const correct = state.marks.filter(Boolean).length;
    const rank = [...SPEC.ranks].reverse().find((r) => correct >= r.min) || SPEC.ranks[0];
    $('rank').textContent = rank.title;
    $('rankline').textContent = rank.line;
    $('tCorrect').textContent = `${correct}/${state.rounds.length}`;
    $('tStreak').textContent = state.best;
    $('tScore').textContent = state.score;
    const marks = $('marks');
    marks.textContent = '';
    state.marks.forEach((hit, i) => { const m = document.createElement('i'); if (hit) m.className = 'hit'; m.style.animationDelay = i * 45 + 'ms'; marks.appendChild(m); });
    const list = $('sourceList');
    list.textContent = '';
    const met = new Map();
    state.rounds.forEach((pair) => pair.forEach((item) => met.set(item.id, item)));
    [...met.values()].sort((x, y) => y.value - x.value).forEach((item) => {
      const li = document.createElement('li'), link = document.createElement('a');
      link.href = item.source_url; link.target = '_blank'; link.rel = 'noopener'; link.textContent = item.source_title || item.source_url;
      li.append(`${item.name} · ${item.display} · `, link);
      list.appendChild(li);
    });
    state.result = { correct, rank: rank.title };
    $('share').textContent = L.share;
    show('result');
  }

  async function share() {
    const { correct, rank } = state.result;
    const grid = state.marks.map((m) => (m ? '▮' : '▯')).join('');
    const text = `${SPEC.title}: ${rank}\n${grid} ${correct}/${state.rounds.length}, ${L.streak} ${state.best}\n${SPEC.question}`;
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

  function start(opening) {
    clearTimeout(state.timer);
    Object.assign(state, { index: 0, score: 0, streak: 0, best: 0, marks: [], open: false, timer: 0 });
    state.rounds = buildRounds(opening && opening.pair);
    $('question').textContent = SPEC.question;
    show('play');
    renderRound();
    if (opening && opening.pick) {
      const side = state.rounds[0].findIndex((i) => i.id === opening.pick);
      if (side >= 0) setTimeout(() => choose(side), reduced ? 0 : 750);
    }
  }

  function boot(opening) {
    if (opening && opening.pair) return start(opening);
    $('kicker').textContent = L.kicker;
    $('title').textContent = SPEC.title;
    $('hook').textContent = SPEC.hook;
    $('begin').textContent = L.begin;
    $('fine').textContent = `${total} ${L.rounds} · ${L.cited}`;
    show('intro');
  }

  $('begin').addEventListener('click', () => start(null));
  $('stoneA').addEventListener('click', () => choose(0));
  $('stoneB').addEventListener('click', () => choose(1));
  $('next').addEventListener('click', advance);
  $('again').addEventListener('click', () => start(null));
  $('share').addEventListener('click', share);
  document.addEventListener('keydown', (e) => {
    if ($('play').hidden) return;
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
