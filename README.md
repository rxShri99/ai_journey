# VYBE

**Ideas deserve to be experienced.** Describe an idea; VYBE finds a visual direction, researches the facts,
generates the media and builds a playable, shareable web experience that publishes to Differ.

The built-in demo is **Startup Graveyard**: two headstones, one question — which dead startup raised more?

## Run it

Needs Python 3.11+ with [uv](https://docs.astral.sh/uv/), Node 20+, and ffmpeg (for the promo video).

```sh
cp .env.example .env      # optional: every key is optional
./dev.sh                  # API on :8000, studio on http://localhost:5173
```

Or separately:

```sh
cd backend && uv run uvicorn vybe.main:app --port 8000
cd frontend && npm install && npm run dev
```

Checks: `cd backend && uv run pytest` and `cd frontend && npm run build`.

### Demo mode

`VYBE_DEMO_MODE=1` forces every provider into mock mode and makes no network calls, so a presentation
never depends on an external API. The pipeline, assets, video and game are all still produced locally.

## Using it

The site opens on a landing page with four live demos (bundled in `frontend/public/demos`); **Start building**
opens the builder at `#/build`. The builder is a chat. Describe an idea and four agents each ask one question before anything is made:
the Creative Director (the visual world), the Experience Designer (what kind of thing it should be), the
Researcher (what real material to bring back) and the Scriptwriter (the narrator's voice). Pick an option, type
your own answer, or skip. The reply then shows the agents working and the playable piece with
**Export bundle (.zip)** and **Publish to Differ**.

**With `FAL_KEY` set, the piece is written from scratch for the concept**, so it can be a toy, a branching
story, a maker, an about-you result, a puzzle or a game, not only trivia. The Experience Designer writes
`index.html` and `preview.html` with the model in `FAL_CODE_MODEL`, using the generated palette, typeface and
photographs. Every draft is checked before it is shown: script syntax (`node --check`), bundle and Differ
preview rules, and a headless Chrome run of both pages at phone size (when Chrome is installed); failures go
back to the designer for up to two repair passes. Afterwards, tell the chat what to change and it reworks the
piece as a new version.

**Timelines get a narrator.** When the idea is a story that happened in order, the Experience Designer offers
a timeline: the Creative Director invents a narrator character, fal draws their portrait, the Researcher
brings back the dated turning points, and the piece has that character tell the story in speech bubbles while
the visitor does one small thing at each moment to move on. Figures that are not in the research are detected
and removed before review.

**Without a language model (or in demo mode)** VYBE uses its built-in card game: three mechanics over the
curated, sourced dataset (head to head, line-up, price tag), three preset themes, and remix by difficulty,
question count, style and mechanic.

## What happens to a brief

| # | Agent | Tool | Without credentials |
|---|-------|------|---------------------|
| 1 | Brief Agent | chat prompt or dictation; PolyAI Chat API behind `/api/voice` | scripted local briefing |
| 2 | Visual Researcher | VASA / PANO MCP (`PANO_API_KEY`) | curated reference archetypes per theme |
| 3 | Creative Director | rules; fal `any-llm` for open topics | curated Startup Graveyard concept |
| 4 | Researcher | Firecrawl search (keyless tier works) | curated dataset, sourced from Wikipedia |
| 5 | Scriptwriter | — | — |
| 6 | Media Producer | fal (`FAL_KEY`), ffmpeg compositor | procedural image generator, macOS `say` narration |
| 7 | Experience Designer | fal (code model) writes the piece; Differ bundle rules | built-in card game template |
| 8 | Quality Reviewer | syntax, bundle rules, headless Chrome run, Differ helper `check` | published limits only |
| 9 | Publisher | Differ helper `publish` (draft), only after you approve | simulated, nothing uploaded |

Agents exchange Pydantic models (`backend/vybe/models.py`); the orchestrator records status, logs and
live/mock mode per stage, and the studio polls it. A failed stage can be retried from where it stopped.

## Layout

```
backend/vybe/
  agents/        one module per agent
  providers/     adapters: vasa, firecrawl, fal, llm, polyai, differ, media_mock, video
  templates/experience/   the game (plain HTML/CSS/JS, no build step)
  demo_data.py   curated facts, references, script
  orchestrator.py, main.py, models.py, store.py (SQLite)
frontend/src/    React + TypeScript + Tailwind studio
data/            generated projects (git-ignored): assets, bundle, experience.json, vybe.sqlite3
```

## Notes on the integrations

- **Facts.** Every figure in the curated dataset was read from the cited Wikipedia article on 2026-12-12 and
  each card says what its number covers. Hedged claims (Kozmo.com, Solyndra) are listed in Research and kept
  out of the game. Pairs closer than 25% are never asked, because several figures are lower bounds.
- **Firecrawl** runs live with no key: it cross-checks the six largest figures against a second source and
  reports which were restated and which were not.
- **VASA / PANO** runs over MCP with `PANO_API_KEY`: `search_inspiration` for references, then `get_inspiration`
  for each one's written description and takeaway. Reference images are loaded from PANO's CDN.
- **PolyAI** has two routes. With a workspace key: set `POLYAI_ACCOUNT_ID`, run
  `cd backend && PYTHONPATH=. uv run python scripts/polyai_setup.py` to create the briefing agent, then set
  `POLYAI_AGENT_ID`; VYBE talks to it over the Debug Chat API. With a connector key, set `POLYAI_ACCOUNT_ID` and
  `POLYAI_PROJECT_ID` for the Chat API.
- **Open topics** (anything that is not about startups) need `FAL_KEY`: the model plans a metric, Firecrawl
  scrapes sources, and only figures found verbatim in a source become cards. If too few can be traced, the
  Researcher stage fails with a retry instead of inventing data. Without the key VYBE says so and uses the
  curated dataset.
- **Differ.** Install the helper per https://github.com/sky-valley/differ-plugin#install. Each visitor connects
  their own Differ account with the **Connect Differ** button in the builder (or posts as a guest); the
  credentials are kept per browser in `data/differ/`, and the machine's own Differ connection is never used.
  A piece can be saved as a private draft or posted publicly, after a confirmation.
- **Voice.** Dictation and spoken replies use the browser's Web Speech API (Chrome, Safari). The text flow
  works everywhere.
- **Remix.** Difficulty, question count and visual style create a new project from an existing one. The game
  also accepts `?difficulty=hard&n=15` on its URL.

Fonts (Instrument Serif, Space Grotesk, IBM Plex Mono) are bundled under the SIL Open Font License.

## Deploying

The static site (landing page, bundled demos and the builder's interface) is on Netlify:
https://vybe-studio-342.netlify.app. Redeploy with:

```sh
cd frontend && npm run build && cd .. && netlify deploy --prod --dir frontend/dist --no-build
```

Netlify cannot run the Python backend, so on its own the hosted builder shows an "offline" notice.

**Sharing the builder from your machine:** with the backend running, `./share.sh` opens a Cloudflare quick
tunnel to it, writes Netlify proxy rules for `/api` and `/files` to that address, and redeploys. The hosted
builder then works for as long as the script runs. The tunnel address changes on every run, which is why it
redeploys each time. While it is running, anyone with the link can start generations on your API keys (their
Differ posts go to their own account, not yours), so stop it (Ctrl+C) when you are done; run the redeploy command above
afterwards to take the proxy rules down.

