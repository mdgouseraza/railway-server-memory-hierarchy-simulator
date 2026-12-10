# FINAL RELEASE AUDIT — COA Railway Memory Hierarchy Simulator

- **Date:** 2026-12-10
- **Commit audited:** `490cef0` on `main` (deployed to production)
- **Environment:** macOS arm64, Python `.venv`, local uvicorn `:8100`, Playwright Chromium 131
- **Scope:** full project — simulator, API, journey + classic frontend, 3D scene, hardware evidence, dataset/metrics.

## Verdicts

| Phase | Result |
|---|---|
| 1 Project integrity | **PASS** — clean tree on `main@490cef0`; backup branch/tag/snapshot intact; both frontends preserved |
| 2 Python simulator | **PASS** — 39/39 unittest OK; `--experiment` suite completed, regenerated `results/*.json|png` |
| 3 Backend/API | **PASS** — all 12 endpoints 200; 7 invalid-input probes → 422; malformed JSON → 422 |
| 4 Website | **PASS** — 9/9 stations open with correct key+content; hash deep-link, refresh, Escape, mobile sheet, classic dashboard all verified; 0 console/page/request errors |
| 5 3D train/environment | **PASS (structural)** — `glb-consist`, 16 wheel pivots, 61,999 tris, 204 draw calls; pixel-level visual quality NOT VERIFIED (no image display capability) |
| 6 Hardware demos | **PASS (evidence on file)** — CircuitVerse PNGs + lc3sim logs present; claims match documented honest limitations (partial FP adder, FSM-only DMA, LC-3 stub). Re-execution NOT VERIFIED (toolchain not re-run) |
| 7 Data/metrics | **PASS** — all six reported metrics reproduced exactly (below) |
| 8 Fix/regression | No new defects found; no changes made this audit |

## Metric reproduction (fresh `--experiment` run)

| Metric | Reported | Recalculated | Match |
|---|---|---|---|
| Normal AMAT | 169.47 | 169.474 | ✓ |
| Peak AMAT | 130.66 | 130.663 | ✓ |
| DMA burst CPU cycles | 41,460 | 41,460 | ✓ |
| DMA cycles saved | 1,068,556 | 1,068,556 | ✓ |
| Fee mean \|err\| | 1.69e-5 | 1.6911e-5 | ✓ |
| Parallel speedup | 0.612× | 0.612 | ✓ |

Peak AMAT < normal AMAT is genuine: stronger request locality under peak load shrinks the working set and raises hit rates. It does **not** mean the server is faster overall — queueing/contention grow with load (noted in UI copy).

## Defects found & fixed during audit window (commit `490cef0`)

1. **Station-clobbering race (major, fixed):** smooth-scroll navigation opened every passed station; slow async renderers (notably `/api/hierarchy`, ~10 s) overwrote the active panel — I/O results appeared empty despite HTTP 200. Fixed via `sp-body.dataset.key` + `active()` guards + `out.isConnected`.
2. **I/O station UX (fixed):** added parameter validation, 4-mode comparison table (CPU/elapsed/bus cycles, blocks, CPU-saved-vs-PIO, notes) — all live API fields.
3. **Finale layout (fixed):** balanced responsive 2×2 stat grid (verified computed: 304px×2 desktop, 140px×2 mobile).
4. **Platform/boarding geometry (fixed earlier, `32f63cf`):** station group was buried ~1.6 u under terrain; rebuilt slab to boarding height, edge at z≈1.1, signage textures added.

## Files modified this release cycle

`web/journey.html`, `web/journey.css`, `web/js/journey.js`, `web/js/stations.js`, `web/js/train.js` (frontend only). **Zero changes** to `backend/`, `api/`, `coa_sim/`, `data/`.

## API endpoints verified

`GET /api/health|meta|hierarchy|results|results/summary|dataset` — 200.
`POST /api/cache|vm|fee/quote|fee|io|parallel` — 200 (defaults), 422 on invalid input.

## Evidence locations

- Screenshots: `/tmp/coa-e2e/shots*/`, `/tmp/coa-e2e/audit/`, `/tmp/coa-e2e/review-package/` (v1–v3, final)
- E2E scripts: `/tmp/coa-e2e/journey.spec.js`, `verify2.js`, `record*.js`
- Fresh results: `results/experiment_results.json`, `results/*.png`

## Remaining limitations (honest)

- **Visual quality NOT VERIFIED by agent** — no image-display capability; all 3D checks are numerical/DOM. Human review of screenshots required for aesthetic sign-off.
- `/api/hierarchy` recomputes the experiment suite per cold request (~10 s); client-cached per session.
- Station deep-links use `replaceState` — back/forward doesn't traverse stations.
- Hardware demos verified via stored evidence, not re-executed this audit.
- Consist is stylized-proportional, not photoreal.

## Release-readiness verdict

**READY** for final report preparation, conditional on one human visual pass over `/tmp/coa-e2e/review-package/final/` screenshots. No known functional defects remain open.
