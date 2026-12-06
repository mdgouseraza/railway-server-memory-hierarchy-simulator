"""I/O and DMA models: programmed I/O, interrupt-driven I/O, and DMA
(burst and cycle-stealing modes), compared in simulated CPU cycles.

Model assumptions (documented for the report)
---------------------------------------------
Transfer of ``transfer_bytes`` N in chunks of ``io_block_size`` B;
K = ceil(N / B) chunks.

* Programmed I/O (PIO):
    The CPU polls the device status and moves every byte itself.
    cpu_cycles = K * (POLL_OVERHEAD + B * bus_cycles_per_byte)

* Interrupt-driven I/O:
    The I/O controller transfers each block; the CPU only runs the
    interrupt handler, which copies the block into memory.
    cpu_cycles = K * (interrupt_overhead + B * CPU_COPY_PER_BYTE)
    (device-paced elapsed = K * (interrupt_overhead + B * bus_cycles_per_byte))

* DMA burst:
    The DMA controller takes the bus for whole bursts. The CPU is
    freed except for setup + per-chunk descriptor overhead, and can do
    ``cpu_other_work_cycles`` of useful work in parallel.
    cpu_cycles = dma_setup + K * DMA_CHUNK_OVERHEAD + cpu_other_work
    elapsed    = dma_setup + max(T_data, cpu_other_work)

* DMA cycle-stealing:
    DMA steals one bus cycle at a time, interleaving with the CPU.
    The CPU stalls for the stolen cycles, so its useful work is
    serialized after the transfer unless it had none.
    cpu_cycles = dma_setup + K * DMA_CHUNK_OVERHEAD + cpu_other_work
                 + T_data            # stolen bus cycles stall the CPU
    elapsed    = dma_setup + T_data + cpu_other_work

where T_data = N * bus_cycles_per_byte is the raw bus cost of moving
the data. "CPU cycles saved by DMA" = pio_cpu_cycles - dma_cpu_cycles.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import IOConfig

# Module-level timing constants (simulated cycles). Kept as named
# constants so experiments can be tuned in one place.
POLL_OVERHEAD_CYCLES = 30        # status-register poll per PIO block
CPU_COPY_CYCLES_PER_BYTE = 2     # load+store per byte in IRQ handler
DMA_CHUNK_OVERHEAD_CYCLES = 20   # descriptor/arbitration per DMA chunk


@dataclass(frozen=True)
class IOResult:
    approach: str
    mode: str
    cpu_cycles: int
    elapsed_cycles: int
    bus_cycles: int
    blocks: int
    notes: str = ""


def _chunks(cfg: IOConfig) -> int:
    return math.ceil(cfg.transfer_bytes / cfg.io_block_size)


def _t_data(cfg: IOConfig) -> int:
    return cfg.transfer_bytes * cfg.bus_cycles_per_byte


def simulate_programmed_io(cfg: IOConfig) -> IOResult:
    k = _chunks(cfg)
    per_block = POLL_OVERHEAD_CYCLES + cfg.io_block_size * cfg.bus_cycles_per_byte
    cpu = k * per_block
    return IOResult("programmed-io", "-", cpu, cpu, cpu, k,
                    "CPU polls and moves every byte")


def simulate_interrupt_io(cfg: IOConfig) -> IOResult:
    k = _chunks(cfg)
    cpu_per_block = (cfg.interrupt_overhead_cycles
                     + cfg.io_block_size * CPU_COPY_CYCLES_PER_BYTE)
    cpu = k * cpu_per_block
    device_elapsed = k * (cfg.interrupt_overhead_cycles
                          + cfg.io_block_size * cfg.bus_cycles_per_byte)
    return IOResult("interrupt-io", "-", cpu, device_elapsed, _t_data(cfg), k,
                    "Controller transfers; CPU runs handler per block")


def simulate_dma(cfg: IOConfig) -> IOResult:
    k = _chunks(cfg)
    t_data = _t_data(cfg)
    base_cpu = (cfg.dma_setup_cycles + k * DMA_CHUNK_OVERHEAD_CYCLES
                + cfg.cpu_other_work_cycles)
    if cfg.mode == "burst":
        elapsed = cfg.dma_setup_cycles + max(t_data, cfg.cpu_other_work_cycles)
        notes = "Bus granted for whole bursts; CPU works in parallel"
    else:  # cycle-stealing
        cpu = base_cpu + t_data  # stolen cycles stall the CPU
        elapsed = cfg.dma_setup_cycles + t_data + cfg.cpu_other_work_cycles
        return IOResult("dma", "cycle-stealing", cpu, elapsed, t_data, k,
                        "DMA steals one bus cycle at a time; CPU stalls")
    return IOResult("dma", "burst", base_cpu, elapsed, t_data, k, notes)


def compare_io_modes(cfg: IOConfig) -> dict[str, IOResult]:
    """Run all three approaches plus both DMA modes; return by name."""
    pio = simulate_programmed_io(cfg)
    irq = simulate_interrupt_io(cfg)
    dma_burst_cfg = IOConfig(**{**cfg.__dict__, "mode": "burst"})
    dma_steal_cfg = IOConfig(**{**cfg.__dict__, "mode": "cycle-stealing"})
    dma_burst = simulate_dma(dma_burst_cfg)
    dma_steal = simulate_dma(dma_steal_cfg)
    # CPU cycles saved vs programmed I/O
    dma_best = min(dma_burst.cpu_cycles, dma_steal.cpu_cycles)
    irq_cpu = irq.cpu_cycles
    return {
        "programmed_io": pio,
        "interrupt_io": irq,
        "dma_burst": dma_burst,
        "dma_cycle_stealing": dma_steal,
        "cpu_cycles_saved_by_dma": IOResult(
            "cycles-saved", "-",
            pio.cpu_cycles - dma_best,
            0, 0, 0,
            f"PIO cpu={pio.cpu_cycles} minus best DMA cpu={dma_best}"),
        "cpu_cycles_saved_by_irq": IOResult(
            "cycles-saved", "-",
            pio.cpu_cycles - irq_cpu, 0, 0, 0,
            f"PIO cpu={pio.cpu_cycles} minus IRQ cpu={irq_cpu}"),
    }
