"""Cache simulator: mapping, replacement, write policies, and the
L1 -> L2 -> main-memory hierarchy with AMAT accounting.

Address decomposition (block address B = addr // block_size):

    direct-mapped : index = B % num_sets, tag = B // num_sets
    set-assoc     : index = B % num_sets, tag = B // num_sets
    fully assoc   : index = 0 (one set),  tag = B

Cycle model (all SIMULATED cycles):
  * hit             -> level.hit_cycles
  * miss at level   -> level.miss_penalty_cycles  (fetch + fill cost)
  * write-through   -> the write is propagated to the next level
                       (and ultimately to main memory)
  * write-back      -> dirty blocks are written back on eviction,
                       costing level.write_penalty_cycles

On a miss the lower level is serviced recursively. A write-back miss
fetches the block as a *read*; a write-through miss propagates the
*write* downward. This is the standard textbook write-allocate model.

Measured AMAT = total_cycles / total_accesses. Per-level hit/miss
ratios come from each level's own stats.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass

from .config import CacheConfig


class _Block:
    __slots__ = ("tag", "dirty", "order")

    def __init__(self, tag: int) -> None:
        self.tag = tag
        self.dirty = False
        self.order = 0  # LRU timestamp


class _Set:
    __slots__ = ("ways", "fifo")

    def __init__(self) -> None:
        self.ways: dict[int, _Block] = {}
        self.fifo: deque[int] = deque()  # insertion order, for FIFO policy


@dataclass
class LevelStats:
    accesses: int = 0
    reads: int = 0
    writes: int = 0
    hits: int = 0
    misses: int = 0
    dirty_writebacks: int = 0
    cycles: int = 0

    @property
    def hit_ratio(self) -> float:
        return self.hits / self.accesses if self.accesses else 0.0

    @property
    def miss_ratio(self) -> float:
        return self.misses / self.accesses if self.accesses else 0.0


class CacheLevel:
    """One cache level (direct / set / fully associative)."""

    def __init__(self, cfg: CacheConfig, seed: int = 0):
        self.cfg = cfg
        self.sets = [_Set() for _ in range(cfg.num_sets)]
        self.rng = random.Random(seed)
        self.stats = LevelStats()
        self._tick = 0

    @property
    def _ways(self) -> int:
        return 1 if self.cfg.mapping == "direct" else self.cfg.associativity

    # -- address decomposition ------------------------------------------
    def _index_tag(self, block_addr: int) -> tuple[int, int]:
        cfg = self.cfg
        if cfg.mapping == "fully":
            return 0, block_addr
        idx = block_addr % cfg.num_sets
        tag = block_addr // cfg.num_sets
        return idx, tag

    # -- replacement ------------------------------------------------------
    def _victim_tag(self, s: _Set) -> int | None:
        ways = self._ways
        if len(s.ways) < ways:
            return None
        pol = self.cfg.replacement
        if pol == "fifo":
            return s.fifo[0]
        if pol == "lru":
            return min(s.ways.values(), key=lambda b: b.order).tag
        return self.rng.choice(list(s.ways.keys()))  # random

    # -- core access ------------------------------------------------------
    def access(self, addr: int, is_write: bool) -> tuple[bool, int]:
        """Access one address. Returns (hit, cycles_consumed_at_this_level)."""
        cfg = self.cfg
        st = self.stats
        st.accesses += 1
        if is_write:
            st.writes += 1
        else:
            st.reads += 1

        block_addr = addr // cfg.block_size
        idx, tag = self._index_tag(block_addr)
        s = self.sets[idx]

        blk = s.ways.get(tag)
        if blk is not None:
            st.hits += 1
            st.cycles += cfg.hit_cycles
            self._tick += 1
            blk.order = self._tick
            if is_write:
                blk.dirty = cfg.write_policy == "write-back"
            return True, cfg.hit_cycles

        # ---- miss ----
        st.misses += 1
        cycles = cfg.miss_penalty_cycles
        victim_tag = self._victim_tag(s)
        if victim_tag is not None:
            old = s.ways.pop(victim_tag)
            try:
                s.fifo.remove(victim_tag)
            except ValueError:
                pass
            if old.dirty and cfg.write_policy == "write-back":
                st.dirty_writebacks += 1
                st.cycles += cfg.write_penalty_cycles
                cycles += cfg.write_penalty_cycles
        self._tick += 1
        nb = _Block(tag)
        nb.order = self._tick
        nb.dirty = is_write and cfg.write_policy == "write-back"
        s.ways[tag] = nb
        s.fifo.append(tag)
        while len(s.fifo) > self._ways:
            s.fifo.popleft()
        st.cycles += cycles
        return False, cycles


class MemoryHierarchy:
    """L1 -> L2 -> ... -> main memory, serviced recursively."""

    def __init__(self, levels: list[CacheLevel], main_access_cycles: int = 200):
        if not levels:
            raise ValueError("hierarchy needs at least one cache level")
        self.levels = levels
        self.main_access_cycles = main_access_cycles
        self.total_cycles = 0
        self.total_accesses = 0
        self.main_accesses = 0   # accesses that reached main memory
        self.main_writes = 0

    @property
    def amat(self) -> float:
        """Measured average memory access time in simulated cycles."""
        return self.total_cycles / self.total_accesses if self.total_accesses else 0.0

    def _service(self, i: int, addr: int, is_write: bool) -> int:
        lvl = self.levels[i]
        last = i == len(self.levels) - 1
        hit, cycles = lvl.access(addr, is_write)
        if hit:
            # Write-through hits must still propagate the write downward.
            if is_write and lvl.cfg.write_policy == "write-through":
                if last:
                    self.main_writes += 1
                    cycles += self.main_access_cycles
                else:
                    cycles += self._service(i + 1, addr, True)
            return cycles
        # Miss: fetch the block from below.
        if last:
            self.main_accesses += 1
            cycles += self.main_access_cycles
            return cycles
        lower_write = is_write and lvl.cfg.write_policy == "write-through"
        cycles += self._service(i + 1, addr, lower_write)
        return cycles

    def access(self, addr: int, is_write: bool) -> int:
        """Simulate one CPU-side memory access; return cycles consumed."""
        self.total_accesses += 1
        cycles = self._service(0, addr, is_write)
        self.total_cycles += cycles
        return cycles


def simulate_trace(trace, hierarchy: MemoryHierarchy) -> MemoryHierarchy:
    """Run a list of MemoryAccess objects through the hierarchy."""
    for a in trace:
        hierarchy.access(a.address, a.is_write)
    return hierarchy


def build_hierarchy(l1: CacheConfig, l2: CacheConfig,
                    main: "object | None" = None) -> MemoryHierarchy:
    """Convenience builder: L1 + L2 caches over main memory."""
    from .config import MemoryConfig
    mc = main if isinstance(main, MemoryConfig) else MemoryConfig()
    return MemoryHierarchy(
        [CacheLevel(l1, seed=1), CacheLevel(l2, seed=2)],
        main_access_cycles=mc.access_cycles,
    )
