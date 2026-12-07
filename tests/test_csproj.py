"""Structural tests for generated CircuitVerse .csproj files."""

import json
import unittest
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent / "docs" / "circuitverse" / "projects"


class TestCsproj(unittest.TestCase):
    def _load(self, name):
        return json.loads((PROJ / name).read_text())

    def test_files_exist_and_parse(self):
        for n in ("tag_comparator.csproj", "fp_adder_block.csproj",
                  "dma_controller.csproj"):
            d = self._load(n)
            self.assertIn("scopes", d)
            self.assertTrue(d["scopes"])

    def test_structure_consistent(self):
        for n in ("tag_comparator.csproj", "fp_adder_block.csproj",
                  "dma_controller.csproj"):
            sc = self._load(n)["scopes"][0]
            nodes = sc["allNodes"]
            # pin references valid
            for k, v in sc.items():
                if (isinstance(v, list) and v and isinstance(v[0], dict)
                        and "objectType" in v[0]):
                    for e in v:
                        for pn, idx in e["customData"]["nodes"].items():
                            idxs = idx if isinstance(idx, list) else [idx]
                            for i in idxs:
                                self.assertIsNotNone(i)
                                self.assertLess(i, len(nodes))
            # symmetric connections
            for i, nd in enumerate(nodes):
                for c in nd["connections"]:
                    self.assertIn(i, nodes[c]["connections"],
                                  f"{n}: node {i}->{c} asymmetric")
            # scope.nodes == type-2 wire nodes
            type2 = {i for i, nd in enumerate(nodes) if nd["type"] == 2}
            self.assertEqual(set(sc["nodes"]), type2)

    def test_tag_comparator_has_required_elements(self):
        sc = self._load("tag_comparator.csproj")["scopes"][0]
        self.assertEqual(len(sc.get("XnorGate", [])), 4)
        self.assertTrue(sc.get("NotGate"))
        labels = [e.get("label") for e in sc.get("Input", [])]
        self.assertIn("VALID", labels)


if __name__ == "__main__":
    unittest.main()
