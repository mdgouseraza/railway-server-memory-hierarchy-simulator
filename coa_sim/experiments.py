"""Experiment runners: cache hierarchy, virtual memory, I/O/DMA,
parallel contention, and the integrated full experiment.

All results are produced from actual simulator runs and saved under
``results/`` (JSON + PNG plots) so every number in the report can be
traced back to a configuration and a seed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .cache import CacheLevel, MemoryHierarchy, simulate_trace, build_hierarchy
from .config import (CacheConfig, FeeConfig, IOConfig, MemoryConfig,
                     ParallelConfig, VMConfig, WorkloadConfig)
from .fee import run_fee_simulation
from .io import compare_io_modes
from .metrics import ExperimentRecord, ExperimentSuite
from .parallel import run_parallel
from .vm import VirtualMemory
from .workload import WorkloadGenerator

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def _l1_default() -> CacheConfig:
    return CacheConfig(size=32 * 1024, block_size=64, associativity=8,
                       mapping="set", replacement="lru",
                       write_policy="write-back", hit_cycles=1,
                       miss_penalty_cycles=12, write_penalty_cycles=8,
                       name="L1")


def _l2_default() -> CacheConfig:
    return CacheConfig(size=256 * 1024, block_size=64, associativity=8,
                       mapping="set", replacement="lru",
                       write_policy="write-back", hit_cycles=10,
                       miss_penalty_cycles=120, write_penalty_cycles=30,
                       name="L2")


def _trace(cfg: WorkloadConfig | None = None):
    cfg = cfg or WorkloadConfig(profile="peak", num_requests=20000, seed=42)
    gen = WorkloadGenerator(cfg)
    return gen.generate(), gen.describe()


def cache_metrics(h: MemoryHierarchy, num_requests: int) -> dict[str, Any]:
    l1, l2 = h.levels[0].stats, h.levels[1].stats
    # Requests ~ instructions proxy; CPI = cycles per request.
    cpi = h.total_cycles / num_requests if num_requests else 0.0
    return {
        "total_accesses": h.total_accesses,
        "total_cycles": h.total_cycles,
        "amat_cycles": round(h.amat, 3),
        "main_memory_accesses": h.main_accesses,
        "l1": _level_dict(l1),
        "l2": _level_dict(l2),
        "cpi_per_request": round(cpi, 3),
    }


def _level_dict(st) -> dict[str, Any]:
    return {
        "accesses": st.accesses,
        "hits": st.hits,
        "misses": st.misses,
        "hit_ratio": round(st.hit_ratio, 4),
        "miss_ratio": round(st.miss_ratio, 4),
        "dirty_writebacks": st.dirty_writebacks,
        "cycles": st.cycles,
    }


def run_cache_experiment(suite: ExperimentSuite,
                         wc: WorkloadConfig | None = None) -> dict[str, Any]:
    trace, desc = _trace(wc)
    n_req = wc.num_requests if wc else 20000
    h = build_hierarchy(_l1_default(), _l2_default(), MemoryConfig())
    simulate_trace(trace, h)
    m = cache_metrics(h, n_req)
    suite.add(ExperimentRecord(
        name="cache-hierarchy-peak",
        config={"workload": desc,
                "l1": _l1_default().__dict__, "l2": _l2_default().__dict__},
        metrics=m))
    return m


def sweep_associativity(suite: ExperimentSuite,
                        wc: WorkloadConfig | None = None) -> list[dict]:
    """Hit ratio / AMAT vs L1 associativity (direct, 2, 4, 8, fully)."""
    trace, desc = _trace(wc)
    n_req = wc.num_requests if wc else 20000
    rows = []
    for assoc, mapping in [(1, "direct"), (2, "set"), (4, "set"),
                           (8, "set"), (0, "fully")]:
        l1 = CacheConfig(size=32 * 1024, block_size=64,
                         associativity=assoc if assoc else 512,
                         mapping=mapping, replacement="lru",
                         write_policy="write-back", hit_cycles=1,
                         miss_penalty_cycles=12, write_penalty_cycles=8,
                         name=f"L1-{mapping}-{assoc}")
        h = build_hierarchy(l1, _l2_default(), MemoryConfig())
        simulate_trace(trace, h)
        m = cache_metrics(h, n_req)
        rows.append({"associativity": assoc or "full", "mapping": mapping,
                     "l1_hit_ratio": m["l1"]["hit_ratio"],
                     "amat": m["amat_cycles"],
                     "total_cycles": m["total_cycles"]})
    suite.add(ExperimentRecord(
        name="assoc-sweep", config={"workload": desc},
        metrics={"sweep": rows}))
    return rows


def sweep_replacement_write(suite: ExperimentSuite,
                            wc: WorkloadConfig | None = None) -> list[dict]:
    """Compare LRU/FIFO/Random x write-through/write-back on L1."""
    trace, desc = _trace(wc)
    n_req = wc.num_requests if wc else 20000
    rows = []
    for rep in ("lru", "fifo", "random"):
        for wp in ("write-through", "write-back"):
            l1 = CacheConfig(size=32 * 1024, block_size=64, associativity=8,
                             mapping="set", replacement=rep,
                             write_policy=wp, hit_cycles=1,
                             miss_penalty_cycles=12, write_penalty_cycles=8,
                             name=f"L1-{rep}-{wp}")
            h = build_hierarchy(l1, _l2_default(), MemoryConfig())
            simulate_trace(trace, h)
            m = cache_metrics(h, n_req)
            rows.append({"replacement": rep, "write_policy": wp,
                         "l1_hit_ratio": m["l1"]["hit_ratio"],
                         "l1_writebacks": m["l1"]["dirty_writebacks"],
                         "amat": m["amat_cycles"],
                         "total_cycles": m["total_cycles"]})
    suite.add(ExperimentRecord(
        name="replacement-write-sweep", config={"workload": desc},
        metrics={"sweep": rows}))
    return rows


def run_vm_experiment(suite: ExperimentSuite,
                      wc: WorkloadConfig | None = None,
                      vm_cfg: VMConfig | None = None) -> dict[str, Any]:
    """End-to-end: virtual addresses -> TLB/page-table -> physical ->
    cache hierarchy."""
    trace, desc = _trace(wc)
    n_req = wc.num_requests if wc else 20000
    vcfg = vm_cfg or VMConfig()
    va_space = wc.address_space if wc else (1 << 30)
    vm = VirtualMemory(vcfg, va_space)
    h = build_hierarchy(_l1_default(), _l2_default(), MemoryConfig())
    for a in trace:
        paddr, _ = vm.translate(a.address)
        h.access(paddr, a.is_write)
    m = cache_metrics(h, n_req)
    m.update({
        "tlb_hit_rate": round(vm.stats.tlb_hit_rate, 4),
        "page_fault_rate": round(vm.stats.page_fault_rate, 4),
        "tlb_hits": vm.stats.tlb_hits,
        "tlb_misses": vm.stats.tlb_misses,
        "page_faults": vm.stats.page_faults,
        "page_replacements": vm.stats.page_replacements,
        "vm_cycles": vm.stats.cycles,
        "avg_translation_cycles": round(vm.stats.cycles / max(1, vm.stats.accesses), 2),
    })
    suite.add(ExperimentRecord(
        name="vm+tlb+cache",
        config={"workload": desc, "vm": vcfg.__dict__},
        metrics=m))
    return m


def run_io_experiment(suite: ExperimentSuite,
                      cfg: IOConfig | None = None) -> dict[str, Any]:
    cfg = cfg or IOConfig()
    res = compare_io_modes(cfg)
    m = {k: {"cpu_cycles": v.cpu_cycles, "elapsed_cycles": v.elapsed_cycles,
             "bus_cycles": v.bus_cycles, "blocks": v.blocks,
             "notes": v.notes}
         for k, v in res.items()}
    m["transfer_bytes"] = cfg.transfer_bytes
    suite.add(ExperimentRecord(
        name="io-dma-comparison",
        config=cfg.__dict__, metrics=m))
    return m


def run_parallel_experiment(suite: ExperimentSuite,
                            cfg: ParallelConfig | None = None) -> dict[str, Any]:
    cfg = cfg or ParallelConfig()
    r = run_parallel(cfg)
    m = {
        "num_cores": r.num_cores,
        "total_accesses": r.total_accesses,
        "total_cycles": r.total_cycles,
        "contention_stalls": r.contention_stalls,
        "aggregate_throughput": round(r.aggregate_throughput, 6),
        "speedup_vs_single_core": round(r.speedup_vs_single, 3),
        "baseline_single_core_cycles": r.baseline_single_core_cycles,
        "l2_hit_ratio": round(r.l2.hit_ratio, 4),
        "l2_miss_ratio": round(r.l2.miss_ratio, 4),
        "per_core": [{"core": c.core_id, "accesses": c.accesses,
                      "cycles": c.cycles,
                      "throughput": round(c.throughput, 6)}
                     for c in r.cores],
    }
    suite.add(ExperimentRecord(
        name="parallel-contention",
        config=cfg.__dict__, metrics=m,
        notes="Simulated multicore model; no hardware coherence claimed."))
    return m


def run_fee_experiment(suite: ExperimentSuite,
                       cfg: FeeConfig | None = None) -> dict[str, Any]:
    cfg = cfg or FeeConfig()
    rep = run_fee_simulation(cfg)
    m = {
        "samples": rep.count,
        "overflows": rep.overflows,
        "underflows": rep.underflows,
        "max_abs_error": rep.max_abs_error,
        "mean_abs_error": rep.mean_abs_error,
        "first_5": [{"ticket": r.ticket_id, "tatkal": r.tatkal,
                     "paid_f32": r.paid, "status": r.status}
                    for r in rep.results[:5]],
        "abs_errors": [round(r.abs_error_vs_f64, 6)
                       for r in rep.results],
    }
    suite.add(ExperimentRecord(
        name="ieee754-fees", config=cfg.__dict__, metrics=m))
    return m


def run_full_experiment(suite: ExperimentSuite | None = None,
                        wc: WorkloadConfig | None = None,
                        include_datasets: bool = True) -> ExperimentSuite:
    """Run every experiment and return the suite (not yet saved)."""
    suite = suite or ExperimentSuite()
    run_cache_experiment(suite, wc)
    sweep_associativity(suite, wc)
    sweep_replacement_write(suite, wc)
    run_vm_experiment(suite, wc)
    run_io_experiment(suite)
    run_parallel_experiment(suite)
    run_fee_experiment(suite)
    if include_datasets:
        try:
            run_dataset_scenarios(suite)
        except FileNotFoundError as exc:
            suite.add(ExperimentRecord(
                name="dataset-scenarios-skipped",
                config={}, metrics={"reason": str(exc)}))
    return suite


def run_dataset_scenarios(suite: ExperimentSuite | None = None,
                          seed: int = 42,
                          n_events: int = 20000) -> ExperimentSuite:
    """Run the SAME cache/VM configuration over the generated normal and
    peak booking-event datasets, then a side-by-side comparison.

    Pipeline per scenario: JSONL events -> events_to_trace (deterministic
    memory addresses) -> VirtualMemory.translate -> cache hierarchy.
    """
    from .dataset import (load_catalogue, events_to_trace,
                          DATA_DIR)
    suite = suite or ExperimentSuite()
    cat = load_catalogue()
    wc = WorkloadConfig(num_trains=len(cat["trains"]),
                        num_pnr_records=50000, profile="peak", seed=seed)
    vcfg = VMConfig()

    per_scenario: dict[str, dict[str, Any]] = {}
    for scenario in ("normal", "peak"):
        path = DATA_DIR / "workloads" / f"{scenario}_bookings.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()
                  if line.strip()]
        trace = events_to_trace(events, cat, wc)
        n_acc = len(trace)

        vm = VirtualMemory(vcfg, wc.address_space)
        h = build_hierarchy(_l1_default(), _l2_default(), MemoryConfig())
        for a in trace:
            paddr, _ = vm.translate(a.address)
            h.access(paddr, a.is_write)

        m = cache_metrics(h, n_events)
        m.update({
            "scenario": scenario,
            "dataset_events": len(events),
            "memory_accesses": n_acc,
            "tlb_hit_rate": round(vm.stats.tlb_hit_rate, 4),
            "page_fault_rate": round(vm.stats.page_fault_rate, 4),
            "page_faults": vm.stats.page_faults,
            "tlb_hits": vm.stats.tlb_hits,
            "tlb_misses": vm.stats.tlb_misses,
        })
        per_scenario[scenario] = m
        suite.add(ExperimentRecord(
            name=f"dataset-{scenario}",
            config={"dataset": f"{scenario}_bookings.jsonl",
                    "seed": seed, "n_events": n_events,
                    "vm": vcfg.__dict__,
                    "l1": _l1_default().__dict__,
                    "l2": _l2_default().__dict__},
            metrics=m,
            notes="Synthetic booking events over OGD-derived train "
                  "catalogue; simulated cycles, not real latency."))

    # comparison record
    comp = {"normal": per_scenario["normal"], "peak": per_scenario["peak"],
            "deltas": {
                "amat": round(per_scenario["peak"]["amat_cycles"]
                              - per_scenario["normal"]["amat_cycles"], 3),
                "l1_hit_ratio": round(
                    per_scenario["peak"]["l1"]["hit_ratio"]
                    - per_scenario["normal"]["l1"]["hit_ratio"], 4),
                "tlb_hit_rate": round(
                    per_scenario["peak"]["tlb_hit_rate"]
                    - per_scenario["normal"]["tlb_hit_rate"], 4),
                "page_fault_rate": round(
                    per_scenario["peak"]["page_fault_rate"]
                    - per_scenario["normal"]["page_fault_rate"], 4),
            }}
    suite.add(ExperimentRecord(
        name="scenario-comparison",
        config={"seed": seed, "n_events": n_events,
                "note": "peak vs normal on identical simulator config"},
        metrics=comp))
    return suite


def plot_scenario_comparison(suite: ExperimentSuite,
                             out_dir: Path) -> Path | None:
    recs = {r.name: r for r in suite.records}
    if "dataset-normal" not in recs or "dataset-peak" not in recs:
        return None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    n = recs["dataset-normal"].metrics
    p = recs["dataset-peak"].metrics
    metrics = [
        ("AMAT (cycles)", n["amat_cycles"], p["amat_cycles"]),
        ("L1 hit ratio", n["l1"]["hit_ratio"], p["l1"]["hit_ratio"]),
        ("L2 hit ratio", n["l2"]["hit_ratio"], p["l2"]["hit_ratio"]),
        ("TLB hit rate", n["tlb_hit_rate"], p["tlb_hit_rate"]),
        ("Page-fault rate", n["page_fault_rate"], p["page_fault_rate"]),
    ]
    labels = [m[0] for m in metrics]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = range(len(labels))
    ax.bar([i - 0.2 for i in x], [m[1] for m in metrics],
           width=0.4, label="normal")
    ax.bar([i + 0.2 for i in x], [m[2] for m in metrics],
           width=0.4, label="peak")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels, rotation=15,
                                             ha="right")
    ax.set_title("Normal vs peak booking workloads "
                 "(simulated cycles / rates)")
    ax.legend()
    fig.tight_layout()
    path = out_dir / "normal_vs_peak.png"
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def save_suite(suite: ExperimentSuite, out_dir: str | Path = RESULTS_DIR
               ) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = suite.save_json(out / "experiment_results.json")
    paths = {"json": json_path}
    try:
        paths.update(plot_all(suite, out))
        sp = plot_scenario_comparison(suite, out)
        if sp:
            paths["scenario_comparison"] = sp
    except Exception as exc:  # plots are best-effort
        paths["plot_error"] = str(exc)
    return paths


# ------------------------------------------------------------------ plots
def plot_all(suite: ExperimentSuite, out_dir: Path) -> dict[str, Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    paths: dict[str, Path] = {}

    def rec(name):
        return next((r for r in suite.records if r.name == name), None)

    # 1. Associativity sweep
    r = rec("assoc-sweep")
    if r:
        rows = r.metrics["sweep"]
        fig, ax1 = plt.subplots()
        xs = [str(x["associativity"]) for x in rows]
        ax1.plot(xs, [x["l1_hit_ratio"] for x in rows], "o-", label="L1 hit ratio")
        ax1.set_xlabel("L1 associativity"); ax1.set_ylabel("hit ratio")
        ax2 = ax1.twinx()
        ax2.plot(xs, [x["amat"] for x in rows], "s--", color="r",
                 label="AMAT (cycles)")
        ax2.set_ylabel("AMAT (cycles)")
        fig.suptitle("Cache associativity sweep (peak workload)")
        fig.tight_layout()
        p = out_dir / "assoc_sweep.png"; fig.savefig(p, dpi=120); plt.close(fig)
        paths["assoc_sweep"] = p

    # 2. Replacement / write-policy sweep
    r = rec("replacement-write-sweep")
    if r:
        rows = r.metrics["sweep"]
        labels = [f"{x['replacement']}/{x['write_policy']}" for x in rows]
        fig, ax = plt.subplots()
        ax.bar(labels, [x["amat"] for x in rows])
        ax.set_ylabel("AMAT (cycles)")
        ax.set_title("Replacement & write-policy comparison")
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
        fig.tight_layout()
        p = out_dir / "replacement_write.png"; fig.savefig(p, dpi=120)
        plt.close(fig)
        paths["replacement_write"] = p

    # 3. I/O comparison
    r = rec("io-dma-comparison")
    if r:
        keys = ["programmed_io", "interrupt_io", "dma_burst",
                "dma_cycle_stealing"]
        cpu = [r.metrics[k]["cpu_cycles"] for k in keys]
        fig, ax = plt.subplots()
        ax.bar(keys, cpu)
        ax.set_ylabel("CPU cycles")
        ax.set_title("I/O approaches: CPU cycles (1 MiB transfer)")
        plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
        fig.tight_layout()
        p = out_dir / "io_comparison.png"; fig.savefig(p, dpi=120)
        plt.close(fig)
        paths["io_comparison"] = p

    # 4. Parallel scaling
    r = rec("parallel-contention")
    if r:
        m = r.metrics
        fig, ax = plt.subplots()
        ax.bar([str(c["core"]) for c in m["per_core"]],
               [c["throughput"] for c in m["per_core"]])
        ax.set_xlabel("core"); ax.set_ylabel("throughput (acc/cycle)")
        ax.set_title(f"Per-core throughput, {m['num_cores']} cores "
                     f"(contention stalls={m['contention_stalls']})")
        fig.tight_layout()
        p = out_dir / "parallel.png"; fig.savefig(p, dpi=120)
        plt.close(fig)
        paths["parallel"] = p

    # 5. Fee rounding errors
    r = rec("ieee754-fees")
    if r and r.metrics.get("abs_errors"):
        fig, ax = plt.subplots()
        ax.hist(r.metrics["abs_errors"], bins=30)
        ax.set_xlabel("|paid_f32 - paid_f64| (INR)")
        ax.set_ylabel("count")
        ax.set_title("IEEE 754 single-precision rounding error "
                     "(fare + GST + Tatkal + refund)")
        fig.tight_layout()
        p = out_dir / "fee_errors.png"; fig.savefig(p, dpi=120)
        plt.close(fig)
        paths["fee_errors"] = p
    return paths
