"""FastAPI backend for the COA PBL web dashboard.

Thin wrapper over the ``coa_sim`` package — every endpoint runs the real
simulator; nothing is re-implemented here. Also serves the static
dashboard in ``web/`` and the generated charts in ``results/``.

Run locally:
    .venv/bin/pip install -r requirements.txt
    .venv/bin/uvicorn backend.main:app --reload --port 8000

On Vercel the same app is served through the ``api/[...slug].py``
serverless catch-all, so ``/api/*`` works on the deployed site too.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from coa_sim.cache import build_hierarchy, simulate_trace
from coa_sim.config import (CacheConfig, ConfigError, FeeConfig, IOConfig,
                            MemoryConfig, ParallelConfig, VMConfig,
                            WorkloadConfig)
from coa_sim.experiments import (_l1_default, _l2_default, cache_metrics,
                                 run_cache_experiment, ExperimentSuite)
from coa_sim.fee import f32, run_fee_simulation
from coa_sim.io import compare_io_modes
from coa_sim.parallel import run_parallel
from coa_sim.vm import VirtualMemory
from coa_sim.workload import WorkloadGenerator

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
RESULTS_DIR = ROOT / "results"
RESULTS_JSON = RESULTS_DIR / "experiment_results.json"

app = FastAPI(title="Railway Memory System Simulator API",
              description="COA PBL — cache/memory-hierarchy demo backend")

# Allow the static frontend to be hosted separately (e.g. Vercel preview).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CacheRequest(BaseModel):
    mapping: Literal["direct", "set", "fully"] = "set"
    associativity: int = Field(8, ge=1, le=512)
    cache_size_kb: int = Field(32, ge=1, le=4096)
    block_size: int = Field(64, ge=16, le=1024)
    replacement: Literal["lru", "fifo", "random"] = "lru"
    write_policy: Literal["write-through", "write-back"] = "write-back"
    profile: Literal["normal", "peak"] = "peak"
    num_requests: int = Field(20000, ge=100, le=100000)
    seed: int = 42


class VMRequest(BaseModel):
    page_size: int = Field(4096, ge=256, le=65536)
    num_frames: int = Field(256, ge=16, le=4096)
    tlb_entries: int = Field(64, ge=4, le=512)
    tlb_replacement: Literal["fifo", "lru"] = "lru"
    page_replacement: Literal["fifo", "lru"] = "lru"
    profile: Literal["normal", "peak"] = "peak"
    num_requests: int = Field(20000, ge=100, le=100000)
    seed: int = 42


class IORequest(BaseModel):
    transfer_bytes: int = Field(1 << 20, ge=1024, le=64 << 20)
    io_block_size: int = Field(512, ge=16, le=65536)
    dma_mode: Literal["burst", "cycle-stealing"] = "burst"
    cpu_other_work_cycles: int = Field(0, ge=0, le=10_000_000)


class ParallelRequest(BaseModel):
    num_cores: int = Field(4, ge=1, le=16)
    requests_per_core: int = Field(5000, ge=100, le=100000)
    shared_l2_size_kb: int = Field(1024, ge=64, le=65536)
    l1_size_kb: int = Field(32, ge=8, le=512)
    contention_penalty_cycles: int = Field(5, ge=0, le=100)
    seed: int = 99


class FeeQuoteRequest(BaseModel):
    base_fare: float = Field(500.0, gt=0, le=1e7)
    tatkal: bool = False
    gst_percent: float = Field(5.0, ge=0, le=100)
    tatkal_percent: float = Field(10.0, ge=0, le=100)
    cancellation_percent: float = Field(10.0, ge=0, le=100)


class FeeRequest(BaseModel):
    base_fare: float = Field(500.0, gt=0, le=1e7)
    gst_percent: float = Field(5.0, ge=0, le=100)
    tatkal_percent: float = Field(10.0, ge=0, le=100)
    cancellation_percent: float = Field(10.0, ge=0, le=100)
    num_samples: int = Field(1000, ge=10, le=20000)
    seed: int = 7


def _err(exc: Exception) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


def _trace(profile: str, n: int, seed: int):
    wc = WorkloadConfig(profile=profile, num_requests=n, seed=seed)
    gen = WorkloadGenerator(wc)
    return gen.generate(), wc


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "coa-sim-api"}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    """Static project/hardware-demo info for the dashboard."""
    return {
        "title": "RAILWAY MEMORY SYSTEM SIMULATOR",
        "subtitle": "Simulation and Evaluation of Cache-Memory Hierarchy "
                    "and Interfacing for Indian Rail Ticketing Servers",
        "circuitverse": [
            {"name": "Tag Comparator",
             "url": "https://circuitverse.org/users/493371/projects/"
                    "coa-pbl-cache-tag-comparator"},
            {"name": "IEEE 754 Floating Point Adder",
             "url": "https://circuitverse.org/users/493371/projects/"
                    "coa-pbl-ieee-754-floating-point-adder"},
            {"name": "DMA Controller",
             "url": "https://circuitverse.org/users/493371/projects/"
                    "coa-pbl-dma-controller"},
        ],
        "cpulator": {
            "status": "VERIFIED via lc3tools (CPUlator has no LC-3)",
            "programs": ["tag_comparator.s", "dma_control.s"],
        },
    }


@app.post("/api/cache")
def run_cache(req: CacheRequest) -> dict[str, Any]:
    """Run the cache hierarchy with a user-configured L1."""
    try:
        size = req.cache_size_kb * 1024
        l1 = CacheConfig(size=size, block_size=req.block_size,
                         associativity=req.associativity,
                         mapping=req.mapping, replacement=req.replacement,
                         write_policy=req.write_policy, name="L1")
        trace, wc = _trace(req.profile, req.num_requests, req.seed)
        h = build_hierarchy(l1, _l2_default(), MemoryConfig())
        simulate_trace(trace, h)
        out = cache_metrics(h, req.num_requests)
        out["l1_config"] = {k: getattr(l1, k) for k in
                            ("size", "block_size", "associativity",
                             "mapping", "replacement", "write_policy",
                             "num_sets", "num_blocks")}
        out["workload"] = {"profile": wc.profile,
                           "num_requests": wc.num_requests,
                           "seed": wc.seed}
        return out
    except ConfigError as exc:
        raise _err(exc)


@app.get("/api/hierarchy")
def hierarchy() -> dict[str, Any]:
    """Default L1/L2/main-memory hierarchy metrics (peak workload)."""
    suite = ExperimentSuite()
    run_cache_experiment(suite)
    return suite.records[0].metrics


@app.post("/api/vm")
def run_vm(req: VMRequest) -> dict[str, Any]:
    """Virtual memory + TLB over a generated trace through the hierarchy."""
    try:
        vcfg = VMConfig(page_size=req.page_size, num_frames=req.num_frames,
                        tlb_entries=req.tlb_entries,
                        tlb_replacement=req.tlb_replacement,
                        page_replacement=req.page_replacement)
        wc = WorkloadConfig(profile=req.profile, num_requests=req.num_requests,
                            seed=req.seed)
        gen = WorkloadGenerator(wc)
        trace = gen.generate()
        vm = VirtualMemory(vcfg, wc.address_space)
        h = build_hierarchy(_l1_default(), _l2_default(), MemoryConfig())
        for a in trace:
            paddr, _ = vm.translate(a.address)
            h.access(paddr, a.is_write)
        m = cache_metrics(h, req.num_requests)
        m.update({
            "tlb_hit_rate": round(vm.stats.tlb_hit_rate, 4),
            "page_fault_rate": round(vm.stats.page_fault_rate, 4),
            "tlb_hits": vm.stats.tlb_hits,
            "tlb_misses": vm.stats.tlb_misses,
            "page_faults": vm.stats.page_faults,
            "page_replacements": vm.stats.page_replacements,
            "vm_cycles": vm.stats.cycles,
            "avg_translation_cycles": round(
                vm.stats.cycles / max(1, vm.stats.accesses), 2),
        })
        m["vm_config"] = vcfg.__dict__
        return m
    except ConfigError as exc:
        raise _err(exc)


@app.post("/api/fee/quote")
def fee_quote(req: FeeQuoteRequest) -> dict[str, Any]:
    """Single-ticket fare breakdown computed step-by-step in binary32,
    with the binary64 reference — mirrors coa_sim.fee._fare_f32."""
    base64 = req.base_fare
    sur64 = base64 * (req.tatkal_percent / 100.0) if req.tatkal else 0.0
    sub64 = base64 + sur64
    gst64 = sub64 * (req.gst_percent / 100.0)
    paid64 = sub64 + gst64
    canc64 = paid64 * (req.cancellation_percent / 100.0)
    ref64 = paid64 - canc64

    base = f32(base64)
    sur = f32(sur64)
    sub = f32(base + sur)
    gst = f32(sub * f32(req.gst_percent / 100.0))
    paid = f32(sub + gst)
    canc = f32(paid * f32(req.cancellation_percent / 100.0))
    refund = f32(paid - canc)

    return {
        "tatkal": req.tatkal,
        "steps_f32": {
            "base_fare": base, "tatkal_surcharge": sur, "subtotal": sub,
            "gst_amount": gst, "paid": paid, "cancellation_fee": canc,
            "refund": refund,
        },
        "reference_f64": {"paid": paid64, "refund": ref64},
        "abs_error_paid": abs(paid - paid64),
        "abs_error_refund": abs(refund - ref64),
        "paid_f32_hex": _f32_hex(paid),
    }


def _f32_hex(x: float) -> str:
    import struct
    return "0x" + struct.pack(">f", x).hex()


@app.post("/api/fee")
def run_fee(req: FeeRequest) -> dict[str, Any]:
    """Batch IEEE-754 fee simulation (binary32 vs binary64)."""
    try:
        rep = run_fee_simulation(FeeConfig(
            base_fare=req.base_fare, gst_percent=req.gst_percent,
            tatkal_percent=req.tatkal_percent,
            cancellation_percent=req.cancellation_percent,
            num_samples=req.num_samples, seed=req.seed))
        return {
            "samples": rep.count,
            "overflows": rep.overflows,
            "underflows": rep.underflows,
            "max_abs_error": rep.max_abs_error,
            "mean_abs_error": rep.mean_abs_error,
            "results": [
                {"ticket": r.ticket_id, "tatkal": r.tatkal,
                 "base_fare": r.base_fare, "subtotal": r.subtotal,
                 "gst": r.gst_amount, "paid": r.paid, "refund": r.refund,
                 "status": r.status,
                 "abs_error": r.abs_error_vs_f64}
                for r in rep.results],
        }
    except ConfigError as exc:
        raise _err(exc)


@app.post("/api/io")
def run_io(req: IORequest) -> dict[str, Any]:
    """Compare PIO / interrupt I/O / DMA burst / cycle-stealing."""
    try:
        cfg = IOConfig(transfer_bytes=req.transfer_bytes,
                       io_block_size=req.io_block_size,
                       mode=req.dma_mode,
                       cpu_other_work_cycles=req.cpu_other_work_cycles)
        res = compare_io_modes(cfg)
        out = {k: {"cpu_cycles": v.cpu_cycles,
                   "elapsed_cycles": v.elapsed_cycles,
                   "bus_cycles": v.bus_cycles, "blocks": v.blocks,
                   "notes": v.notes}
               for k, v in res.items()}
        out["transfer_bytes"] = cfg.transfer_bytes
        out["dma_mode"] = cfg.mode
        return out
    except ConfigError as exc:
        raise _err(exc)


@app.post("/api/parallel")
def run_parallel_endpoint(req: ParallelRequest) -> dict[str, Any]:
    """Multicore booking simulation with shared-L2 contention model."""
    try:
        cfg = ParallelConfig(
            num_cores=req.num_cores,
            requests_per_core=req.requests_per_core,
            shared_l2_size=req.shared_l2_size_kb * 1024,
            l1_size=req.l1_size_kb * 1024,
            contention_penalty_cycles=req.contention_penalty_cycles,
            seed=req.seed)
        r = run_parallel(cfg)
        return {
            "num_cores": r.num_cores,
            "total_accesses": r.total_accesses,
            "total_cycles": r.total_cycles,
            "contention_stalls": r.contention_stalls,
            "aggregate_throughput": round(r.aggregate_throughput, 6),
            "speedup_vs_single_core": round(r.speedup_vs_single, 3),
            "baseline_single_core_cycles": r.baseline_single_core_cycles,
            "l2_hit_ratio": round(r.l2.hit_ratio, 4),
            "per_core": [{"core": c.core_id, "accesses": c.accesses,
                          "cycles": c.cycles,
                          "throughput": round(c.throughput, 6)}
                         for c in r.cores],
            "note": "Simulated contention model; no hardware "
                    "cache-coherence claimed.",
        }
    except ConfigError as exc:
        raise _err(exc)


@app.get("/api/results")
def stored_results() -> JSONResponse:
    """The full experiment suite output (deterministic, seed=42)."""
    if not RESULTS_JSON.exists():
        raise HTTPException(404, "results/experiment_results.json not found")
    return JSONResponse(json.loads(RESULTS_JSON.read_text()))


@app.get("/api/results/summary")
def results_summary() -> dict[str, Any]:
    """Key metrics extracted from the stored experiment results."""
    data = json.loads(RESULTS_JSON.read_text())
    recs = {r["name"]: r["metrics"] for r in data["records"]}
    n, p = recs["dataset-normal"], recs["dataset-peak"]
    return {
        "dataset": {
            "normal": {"amat": n["amat_cycles"],
                       "l1_hit": n["l1"]["hit_ratio"],
                       "l2_hit": n["l2"]["hit_ratio"],
                       "tlb_hit": n["tlb_hit_rate"],
                       "pf_rate": n["page_fault_rate"],
                       "cycles": n["total_cycles"]},
            "peak": {"amat": p["amat_cycles"],
                     "l1_hit": p["l1"]["hit_ratio"],
                     "l2_hit": p["l2"]["hit_ratio"],
                     "tlb_hit": p["tlb_hit_rate"],
                     "pf_rate": p["page_fault_rate"],
                     "cycles": p["total_cycles"]},
            "deltas": recs["scenario-comparison"]["deltas"],
        },
        "cache_peak": {"amat": recs["cache-hierarchy-peak"]["amat_cycles"],
                       "l1_hit": recs["cache-hierarchy-peak"]["l1"]["hit_ratio"],
                       "cpi": recs["cache-hierarchy-peak"]["cpi_per_request"]},
        "vm": {"tlb_hit": recs["vm+tlb+cache"]["tlb_hit_rate"],
               "pf_rate": recs["vm+tlb+cache"]["page_fault_rate"]},
        "io": {"pio_cpu": recs["io-dma-comparison"]["programmed_io"]["cpu_cycles"],
               "dma_cpu": recs["io-dma-comparison"]["dma_burst"]["cpu_cycles"],
               "saved": recs["io-dma-comparison"]["cpu_cycles_saved_by_dma"]["cpu_cycles"]},
        "parallel": {"cores": recs["parallel-contention"]["num_cores"],
                     "throughput": recs["parallel-contention"]["aggregate_throughput"],
                     "stalls": recs["parallel-contention"]["contention_stalls"]},
        "fees": {"mean_abs_error": recs["ieee754-fees"]["mean_abs_error"],
                 "max_abs_error": recs["ieee754-fees"]["max_abs_error"],
                 "samples": recs["ieee754-fees"]["samples"]},
    }


@app.get("/api/dataset")
def dataset_info() -> dict[str, Any]:
    """Dataset/workload provenance summary."""
    manifest = ROOT / "data" / "source_manifest.json"
    info: dict[str, Any] = {"manifest": None, "workloads": {}}
    if manifest.exists():
        info["manifest"] = json.loads(manifest.read_text())
    wl = ROOT / "data" / "workloads"
    if wl.exists():
        for p in sorted(wl.glob("*.jsonl")):
            n = sum(1 for _ in p.open())
            info["workloads"][p.name] = {"events": n}
    return info


# ---- static frontend + generated charts ---------------------------------
# Mount order matters: the most specific prefix must be registered first.
if RESULTS_DIR.exists():
    app.mount("/results", StaticFiles(directory=RESULTS_DIR), name="results")
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
