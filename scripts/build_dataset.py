#!/usr/bin/env python3
"""Build the railway reference catalogue + normal/peak booking workloads.

Usage (from repo root):
    .venv/bin/python scripts/build_dataset.py [--events 20000] [--seed 42]

Steps: normalize raw OGD-derived JSON -> generate normal & peak event
traces -> validate -> write JSONL+CSV -> profile summaries -> manifest.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from coa_sim import dataset as ds  # noqa: E402
from coa_sim.config import WorkloadConfig  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pnrs", type=int, default=50000)
    args = ap.parse_args()

    print("== 1. normalize catalogue ==")
    if not ds.RAW_PATH.exists():
        print(f"missing raw snapshot: {ds.RAW_PATH}")
        return 1
    cat = ds.normalize_trains()
    print(f"  trains={cat['stats']['unique_trains']} "
          f"stations={cat['stats']['unique_stations']} "
          f"malformed_skipped={cat['stats']['malformed_rows_skipped']}")

    wc = WorkloadConfig(num_trains=len(cat["trains"]),
                        num_pnr_records=args.pnrs, profile="peak",
                        seed=args.seed)

    summaries = {}
    for scenario in ("normal", "peak"):
        print(f"== 2. generate {scenario} events ==")
        params = ds.EventParams.for_scenario(
            scenario, n_events=args.events, seed=args.seed,
            num_pnr_records=args.pnrs)
        events = ds.generate_events(cat, scenario, params)
        # fill deterministic memory addresses (also persisted)
        ds.events_to_trace(events, cat, wc)
        issues = ds.validate_events(events, cat)
        paths = ds.write_events(events, scenario)
        summ = ds.summarize_events(events)
        summ["validation_issues"] = len(issues)
        summ["validation_issue_sample"] = issues[:10]
        summaries[scenario] = summ
        print(f"  events={len(events)} issues={len(issues)}")
        print(f"  rate={summ['request_rate_per_s']}/s "
              f"span={summ['time_span_s']}s "
              f"rw={summ['read_write_ratio']} "
              f"hot5={summ['hot_train_concentration']}")
        for p in paths.values():
            print(f"  wrote {p}")
        if issues:
            print("  FIRST ISSUES:")
            for s in issues[:10]:
                print("   ", s)

    print("== 3. manifest ==")
    manifest = ds.build_manifest(cat)
    manifest["workloads"] = {
        s: {"events": summaries[s]["event_count"],
            "seed": args.seed,
            "params": {k: (list(v) if isinstance(v, tuple) else v)
                       for k, v in ds.PROFILE_PARAMS[s].items()}}
        for s in summaries}
    mpath = ds.DATA_DIR / "source_manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2))
    (ds.DATA_DIR / "workload_summaries.json").write_text(
        json.dumps(summaries, indent=2))
    print(f"  wrote {mpath}")
    print("done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
