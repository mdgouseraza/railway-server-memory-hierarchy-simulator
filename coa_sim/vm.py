"""Virtual memory simulation: address translation, TLB, page faults
and FIFO/LRU page replacement.

Model
-----
* Virtual address space is split into pages of ``page_size`` bytes.
* VPN = vaddr >> log2(page_size); offset = vaddr & (page_size - 1).
* A page table maps VPN -> physical frame (PFN). Frames are a flat
  array of ``num_frames`` entries.
* The TLB is a fully-associative cache of recent VPN->PFN translations.
* A VPN absent from the page table is a *page fault*: the OS picks a
  victim frame (FIFO or LRU), evicts its page, and maps the VPN to the
  freed frame. The evicted VPN's TLB entry is invalidated.

Cycle accounting (simulated cycles):
  TLB hit                 -> tlb_hit_cycles
  TLB miss                -> tlb_miss_penalty_cycles (page-table walk)
  page fault              -> + page_fault_penalty_cycles (disk I/O)

``translate`` returns the physical address so the result can be fed
into the cache hierarchy for end-to-end experiments.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from .config import VMConfig


class VMError(ValueError):
    """Raised for invalid virtual addresses or VM states."""


@dataclass
class VMStats:
    accesses: int = 0
    tlb_hits: int = 0
    tlb_misses: int = 0
    page_faults: int = 0
    page_replacements: int = 0
    cycles: int = 0

    @property
    def tlb_hit_rate(self) -> float:
        tot = self.tlb_hits + self.tlb_misses
        return self.tlb_hits / tot if tot else 0.0

    @property
    def page_fault_rate(self) -> float:
        return self.page_faults / self.accesses if self.accesses else 0.0


class _TLBEntry:
    __slots__ = ("vpn", "pfn", "order")

    def __init__(self, vpn: int, pfn: int, order: int) -> None:
        self.vpn = vpn
        self.pfn = pfn
        self.order = order


class VirtualMemory:
    def __init__(self, cfg: VMConfig, va_space: int):
        if va_space <= 0 or (va_space & (va_space - 1)) != 0:
            raise VMError("virtual address space must be a power of two")
        if va_space % cfg.page_size != 0:
            raise VMError("virtual address space must be a multiple of page size")
        if cfg.num_frames * cfg.page_size > (1 << 40):
            raise VMError("physical memory too large")
        self.cfg = cfg
        self.va_space = va_space
        self.page_shift = int(math.log2(cfg.page_size))
        self.num_vpages = va_space >> self.page_shift
        # page table: vpn -> pfn (only resident pages present)
        self.page_table: dict[int, int] = {}
        # frame -> vpn currently occupying it (for eviction)
        self.frame_owner: dict[int, int] = {}
        self._free_frames = list(range(cfg.num_frames))
        self._tlb: dict[int, _TLBEntry] = {}
        self._tlb_fifo: deque[int] = deque()
        self._page_fifo: deque[int] = deque()   # vpn insertion order
        self._page_lru: dict[int, int] = {}     # vpn -> last-use tick
        self._tick = 0
        self.stats = VMStats()

    # -- helpers ---------------------------------------------------------
    def _check_vaddr(self, vaddr: int) -> None:
        if not (0 <= vaddr < self.va_space):
            raise VMError(
                f"virtual address {vaddr} outside space [0, {self.va_space})"
            )

    def _tlb_lookup(self, vpn: int) -> int | None:
        e = self._tlb.get(vpn)
        if e is None:
            return None
        self._tick += 1
        e.order = self._tick
        return e.pfn

    def _tlb_insert(self, vpn: int, pfn: int) -> None:
        if vpn in self._tlb:
            e = self._tlb[vpn]
            e.pfn = pfn
            self._tick += 1
            e.order = self._tick
            return
        if len(self._tlb) >= self.cfg.tlb_entries:
            self._tlb_evict()
        self._tick += 1
        self._tlb[vpn] = _TLBEntry(vpn, pfn, self._tick)
        self._tlb_fifo.append(vpn)

    def _tlb_evict(self) -> None:
        pol = self.cfg.tlb_replacement
        if pol == "fifo":
            # Evict least-recently-INSERTED entry still present.
            while self._tlb_fifo:
                cand = self._tlb_fifo.popleft()
                if cand in self._tlb:
                    del self._tlb[cand]
                    return
            return
        # lru: evict smallest last-use tick
        victim = min(self._tlb.values(), key=lambda e: e.order)
        del self._tlb[victim.vpn]
        try:
            self._tlb_fifo.remove(victim.vpn)
        except ValueError:
            pass

    def _page_evict_vpn(self) -> int:
        """Choose a resident VPN to evict."""
        pol = self.cfg.page_replacement
        if pol == "fifo":
            while self._page_fifo:
                cand = self._page_fifo.popleft()
                if cand in self.page_table:
                    return cand
            # fallback (should not happen)
            return next(iter(self.page_table))
        # lru
        return min(self._page_lru, key=lambda v: self._page_lru[v])

    def _invalidate_tlb_for_pfn(self, pfn: int) -> None:
        for vpn, e in list(self._tlb.items()):
            if e.pfn == pfn:
                del self._tlb[vpn]
                try:
                    self._tlb_fifo.remove(vpn)
                except ValueError:
                    pass

    # -- main translation -------------------------------------------------
    def translate(self, vaddr: int) -> tuple[int, int]:
        """Translate a virtual address.

        Returns (physical_address, cycles_consumed).
        Raises VMError for out-of-range addresses.
        """
        self._check_vaddr(vaddr)
        st = self.stats
        st.accesses += 1
        vpn = vaddr >> self.page_shift
        offset = vaddr & (self.cfg.page_size - 1)
        cycles = 0

        # 1. TLB lookup
        pfn = self._tlb_lookup(vpn)
        if pfn is not None:
            st.tlb_hits += 1
            st.cycles += self.cfg.tlb_hit_cycles
            self.touch_page(vpn)
            return (pfn << self.page_shift) | offset, self.cfg.tlb_hit_cycles

        st.tlb_misses += 1
        cycles += self.cfg.tlb_miss_penalty_cycles  # page-table walk

        # 2. Page table lookup / page fault
        if vpn in self.page_table:
            pfn = self.page_table[vpn]
            self.touch_page(vpn)
        else:
            st.page_faults += 1
            cycles += self.cfg.page_fault_penalty_cycles
            pfn = self._handle_fault(vpn)

        # 3. Fill TLB
        self._tlb_insert(vpn, pfn)
        st.cycles += cycles
        return (pfn << self.page_shift) | offset, cycles

    def _handle_fault(self, vpn: int) -> int:
        """Service a page fault; return the PFN now mapped to vpn."""
        st = self.stats
        if self._free_frames:
            pfn = self._free_frames.pop(0)
        else:
            victim_vpn = self._page_evict_vpn()
            victim_pfn = self.page_table.pop(victim_vpn)
            self.frame_owner.pop(victim_pfn, None)
            try:
                self._page_fifo.remove(victim_vpn)
            except ValueError:
                pass
            self._page_lru.pop(victim_vpn, None)
            self._invalidate_tlb_for_pfn(victim_pfn)
            st.page_replacements += 1
            pfn = victim_pfn
        self.page_table[vpn] = pfn
        self.frame_owner[pfn] = vpn
        self._page_fifo.append(vpn)
        self._tick += 1
        self._page_lru[vpn] = self._tick
        return pfn

    def touch_page(self, vpn: int) -> None:
        """Record a use for LRU page replacement (call on hits)."""
        if vpn in self._page_lru:
            self._tick += 1
            self._page_lru[vpn] = self._tick
