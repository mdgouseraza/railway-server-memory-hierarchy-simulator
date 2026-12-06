"""Synthetic booking-workload generation.

The workload models an IRCTC-like ticketing server: searches for popular
trains, seat-map accesses, repeated PNR enquiries, bookings, fee
calculations and storage (disk) operations.

Address-space layout (all regions inside a power-of-two space):

    [0,            TRAIN_REGION)   train metadata (512 B per train)
    [TRAIN_REGION, SEAT_REGION)    seat maps   (4 KiB per train)
    [SEAT_REGION,  PNR_REGION)     PNR records (128 B per record)
    [PNR_REGION,   FARE_REGION)    fare table  (256 B)
    [FARE_REGION,  DISK_REGION)    "disk" storage area (simulated)
    [DISK_REGION,  ADDRESS_SPACE)  unused

Request mix differs between the *normal* and *peak* profiles. Peak has a
higher request rate (more requests generated) and stronger locality
(more accesses concentrated on hot trains / hot PNRs), matching the PBL
requirement for configurable request rate and locality.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from .config import WorkloadConfig


class Op(str, Enum):
    READ = "read"
    WRITE = "write"


class RequestKind(str, Enum):
    TRAIN_SEARCH = "train_search"
    SEAT_MAP = "seat_map"
    PNR_QUERY = "pnr_query"
    BOOKING = "booking"
    FEE_CALC = "fee_calc"
    STORAGE = "storage"


# Bytes per object in each region.
TRAIN_STRIDE = 512
SEAT_MAP_STRIDE = 4096
PNR_STRIDE = 128
FARE_TABLE_SIZE = 256
DISK_STRIDE = 4096          # one disk sector per storage object

# Profile definitions: (requests multiplier applied via num_requests,
# request mix weights, zipf skew, hot-set concentration).
_PROFILES = {
    "normal": {
        "mix": {
            RequestKind.TRAIN_SEARCH: 0.30,
            RequestKind.SEAT_MAP: 0.20,
            RequestKind.PNR_QUERY: 0.25,
            RequestKind.BOOKING: 0.10,
            RequestKind.FEE_CALC: 0.10,
            RequestKind.STORAGE: 0.05,
        },
        "zipf_s": 0.9,     # mild skew -> weaker locality
        "hot_frac": 0.4,   # smaller hot subset
    },
    "peak": {
        "mix": {
            RequestKind.TRAIN_SEARCH: 0.35,
            RequestKind.SEAT_MAP: 0.25,
            RequestKind.PNR_QUERY: 0.20,
            RequestKind.BOOKING: 0.12,
            RequestKind.FEE_CALC: 0.05,
            RequestKind.STORAGE: 0.03,
        },
        "zipf_s": 1.3,     # strong skew -> hot trains/PNRs dominate
        "hot_frac": 0.6,
    },
}


@dataclass(frozen=True)
class MemoryAccess:
    """One simulated memory access produced by a booking request."""

    address: int
    op: Op
    kind: RequestKind
    request_id: int
    core_id: int = 0

    @property
    def is_write(self) -> bool:
        return self.op is Op.WRITE


@dataclass(frozen=True)
class RegionMap:
    """Resolved region boundaries for a workload."""

    train_base: int
    seat_base: int
    pnr_base: int
    fare_base: int
    disk_base: int
    disk_end: int

    @classmethod
    def build(cls, cfg: WorkloadConfig) -> "RegionMap":
        space = cfg.address_space
        train_sz = cfg.num_trains * TRAIN_STRIDE
        seat_sz = cfg.num_trains * SEAT_MAP_STRIDE
        pnr_sz = cfg.num_pnr_records * PNR_STRIDE
        disk_sz = min(1 << 24, space // 8)  # up to 16 MiB simulated disk
        fare_sz = FARE_TABLE_SIZE
        total = train_sz + seat_sz + pnr_sz + fare_sz + disk_sz
        if total >= space:
            raise ValueError(
                f"workload regions need {total} bytes but address space is {space}"
            )
        t = 0
        train_base = t; t += train_sz
        seat_base = t; t += seat_sz
        pnr_base = t; t += pnr_sz
        fare_base = t; t += fare_sz
        disk_base = t
        return cls(train_base, seat_base, pnr_base, fare_base, disk_base,
                   disk_base + disk_sz)


class WorkloadGenerator:
    """Generates deterministic synthetic booking traces."""

    def __init__(self, cfg: WorkloadConfig):
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        self.regions = RegionMap.build(cfg)
        prof = _PROFILES[cfg.profile]
        self.mix = prof["mix"]
        self.zipf_s = prof["zipf_s"]
        self.hot_frac = min(cfg.hot_pnr_fraction, prof["hot_frac"])

        # Zipf weights over trains and PNRs (rejection-free via cumulative).
        n_tr = cfg.num_trains
        n_pnr = cfg.num_pnr_records
        self._train_cdf = self._zipf_cdf(n_tr, self.zipf_s)
        self._pnr_cdf = self._zipf_cdf(n_pnr, self.zipf_s)
        # Hot sets: the first `hot_trains`/`hot_pnr` indices get boosted.
        self._hot_trains = max(1, int(n_tr * self.hot_frac))
        self._hot_pnrs = max(1, int(n_pnr * self.hot_frac))

    @staticmethod
    def _zipf_cdf(n: int, s: float) -> list[float]:
        weights = [1.0 / ((i + 1) ** s) for i in range(n)]
        total = sum(weights)
        cdf, acc = [], 0.0
        for w in weights:
            acc += w / total
            cdf.append(acc)
        cdf[-1] = 1.0
        return cdf

    def _zipf_pick(self, cdf: list[float]) -> int:
        return min(range(len(cdf)), key=lambda i: abs(cdf[i] - self.rng.random()))

    # -- object pickers -------------------------------------------------
    def _pick_train(self) -> int:
        # With probability hot_frac, restrict to the hot subset.
        if self.rng.random() < self.hot_frac:
            return self.rng.randrange(self._hot_trains)
        return self._zipf_pick(self._train_cdf)

    def _pick_pnr(self) -> int:
        if self.rng.random() < self.hot_frac:
            return self.rng.randrange(self._hot_pnrs)
        return self._zipf_pick(self._pnr_cdf)

    # -- address helpers -------------------------------------------------
    def _train_addr(self, t: int) -> int:
        return self.regions.train_base + t * TRAIN_STRIDE + self.rng.randrange(64)

    def _seat_addr(self, t: int) -> int:
        # Seat maps are 4 KiB; access a random 64 B line within it.
        return (self.regions.seat_base + t * SEAT_MAP_STRIDE
                + self.rng.randrange(0, SEAT_MAP_STRIDE, 64))

    def _pnr_addr(self, p: int) -> int:
        return self.regions.pnr_base + p * PNR_STRIDE + self.rng.randrange(32)

    def _fare_addr(self) -> int:
        return self.regions.fare_base + self.rng.randrange(0, FARE_TABLE_SIZE, 32)

    def _disk_addr(self) -> int:
        span = self.regions.disk_end - self.regions.disk_base
        return self.regions.disk_base + self.rng.randrange(0, span, DISK_STRIDE)

    # -- request -> memory accesses --------------------------------------
    def _accesses_for(self, kind: RequestKind, rid: int) -> list[MemoryAccess]:
        cfg = self.cfg
        out: list[MemoryAccess] = []
        r = self.regions

        def acc(addr: int, op: Op, k: RequestKind = kind) -> None:
            out.append(MemoryAccess(addr, op, k, rid))

        if kind is RequestKind.TRAIN_SEARCH:
            # Read train metadata + a few adjacent fields (locality).
            base = self._train_addr(self._pick_train())
            acc(base, Op.READ)
            for _ in range(cfg.block_locality - 1):
                acc(min(base + self.rng.randrange(0, 128),
                        r.train_base + cfg.num_trains * TRAIN_STRIDE - 1),
                    Op.READ)
        elif kind is RequestKind.SEAT_MAP:
            base = self._seat_addr(self._pick_train())
            acc(base, Op.READ)
            # Users re-check the same coach a few times -> intra-request reuse.
            for _ in range(self.rng.randrange(1, 4)):
                acc(min(base + self.rng.randrange(0, 256),
                        base + SEAT_MAP_STRIDE - 1), Op.READ)
        elif kind is RequestKind.PNR_QUERY:
            acc(self._pnr_addr(self._pick_pnr()), Op.READ)
        elif kind is RequestKind.BOOKING:
            t = self._pick_train()
            acc(self._seat_addr(t), Op.READ)          # check availability
            acc(self._seat_addr(t), Op.WRITE)         # reserve seat
            acc(self._pnr_addr(self._pick_pnr()), Op.WRITE)  # write PNR
            acc(self._train_addr(t), Op.READ)         # fare lookup
        elif kind is RequestKind.FEE_CALC:
            acc(self._fare_addr(), Op.READ)
            acc(self._train_addr(self._pick_train()), Op.READ)
        elif kind is RequestKind.STORAGE:
            acc(self._disk_addr(), Op.READ)
        else:  # pragma: no cover - guarded by RequestKind
            raise ValueError(f"unknown request kind {kind}")
        return out

    def generate(self, num_requests: int | None = None,
                 cores: int = 1) -> list[MemoryAccess]:
        """Return a flat list of memory accesses for the trace."""
        n = num_requests if num_requests is not None else self.cfg.num_requests
        kinds = list(self.mix)
        weights = [self.mix[k] for k in kinds]
        trace: list[MemoryAccess] = []
        for rid in range(n):
            kind = self.rng.choices(kinds, weights=weights, k=1)[0]
            accs = self._accesses_for(kind, rid)
            if cores > 1:
                # Round-robin cores; each access keeps its request id.
                for i, a in enumerate(accs):
                    trace.append(MemoryAccess(a.address, a.op, a.kind,
                                               a.request_id,
                                               core_id=(rid + i) % cores))
            else:
                trace.extend(accs)
        return trace

    def describe(self) -> str:
        p = _PROFILES[self.cfg.profile]
        return (f"profile={self.cfg.profile} requests={self.cfg.num_requests} "
                f"seed={self.cfg.seed} trains={self.cfg.num_trains} "
                f"pnrs={self.cfg.num_pnr_records} zipf_s={p['zipf_s']} "
                f"hot_frac={self.hot_frac:.2f}")
