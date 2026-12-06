"""Tests for the dataset pipeline (coa_sim/dataset.py)."""

import json
import tempfile
import unittest
from pathlib import Path

from coa_sim import dataset as ds
from coa_sim.workload import MemoryAccess, Op


def _tiny_catalogue():
    return {
        "trains": [
            {"train_number": "00001", "train_name": "TEST EXPRESS",
             "source_station_code": "SRC", "destination_station_code": "DST",
             "stops": []},
            {"train_number": "00002", "train_name": "OTHER MAIL",
             "source_station_code": "AAA", "destination_station_code": "BBB",
             "stops": []},
        ],
        "stations": {"SRC": "Source", "DST": "Dest"},
        "stats": {},
    }


class TestNormalize(unittest.TestCase):
    def test_clean_train_no(self):
        self.assertEqual(ds._clean_train_no({"':'00851'"}), "00851")
        self.assertEqual(ds._clean_train_no("12345"), "12345")
        self.assertIsNone(ds._clean_train_no(None))
        self.assertIsNone(ds._clean_train_no({"x": "abc"}))

    def test_normalize_groups_by_train(self):
        raw = [
            {"Train No": {"raw": "00001"}, "train Name": "T ONE",
             "islno": 1, "station Code": "A", "Station Name": "Alpha",
             "Arrival time": "'00:00:00'", "Departure time": "'00:10:00'",
             "Distance": 0, "Source Station Code": "A",
             "source Station Name": "Alpha",
             "Destination station Code": "B",
             "Destination Station Name": "Beta"},
            {"Train No": {"raw": "00001"}, "train Name": "T ONE",
             "islno": 2, "station Code": "B", "Station Name": "Beta",
             "Arrival time": "'02:00:00'", "Departure time": "'02:05:00'",
             "Distance": 100, "Source Station Code": "A",
             "source Station Name": "Alpha",
             "Destination station Code": "B",
             "Destination Station Name": "Beta"},
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "raw.json"
            p.write_text(json.dumps(raw))
            out = ds.normalize_trains(p)
        self.assertEqual(out["stats"]["unique_trains"], 1)
        self.assertEqual(len(out["trains"][0]["stops"]), 2)
        self.assertEqual(out["stations"]["A"], "Alpha")


class TestGenerateEvents(unittest.TestCase):
    def setUp(self):
        self.cat = _tiny_catalogue()

    def test_deterministic(self):
        p = ds.EventParams.for_scenario("peak", n_events=500, seed=9)
        e1 = ds.generate_events(self.cat, "peak", p)
        e2 = ds.generate_events(self.cat, "peak", p)
        self.assertEqual(e1, e2)

    def test_schema_and_monotonic(self):
        p = ds.EventParams.for_scenario("peak", n_events=1000, seed=3)
        events = ds.generate_events(self.cat, "peak", p)
        ids = [e["event_id"] for e in events]
        self.assertEqual(len(ids), len(set(ids)))
        ts = [e["timestamp_offset_ms"] for e in events]
        self.assertEqual(ts, sorted(ts))
        self.assertTrue(all(e["scenario"] == "peak" for e in events))
        self.assertTrue(all(e["record_origin"] == "synthetic_event"
                            for e in events))
        self.assertTrue(all(e["request_type"] in ds.EVENT_TYPES
                            for e in events))

    def test_pnr_format_synthetic(self):
        p = ds.EventParams.for_scenario("peak", n_events=2000, seed=5)
        events = ds.generate_events(self.cat, "peak", p)
        pnrs = [e["synthetic_pnr"] for e in events
                if e["synthetic_pnr"]]
        self.assertTrue(pnrs)
        self.assertTrue(all(x.startswith("SIMPNR") for x in pnrs))

    def test_validate_clean(self):
        p = ds.EventParams.for_scenario("normal", n_events=1000, seed=11)
        events = ds.generate_events(self.cat, "normal", p)
        issues = ds.validate_events(events, self.cat)
        self.assertEqual(issues, [])

    def test_peak_faster_than_normal(self):
        pn = ds.EventParams.for_scenario("normal", n_events=3000, seed=1)
        pp = ds.EventParams.for_scenario("peak", n_events=3000, seed=1)
        en = ds.generate_events(self.cat, "normal", pn)
        ep = ds.generate_events(self.cat, "peak", pp)
        sn = ds.summarize_events(en)
        sp = ds.summarize_events(ep)
        self.assertGreater(sp["request_rate_per_s"],
                           sn["request_rate_per_s"])

    def test_forbidden_fields_absent(self):
        p = ds.EventParams.for_scenario("peak", n_events=500, seed=2)
        events = ds.generate_events(self.cat, "peak", p)
        for ev in events:
            for bad in ("passenger_name", "phone", "email"):
                self.assertNotIn(bad, ev)


class TestEventsToTrace(unittest.TestCase):
    def test_produces_valid_accesses(self):
        cat = _tiny_catalogue()
        p = ds.EventParams.for_scenario("peak", n_events=500, seed=4)
        events = ds.generate_events(cat, "peak", p)
        ds.events_to_trace(events, cat)
        for ev in events:
            self.assertIsNotNone(ev["memory_address"])
            self.assertGreaterEqual(ev["memory_address"], 0)
        self.assertTrue(all(e["logical_object"] for e in events))

    def test_trace_is_memory_access(self):
        cat = _tiny_catalogue()
        p = ds.EventParams.for_scenario("normal", n_events=100, seed=6)
        events = ds.generate_events(cat, "normal", p)
        trace = ds.events_to_trace(events, cat)
        self.assertTrue(all(isinstance(a, MemoryAccess) for a in trace))
        self.assertTrue(all(isinstance(a.op, Op) for a in trace))


if __name__ == "__main__":
    unittest.main()
