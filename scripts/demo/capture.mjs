// Records one scene of the VYBE walkthrough by driving headless Chrome over the DevTools protocol.
//   node scripts/demo/capture.mjs <landing|builder|rework|studio|post>
// Frames and timing markers go to data/demo/<scene>/; assemble.py turns them into the video.
import { spawn } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'

const ROOT = new URL('../../', import.meta.url).pathname
const OUT = ROOT + 'data/demo/'
const BASE = process.env.VYBE_URL ?? 'http://localhost:5173'
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const W = 1280, H = 720, SCALE = 1.5
const IDEA = process.env.VYBE_IDEA ?? 'The rise and fall of Concorde, the supersonic airliner'
const CHANGE = process.env.VYBE_CHANGE ?? 'Make the text larger and slow the animations down a little'
const STATE = OUT + 'state.json'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const now = () => Date.now() / 1000
const scene = process.argv[2]
const dir = OUT + scene + '/'
rmSync(dir, { recursive: true, force: true })
mkdirSync(dir, { recursive: true })
const profile = OUT + '.chrome-' + scene
rmSync(profile, { recursive: true, force: true })

const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--mute-audio',
  '--remote-debugging-port=9334', `--user-data-dir=${profile}`, `--window-size=${W},${H + 87}`, `--force-device-scale-factor=${SCALE}`, 'about:blank'], { stdio: 'ignore' })

let ws, nextId = 0
const waiting = new Map()
const frames = [], markers = {}
let minGap = 1 / 26, lastSaved = 0, recording = false

const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++nextId
  waiting.set(id, { resolve, reject, method })
  ws.send(JSON.stringify({ id, method, params }))
})
const ev = async (expression) => {
  const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (r.exceptionDetails) throw new Error(`${r.exceptionDetails.exception?.description ?? r.exceptionDetails.text}\n in: ${expression.slice(0, 160)}`)
  return r.result?.value
}
const mark = (name) => { markers[name] = now(); console.log(`  mark ${name}`) }
const fast = (on) => { minGap = on ? 0.4 : 1 / 26 }

const CURSOR = `(() => {
  if (window.top !== window || window.__cur) return;
  const make = () => {
    const el = document.createElement('div');
    el.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 9.2-6.6 1.5 4 7.6-2.9 1.5-4-7.7L4 18.5z" fill="#fff" stroke="#000" stroke-width="1.4" stroke-linejoin="round"/></svg><i></i>';
    el.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform:translate(640px,420px);transition:transform .45s cubic-bezier(.3,.7,.2,1);filter:drop-shadow(0 2px 3px rgba(0,0,0,.5))';
    const ring = el.querySelector('i');
    ring.style.cssText = 'position:absolute;left:-14px;top:-14px;width:32px;height:32px;border-radius:50%;border:2px solid #c4784a;opacity:0;transform:scale(.4)';
    document.documentElement.appendChild(el);
    window.__cur = {
      to(x, y, ms) { el.style.transitionDuration = ms + 'ms'; el.style.transform = 'translate(' + x + 'px,' + y + 'px)'; },
      tap() { ring.animate([{ opacity: .9, transform: 'scale(.4)' }, { opacity: 0, transform: 'scale(1.5)' }], { duration: 450, easing: 'ease-out' }); },
    };
  };
  if (document.documentElement) make(); else document.addEventListener('DOMContentLoaded', make);
})()`

let cx = 640, cy = 420
const mouse = (type, x, y, extra = {}) => send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1, ...extra })
async function moveTo(x, y, ms = 480) {
  await ev(`window.__cur && window.__cur.to(${x}, ${y}, ${ms})`)
  await sleep(ms + 40)
  await mouse('mouseMoved', x, y, { button: 'none', clickCount: 0 })
  cx = x; cy = y
}
async function click(x, y) {
  await moveTo(x, y)
  await sleep(120)
  await ev('window.__cur && window.__cur.tap()')
  await mouse('mousePressed', x, y)
  await sleep(70)
  await mouse('mouseReleased', x, y)
  await sleep(220)
}
async function drag(x1, y1, x2, y2, ms = 900) {
  await moveTo(x1, y1)
  await sleep(150)
  await mouse('mousePressed', x1, y1)
  const steps = Math.max(12, Math.round(ms / 28))
  for (let i = 1; i <= steps; i++) {
    const t = i / steps, e = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2
    const x = x1 + (x2 - x1) * e, y = y1 + (y2 - y1) * e
    await ev(`window.__cur && window.__cur.to(${x}, ${y}, 0)`)
    await mouse('mouseMoved', x, y, { buttons: 1 })
    await sleep(ms / steps)
  }
  await mouse('mouseReleased', x2, y2)
  cx = x2; cy = y2
  await sleep(200)
}
const rectOf = (expr, scroll) => ev(`(async () => { const el = ${expr}; if (!el) return null;
  ${scroll ? "el.scrollIntoView({ block: 'center', behavior: 'smooth' }); await new Promise(r => setTimeout(r, 750));" : ''}
  const r = el.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2 } })()`)
async function clickEl(expr, scroll = false) {
  const r = await rectOf(expr, scroll)
  if (!r) throw new Error('Nothing to click: ' + expr)
  await click(r.cx, r.cy)
}
async function waitFor(expr, timeout = 30000, every = 300) {
  const until = Date.now() + timeout
  while (Date.now() < until) {
    const v = await ev(`(() => { const v = (${expr}); return v instanceof Node ? true : v })()`).catch(() => null)
    if (v) return v
    await sleep(every)
  }
  throw new Error('Timed out waiting for: ' + expr)
}
async function type(text, per = 34) {
  for (const ch of text) { await send('Input.insertText', { text: ch }); await sleep(per + Math.random() * 30) }
}
const scrollTo = async (expr, offset = 0, wait = 1100) => {
  await ev(`(() => { const el = ${expr}; window.scrollTo({ top: el.getBoundingClientRect().top + scrollY + ${offset}, behavior: 'smooth' }) })()`)
  await sleep(wait)
}
const scrollBy = async (dy, wait = 1500) => { await ev(`window.scrollBy({ top: ${dy}, behavior: 'smooth' })`); await sleep(wait) }
const button = (label, root = 'document') => `[...${root}.querySelectorAll('button,a')].find(b => b.textContent.trim() === ${JSON.stringify(label)})`
const containing = (text, root = 'document') => `[...${root}.querySelectorAll('button,a')].find(b => b.textContent.includes(${JSON.stringify(text)}))`
const goto = async (url) => { await send('Page.navigate', { url }); await sleep(900); await ev(CURSOR) }
const saveState = async () => {
  const state = await ev(`({ chat: sessionStorage.getItem('vybe-chat'), session: localStorage.getItem('vybe-session') })`)
  const ids = JSON.parse(state.chat || '[]').map((m) => m.projectId).filter(Boolean)
  writeFileSync(STATE, JSON.stringify({ ...state, project: ids.at(-1) }))
  return ids.at(-1)
}
const loadState = async () => {
  const state = JSON.parse(readFileSync(STATE, 'utf8'))
  await goto(BASE + '/#/build')
  await ev(`sessionStorage.setItem('vybe-chat', ${JSON.stringify(state.chat)}); localStorage.setItem('vybe-session', ${JSON.stringify(state.session)}); location.reload()`)
  await sleep(1200)
  await ev(CURSOR)
  return state
}
const OPTIONS = `[...document.querySelectorAll('main button.rounded-2xl.p-4:not([disabled])')].filter(b => b.querySelector('span'))`
const lastProject = `(JSON.parse(sessionStorage.getItem('vybe-chat') || '[]').map(m => m.projectId).filter(Boolean).at(-1) || '')`

/** Waits for the piece to open on the right, retrying a failed stage up to twice. */
async function waitForPiece(previous = '') {
  const until = Date.now() + 12 * 60 * 1000
  let retries = 0
  while (Date.now() < until) {
    await ev(`window.scrollTo(0, document.documentElement.scrollHeight)`)
    const state = await ev(`(() => { const id = ${lastProject}; const f = document.querySelector('aside iframe');
      if (id && id !== ${JSON.stringify(previous)} && f && f.src.includes(id)) return 'ready';
      return ${containing('Retry from')} ? 'failed' : '' })()`)
    if (state === 'ready') return
    if (state === 'failed') {
      if (++retries > 2) throw new Error('The run failed three times')
      console.log('  a stage failed; retrying')
      await clickEl(containing('Retry from'), true)
    }
    await sleep(1500)
  }
  throw new Error('The piece never became ready')
}
const frameOf = (sel = 'iframe') => rectOf(`document.querySelector(${JSON.stringify(sel)})`)
/** Page coordinates of an element inside a same-origin iframe. */
const inFrame = (frameSel, sel, expr) => ev(`(() => { const f = document.querySelector(${JSON.stringify(frameSel)}); const d = f?.contentDocument; const el = ${expr ?? 'd?.querySelector(' + JSON.stringify(sel) + ')'};
  if (!el) return null; const fr = f.getBoundingClientRect(), k = fr.width / f.clientWidth, r = el.getBoundingClientRect();
  return { cx: fr.left + (r.left + r.width / 2) * k, cy: fr.top + (r.top + r.height / 2) * k, x: fr.left + r.left * k, y: fr.top + r.top * k, w: r.width * k, h: r.height * k, k } })()`)

const SCENES = {
  async landing() {
    await goto(BASE + '/')
    await waitFor(`document.querySelector('h1')`)
    mark('start'); await sleep(5200)
    await scrollTo(`document.getElementById('demos')`, -10); mark('demos'); await sleep(2200)
    await scrollTo(`document.querySelector('#demos iframe, #demos [role=tablist]').closest('#demos').querySelector('.origin-top-left')`, -2)
    await clickEl(containing('Tap to start')); await waitFor(`document.querySelector('#demos iframe')`); await sleep(3200)
    const knob = await inFrame('#demos iframe', '.throttle-knob')
    await drag(knob.cx, knob.cy, knob.cx, knob.cy - 125 * knob.k, 1100); await sleep(4200)
    const toggle = await inFrame('#demos iframe', '.switch-knob')
    if (toggle) { await click(toggle.cx, toggle.cy); await sleep(4200) }
    let f
    mark('hydra')
    await clickEl(`document.querySelectorAll('[role=tab]')[1]`); await sleep(900)
    await clickEl(containing('Tap to start')); await waitFor(`document.querySelector('#demos iframe')`); await sleep(2600)
    f = await frameOf('#demos iframe')
    await drag(f.x + f.w * .08, f.y + f.h * .36, f.x + f.w * .92, f.y + f.h * .36, 1300); await sleep(500)
    await drag(f.x + f.w * .92, f.y + f.h * .6, f.x + f.w * .08, f.y + f.h * .6, 1300); await sleep(3600)
    mark('how')
    await scrollTo(`document.getElementById('how')`, -10); await sleep(4200)
    await scrollBy(640); await sleep(3000)
    await clickEl(`[...document.querySelectorAll('main button')].filter(b => b.textContent.trim() === 'Start building').at(-1)`, true); await waitFor(`document.getElementById('prompt')`); await sleep(1600)
  },

  async builder() {
    await goto(BASE + '/#/build')
    await waitFor(`document.getElementById('prompt') && document.querySelector('section[aria-label="Differ account"]')`)
    mark('start'); await sleep(3000)
    const connect = await rectOf(button('Connect Differ'))
    if (connect) { await moveTo(connect.cx, connect.cy); await sleep(2600) }
    await clickEl(`document.getElementById('prompt')`)
    mark('typing'); await type(IDEA); await sleep(700)
    await clickEl(button('Send'))
    await waitFor(`${OPTIONS}.length`, 90000)
    for (let q = 0; q < 4; q++) {
      mark('q' + q); await sleep(q === 1 ? 4200 : 3000)
      const pick = q === 1 ? await ev(`Math.max(0, ${OPTIONS}.findIndex(b => /^timeline/i.test(b.querySelectorAll('span')[1]?.textContent || '')))`) : 0
      const label = await ev(`${OPTIONS}[${pick}].querySelector('span').textContent`)
      console.log(`  question ${q + 1}: chose "${label}"`)
      await clickEl(`${OPTIONS}[${pick}]`, true)
      await sleep(900)
      if (q < 3) await waitFor(`${OPTIONS}.length`, 30000)
    }
    await waitFor(lastProject, 60000)
    mark('gen'); fast(true)
    await waitForPiece()
    fast(false); mark('ready'); await sleep(5200)
    const f = await frameOf('aside iframe')
    const start = await ev(`(() => { const d = document.querySelector('aside iframe').contentDocument;
      const b = [...d.querySelectorAll('button,[role=button]')].find(b => b.offsetParent && b.getBoundingClientRect().width > 80 && !/sound|mute|audio|share/i.test((b.textContent || '') + (b.getAttribute('aria-label') || '')));
      if (!b) return null; const r = b.getBoundingClientRect(); return { x: (r.left + r.width / 2) / d.documentElement.clientWidth, y: (r.top + r.height / 2) / d.documentElement.clientHeight } })()`).catch(() => null)
    mark('poke')
    if (start) { await click(f.x + f.w * start.x, f.y + f.h * start.y); await sleep(2600) }
    await drag(f.x + f.w * .5, f.y + f.h * .82, f.x + f.w * .5, f.y + f.h * .5, 1100); await sleep(1800)
    await drag(f.x + f.w * .2, f.y + f.h * .55, f.x + f.w * .8, f.y + f.h * .55, 1100); await sleep(3800)
    console.log('  project', await saveState())
  },

  // Uses the piece properly. The gestures below belong to the piece recorded in the builder scene
  // ("Mach 2 Descent"); a different piece needs its own steps here.
  async piece() {
    await loadState()
    const F = 'aside iframe'
    await waitFor(`document.querySelector('aside iframe')`, 30000)
    await waitFor(`document.querySelector('aside iframe').contentDocument?.getElementById('throttleKnob')`, 20000)
    mark('start'); await sleep(3600)
    const slide = async (ratio) => {
      const knob = await inFrame(F, '#throttleKnob'), track = await inFrame(F, '#throttleTrack')
      await drag(knob.cx, knob.cy, knob.cx + (track.w - knob.w) * ratio, knob.cy, 1200)
    }
    await slide(0.8); await sleep(4200)
    mark('treaty')
    const doc = await inFrame(F, '', `[...d.querySelectorAll('div')].find(e => e.textContent === 'TREATY')`)
    const target = await inFrame(F, '', `[...d.querySelectorAll('div')].find(e => e.style.border.includes('dashed'))`)
    if (doc && target) { await drag(doc.cx, doc.cy, target.cx, target.cy, 1200); await sleep(4200) }
    mark('wipe')
    const host = await inFrame(F, '#gestureHost')
    if (host) {
      await drag(host.x + host.w * .12, host.cy, host.x + host.w * .88, host.cy, 1300)
      await drag(host.x + host.w * .88, host.cy + 14, host.x + host.w * .12, host.cy + 14, 1100)
      await sleep(4200)
    }
    const knob = await inFrame(F, '#throttleKnob')
    if (knob) { await slide(1); await sleep(4200) }
  },

  async probe() {
    await loadState()
    await waitFor(`document.querySelector('aside iframe').contentDocument?.getElementById('throttleKnob')`, 20000)
    await sleep(2500)
    const F = 'aside iframe'
    const knob = await inFrame(F, '#throttleKnob'), track = await inFrame(F, '#throttleTrack')
    console.log('knob', JSON.stringify(knob)); console.log('track', JSON.stringify(track))
    console.log(await ev(`(() => { const f = document.querySelector('aside iframe'); const r = f.getBoundingClientRect(); const d = f.contentDocument; const k = d.getElementById('throttleKnob').getBoundingClientRect();
      return JSON.stringify({ iframe: [r.left, r.top, r.width, r.height], client: [f.clientWidth, f.clientHeight], inner: [d.documentElement.clientWidth, d.documentElement.clientHeight], knobInner: [k.left, k.top, k.width, k.height],
        top: document.elementFromPoint(${knob.cx}, ${knob.cy})?.tagName, hit: d.elementFromPoint(k.left + k.width / 2, k.top + k.height / 2)?.id }) })()`))
    await drag(knob.cx, knob.cy, knob.cx + 150, knob.cy, 900)
    console.log(await ev(`(() => { const d = document.querySelector('aside iframe').contentDocument; return d.getElementById('throttleKnob') ? 'knob left ' + d.getElementById('throttleKnob').style.left : 'advanced: ' + d.body.innerText.slice(0, 80) })()`))
  },

  async rework() {
    const state = await loadState()
    await waitFor(`document.querySelector('aside iframe')`, 30000)
    mark('start'); await sleep(2600)
    await clickEl(`document.getElementById('prompt')`)
    await type(CHANGE); await sleep(600)
    await clickEl(button('Send'))
    mark('gen'); fast(true)
    await waitForPiece(state.project)
    fast(false); mark('ready'); await sleep(6500)
    console.log('  project', await saveState())
  },

  async studio() {
    const { project } = JSON.parse(readFileSync(STATE, 'utf8'))
    await goto(`${BASE}/#/p/${project}`)
    const row = (name) => `[...document.querySelectorAll('section ol button')].find(b => b.textContent.startsWith(${JSON.stringify(name)}))`
    await waitFor(row('Researcher'))
    await scrollTo(`document.querySelector('nav')`, -6); mark('start'); await sleep(3200)
    for (const [name, hold] of [['Researcher', 4600], ['Creative Director', 3600], ['Quality Reviewer', 4600]]) { await clickEl(row(name)); await sleep(hold) }
    mark('direction')
    await clickEl(`[...document.querySelectorAll('nav button')].find(b => b.textContent.startsWith('Direction'))`); await sleep(2600)
    for (let i = 0; i < 4; i++) await scrollBy(560, 2300)
    mark('assets')
    await clickEl(`[...document.querySelectorAll('nav button')].find(b => b.textContent.startsWith('Assets'))`); await sleep(600)
    await scrollTo(`document.querySelector('nav')`, -6); await sleep(2200)
    for (let i = 0; i < 2; i++) await scrollBy(480, 2400)
  },

  async post() {
    await loadState()
    await waitFor(`document.querySelector('aside iframe')`, 30000)
    mark('start'); await sleep(2000)
    await clickEl(containing('Post to Differ', `document.querySelector('aside')`), true); await sleep(3600)
    for (const label of ['Connect Differ', 'Save as draft', 'Post to Differ']) {
      const r = await rectOf(button(label, `document.querySelector('aside')`), true)
      if (r) { await moveTo(r.cx, r.cy); await sleep(2100) }
    }
    await sleep(1200)
  },
}

try {
  if (!SCENES[scene]) throw new Error(`Unknown scene "${scene}". Use one of: ${Object.keys(SCENES).join(', ')}`)
  if (['piece', 'probe', 'rework', 'studio', 'post'].includes(scene) && !existsSync(STATE)) throw new Error('Record the builder scene first')
  let target
  for (let i = 0; i < 60 && !target; i++) {
    await sleep(250)
    try { target = (await (await fetch('http://127.0.0.1:9334/json')).json()).find((t) => t.type === 'page') } catch {}
  }
  ws = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise((r) => (ws.onopen = r))
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data)
    if (m.id && waiting.has(m.id)) {
      const w = waiting.get(m.id); waiting.delete(m.id)
      m.error ? w.reject(new Error(`${w.method}: ${m.error.message}`)) : w.resolve(m.result)
    } else if (m.method === 'Page.screencastFrame') {
      send('Page.screencastFrameAck', { sessionId: m.params.sessionId }).catch(() => {})
      const t = now()
      if (!recording || t - lastSaved < minGap) return
      lastSaved = t
      const file = `f${String(frames.length).padStart(6, '0')}.jpg`
      writeFileSync(dir + file, Buffer.from(m.params.data, 'base64'))
      frames.push({ file, t })
    }
  }
  await send('Page.enable')
  await send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: W * SCALE, maxHeight: H * SCALE, everyNthFrame: 1 })
  recording = true
  console.log(`recording ${scene}`)
  await SCENES[scene]()
  await sleep(400)
  recording = false
  writeFileSync(dir + 'meta.json', JSON.stringify({ scene, frames, markers, end: now() }))
  console.log(`done: ${frames.length} frames, ${(now() - frames[0].t).toFixed(1)}s`)
} catch (e) {
  console.error('FAILED:', e.message)
  console.error('  page:', await ev(`JSON.stringify({ url: location.href, ready: document.readyState, root: document.getElementById('root')?.innerHTML.slice(0, 300), body: document.body?.innerText.slice(0, 200) })`).catch((x) => x.message))
  process.exitCode = 1
} finally {
  chrome.kill()
}
