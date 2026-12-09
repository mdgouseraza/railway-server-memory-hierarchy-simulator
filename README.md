# COA PBL — Cache-Memory Hierarchy & Interfacing Simulator

**"Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing
for Indian Rail Ticketing Servers."**

A modular Python simulator that models the memory subsystem of a
simulated IRCTC-like booking server: synthetic booking workloads, an
L1/L2/main-memory cache hierarchy, virtual memory with TLB, IEEE 754
single-precision fare processing, programmed/interrupt/DMA I/O, and a
simulated multicore contention model.

> All numbers produced are **simulated cycles**, not wall-clock time.
> This is a computer-architecture teaching model, not a real railway
> server, CPU, or payment system.

**Live demo:** https://coa-black.vercel.app — dashboard + simulator API
(Vercel, auto-deploys from `main`). See `docs/DEPLOYMENT.md`.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # matplotlib + fastapi/uvicorn
```

## Run

```bash
# Interactive menu (10 options per the PBL spec)
.venv/bin/python -m coa_sim

# Non-interactive: run every experiment, save results + graphs
.venv/bin/python -m coa_sim --experiment

# Tests
.venv/bin/python -m unittest discover -s tests -v

# Web dashboard + API (serves web/ and results/ too)
.venv/bin/uvicorn backend.main:app --port 8000   # -> http://localhost:8000
```

Outputs land in `results/`:
`experiment_results.json` (all raw metrics + configs) and PNG plots
(`assoc_sweep.png`, `replacement_write.png`, `io_comparison.png`,
`parallel.png`, `fee_errors.png`).

## Architecture

```
coa_sim/
  config.py        validated configuration dataclasses (ConfigError on bad input)
  workload.py      synthetic normal/peak booking traces (Zipf locality)
  cache.py         direct/set/fully-assoc caches; LRU/FIFO/Random;
                   write-through/write-back; L1->L2->memory AMAT
  vm.py            page table, TLB, address translation, page faults,
                   FIFO/LRU page replacement
  fee.py           IEEE 754 binary32 fare/GST/Tatkal/refund + error vs f64
  io.py            programmed I/O, interrupt I/O, DMA burst & cycle-stealing
  parallel.py      private-L1/shared-L2 multicore contention model
  metrics.py       experiment records -> JSON
  experiments.py   experiment runners + matplotlib plots
  cli.py           menu interface          __main__.py   entry point
backend/main.py    FastAPI wrapper exposing coa_sim over /api/*
web/               static dashboard SPA (vanilla JS + Chart.js)
tests/             39 unit tests
docs/              report, CircuitVerse + LC-3 evidence, deployment notes
data/              OGD-derived train catalogue + normal/peak JSONL/CSV
                   booking workloads + schema + manifest + summaries
tools/             build_csproj.py (CircuitVerse project generator)
scripts/           build_dataset.py (dataset pipeline entry point)
```

## Requirement mapping

| PBL requirement | Where |
|---|---|
| Normal/peak synthetic traces, hot trains, seat maps, PNR, rate & locality | `workload.py` (`WorkloadConfig.profile`, Zipf skew, `hot_frac`) |
| Direct/set/fully-assoc; LRU/FIFO/Random; WT/WB | `cache.py` `CacheLevel` |
| L1, L2, main memory; hit/miss ratio; AMAT | `cache.py` `MemoryHierarchy` |
| Page table, TLB, translation, faults, FIFO/LRU pages | `vm.py` `VirtualMemory` |
| IEEE 754 single precision; fare/GST/Tatkal/refund; rounding compare | `fee.py` (`struct` pack/unpack = true binary32) |
| Programmed I/O, interrupt I/O, DMA burst & cycle-stealing; cycles saved | `io.py` `compare_io_modes` |
| Concurrent cores, cache contention, throughput | `parallel.py` (documented simulated model) |
| Metrics: hit/miss, AMAT, CPI, cycles, PF rate, TLB rate, DMA savings | `experiments.py` `cache_metrics` + records |
| Invalid config/address, overflow/underflow handling | `config.py` `ConfigError`, `vm.py` `VMError`, `fee.py` status flags |
| Menu/command interface | `cli.py` |
| Web dashboard + live API | `web/` + `backend/main.py` → https://coa-black.vercel.app |
| CircuitVerse demos | `docs/circuitverse/projects/*.csproj` — **published & verified** on circuitverse.org (URLs in `docs/circuitverse/README.md`) |
| LC-3 assembly demos | `docs/cpulator/*.s` — **verified in lc3tools/lc3sim** (CPUlator lacks LC-3; see `docs/cpulator/README.md`) |

**Status:** see `docs/FINAL_VERIFICATION_REPORT.md` for the full
VERIFIED / PENDING breakdown (tests, experiments, hardware demos,
GitHub).

## Key modelling assumptions

- Block address `B = addr // block_size`; index/tag split per mapping.
- Write-allocate caches; write-through propagates writes to lower
  levels, write-back only on dirty eviction (`write_penalty_cycles`).
- TLB is fully associative; page faults evict via FIFO or LRU.
- DMA burst lets the CPU overlap `cpu_other_work_cycles`; cycle-stealing
  serializes stolen bus cycles against the CPU.
- The parallel model uses round-robin scheduling and a shared L2 —
  contention stalls are simulated, **not** hardware cache coherence.

Deterministic seeds everywhere (`WorkloadConfig.seed`, etc.) make every
experiment reproducible from `results/experiment_results.json`.
