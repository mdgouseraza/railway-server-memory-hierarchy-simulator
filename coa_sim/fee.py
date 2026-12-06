"""IEEE 754 single-precision fee processing.

Every arithmetic step is rounded to binary32 (IEEE 754 single
precision) using struct pack/unpack -- Python floats are binary64, so
we explicitly quantize each intermediate result. Results are compared
against an exact binary64 reference to measure accumulated rounding
error.

Ticket flow modelled:
    base fare -> + Tatkal surcharge (if tatkal) -> * (1 + GST%)
    -> paid amount
    refund   = paid - cancellation_fee% of paid

Overflow produces IEEE 754 `inf`; underflow produces subnormals/zero.
Both are detected and reported, never silently wrapped.
"""

from __future__ import annotations

import math
import random
import struct
from dataclasses import dataclass, field

from .config import FeeConfig


def f32(x: float) -> float:
    """Round a Python float to IEEE 754 binary32 and back."""
    return struct.unpack("f", struct.pack("f", x))[0]


def _classify(x: float) -> str:
    if math.isnan(x):
        return "nan"
    if math.isinf(x):
        return "overflow(+inf)" if x > 0 else "overflow(-inf)"
    if x == 0.0:
        return "underflow(zero)"
    # smallest normal binary32 ~ 1.18e-38
    if abs(x) < 1.17549435e-38:
        return "underflow(subnormal)"
    return "ok"


@dataclass
class FeeResult:
    ticket_id: int
    tatkal: bool
    base_fare: float          # f32
    tatkal_surcharge: float   # f32
    subtotal: float           # f32
    gst_amount: float         # f32
    paid: float               # f32
    refund: float             # f32
    status: str               # ok | overflow... | underflow...
    abs_error_vs_f64: float   # |paid_f32 - paid_f64|


@dataclass
class FeeReport:
    results: list[FeeResult] = field(default_factory=list)
    overflows: int = 0
    underflows: int = 0
    max_abs_error: float = 0.0
    mean_abs_error: float = 0.0

    @property
    def count(self) -> int:
        return len(self.results)


def _fare_f32(cfg: FeeConfig, rng: random.Random, ticket_id: int) -> FeeResult:
    """Compute one ticket entirely in binary32, tracking f64 reference."""
    tatkal = rng.random() < 0.3
    # Vary base fare slightly per ticket (distance/class proxy).
    base64 = cfg.base_fare * (0.5 + rng.random())
    base = f32(base64)

    # Tatkal surcharge
    sur64 = base64 * (cfg.tatkal_percent / 100.0) if tatkal else 0.0
    sur = f32(sur64)
    sub64 = base64 + sur64
    sub = f32(base + sur)  # f32 add of f32 operands

    # GST on subtotal
    gst_rate = f32(cfg.gst_percent / 100.0)
    gst64 = sub64 * (cfg.gst_percent / 100.0)
    gst = f32(sub * gst_rate)
    paid64 = sub64 + gst64
    paid = f32(sub + gst)

    # Refund = paid - cancellation fee on paid
    canc_rate = f32(cfg.cancellation_percent / 100.0)
    canc64 = paid64 * (cfg.cancellation_percent / 100.0)
    canc = f32(paid * canc_rate)
    ref64 = paid64 - canc64
    refund = f32(paid - canc)

    # Status: worst classification among intermediates
    statuses = [_classify(v) for v in
                (base, sur, sub, gst, paid, canc, refund)]
    bad = [s for s in statuses if s != "ok"]
    status = bad[0] if bad else "ok"

    err = abs(paid - paid64)
    return FeeResult(ticket_id, tatkal, base, sur, sub, gst, paid,
                     refund, status, err)


def run_fee_simulation(cfg: FeeConfig) -> FeeReport:
    rng = random.Random(cfg.seed)
    rep = FeeReport()
    for i in range(cfg.num_samples):
        r = _fare_f32(cfg, rng, i)
        rep.results.append(r)
        rep.max_abs_error = max(rep.max_abs_error, r.abs_error_vs_f64)
        if "overflow" in r.status:
            rep.overflows += 1
        if "underflow" in r.status:
            rep.underflows += 1
    rep.mean_abs_error = (sum(r.abs_error_vs_f64 for r in rep.results)
                          / rep.count) if rep.count else 0.0
    return rep
