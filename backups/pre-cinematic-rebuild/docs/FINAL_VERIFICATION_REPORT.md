# Final Verification Report — COA PBL

**Project:** Simulation and Evaluation of Cache-Memory Hierarchy and
Interfacing for Indian Rail Ticketing Servers
**Date:** 2026-12-07 · **Branch:** `main`
**Repo:** https://github.com/mdgouseraza/railway-server-memory-hierarchy-simulator

Status legend: **VERIFIED** · IMPLEMENTED — NOT YET VERIFIED ·
PENDING USER ACTION · NOT IMPLEMENTED

## 1. What was implemented

| Component | Status | Evidence |
|---|---|---|
| Cache simulator (direct/set/fully-assoc, LRU/FIFO/Random, WT/WB, L1→L2→mem, AMAT) | VERIFIED | `coa_sim/cache.py`, 39 unit tests, `assoc_sweep`/`replacement_write` results |
| Virtual memory (page table, TLB, faults, FIFO/LRU) | VERIFIED | `coa_sim/vm.py`, tests, `dataset-*` scenario metrics |
| IEEE-754 binary32 fare/GST/Tatkal/refund processing | VERIFIED | `coa_sim/fee.py` (real binary32 via `struct`), `fee_errors` results |
| I/O models (PIO, interrupt I/O, DMA burst & cycle-stealing) | VERIFIED | `coa_sim/io.py`, `io-dma-comparison` results |
| Parallel booking model (contention, throughput; no coherence) | VERIFIED | `coa_sim/parallel.py`, `parallel` results — limitation documented |
| Synthetic + dataset-driven workloads (normal/peak, schema-conformant) | VERIFIED | `coa_sim/dataset.py`, `data/workloads/*.jsonl|csv`, 0 validation issues |
| Railway reference catalogue (OGD-derived) | VERIFIED | `data/processed/trains_normalized.json` — 2,810 trains / 4,344 stations; provenance + SHA-256 in `data/source_manifest.json` |
| CLI / experiment runner | VERIFIED | `coa_sim/cli.py`, `--experiment` reproduces `results/` |
| CircuitVerse tag comparator | **VERIFIED in browser** | imported + all 5 test vectors pass — see `docs/circuitverse/README.md` |
| CircuitVerse FP adder block | **VERIFIED in browser** | imported + smoke test passes (EXP_DIFF=253, FRAC_SUM=9, SIGN=1) |
| CircuitVerse DMA controller FSM | **VERIFIED in browser** | imported + FSM cycle IDLE→REQ→XFER→DONE→IDLE observed live |
| LC-3 assembly programs (tag comparator, DMA control) | **VERIFIED via lc3tools** | assembled 0 errors + executed in lc3sim; outputs `2`/`3`/`N` and `D` confirmed — see `docs/cpulator/README.md`. CPUlator itself still unsupported (no LC-3) |
| Web dashboard + FastAPI backend | **VERIFIED live** | `web/` SPA + `backend/main.py`; all 9 sections render real API data; deployed at https://coa-black.vercel.app |
| Vercel deployment (frontend + serverless API) | **VERIFIED live** | production URL serving UI + `/api/*` (health, cache, io POSTs verified); auto-deploys from `main` — see `docs/DEPLOYMENT.md` |
| Final PBL report (≤12 pp) | IMPLEMENTED — PENDING TEAM DATA | `docs/report/COA_PBL_Report.md` written with real results; contribution table left pending (no invented names) |
| CircuitVerse share URLs | **VERIFIED** | all 3 projects published Public and pages confirmed — see §4 |

## 2. Test results (actual, this run)

```
.venv/bin/python -m unittest discover -s tests
Ran 39 tests in ~1.6s — OK (0 failures)
```

## 3. Experiment results (reproduced 2026-12-07)

`results/experiment_results.json` regenerated; key figures:

| Metric | Normal | Peak |
|---|---|---|
| AMAT (cycles) | **169.47** | **130.66** |
| TLB hit rate | 0.588 | 0.784 |
| Page-fault rate | 0.327 | 0.194 |
| Dataset events | 20,000 | 20,000 |

Interpretation (for viva): peak shows *lower* AMAT because stronger
hot-train locality (top-5 share 21% vs 12%) shrinks the effective
working set — higher request rate does not imply higher AMAT. Lower
AMAT also does not mean the whole server is faster under peak:
queueing/contention costs are modelled separately in `parallel.py`.

Other measured results: PIO ≈ 1.11 M cycles vs DMA-burst ≈ 41 K cycles
for a 1 MiB transfer; mean |binary32 − binary64| fare error ≈ 1.7e-5
INR over 1,000 tickets.

## 4. CircuitVerse verification status

All three `.csproj` files import cleanly into circuitverse.org and
simulate correctly (details + observed vectors in
`docs/circuitverse/README.md`). The import format had to be corrected
to match the live validator (key order, `orderedTabs`, scope schema,
`inp[]` pin arrays, non-aligned junction lattice) — fixes are in
`tools/build_csproj.py` and covered by `tests/test_csproj.py`.

Limitations stated honestly: the FP adder is an educational datapath
(shifter/normalize/round are conceptual Text blocks); the DMA
circuit is a controller FSM only — no bus arbitration or real memory
bus.

**Published (all Public, pages verified):**

- Tag comparator → https://circuitverse.org/users/493371/projects/coa-pbl-cache-tag-comparator
- FP adder → https://circuitverse.org/users/493371/projects/coa-pbl-ieee-754-floating-point-adder
- DMA controller → https://circuitverse.org/users/493371/projects/coa-pbl-dma-controller

Circuit canvas evidence: `docs/circuitverse/evidence/fp_adder_circuit.png`,
`docs/circuitverse/evidence/dma_controller_circuit.png`.

## 5. Dataset verification

- Raw snapshot: `data/raw/indian_railways_trains_raw.json` (22 MB,
  SHA-256 in manifest) — public GitHub mirror of OGD data, ~2016
  snapshot, no separate licence file (GODL-India underlying).
- Normalized: 2,810 trains / 4,344 stations, 0 malformed rows.
- Workloads: 20,000 schema-conformant events per scenario, all 10
  request types, synthetic `SIMPNR*` IDs, deterministic seeds,
  0 validation issues. No real passenger data anywhere.
- **Bug found & fixed:** `dataset.normalize_trains()` used to
  overwrite `data/processed/trains_normalized.json` even when called
  with a custom raw path — unit tests had silently replaced the real
  catalogue with a 1-train fixture. Fixed (write only for the real
  raw path) and catalogue regenerated; tests re-run clean.

## 6. GitHub

- Remote: `origin` → https://github.com/mdgouseraza/railway-server-memory-hierarchy-simulator
- Baseline commit: `57c7412` "Initial commit: COA railway server
  memory hierarchy simulator" (50 files; `.venv`, caches excluded).
- This verification round adds: corrected `.csproj` files, verification
  docs, the `normalize_trains` fix, restored real catalogue, regenerated
  workloads/results.

## 7. Remaining limitations

- Parallel model simulates contention, **not** cache-coherence
  protocols.
- FP hardware demo is partial by design (see above).
- DMA demo is FSM-level only.
- ~~CPUlator path blocked~~ — resolved via lc3tools; both LC-3 programs
  assemble and run correctly (CPUlator itself still lacks LC-3).
- ~~CircuitVerse projects not yet published~~ — resolved; all three
  published Public (see §4).
- Railway data is a ~2016 snapshot via an unlicensed GitHub mirror.

## 7b. Web interface & deployment verification (2026-12-09)

- **Audit:** repository had no frontend — pure Python package + docs.
  Built a static SPA (`web/`: index.html, style.css, js/app.js) plus a
  thin FastAPI wrapper (`backend/main.py`) that calls `coa_sim`
  directly; no simulation logic duplicated in JavaScript.
- **Local:** `uvicorn backend.main:app` serves UI + `/api/*`; every
  endpoint exercised (GET health/meta/results/dataset/hierarchy; POST
  cache/vm/fee/fee-quote/io/parallel) — all 200 with correct metrics.
  UI smoke-tested in browser: dashboard stats, cache run (57.44% L1
  hit), I/O comparison table, experiments page with 6 charts.
- **Vercel:** deployed via CLI as `mdgouserazas-projects/coa`,
  production https://coa-black.vercel.app. Vercel's FastAPI preset uses
  `pyproject.toml [tool.vercel] entrypoint = "backend.main:app"` with
  `[project.dependencies]` (requirements.txt is local-only). The app
  itself mounts `web/` at `/` and `results/` at `/results`, so one
  serverless function serves UI, API and charts. Verified live:
  `/` 200, `/api/health` ok, POST `/api/io` and `/api/cache` return
  identical numbers to local runs. GitHub repo is connected → pushes
  to `main` auto-deploy.
- **Caveat:** `vercel_authentication` deployment protection was shown
  in deploy metadata but public curl/browser access works; if it is
  re-enabled, disable it under Project → Settings → Deployment
  Protection for a public demo.

## 8. Steps requiring user action

1. ~~Run `docs/cpulator/*.s` in lc3tools~~ — done; both programs
   verified, evidence in `docs/cpulator/evidence/`.
2. ~~Sign in to circuitverse.org~~ — done; all three projects
   published with URLs recorded in `docs/circuitverse/README.md`.
   Optional: capture full-page screenshots for the report (canvas
   PNGs already in `docs/circuitverse/evidence/`).
3. Supply team member names, roles, and contribution percentages for
   the report's contribution table; then the ≤12-page report can be
   finalized.
