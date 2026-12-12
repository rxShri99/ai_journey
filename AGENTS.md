# VYBE — notes for agents

- Run everything: `./dev.sh` (API :8000, studio :5173). Backend only: `cd backend && uv run uvicorn vybe.main:app --port 8000`.
- Verify: `cd backend && uv run pytest` (runs the whole pipeline in demo mode) and `cd frontend && npm run build` (typecheck + build).
- `VYBE_DEMO_MODE=1` = no network, all providers mocked. Missing keys put a single provider in mock mode.
- The game template lives in `backend/vybe/templates/experience/` (no build step). It is copied into
  `data/projects/<id>/bit/content/` per project; edit the template, not the copy.
- Differ rules for the bundle: root `index.html` and `preview.html` (390×520, pointer events only, top-right 48px free),
  no `data/`, `uploads/`, `v/`, `-/`, `__differ/` folders. Check with
  `node ~/.local/share/differ-plugin/differ/scripts/differ.cjs check <content dir>`.
- Never upload to Differ without the user's approval; the publish endpoint requires `approved: true`.
- Figures in `demo_data.py` must come from the cited source. Do not add a number you have not read there.
