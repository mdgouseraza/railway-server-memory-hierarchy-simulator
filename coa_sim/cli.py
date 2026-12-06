"""Menu-driven CLI for the COA PBL simulator."""

from __future__ import annotations

import sys
from pathlib import Path

from .config import (CacheConfig, FeeConfig, IOConfig, MemoryConfig,
                     ParallelConfig, VMConfig, WorkloadConfig, ConfigError)
from .experiments import (RESULTS_DIR, run_cache_experiment,
                          run_fee_experiment, run_full_experiment,
                          run_io_experiment, run_parallel_experiment,
                          run_vm_experiment, save_suite, sweep_associativity,
                          sweep_replacement_write)
from .metrics import ExperimentSuite
from .workload import WorkloadGenerator


def _ask(prompt: str, default: str) -> str:
    try:
        s = input(f"{prompt} [{default}]: ").strip()
    except EOFError:
        return default
    return s or default


def _ask_int(prompt: str, default: int) -> int:
    s = _ask(prompt, str(default))
    try:
        return int(s)
    except ValueError:
        print(f"  invalid integer '{s}', using {default}")
        return default


def _print_dict(d: dict, indent: int = 2) -> None:
    pad = " " * indent
    for k, v in d.items():
        if isinstance(v, dict):
            print(f"{pad}{k}:")
            _print_dict(v, indent + 2)
        else:
            print(f"{pad}{k}: {v}")


def menu_generate() -> None:
    profile = _ask("profile (normal/peak)", "peak")
    n = _ask_int("num requests", 10000)
    seed = _ask_int("seed", 42)
    try:
        cfg = WorkloadConfig(num_requests=n, profile=profile, seed=seed)
    except ConfigError as e:
        print(f"ConfigError: {e}")
        return
    gen = WorkloadGenerator(cfg)
    trace = gen.generate()
    from collections import Counter
    kinds = Counter(a.kind.value for a in trace)
    writes = sum(1 for a in trace if a.is_write)
    print(f"\nGenerated {len(trace)} memory accesses from {n} requests")
    print(f"  description : {gen.describe()}")
    print(f"  regions     : {gen.regions}")
    print(f"  accesses    : {dict(kinds)}")
    print(f"  writes      : {writes}  reads: {len(trace) - writes}")


def menu_cache() -> None:
    suite = ExperimentSuite()
    assoc = _ask("L1 associativity (1,2,4,8,full)", "8")
    wp = _ask("write policy (write-back/write-through)", "write-back")
    rep = _ask("replacement (lru/fifo/random)", "lru")
    try:
        if assoc == "full":
            l1 = CacheConfig(size=32 * 1024, block_size=64,
                             associativity=512, mapping="fully",
                             replacement=rep, write_policy=wp, name="L1")
        else:
            l1 = CacheConfig(size=32 * 1024, block_size=64,
                             associativity=int(assoc), mapping="set",
                             replacement=rep, write_policy=wp, name="L1")
        l2 = CacheConfig(size=256 * 1024, block_size=64, associativity=8,
                         mapping="set", replacement="lru",
                         write_policy="write-back", name="L2")
        wc = WorkloadConfig(profile="peak", num_requests=20000, seed=42)
        from .experiments import _trace, cache_metrics
        from .cache import build_hierarchy, simulate_trace
        from .config import MemoryConfig
        trace, desc = _trace(wc)
        h = build_hierarchy(l1, l2, MemoryConfig())
        simulate_trace(trace, h)
        m = cache_metrics(h, wc.num_requests)
        print(f"\nworkload: {desc}")
        print(f"L1: {l1.mapping} assoc={l1.associativity} "
              f"{l1.replacement} {l1.write_policy}")
        _print_dict(m)
    except (ConfigError, ValueError) as e:
        print(f"ConfigError: {e}")


def menu_vm() -> None:
    suite = ExperimentSuite()
    frames = _ask_int("physical frames", 256)
    tlb = _ask_int("TLB entries", 64)
    pol = _ask("page replacement (fifo/lru)", "lru")
    try:
        vm_cfg = VMConfig(num_frames=frames, tlb_entries=tlb,
                          page_replacement=pol)
        m = run_vm_experiment(suite,
                              WorkloadConfig(profile="peak",
                                             num_requests=20000, seed=42),
                              vm_cfg)
        print("\nVM + TLB + cache hierarchy results:")
        _print_dict(m)
    except (ConfigError, ValueError) as e:
        print(f"ConfigError: {e}")


def menu_fee() -> None:
    suite = ExperimentSuite()
    n = _ask_int("samples", 1000)
    try:
        m = run_fee_experiment(suite, FeeConfig(num_samples=n))
        print("\nIEEE 754 single-precision fee results:")
        _print_dict({k: v for k, v in m.items() if k != "abs_errors"})
        print("  (per-ticket errors saved in suite)")
    except (ConfigError, ValueError) as e:
        print(f"ConfigError: {e}")


def menu_io() -> None:
    mib = _ask_int("transfer size (MiB)", 1)
    try:
        m = run_io_experiment(ExperimentSuite(),
                              IOConfig(transfer_bytes=mib << 20))
        print("\nI/O approach comparison (simulated CPU cycles):")
        for k in ("programmed_io", "interrupt_io", "dma_burst",
                  "dma_cycle_stealing"):
            v = m[k]
            print(f"  {k:22s} cpu={v['cpu_cycles']:>10} "
                  f"elapsed={v['elapsed_cycles']:>10}")
        print(f"  cycles saved by DMA : {m['cpu_cycles_saved_by_dma']['cpu_cycles']}")
        print(f"  cycles saved by IRQ : {m['cpu_cycles_saved_by_irq']['cpu_cycles']}")
    except (ConfigError, ValueError) as e:
        print(f"ConfigError: {e}")


def menu_parallel() -> None:
    cores = _ask_int("number of cores", 4)
    try:
        m = run_parallel_experiment(ExperimentSuite(),
                                    ParallelConfig(num_cores=cores))
        print("\nParallel contention results:")
        _print_dict(m)
    except (ConfigError, ValueError) as e:
        print(f"ConfigError: {e}")


def menu_full() -> None:
    print("\nRunning FULL experiment suite (cache sweeps, VM, I/O, "
          "parallel, fees)...")
    suite = run_full_experiment()
    paths = save_suite(suite, RESULTS_DIR)
    print("Saved:")
    for k, v in paths.items():
        print(f"  {k}: {v}")
    # Print headline metrics
    for r in suite.records:
        if r.name == "cache-hierarchy-peak":
            m = r.metrics
            print(f"\n[cache] AMAT={m['amat_cycles']} cycles  "
                  f"L1 hit={m['l1']['hit_ratio']}  "
                  f"L2 hit={m['l2']['hit_ratio']}  "
                  f"CPI/req={m['cpi_per_request']}")
        elif r.name == "vm+tlb+cache":
            m = r.metrics
            print(f"[vm]    TLB hit={m['tlb_hit_rate']}  "
                  f"page-fault rate={m['page_fault_rate']}")
        elif r.name == "io-dma-comparison":
            print(f"[io]    PIO cpu={m['programmed_io']['cpu_cycles']}  "
                  f"DMA-burst cpu={m['dma_burst']['cpu_cycles']}  "
                  f"saved={m['cpu_cycles_saved_by_dma']['cpu_cycles']}")
        elif r.name == "parallel-contention":
            print(f"[par]   cores={m['num_cores']}  "
                  f"agg throughput={m['aggregate_throughput']}  "
                  f"speedup={m['speedup_vs_single_core']}")
        elif r.name == "ieee754-fees":
            print(f"[fee]   mean |err|={m['mean_abs_error']:.3e}  "
                  f"max={m['max_abs_error']:.3e}  "
                  f"overflows={m['overflows']}")


def menu_view() -> None:
    js = RESULTS_DIR / "experiment_results.json"
    if not js.exists():
        print("No saved results yet. Run option 7 (full experiment) first.")
        return
    print(f"\nSaved results: {js}")
    import json
    data = json.loads(js.read_text())
    for r in data["records"]:
        print(f"  - {r['name']}")
    pngs = sorted(RESULTS_DIR.glob("*.png"))
    if pngs:
        print("  plots:")
        for p in pngs:
            print(f"    {p.name}")


def menu_tests() -> None:
    import subprocess
    root = Path(__file__).resolve().parent.parent
    py = sys.executable
    proc = subprocess.run(
        [py, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=root)
    print(f"\nunittest exit code: {proc.returncode}")


_MENU = """
=== COA PBL: Cache-Memory Hierarchy Simulator ===
 1. Generate normal/peak workload
 2. Configure & run cache hierarchy
 3. Run virtual-memory / TLB simulation
 4. Run IEEE 754 fee calculations
 5. Compare programmed I/O, interrupt I/O & DMA
 6. Run parallel workload & contention
 7. Run COMPLETE experiment (saves results + graphs)
 8. View saved metrics & graphs
 9. Run validation tests
10. Exit
"""


def main() -> None:
    handlers = {
        "1": menu_generate, "2": menu_cache, "3": menu_vm,
        "4": menu_fee, "5": menu_io, "6": menu_parallel,
        "7": menu_full, "8": menu_view, "9": menu_tests,
    }
    while True:
        print(_MENU)
        choice = _ask("Select", "7").strip()
        if choice == "10":
            print("Bye.")
            return
        h = handlers.get(choice)
        if h is None:
            print("Invalid choice.")
            continue
        try:
            h()
        except KeyboardInterrupt:
            print("\n(interrupted)")
        except Exception as e:  # keep the demo alive
            print(f"\nError: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
