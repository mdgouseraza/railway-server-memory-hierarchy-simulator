"""Public railway reference data + synthetic booking-event workloads.

Data provenance
---------------
* ``data/raw/indian_railways_trains_raw.json`` is a snapshot of the
  Indian Railways train time-table dataset published on the Open
  Government Data (OGD) platform India (data.gov.in, Ministry of
  Railways, GODL-India), obtained via the public GitHub mirror
  ``arunasank/indian-railways`` (no licence file on the mirror; the
  underlying data is GODL-India). The snapshot is from 2016 and is
  STALE -- used only as reference catalogue, never as live data.
* Booking events are 100% SYNTHETIC. ``record_origin`` marks every
  record. Synthetic PNRs look like ``SIMPNR000123`` -- never real PNRs.
  No passenger-identifying data exists anywhere in this pipeline.

Event schema (canonical JSONL; CSV is an export view)
-----------------------------------------------------
event_id, timestamp_offset_ms, scenario, request_type, synthetic_pnr,
train_number, train_name, source_station_code, destination_station_code,
journey_date, travel_class, seat_map_segment, fare_components,
read_or_write, memory_address, logical_object, locality_group,
record_origin, generator_seed
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import WorkloadConfig
from .workload import (DISK_STRIDE, FARE_TABLE_SIZE, MemoryAccess, Op,
                       RegionMap, RequestKind, TRAIN_STRIDE)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_PATH = DATA_DIR / "raw" / "indian_railways_trains_raw.json"
PROCESSED_PATH = DATA_DIR / "processed" / "trains_normalized.json"

EVENT_TYPES = (
    "TRAIN_SEARCH", "ROUTE_LOOKUP", "SEAT_MAP_READ",
    "AVAILABILITY_CHECK", "PNR_STATUS_LOOKUP", "BOOKING_WRITE",
    "FARE_CALCULATION", "REFUND_CALCULATION", "PAYMENT_STATUS_READ",
    "PERSISTENCE_WRITE",
)

TRAVEL_CLASSES = ("SL", "3A", "2A", "1A", "CC", "3E", "2S")

# request_type -> (memory region, op) used by events_to_trace
_REGION_OP = {
    "TRAIN_SEARCH": ("train", Op.READ),
    "ROUTE_LOOKUP": ("train", Op.READ),
    "SEAT_MAP_READ": ("seat", Op.READ),
    "AVAILABILITY_CHECK": ("seat", Op.READ),
    "PNR_STATUS_LOOKUP": ("pnr", Op.READ),
    "BOOKING_WRITE": ("seat", Op.WRITE),
    "FARE_CALCULATION": ("fare", Op.READ),
    "REFUND_CALCULATION": ("fare", Op.READ),
    "PAYMENT_STATUS_READ": ("fare", Op.READ),
    "PERSISTENCE_WRITE": ("disk", Op.WRITE),
}

# Default profile parameters (all overridable -- nothing hidden).
PROFILE_PARAMS = {
    "normal": {
        "mean_interarrival_ms": 100.0,
        "burst_prob": 0.05, "burst_size": (1, 3),
        "zipf_s": 0.9, "hot_frac": 0.4,
        "write_mix": {"BOOKING_WRITE": 0.10, "PERSISTENCE_WRITE": 0.05},
    },
    "peak": {
        "mean_interarrival_ms": 8.0,
        "burst_prob": 0.30, "burst_size": (3, 10),
        "zipf_s": 1.3, "hot_frac": 0.6,
        "write_mix": {"BOOKING_WRITE": 0.18, "PERSISTENCE_WRITE": 0.08},
    },
}

_READ_TYPES = ("TRAIN_SEARCH", "ROUTE_LOOKUP", "SEAT_MAP_READ",
               "AVAILABILITY_CHECK", "PNR_STATUS_LOOKUP",
               "FARE_CALCULATION", "REFUND_CALCULATION",
               "PAYMENT_STATUS_READ")


# ------------------------------------------------------------------ ingest
def _clean_train_no(v) -> str | None:
    """The raw 'Train No' cell is a malformed dict like {\"'::'00851'\"}."""
    if v is None:
        return None
    if isinstance(v, dict):
        v = next(iter(v.values()), None)
    s = str(v).strip().strip("'\":")
    digits = "".join(ch for ch in s if ch.isdigit())
    return digits.zfill(5) if digits else None


def _clean_time(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip().strip("'\"")
    # formats seen: '22H 50M 0S', '00:00:00'
    if "H" in s or "M" in s:
        parts = s.replace("H", ":").replace("M", ":").replace("S", "").split(":")
        try:
            h, m = int(parts[0]), int(parts[1])
            return f"{h:02d}:{m:02d}:00"
        except (ValueError, IndexError):
            return None
    return s if len(s) >= 5 else None


def normalize_trains(raw_path: str | Path = RAW_PATH) -> dict:
    """Parse the raw OGD-derived JSON into a clean catalogue.

    Returns {"trains": [...], "stations": {...}, "stats": {...}}.
    Missing values stay null; nothing is inferred.
    """
    raw = json.loads(Path(raw_path).read_text())
    by_train: dict[str, dict] = {}
    stations: dict[str, str] = {}
    malformed = 0

    for row in raw:
        tno = _clean_train_no(row.get("Train No"))
        if not tno:
            malformed += 1
            continue
        code = row.get("station Code")
        name = row.get("Station Name")
        if code and name:
            stations.setdefault(str(code).strip(), str(name).strip())

        tr = by_train.get(tno)
        if tr is None:
            tr = {
                "train_number": tno,
                "train_name": row.get("train Name"),
                "source_station_code": row.get("Source Station Code"),
                "source_station_name": row.get("source Station Name"),
                "destination_station_code": row.get("Destination station Code"),
                "destination_station_name": row.get("Destination Station Name"),
                "stops": [],
                "record_origin": "ogd_timetable_via_github_mirror_arunasank",
            }
            by_train[tno] = tr
        islno = row.get("islno")
        tr["stops"].append({
            "islno": islno if isinstance(islno, int) else None,
            "station_code": code,
            "station_name": name,
            "arrival_time": _clean_time(row.get("Arrival time")),
            "departure_time": _clean_time(row.get("Departure time")),
            "distance_km": row.get("Distance")
                if isinstance(row.get("Distance"), (int, float)) else None,
        })

    trains = sorted(by_train.values(), key=lambda t: t["train_number"])
    for t in trains:
        t["stops"].sort(key=lambda s: (s["islno"] is None, s["islno"] or 0))

    out = {
        "trains": trains,
        "stations": stations,
        "stats": {
            "raw_rows": len(raw),
            "unique_trains": len(trains),
            "unique_stations": len(stations),
            "malformed_rows_skipped": malformed,
            "source": "OGD Indian Railways Train Time Table via "
                      "github.com/arunasank/indian-railways (2016 snapshot)",
            "licence": "GODL-India (underlying OGD data); mirror repo "
                       "has no explicit licence file",
        },
    }
    # Only persist when normalizing the real raw snapshot; callers that
    # pass a custom raw_path (e.g. tests) get a pure in-memory result and
    # must not clobber data/processed/trains_normalized.json.
    if Path(raw_path) == RAW_PATH:
        PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
        PROCESSED_PATH.write_text(json.dumps(out, indent=1))
    return out


def load_catalogue(path: str | Path = PROCESSED_PATH) -> dict:
    return json.loads(Path(path).read_text())


# ------------------------------------------------------------------ events
@dataclass
class EventParams:
    """All workload-profile knobs (nothing hidden)."""
    n_events: int = 20000
    seed: int = 42
    mean_interarrival_ms: float = 100.0
    burst_prob: float = 0.05
    burst_size: tuple[int, int] = (1, 3)
    zipf_s: float = 0.9
    hot_frac: float = 0.4
    write_boost: float = 1.0   # scales BOOKING_WRITE/PERSISTENCE_WRITE
    num_pnr_records: int = 50000
    address_space: int = 1 << 30
    journey_date: str = "2026-12-15"

    @classmethod
    def for_scenario(cls, scenario: str, **overrides) -> "EventParams":
        if scenario not in PROFILE_PARAMS:
            raise ValueError(f"unknown scenario {scenario!r}")
        p = dict(PROFILE_PARAMS[scenario])
        p.pop("write_mix", None)   # read directly from PROFILE_PARAMS
        p.update(overrides)
        bs = p.pop("burst_size")
        return cls(burst_size=tuple(bs), **p)


def _zipf_cdf(n: int, s: float) -> list[float]:
    w = [1.0 / ((i + 1) ** s) for i in range(n)]
    tot = sum(w)
    cdf, acc = [], 0.0
    for x in w:
        acc += x / tot
        cdf.append(acc)
    cdf[-1] = 1.0
    return cdf


def _pick(cdf: list[float], rng: random.Random) -> int:
    r = rng.random()
    lo, hi = 0, len(cdf) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if cdf[mid] < r:
            lo = mid + 1
        else:
            hi = mid
    return lo


def generate_events(catalogue: dict, scenario: str,
                    params: EventParams | None = None) -> list[dict]:
    """Generate a deterministic synthetic booking-event trace."""
    params = params or EventParams.for_scenario(scenario)
    if params.n_events <= 0:
        raise ValueError("n_events must be > 0")
    rng = random.Random(params.seed)
    trains = catalogue["trains"]
    n_tr = len(trains)
    if n_tr == 0:
        raise ValueError("catalogue has no trains")

    cdf = _zipf_cdf(n_tr, params.zipf_s)
    hot_n = max(1, int(n_tr * params.hot_frac))

    # request-type weights: reads share the remainder after writes
    wm = PROFILE_PARAMS[scenario]["write_mix"]
    w_write = {k: v * params.write_boost for k, v in wm.items()}
    total_w = sum(w_write.values())
    read_total = max(0.0, 1.0 - total_w)
    weights = []
    for t in _READ_TYPES:
        weights.append((t, read_total / len(_READ_TYPES)))
    for t, w in w_write.items():
        weights.append((t, w))
    types = [t for t, _ in weights]
    wts = [w for _, w in weights]

    events: list[dict] = []
    t_ms = 0.0
    seq = 0
    pnr_counter = rng.randrange(1, 10**6)
    base_date = params.journey_date
    id_prefix = f"{scenario[:1].upper()}EV{params.seed:04d}"

    def _eid() -> str:
        nonlocal seq
        seq += 1
        return f"{id_prefix}-{seq:08d}"

    for i in range(params.n_events):
        # inter-arrival: exponential-ish + bursts for peak
        mean = params.mean_interarrival_ms
        dt = rng.expovariate(1.0 / mean) if mean > 0 else 0.0
        t_ms += dt
        rtype = rng.choices(types, weights=wts, k=1)[0]

        # hot-train skew
        if rng.random() < params.hot_frac:
            ti = rng.randrange(hot_n)
        else:
            ti = _pick(cdf, rng)
        tr = trains[ti]

        needs_pnr = rtype in ("PNR_STATUS_LOOKUP", "BOOKING_WRITE",
                              "PAYMENT_STATUS_READ")
        pnr = None
        if needs_pnr:
            pnr_counter += 1
            pnr = f"SIMPNR{pnr_counter % 10**9:09d}"

        cls = rng.choice(TRAVEL_CLASSES)
        seat_seg = None
        if rtype in ("SEAT_MAP_READ", "AVAILABILITY_CHECK", "BOOKING_WRITE"):
            seat_seg = f"coach{rng.randrange(1, 13)}-berth{rng.randrange(1, 72)}"

        fare = None
        if rtype in ("FARE_CALCULATION", "REFUND_CALCULATION",
                     "BOOKING_WRITE"):
            base = round(rng.uniform(120.0, 4200.0), 2)
            fare = {"base_fare_inr": base,
                    "gst_percent": 5.0,
                    "tatkal": rtype == "BOOKING_WRITE" and rng.random() < 0.3,
                    "class": cls}

        src = tr.get("source_station_code") or "----"
        dst = tr.get("destination_station_code") or "----"
        # locality group = route signature -> same trains share groups
        lg = f"{src}-{dst}"

        ev = {
            "event_id": _eid(),
            "timestamp_offset_ms": round(t_ms, 3),
            "scenario": scenario,
            "request_type": rtype,
            "synthetic_pnr": pnr,
            "train_number": tr["train_number"],
            "train_name": tr.get("train_name"),
            "source_station_code": src,
            "destination_station_code": dst,
            "journey_date": base_date,
            "travel_class": cls,
            "seat_map_segment": seat_seg,
            "fare_components": fare,
            "read_or_write": "write" if rtype in ("BOOKING_WRITE",
                                                  "PERSISTENCE_WRITE")
                             else "read",
            "memory_address": None,   # filled by events_to_trace
            "logical_object": None,
            "locality_group": lg,
            "record_origin": "synthetic_event",
            "generator_seed": params.seed,
        }
        events.append(ev)

        # burst companions: clone-ish extra events at ~same timestamp,
        # with strictly increasing offsets so timestamps stay monotonic
        if rng.random() < params.burst_prob:
            bsz = rng.randint(*params.burst_size)
            room = params.n_events - len(events)
            for j in range(min(bsz, room)):
                comp = dict(ev)
                comp["event_id"] = _eid()
                comp["timestamp_offset_ms"] = round(t_ms + 0.05 * (j + 1), 3)
                events.append(comp)
            # keep timestamps monotonic for the next main event
            t_ms += 0.05 * min(bsz, room) + 0.5

    return events[: params.n_events]


# ------------------------------------------------------- events -> memory
def _train_index(catalogue: dict) -> dict[str, int]:
    return {t["train_number"]: i for i, t in enumerate(catalogue["trains"])}


def events_to_trace(events: list[dict], catalogue: dict,
                    wc: WorkloadConfig | None = None) -> list[MemoryAccess]:
    """Convert booking events into MemoryAccess objects for the sim.

    Deterministic mapping: each event produces the same *kind* of memory
    reference the original workload.py produced for that request type.
    """
    n_tr = len(catalogue["trains"])
    wc = wc or WorkloadConfig(
        num_trains=n_tr, hot_trains=min(5, n_tr),
        num_pnr_records=50000, profile="peak", seed=1)
    regions = RegionMap.build(wc)
    tidx = _train_index(catalogue)
    rng = random.Random(wc.seed)
    trace: list[MemoryAccess] = []

    for ev in events:
        rtype = ev["request_type"]
        region, op = _REGION_OP[rtype]
        rid = int(ev["event_id"].rsplit("-", 1)[-1])
        addr = None
        if region == "train":
            ti = tidx.get(ev["train_number"], 0)
            addr = regions.train_base + ti * TRAIN_STRIDE + rng.randrange(64)
        elif region == "seat":
            ti = tidx.get(ev["train_number"], 0)
            seat_base = regions.seat_base + ti * 4096
            addr = seat_base + rng.randrange(0, 4096, 64)
        elif region == "pnr":
            pnr = ev.get("synthetic_pnr") or "SIMPNR000000001"
            pi = int(pnr[-9:]) % wc.num_pnr_records
            addr = regions.pnr_base + pi * 128 + rng.randrange(32)
        elif region == "fare":
            addr = regions.fare_base + rng.randrange(0, FARE_TABLE_SIZE, 32)
        else:  # disk
            span = regions.disk_end - regions.disk_base
            addr = regions.disk_base + rng.randrange(0, span, DISK_STRIDE)

        ev["memory_address"] = addr
        ev["logical_object"] = f"{region}:{ev['train_number']}"
        trace.append(MemoryAccess(addr, op, _kind_for(rtype), rid))
        # booking writes also touch the PNR record (like workload.py)
        if rtype == "BOOKING_WRITE":
            pnr = ev.get("synthetic_pnr") or "SIMPNR000000001"
            pi = int(pnr[-9:]) % wc.num_pnr_records
            trace.append(MemoryAccess(
                regions.pnr_base + pi * 128 + rng.randrange(32),
                Op.WRITE, RequestKind.BOOKING, rid))
    return trace


def _kind_for(rtype: str) -> RequestKind:
    return {
        "TRAIN_SEARCH": RequestKind.TRAIN_SEARCH,
        "ROUTE_LOOKUP": RequestKind.TRAIN_SEARCH,
        "SEAT_MAP_READ": RequestKind.SEAT_MAP,
        "AVAILABILITY_CHECK": RequestKind.SEAT_MAP,
        "PNR_STATUS_LOOKUP": RequestKind.PNR_QUERY,
        "BOOKING_WRITE": RequestKind.BOOKING,
        "FARE_CALCULATION": RequestKind.FEE_CALC,
        "REFUND_CALCULATION": RequestKind.FEE_CALC,
        "PAYMENT_STATUS_READ": RequestKind.FEE_CALC,
        "PERSISTENCE_WRITE": RequestKind.STORAGE,
    }[rtype]


# ------------------------------------------------------------- validation
def validate_events(events: list[dict], catalogue: dict) -> list[str]:
    """Return a list of validation issues (empty = clean)."""
    issues: list[str] = []
    known_trains = {t["train_number"] for t in catalogue["trains"]}
    ids = set()
    last_ts = -1.0
    type_counts: dict[str, int] = {}

    for i, ev in enumerate(events):
        eid = ev.get("event_id")
        if not eid:
            issues.append(f"[{i}] missing event_id")
        elif eid in ids:
            issues.append(f"[{i}] duplicate event_id {eid}")
        ids.add(eid)

        if ev.get("scenario") not in ("normal", "peak"):
            issues.append(f"[{i}] bad scenario {ev.get('scenario')!r}")
        if ev.get("request_type") not in EVENT_TYPES:
            issues.append(f"[{i}] bad request_type {ev.get('request_type')!r}")
        if ev.get("record_origin") != "synthetic_event":
            issues.append(f"[{i}] record_origin={ev.get('record_origin')!r}")

        tn = ev.get("train_number")
        if tn not in known_trains:
            issues.append(f"[{i}] train_number {tn} not in catalogue")

        pnr = ev.get("synthetic_pnr")
        if pnr is not None and not pnr.startswith("SIMPNR"):
            issues.append(f"[{i}] non-synthetic PNR {pnr!r}")
        # NOTE: the same synthetic PNR may legitimately be looked up
        # repeatedly ("repeated PNR enquiries" is a required workload
        # behaviour), so uniqueness is NOT enforced on pnr values.

        ts = ev.get("timestamp_offset_ms")
        if ts is None or ts < last_ts:
            issues.append(f"[{i}] non-monotonic timestamp {ts}")
        last_ts = ts if ts is not None else last_ts

        for bad in ("passenger_name", "phone", "email", "payment_card"):
            if bad in ev:
                issues.append(f"[{i}] forbidden field {bad!r}")
        type_counts[ev.get("request_type")] = \
            type_counts.get(ev.get("request_type"), 0) + 1

    missing_types = [t for t in EVENT_TYPES
                     if t not in ("BOOKING_WRITE", "PERSISTENCE_WRITE")
                     and type_counts.get(t, 0) == 0]
    # booking/persistence may legitimately be absent in tiny traces;
    # only flag read types as hard misses
    if missing_types:
        issues.append(f"read request types absent: {missing_types}")
    return issues


def summarize_events(events: list[dict]) -> dict:
    """Profile summary for the dataset README / report."""
    n = len(events)
    types = {}
    writes = 0
    hot: dict[str, int] = {}
    ts = []
    for ev in events:
        types[ev["request_type"]] = types.get(ev["request_type"], 0) + 1
        if ev["read_or_write"] == "write":
            writes += 1
        hot[ev["train_number"]] = hot.get(ev["train_number"], 0) + 1
        ts.append(ev["timestamp_offset_ms"])
    top = sorted(hot.items(), key=lambda kv: -kv[1])[:5]
    span = (max(ts) - min(ts)) / 1000.0 if ts else 0.0
    return {
        "event_count": n,
        "event_mix": {k: round(v / n, 4) for k, v in sorted(types.items())},
        "request_rate_per_s": round(n / span, 2) if span > 0 else None,
        "time_span_s": round(span, 3),
        "read_write_ratio": round((n - writes) / writes, 3) if writes else None,
        "unique_trains_touched": len(hot),
        "top5_hot_trains": [{"train_number": t, "events": c}
                            for t, c in top],
        "hot_train_concentration": round(
            sum(c for _, c in top) / n, 4) if n else 0.0,
    }


# ------------------------------------------------------------------ output
def write_events(events: list[dict], scenario: str,
                 out_dir: str | Path = DATA_DIR / "workloads") -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    jsonl = out / f"{scenario}_bookings.jsonl"
    csvp = out / f"{scenario}_bookings.csv"
    with jsonl.open("w") as f:
        for ev in events:
            f.write(json.dumps(ev) + "\n")
    if events:
        keys = list(events[0].keys())
        with csvp.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for ev in events:
                w.writerow({k: (json.dumps(v) if isinstance(v, (dict, list))
                                else v) for k, v in ev.items()})
    return {"jsonl": jsonl, "csv": csvp}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(catalogue: dict, raw_path: str | Path = RAW_PATH,
                   retrieved: str | None = None) -> dict:
    retrieved = retrieved or datetime.now(timezone.utc).isoformat()
    stats = catalogue.get("stats", {})
    return {
        "dataset_name": "Indian Railways Train Time Table (OGD) + "
                        "synthetic booking events",
        "publisher": "Ministry of Railways, Government of India "
                     "(via OGD platform / GitHub mirror)",
        "source_url": "https://data.gov.in/catalog/"
                      "indian-railways-train-time-table",
        "mirror_url": "https://github.com/arunasank/indian-railways",
        "resource_used": "data/trains.json (train-wise stops, times, "
                         "distances, source/destination)",
        "retrieved_at_utc": retrieved,
        "licence": "GODL-India for underlying OGD data; GitHub mirror "
                   "repository carries no explicit licence file",
        "terms_statement": "Public government open data; used as "
                           "reference catalogue only. No live service "
                           "was accessed.",
        "raw_snapshot": {
            "path": str(raw_path),
            "sha256": sha256_file(raw_path),
        },
        "processed": {
            "path": str(PROCESSED_PATH),
            "unique_trains": stats.get("unique_trains"),
            "unique_stations": stats.get("unique_stations"),
            "raw_rows": stats.get("raw_rows"),
            "malformed_rows_skipped": stats.get("malformed_rows_skipped"),
        },
        "schema_version": "booking_event/v1",
        "generated_fields": "All booking events are synthetic "
                            "(record_origin=synthetic_event); PNRs are "
                            "SIMPNR* opaque IDs; no passenger data.",
        "limitations": [
            "Timetable snapshot is from ~2016; schedules may be stale.",
            "Mirror repo has no licence file; attribution required.",
            "Trains/stations are reference data only -- events are "
            "synthetic and NOT actual bookings or IRCTC transactions.",
            "Some raw rows have malformed fields; skipped rows are "
            "counted in stats.malformed_rows_skipped.",
        ],
    }
