# COA PBL Report — Railway Memory System Simulator

**Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for
Indian Rail Ticketing Servers**

*Computer Organization & Architecture — Semester 3 Project*

---

## 1. Cover Page

| | |
|---|---|
| **Title** | Railway Memory System Simulator — Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers |
| **Course** | Computer Organization & Architecture (COA), Semester 3 |
| **Team** | *[pending — see contribution table]* |
| **Guide** | *[pending]* |
| **Institution** | *[pending]* |
| **Date** | December 2025 |
| **Repository** | https://github.com/mdgouseraza/railway-server-memory-hierarchy-simulator |
| **Live demo** | https://coa-black.vercel.app |

**Team Contribution**

| Name | Role | Contribution | % Contribution | Signature |
|---|---|---|---|---|
| *[pending]* | | | | |
| *[pending]* | | | | |
| *[pending]* | | | | |

*This table is intentionally left pending until the final team roster and
roles are confirmed. No names or contributions have been invented.*

---

## 2. Abstract

This project designs and implements a modular, cycle-accurate teaching
simulator for the memory subsystem of an Indian Railways ticketing
server. It models an L1/L2/main-memory cache hierarchy with three
address mappings, three replacement policies and both write policies;
virtual memory with a TLB and page-fault handling; IEEE-754
single-precision fare computation; programmed-I/O, interrupt-driven I/O
and DMA transfer strategies; and a multicore contention model.

Two synthetic booking workloads — *normal* and *peak* — are generated
from schema-validated events over an OGD-derived Indian Railways train
catalogue (2,810 trains, 4,344 stations). Under identical configuration,
the peak workload produces a **lower AMAT (130.66 vs 169.47 cycles)**
because stronger request locality raises hit ratios — a result we
discuss honestly, since lower AMAT does not imply better end-to-end
server performance under load.

All results are reproducible: every number in this report traces to a
seeded simulator run stored in `results/experiment_results.json`, a
live recomputation through the deployed FastAPI backend, or a published
CircuitVerse/LC-3 verification.

**Keywords:** cache hierarchy, AMAT, TLB, page faults, IEEE 754,
DMA, multicore contention, synthetic workloads, IRCTC.

---

## 3. Introduction

Indian Railways' ticketing system (IRCTC) is one of the world's largest
transaction platforms, with booking surges during Tatkal windows and
festival seasons. The memory subsystem of such a server — caches,
virtual memory, I/O paths — determines how booking latency behaves under
load.

This PBL builds a **simulation and evaluation platform** rather than a
production system. The simulator is implemented in Python
(`coa_sim`, ~2,000 LOC, stdlib + matplotlib only), exposes every
experiment through both a CLI and a web API, and is demonstrated through
a deployed web dashboard, three published CircuitVerse logic circuits,
and LC-3 assembly programs verified on a real assembler/simulator.

Scope and honesty notes:

- All cycle counts are **simulated architectural cycles**, not wall
  time.
- The DMA "controller" is a **timing model**, and its CircuitVerse
  counterpart is an **FSM demonstration** — no physical DMA hardware or
  full bus arbitration is claimed.
- The floating-point adder on CircuitVerse implements exponent
  difference, significand addition and sign comparison; shifting,
  normalization and rounding are conceptual blocks.
- No real passenger data is used; PNR identifiers are synthetic
  `SIMPNR*` IDs.

---

## 4. Problem Statement

Design a computer-organization-level model that answers:

1. How does an L1/L2/main-memory hierarchy behave under normal vs peak
   booking loads — measured by hit ratios, AMAT and CPI?
2. How do address-translation costs (TLB hits, page-table walks, page
   faults) contribute to memory-access latency?
3. What rounding error does IEEE-754 **binary32** fare arithmetic
   introduce versus binary64 reference computation?
4. How many CPU cycles do programmed I/O, interrupt-driven I/O and DMA
   consume for a large ticket-data transfer, and when does DMA pay off?
5. How does a shared L2 cache degrade per-core throughput as cores are
   added (contention model)?

The platform must be reproducible (fixed seeds), validated
(schema-checked datasets), and demonstrable both numerically and in
hardware logic.

---

## 5. Project Objectives

- Implement configurable cache levels: direct/set/fully-associative
  mapping; LRU/FIFO/Random replacement; write-through/write-back.
- Model L1→L2→main-memory with a computed **AMAT**.
- Implement virtual memory: page table, TLB, FIFO/LRU replacement,
  page-fault penalties.
- Implement fare processing (fare + Tatkal surcharge + GST → paid →
  cancellation → refund) in binary32 with binary64 comparison.
- Compare PIO / interrupt I/O / DMA (burst and cycle-stealing) in CPU
  cycles.
- Model multicore booking with private L1s and a shared L2.
- Generate reproducible normal/peak workloads from a real-derived
  station/train catalogue.
- Provide a live web dashboard, three CircuitVerse circuits, and LC-3
  assembly verification.
- Publish all artefacts: GitHub repo, live site, public circuits,
  verification logs.

---

## 6. Methodology / Design

### 6.1 System architecture

```
                 ┌──────────────────────────────────────────┐
  booking trace  │           coa_sim (Python)               │
  (JSONL/CSV) ──►│  workload → cache hierarchy → VM/TLB     │
                 │  fee (f32) · io · parallel · metrics     │
                 └───────┬──────────────────────┬───────────┘
                         │ CLI / experiments    │ FastAPI (backend/main.py)
                         ▼                      ▼
                  results/*.json+png      web/ dashboard (Vercel)
```

The simulator is the single source of truth. The web layer contains
**no** re-implemented algorithms — every chart and table is rendered
from live API responses or committed experiment artifacts.

### 6.2 Cache hierarchy

`CacheLevel` models tag/index/offset decoding for all three mappings.
Replacement state (LRU stack, FIFO queue, random choice) is per set.
Write-back caches track dirty blocks and count writebacks to the next
level. `MemoryHierarchy` chains L1→L2→main memory; `amat` is computed
from measured hit/miss counts and configured per-level latencies:

```
AMAT = h1·c1 + (1−h1)·[ h2·c2 + (1−h2)·c_mem ]
```

Default L1: 32 KiB, 64 B blocks, 8-way set-associative, LRU,
write-back. L2: 256 KiB, same geometry, higher latencies.

### 6.3 Virtual memory and TLB

`VirtualMemory` performs page-table lookup per access with a fully
associative TLB (configurable entries, FIFO/LRU). Page faults trigger
the configured replacement policy and a configurable penalty
(default 100,000 cycles ≈ disk I/O + context switch). Translation
cycles feed the same access stream through the cache hierarchy, so TLB
and cache effects compound realistically.

### 6.4 IEEE-754 fee processing

Each ticket computes `paid = (fare + tatkal? + GST%)` then
`refund = paid − cancellation%` entirely in **binary32** (`f32()`
helper), compared against a binary64 reference. Per-stage values,
absolute error, and IEEE exception classes (overflow/underflow/nan)
are recorded per ticket.

### 6.5 I/O and DMA

`compare_io_modes` models four strategies for moving `transfer_bytes`:

- **Programmed I/O** — CPU polls and copies every byte/block.
- **Interrupt I/O** — controller transfers blocks; CPU runs a handler
  per block (per-block interrupt overhead).
- **DMA burst** — bus granted for whole bursts; CPU works in parallel.
- **DMA cycle-stealing** — DMA steals one bus cycle at a time; CPU
  stalls proportionally.

### 6.6 Parallel booking

`run_parallel` gives each core a private L1 and a seeded trace, shares
one L2, and charges `contention_penalty_cycles` whenever cores collide
on the shared cache in the same cycle — a deliberately simple,
documented contention model (no coherence protocol is claimed).

### 6.7 Dataset and workload provenance

- **Catalogue:** Indian Railways train time-table data via OGD
  (Ministry of Railways), mirrored from `arunasank/indian-railways`
  (~2016 snapshot). After cleaning: **2,810 trains / 4,344 stations**,
  stored under `data/` with `source_manifest.json` provenance.
- **Events:** schema-validated synthetic booking events
  (`booking_event.schema.json`) — `SIMPNR*` IDs only, no real
  passenger data.
- **Profiles:** `normal` (10.9 events/s mean rate) vs `peak`
  (356.2 events/s), same simulator seed → same request stream shape,
  different locality pressure.

### 6.8 Hardware demonstrations

- **CircuitVerse** (public, verified live in-simulator):
  tag comparator, partial IEEE-754 adder, DMA controller FSM — URLs in
  §8/Hardware page.
- **LC-3:** `tag_comparator.s` and `dma_control.s` assembled and run
  under official `lc3tools` (CPUlator lacks LC-3); transcripts in
  `docs/cpulator/evidence/`.

---

## 7. Implementation

| Component | Path | Notes |
|---|---|---|
| Simulator core | `coa_sim/` | config, workload, cache, vm, fee, io, parallel, metrics, experiments, cli |
| Dataset pipeline | `scripts/build_dataset.py`, `data/` | OGD catalogue + JSONL/CSV workloads + schema |
| Web API | `backend/main.py` | FastAPI; thin wrappers, `ConfigError`→HTTP 422 |
| Dashboard | `web/` | static SPA, vanilla JS + Chart.js, hash router, 9 sections |
| Deployment | `pyproject.toml`, `vercel.json` | Vercel Python entrypoint `backend.main:app` |
| Tests | `tests/` | 39 unit tests, all passing |
| Docs/evidence | `docs/` | CircuitVerse, CPUlator/LC-3, references, verification report |

The dashboard implements loading/error/empty states, responsive
sidebar layout, and live Chart.js visualisations for every module.
API base URL is environment-configurable (`?api=` override /
`localStorage`), and the backend URL is never hardcoded into secrets —
there are no secrets at all.

---

## 8. Results & Discussion

All figures below are reproduced from
`results/experiment_results.json` (seed 42) and are recomputed live by
the deployed API.

### 8.1 Cache hierarchy — normal vs peak

| Metric | Normal | Peak | Δ |
|---|---|---|---|
| AMAT (cycles) | **169.474** | **130.663** | −38.811 |
| L1 hit ratio | 0.3600 | 0.5349 | +0.1749 |
| L2 hit ratio | 0.2272 | 0.1823 | −0.0449 |
| TLB hit rate | 0.5876 | 0.7839 | +0.1963 |
| Page-fault rate | 0.3267 | 0.1938 | −0.1329 |
| Total cycles (20k req) | 3,736,910 | 3,073,466 | −663,444 |

**Discussion.** Peak load *lowers* AMAT: the peak generator concentrates
requests on the hot train/PNR subset (Zipf locality), shrinking the
working set and raising L1/TLB hit rates. This is the honest,
correctly-interpreted result — **lower AMAT ≠ faster server under
peak**, because request volume, queueing and contention grow with load
(see §8.5 where added cores *reduce* speedup). The simulator measures
memory-system behaviour, not end-to-end service time.

### 8.2 I/O vs DMA (1 MiB transfer, 512 B blocks)

| Approach | CPU cycles | Notes |
|---|---|---|
| Programmed I/O | 1,110,016 | CPU polls & moves every byte |
| Interrupt I/O | 2,506,752 | handler per block; CPU still busy |
| **DMA burst** | **41,460** | bus granted per burst; CPU free |
| DMA cycle-stealing | 1,090,036 | steals bus cycles; CPU stalls |

DMA burst saves **1,068,556 CPU cycles (96.3%)** vs PIO. Interrupt I/O
is *worse* than PIO here because per-block handler overhead dominates —
a realistic, instructive result. DMA remains a timing model; the
CircuitVerse controller demonstrates only the request/transfer/done FSM.

### 8.3 Virtual memory

Peak workload through VM+TLB+cache (20k requests): TLB hit rate
**0.7839**, page-fault rate **0.1938** (4,558 faults), average
translation cost **8,353.65 cycles/access** dominated by the 100k-cycle
fault penalty — page-fault rate, not TLB size, is the first-order term.

### 8.4 IEEE-754 fee processing (1,000 tickets)

- Mean |paid_f32 − paid_f64| = **1.69e-5 INR**; max = **8.24e-5 INR**.
- 0 overflows; 672 records flagged `underflow(zero)` — these are
  **non-Tatkal tickets whose surcharge intermediate is exactly 0.0**,
  i.e. a status-label artefact of the classifier, not numeric
  underflow (verified in `coa_sim/fee.py::_classify`).
- Single-quote endpoint shows per-stage binary32 vs binary64 values and
  the raw f32 bit pattern.

### 8.5 Parallel booking (4 cores, shared 1 MiB L2)

Aggregate throughput **0.016889 acc/cycle**, contention stalls
**113,485**, speedup vs single core **0.612×** — adding cores *loses*
performance because the shared-L2 contention penalty outweighs
parallelism at this scale. Per-core throughput is near-uniform
(0.0167–0.0172), confirming symmetric contention rather than a
straggler effect.

### 8.6 Hardware verification

| Artefact | Result |
|---|---|
| CircuitVerse tag comparator | 5/5 vectors pass (incl. VALID=0→MISS) |
| CircuitVerse FP adder | EXP_DIFF=253, FRAC_SUM=9, SIGN=1 (smoke test) |
| CircuitVerse DMA FSM | IDLE→REQ→XFER→DONE→IDLE observed |
| LC-3 `tag_comparator.s` | prints 2 / 3 / N correctly (lc3tools) |
| LC-3 `dma_control.s` | MMIO writes verified, prints `D` |

### 8.7 Website

Live at **https://coa-black.vercel.app** — dashboard, all six
interactive simulators, stored-results explorer with the six generated
charts, and the hardware-demo page. Every figure is served from the
same `coa_sim` code via the FastAPI backend (Vercel Python runtime);
nothing is hardcoded. Deployment details: `docs/DEPLOYMENT.md`.

---

## 9. Conclusion & Future Scope

**Conclusion.** The platform demonstrates the full COA stack —
workloads → cache hierarchy → VM/TLB → arithmetic → I/O → multicore —
with reproducible numbers, a live web interface, and hardware-level
evidence in both schematic (CircuitVerse) and assembly (LC-3) form.
Key findings: locality, not volume, drives AMAT; DMA removes ~96% of
CPU cycles for bulk transfers; page-fault rate dominates translation
cost; naive multicore scaling loses to shared-cache contention.

**Future scope.** Cache-coherence protocols (MESI) for the parallel
model; a complete IEEE-754 adder (normalization/RNE rounding);
cycle-accurate DRAM timing; real IRCTC trace replay (privacy-permitting);
containerised persistent backend if serverless limits are hit;
access-trace visualisations (heatmaps of set conflicts).

**Limitations.** Simulated cycles only; no coherence; DMA/FP adder are
partial by design; dataset is a ~2016 OGD snapshot; fee classifier's
`underflow(zero)` label conflates exact-zero intermediates with true
underflow; single-machine Python performance bounds trace length.

---

## 10. References

1. Hennessy, J. L. & Patterson, D. A., *Computer Organization and
   Design*, 6th ed., Morgan Kaufmann — cache hierarchy, AMAT, VM.
2. Tanenbaum, A. S. & Bos, H., *Modern Operating Systems* — TLB,
   page replacement, I/O organisation.
3. IEEE Std 754-2019 — binary32/binary64 semantics.
4. Indian Railways — Train Time Table data, Open Government Data
   (data.gov.in), Ministry of Railways; GODL-India licence.
   Machine-readable mirror: `github.com/arunasank/indian-railways`.
5. CircuitVerse — https://circuitverse.org (public project pages listed
   in §8.7).
6. Patt, Y. N. & Patel, J., *Introduction to Computing Systems* —
   lc3tools (lc3as/lc3sim), official MHEducation toolchain.
7. Project repository —
   https://github.com/mdgouseraza/railway-server-memory-hierarchy-simulator
8. Third-party reference list — `docs/references/THIRD_PARTY_REFERENCES.md`.

*End of report.*
