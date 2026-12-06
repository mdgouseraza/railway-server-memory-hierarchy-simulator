"""Parallel booking workload and cache-contention model.

Model (documented assumptions -- this is a *simulated* multicore, not a
hardware-accurate one):

* ``num_cores`` cores each run ``requests_per_core`` requests.
* Every core has a PRIVATE L1 cache; all cores share ONE L2 cache and
  main memory -- so capacity misses in L2 genuinely rise with core
  count because the working set is shared.
* Cores are scheduled round-robin. The shared L2 is a single resource:
  whenever the core accessing L2 changes between consecutive L2
  accesses, a ``contention_penalty_cycles`` arbitration stall is added.
  This models bus/lock contention, NOT cache-coherence protocols --
  Python threads are not used and no MESI-style coherence is claimed.

Outputs: per-core and aggregate throughput (accesses per simulated
cycle), L1/L2 hit ratios, total contention stalls, and a comparison
against a single-core baseline running the same total number of
requests.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .cache import CacheLevel, LevelStats
from .config import CacheConfig, ParallelConfig
from .workload import MemoryAccess, Op, RequestKind, WorkloadConfig, \
    WorkloadGenerator


@dataclass
class CoreResult:
    core_id: int
    accesses: int = 0
    l1: LevelStats = field(default_factory=LevelStats)
    cycles: int = 0

    @property
    def throughput(self) -> float:
        return self.accesses / self.cycles if self.cycles else 0.0


@dataclass
class ParallelResult:
    num_cores: int
    total_accesses: int
    total_cycles: int
    contention_stalls: int
    l2: LevelStats
    cores: list[CoreResult]
    baseline_single_core_cycles: int
    speedup_vs_single: float
    aggregate_throughput: float


def _trace_for_core(cfg: ParallelConfig, core_id: int) -> list[MemoryAccess]:
    """Deterministic per-core trace: same generator, different seed."""
    wc = WorkloadConfig(
        num_requests=cfg.requests_per_core,
        profile="peak",
        seed=cfg.seed + core_id * 1009,
        address_space=1 << 30,
    )
    gen = WorkloadGenerator(wc)
    return gen.generate()


def run_parallel(cfg: ParallelConfig) -> ParallelResult:
    # Shared L2 over main memory.
    l2_cfg = CacheConfig(
        size=cfg.shared_l2_size, block_size=cfg.shared_l2_block_size,
        associativity=8, mapping="set", replacement="lru",
        write_policy="write-back", hit_cycles=10,
        miss_penalty_cycles=120, write_penalty_cycles=20, name="shared-L2",
    )
    shared_l2 = CacheLevel(l2_cfg, seed=cfg.seed)
    main_cycles = 200

    # Per-core private L1.
    l1_cfg = CacheConfig(
        size=cfg.l1_size, block_size=cfg.l1_block_size,
        associativity=4, mapping="set", replacement="lru",
        write_policy="write-back", hit_cycles=1,
        miss_penalty_cycles=10, write_penalty_cycles=5, name="L1",
    )

    core_traces = [_trace_for_core(cfg, c) for c in range(cfg.num_cores)]
    # Pad shorter traces so round-robin stays aligned.
    max_len = max(len(t) for t in core_traces)
    for t in core_traces:
        t.extend([MemoryAccess(0, Op.READ, RequestKind.PNR_QUERY, -1,
                               core_id=0)] * (max_len - len(t)))

    cores = [CoreResult(core_id=c) for c in range(cfg.num_cores)]
    l1s = [CacheLevel(l1_cfg, seed=cfg.seed + c) for c in range(cfg.num_cores)]

    contention_stalls = 0
    last_l2_core: int | None = None

    # Round-robin merge of all core traces.
    for step in range(max_len):
        for c in range(cfg.num_cores):
            a = core_traces[c][step]
            core = cores[c]
            core.accesses += 1
            # Private L1
            hit, c1 = l1s[c].access(a.address, a.is_write)
            core.cycles += c1
            core.l1 = l1s[c].stats  # snapshot ref; stats object is live
            if hit:
                continue
            # L1 miss -> shared L2 (contention point)
            if last_l2_core is not None and last_l2_core != c:
                contention_stalls += cfg.contention_penalty_cycles
                core.cycles += cfg.contention_penalty_cycles
            last_l2_core = c
            hit2, c2 = shared_l2.access(a.address, a.is_write)
            core.cycles += c2
            if not hit2:
                core.cycles += main_cycles  # main-memory access

    total_cycles = sum(cr.cycles for cr in cores)
    total_accesses = sum(cr.accesses for cr in cores)

    # Single-core baseline: one core, same per-core work, private L1 +
    # the same L2 config but uncontended (no other cores).
    base_l2 = CacheLevel(l2_cfg, seed=cfg.seed)
    base_l1 = CacheLevel(l1_cfg, seed=cfg.seed)
    base_trace = _trace_for_core(cfg, 0) * cfg.num_cores  # same total work
    base_cycles = 0
    for a in base_trace:
        _, c1 = base_l1.access(a.address, a.is_write)
        base_cycles += c1
        hit2, c2 = base_l2.access(a.address, a.is_write)
        base_cycles += c2
        if not hit2:
            base_cycles += main_cycles

    agg_tp = total_accesses / total_cycles if total_cycles else 0.0
    speedup = base_cycles / total_cycles if total_cycles else 0.0

    return ParallelResult(
        num_cores=cfg.num_cores,
        total_accesses=total_accesses,
        total_cycles=total_cycles,
        contention_stalls=contention_stalls,
        l2=shared_l2.stats,
        cores=cores,
        baseline_single_core_cycles=base_cycles,
        speedup_vs_single=speedup,
        aggregate_throughput=agg_tp,
    )
