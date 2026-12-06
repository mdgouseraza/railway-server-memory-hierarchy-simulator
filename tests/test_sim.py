"""Unit tests for the COA PBL simulator."""

import math
import struct
import unittest

from coa_sim.cache import CacheLevel, MemoryHierarchy, simulate_trace
from coa_sim.config import (CacheConfig, ConfigError, IOConfig,
                            MemoryConfig, ParallelConfig, VMConfig,
                            WorkloadConfig)
from coa_sim.fee import f32, run_fee_simulation
from coa_sim.io import compare_io_modes
from coa_sim.parallel import run_parallel
from coa_sim.vm import VirtualMemory, VMError
from coa_sim.workload import MemoryAccess, Op, RequestKind, \
    WorkloadGenerator


def mk_cache(size=1024, block=64, assoc=1, mapping="direct",
             replacement="lru", wp="write-back", **kw):
    base = dict(size=size, block_size=block, associativity=assoc,
                mapping=mapping, replacement=replacement,
                write_policy=wp, hit_cycles=1,
                miss_penalty_cycles=10, write_penalty_cycles=5)
    base.update(kw)
    return CacheConfig(**base)


class TestConfig(unittest.TestCase):
    def test_rejects_non_power_of_two(self):
        with self.assertRaises(ConfigError):
            mk_cache(size=1000)

    def test_rejects_bad_block(self):
        with self.assertRaises(ConfigError):
            mk_cache(size=1024, block=100)

    def test_rejects_direct_with_assoc(self):
        with self.assertRaises(ConfigError):
            mk_cache(assoc=4, mapping="direct")

    def test_rejects_block_larger_than_cache(self):
        with self.assertRaises(ConfigError):
            mk_cache(size=64, block=128)

    def test_fully_assoc_normalizes(self):
        c = mk_cache(size=1024, block=64, assoc=1, mapping="fully")
        self.assertEqual(c.associativity, c.num_blocks)
        self.assertEqual(c.num_sets, 1)


class TestCache(unittest.TestCase):
    def test_repeat_access_hits(self):
        c = CacheLevel(mk_cache(size=1024, block=64))
        c.access(0, False)
        hit, _ = c.access(0, False)
        self.assertTrue(hit)
        self.assertEqual(c.stats.hits, 1)
        self.assertEqual(c.stats.misses, 1)

    def test_distinct_blocks_miss_direct(self):
        # direct-mapped, 16 blocks; addresses 64B apart map to distinct sets
        c = CacheLevel(mk_cache(size=1024, block=64, assoc=1,
                                mapping="direct"))
        for i in range(16):
            c.access(i * 64, False)
        self.assertEqual(c.stats.misses, 16)
        self.assertEqual(c.stats.hits, 0)

    def test_set_assoc_conflict_miss(self):
        # 4 sets x 2 ways; blocks 0,4,8 map to same set -> 3rd evicts
        c = CacheLevel(mk_cache(size=512, block=64, assoc=2,
                                mapping="set"))
        c.access(0, False)      # set 0
        c.access(4 * 64, False)  # set 0
        c.access(0, False)      # hit -> block0 becomes MRU
        c.access(8 * 64, False)  # set 0 -> LRU evicts block 4*64 (256)
        hit, _ = c.access(0, False)
        self.assertTrue(hit)    # block 0 survived (it was MRU)
        hit2, _ = c.access(4 * 64, False)
        self.assertFalse(hit2)  # block at 256 was evicted
        self.assertEqual(c.stats.misses, 4)

    def test_fifo_vs_lru_difference(self):
        # With FIFO, a hit does NOT refresh; LRU does.
        for rep in ("fifo", "lru"):
            c = CacheLevel(mk_cache(size=512, block=64, assoc=2,
                                    mapping="set", replacement=rep))
            c.access(0, False)          # A set0
            c.access(4 * 64, False)     # B set0
            c.access(0, False)          # hit A
            c.access(8 * 64, False)     # C set0 -> evict one
            c.access(4 * 64, False)     # B still there?
            if rep == "lru":
                # LRU: A was refreshed by hit, so B evicted -> miss
                self.assertEqual(c.stats.misses, 4)
            else:
                # FIFO: A is oldest -> A evicted, B still present -> hit
                self.assertEqual(c.stats.misses, 3)

    def test_random_replacement_runs(self):
        c = CacheLevel(mk_cache(size=512, block=64, assoc=2,
                                mapping="set", replacement="random",
                                ), seed=1)
        for i in range(64):
            c.access(i * 64, False)
        self.assertGreater(c.stats.misses, 0)

    def test_write_back_dirty_eviction(self):
        c = CacheLevel(mk_cache(size=512, block=64, assoc=1,
                                mapping="direct", wp="write-back"))
        c.access(0, True)    # write -> dirty
        c.access(16 * 64, True)  # same set? need same index
        # block_addr = addr//64; index = block_addr % 8 (512/64=8 blocks)
        # addr 0 -> block 0 idx0; addr 16*64=1024 -> block16 idx0 -> evict
        self.assertEqual(c.stats.dirty_writebacks, 1)

    def test_write_through_no_writeback(self):
        c = CacheLevel(mk_cache(size=512, block=64, assoc=1,
                                mapping="direct", wp="write-through"))
        c.access(0, True)
        c.access(16 * 64, True)
        self.assertEqual(c.stats.dirty_writebacks, 0)


class TestHierarchy(unittest.TestCase):
    def test_amat_and_cycles(self):
        l1 = mk_cache(size=1024, block=64, assoc=4, mapping="set",
                      hit_cycles=1, miss_penalty_cycles=10)
        l2 = mk_cache(size=4096, block=64, assoc=4, mapping="set",
                      hit_cycles=5, miss_penalty_cycles=50)
        h = MemoryHierarchy([CacheLevel(l1, 1), CacheLevel(l2, 2)],
                            main_access_cycles=100)
        for i in range(100):
            h.access(i * 64, False)
        self.assertGreater(h.total_cycles, 0)
        self.assertGreater(h.amat, 0)
        self.assertEqual(h.total_accesses, 100)

    def test_l2_sees_l1_misses(self):
        l1 = mk_cache(size=128, block=64, assoc=1, mapping="direct")
        l2 = mk_cache(size=4096, block=64, assoc=4, mapping="set")
        h = MemoryHierarchy([CacheLevel(l1, 1), CacheLevel(l2, 2)], 100)
        # 8 distinct L1 blocks thrash a 2-block L1 but fit L2
        for rep in range(3):
            for i in range(8):
                h.access(i * 64, False)
        self.assertGreater(h.levels[1].stats.accesses, 0)


class TestWorkload(unittest.TestCase):
    def test_deterministic(self):
        cfg = WorkloadConfig(num_requests=500, seed=7, profile="peak")
        t1 = WorkloadGenerator(cfg).generate()
        t2 = WorkloadGenerator(cfg).generate()
        self.assertEqual(t1, t2)

    def test_profiles_differ(self):
        n = WorkloadConfig(num_requests=2000, profile="normal", seed=1)
        p = WorkloadConfig(num_requests=2000, profile="peak", seed=1)
        self.assertNotEqual(WorkloadGenerator(n).generate(),
                            WorkloadGenerator(p).generate())

    def test_access_fields_valid(self):
        cfg = WorkloadConfig(num_requests=200, seed=3)
        trace = WorkloadGenerator(cfg).generate()
        self.assertTrue(all(isinstance(a, MemoryAccess) for a in trace))
        self.assertTrue(all(0 <= a.address < cfg.address_space
                            for a in trace))
        self.assertTrue(all(a.kind in RequestKind for a in trace))


class TestVM(unittest.TestCase):
    def test_translation_and_tlb(self):
        vm = VirtualMemory(VMConfig(page_size=4096, num_frames=64,
                                     tlb_entries=16), 1 << 20)
        paddr, _ = vm.translate(0)
        self.assertEqual(paddr, 0)
        paddr2, _ = vm.translate(8192)  # second page -> fault
        self.assertNotEqual(paddr2, 8192)  # remapped PFN
        # repeat -> TLB hit
        _, c = vm.translate(0)
        self.assertEqual(c, vm.cfg.tlb_hit_cycles)
        self.assertEqual(vm.stats.tlb_hits, 1)

    def test_page_fault_on_new_pages(self):
        vm = VirtualMemory(VMConfig(page_size=4096, num_frames=4,
                                     tlb_entries=64), 1 << 20)
        for pg in range(10):
            vm.translate(pg * 4096)
        self.assertGreaterEqual(vm.stats.page_faults, 10)
        self.assertGreater(vm.stats.page_replacements, 0)

    def test_invalid_address(self):
        vm = VirtualMemory(VMConfig(), 1 << 20)
        with self.assertRaises(VMError):
            vm.translate(1 << 21)
        with self.assertRaises(VMError):
            vm.translate(-1)

    def test_fifo_vs_lru_pages(self):
        for pol in ("fifo", "lru"):
            vm = VirtualMemory(VMConfig(page_size=4096, num_frames=4,
                                         tlb_entries=128,
                                         page_replacement=pol), 1 << 20)
            for pg in range(4):
                vm.translate(pg * 4096)
            vm.translate(0)      # touch page0
            vm.translate(4 * 4096)  # fault -> evict someone
            if pol == "lru":
                # page0 was just used -> pages 1..3 candidates; page1 evicted
                self.assertIn(0, vm.page_table)
            else:
                # FIFO: page0 oldest -> evicted despite recent use
                self.assertNotIn(0, vm.page_table)


class TestFee(unittest.TestCase):
    def test_f32_rounding(self):
        self.assertEqual(f32(0.1), struct.unpack("f", struct.pack("f", 0.1))[0])
        self.assertNotEqual(f32(0.1), 0.1)

    def test_simulation_runs(self):
        from coa_sim.config import FeeConfig
        rep = run_fee_simulation(FeeConfig(num_samples=100, seed=1))
        self.assertEqual(rep.count, 100)
        self.assertTrue(all(math.isfinite(r.paid) for r in rep.results))
        self.assertTrue(all(r.refund <= r.paid for r in rep.results))


class TestIO(unittest.TestCase):
    def test_dma_beats_pio(self):
        cfg = IOConfig(transfer_bytes=1 << 20)
        res = compare_io_modes(cfg)
        self.assertLess(res["dma_burst"].cpu_cycles,
                        res["programmed_io"].cpu_cycles)
        self.assertGreater(res["cpu_cycles_saved_by_dma"].cpu_cycles, 0)

    def test_cycle_stealing_costs_more_cpu_than_burst(self):
        cfg = IOConfig(transfer_bytes=1 << 20, cpu_other_work_cycles=5000)
        res = compare_io_modes(cfg)
        self.assertGreater(res["dma_cycle_stealing"].cpu_cycles,
                           res["dma_burst"].cpu_cycles)


class TestParallel(unittest.TestCase):
    def test_runs_and_reports(self):
        r = run_parallel(ParallelConfig(num_cores=2,
                                        requests_per_core=500))
        self.assertEqual(r.num_cores, 2)
        self.assertGreater(r.total_accesses, 0)
        self.assertGreater(r.total_cycles, 0)
        self.assertGreaterEqual(r.contention_stalls, 0)
        self.assertEqual(len(r.cores), 2)


if __name__ == "__main__":
    unittest.main()
