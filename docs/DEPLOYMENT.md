# Deployment

The whole demo — static dashboard **and** the Python simulator API — is
deployed as a single Vercel project.

- **Production URL:** https://coa-black.vercel.app
- **Vercel project:** `mdgouserazas-projects/coa`
- **Git integration:** the Vercel project is connected to
  `mdgouseraza/railway-server-memory-hierarchy-simulator` — every push to
  `main` triggers a production redeploy automatically.

## Architecture

```
Browser ──► Vercel edge
              │
              ├─ /api/* , / , unmatched paths ──► Python serverless function
              │     (FastAPI app: backend/main.py, entrypoint in pyproject.toml)
              │        ├─ /api/health, /api/cache, /api/vm, /api/fee,
              │        │   /api/io, /api/parallel, /api/results*, /api/meta,
              │        │   /api/dataset, /api/hierarchy
              │        └─ mounts web/ at / and results/ at /results
              │
              └─ static repo files served directly when present
```

There is **no separate backend host**: the FastAPI app is the Vercel
Python runtime entrypoint (`[tool.vercel] entrypoint = "backend.main:app"`
in `pyproject.toml`). Dependencies are declared in `pyproject.toml`
(`[project.dependencies]`) — that is what the Vercel Python builder
installs (`requirements.txt` is for local development).

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn backend.main:app --port 8000
# open http://localhost:8000
```

The dashboard talks to `/api/*` on the same origin. To point a local
frontend at a different backend, open `/?api=http://host:port` once —
the base URL is stored in `localStorage`.

## Redeploy manually

```bash
vercel --prod --yes
```

## Notes & limits

- Vercel serverless functions have execution-time limits; every endpoint
  here completes in ~1–3 s for the default workloads. The heaviest
  inputs (100k requests, 16 cores) can be raised via the form fields but
  stay well under the limit.
- `results/*.png` and `experiment_results.json` are generated locally by
  `python -m coa_sim --experiment`; the site serves the committed
  artifacts (stored-results view) plus live recomputation via the API.
- Deployment protection: if "Vercel Authentication" is enabled on the
  project, visitors must be logged in — disable it in
  Project → Settings → Deployment Protection for a public demo.
