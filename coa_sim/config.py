"""Configuration objects and validation for the simulator.

All size arguments are in bytes unless stated otherwise. Every value is
validated eagerly: invalid configurations raise ConfigError with a clear
message instead of producing silently wrong simulation results.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class ConfigError(ValueError):
    """Raised when a simulator configuration is invalid."""


def _require_positive_int(name: str, value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ConfigError(f"{name} must be an integer, got {value!r}")
    if value <= 0:
        raise ConfigError(f"{name} must be > 0, got {value}")
    return value


def _require_power_of_two(name: str, value: int) -> int:
    _require_positive_int(name, value)
    if value & (value - 1) != 0:
        raise ConfigError(f"{name} must be a power of two, got {value}")
    return value


def _require_choice(name: str, value: str, choices: tuple[str, ...]) -> str:
    if value not in choices:
        raise ConfigError(f"{name} must be one of {choices}, got {value!r}")
    return value


MAPPINGS = ("direct", "set", "fully")
REPLACEMENTS = ("lru", "fifo", "random")
WRITE_POLICIES = ("write-through", "write-back")
PAGE_REPLACEMENTS = ("fifo", "lru")


@dataclass(frozen=True)
class CacheConfig:
    """Configuration of one cache level."""

    size: int                 # total cache size in bytes
    block_size: int           # cache line / block size in bytes
    associativity: int = 1    # 1 = direct-mapped; #sets = fully assoc
    mapping: str = "set"      # direct | set | fully
    replacement: str = "lru"  # lru | fifo | random
    write_policy: str = "write-back"
    hit_cycles: int = 1       # simulated cycles for a hit
    miss_penalty_cycles: int = 100  # added cost of a miss (fetch+fill)
    write_penalty_cycles: int = 10  # dirty write-back eviction cost
    name: str = "L1"

    def __post_init__(self) -> None:
        _require_power_of_two("cache size", self.size)
        _require_power_of_two("block size", self.block_size)
        _require_positive_int("associativity", self.associativity)
        _require_positive_int("hit cycles", self.hit_cycles)
        _require_positive_int("miss penalty cycles", self.miss_penalty_cycles)
        _require_positive_int("write penalty cycles", self.write_penalty_cycles)
        _require_choice("mapping", self.mapping, MAPPINGS)
        _require_choice("replacement", self.replacement, REPLACEMENTS)
        _require_choice("write policy", self.write_policy, WRITE_POLICIES)
        if self.block_size > self.size:
            raise ConfigError(
                f"block size ({self.block_size}) cannot exceed cache size ({self.size})"
            )
        num_blocks = self.size // self.block_size
        if self.mapping == "direct" and self.associativity != 1:
            raise ConfigError("direct-mapped cache requires associativity == 1")
        if self.mapping == "set":
            sets = num_blocks // self.associativity
            if sets * self.associativity != num_blocks or sets == 0:
                raise ConfigError(
                    "cache size / block size must be divisible by associativity "
                    f"(blocks={num_blocks}, assoc={self.associativity})"
                )
            if not (sets & (sets - 1)) == 0:
                raise ConfigError(f"number of sets ({sets}) must be a power of two")
        if self.mapping == "fully" and self.associativity != num_blocks:
            # Fully associative means one set containing every block.
            object.__setattr__(self, "associativity", num_blocks)

    @property
    def num_blocks(self) -> int:
        return self.size // self.block_size

    @property
    def num_sets(self) -> int:
        if self.mapping == "direct":
            return self.num_blocks
        if self.mapping == "fully":
            return 1
        return self.num_blocks // self.associativity


@dataclass(frozen=True)
class MemoryConfig:
    """Main-memory parameters for the hierarchy."""

    size: int = 1 << 30          # 1 GiB simulated address space
    access_cycles: int = 200     # cost of a main-memory access

    def __post_init__(self) -> None:
        _require_power_of_two("memory size", self.size)
        _require_positive_int("memory access cycles", self.access_cycles)


@dataclass(frozen=True)
class VMConfig:
    """Virtual-memory / TLB configuration."""

    page_size: int = 4096
    num_frames: int = 256        # physical frames in main memory
    tlb_entries: int = 64
    tlb_replacement: str = "lru"  # fifo | lru
    page_replacement: str = "lru"  # fifo | lru
    tlb_hit_cycles: int = 1
    tlb_miss_penalty_cycles: int = 10   # page-table walk cost
    page_fault_penalty_cycles: int = 100000  # disk I/O + context switch

    def __post_init__(self) -> None:
        _require_power_of_two("page size", self.page_size)
        _require_positive_int("num frames", self.num_frames)
        _require_positive_int("tlb entries", self.tlb_entries)
        _require_positive_int("tlb hit cycles", self.tlb_hit_cycles)
        _require_positive_int("tlb miss penalty", self.tlb_miss_penalty_cycles)
        _require_positive_int("page fault penalty", self.page_fault_penalty_cycles)
        _require_choice("tlb replacement", self.tlb_replacement, PAGE_REPLACEMENTS)
        _require_choice("page replacement", self.page_replacement, PAGE_REPLACEMENTS)


@dataclass(frozen=True)
class WorkloadConfig:
    """Synthetic booking-trace generation parameters."""

    num_requests: int = 10000
    profile: str = "peak"                 # normal | peak
    num_trains: int = 50
    hot_trains: int = 5                    # Zipf "hot" subset size
    num_pnr_records: int = 20000
    hot_pnr_fraction: float = 0.7          # fraction of requests hitting hot set
    seed: int = 42
    address_space: int = 1 << 30
    block_locality: int = 4                # extra accesses within a hot block
    storage_fraction: float = 0.05         # fraction of requests that are disk I/O

    def __post_init__(self) -> None:
        _require_positive_int("num_requests", self.num_requests)
        _require_positive_int("num_trains", self.num_trains)
        _require_positive_int("hot_trains", self.hot_trains)
        _require_positive_int("num_pnr_records", self.num_pnr_records)
        _require_power_of_two("address space", self.address_space)
        _require_positive_int("block locality", self.block_locality)
        _require_choice("profile", self.profile, ("normal", "peak"))
        if not (0.0 <= self.hot_pnr_fraction <= 1.0):
            raise ConfigError("hot_pnr_fraction must be in [0, 1]")
        if not (0.0 <= self.storage_fraction <= 1.0):
            raise ConfigError("storage_fraction must be in [0, 1]")
        if self.hot_trains > self.num_trains:
            raise ConfigError("hot_trains cannot exceed num_trains")


@dataclass(frozen=True)
class FeeConfig:
    """Fare-processing parameters (all monetary values in INR rupees)."""

    base_fare: float = 500.0
    gst_percent: float = 5.0
    tatkal_percent: float = 10.0
    cancellation_percent: float = 10.0  # refund = paid - cancellation fee
    num_samples: int = 1000
    seed: int = 7

    def __post_init__(self) -> None:
        for name in ("base_fare", "gst_percent", "tatkal_percent",
                     "cancellation_percent"):
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                raise ConfigError(f"{name} must be a number")
            if v < 0:
                raise ConfigError(f"{name} must be >= 0")
        _require_positive_int("num_samples", self.num_samples)


@dataclass(frozen=True)
class IOConfig:
    """I/O and DMA timing parameters (simulated cycles)."""

    transfer_bytes: int = 1 << 20      # 1 MiB transfer
    io_block_size: int = 512           # programmed-I/O poll granularity
    bus_cycles_per_byte: int = 1       # memory-bus cost per byte moved
    dma_setup_cycles: int = 500        # DMA controller programming cost
    interrupt_overhead_cycles: int = 200  # per interrupt (ack + handler entry/exit)
    cpu_other_work_cycles: int = 0     # work CPU does while DMA runs (0 = idle)
    mode: str = "burst"                # burst | cycle-stealing

    def __post_init__(self) -> None:
        _require_positive_int("transfer bytes", self.transfer_bytes)
        _require_positive_int("io block size", self.io_block_size)
        _require_positive_int("bus cycles per byte", self.bus_cycles_per_byte)
        _require_positive_int("dma setup cycles", self.dma_setup_cycles)
        _require_positive_int("interrupt overhead cycles", self.interrupt_overhead_cycles)
        _require_choice("dma mode", self.mode, ("burst", "cycle-stealing"))


@dataclass(frozen=True)
class ParallelConfig:
    """Multicore contention experiment parameters."""

    num_cores: int = 4
    requests_per_core: int = 5000
    shared_l2_size: int = 1 << 20
    shared_l2_block_size: int = 64
    l1_size: int = 32 * 1024
    l1_block_size: int = 64
    contention_penalty_cycles: int = 5   # extra cycles when cores collide on L2
    seed: int = 99

    def __post_init__(self) -> None:
        _require_positive_int("num_cores", self.num_cores)
        _require_positive_int("requests_per_core", self.requests_per_core)
        _require_power_of_two("shared L2 size", self.shared_l2_size)
        _require_power_of_two("shared L2 block size", self.shared_l2_block_size)
        _require_power_of_two("L1 size", self.l1_size)
        _require_power_of_two("L1 block size", self.l1_block_size)
        _require_positive_int("contention penalty", self.contention_penalty_cycles)
