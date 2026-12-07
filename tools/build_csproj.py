#!/usr/bin/env python3
"""Generate CircuitVerse .csproj files for the three required demos.

Format reverse-engineered from CircuitVerse/CircuitVerse db/examples
(fullAdder.json) and cv-frontend source (src/modules, src/sequential):

* scope.allNodes  : every pin endpoint + wire junction.
    type 0 = element input pin, type 1 = element output pin,
    type 2 = wire junction (listed in scope.nodes).
* element.customData.nodes maps pin names -> allNodes indices.
* Every connection goes through a type-2 wire node; connections are
  symmetric (wire lists member pins, pins list the wire).

Circuits produced (saved under docs/circuitverse/projects/):
  1. tag_comparator.csproj  -- 4-bit tag + valid -> HIT/MISS
  2. fp_adder_block.csproj  -- labelled IEEE-754-style FP adder datapath
  3. dma_controller.csproj  -- 2-bit FSM DMA control block

NOTE: .csproj files are best-effort authoring; ALWAYS open each in
circuitverse.org, run the documented test vectors, and re-save from
the editor before citing a share URL.
"""

from __future__ import annotations

import json
import random
import string
from pathlib import Path

OUT_DIR = (Path(__file__).resolve().parent.parent
           / "docs" / "circuitverse" / "projects")


def _rid(n: int = 20) -> str:
    return "".join(random.choices(string.ascii_letters + string.digits,
                                  k=n))


# ------------------------------------------------------------------ builder
class Scope:
    """One CircuitVerse circuit (scope)."""

    def __init__(self, name: str):
        self.name = name
        self.allNodes: list[dict] = []
        self.elements: dict[str, list[dict]] = {}
        self.wire_nodes: list[int] = []
        # Junction nodes must NOT share x or y coordinates: aligned
        # type-2 nodes get merged by CircuitVerse's wire convergence,
        # shorting unrelated nets. A global diagonal lattice guarantees
        # every junction has a unique row and column.
        self._jcount = 0

    def _node(self, x, y, ntype, bw=1):
        idx = len(self.allNodes)
        self.allNodes.append({"x": x, "y": y, "type": ntype,
                              "bitWidth": bw, "label": "",
                              "connections": []})
        return idx

    def pin(self, dx, dy, ptype, bw=1):
        return self._node(dx, dy, ptype, bw)

    def wire(self, pin_indices, x, y):
        """Join pins into one net via a type-2 junction node.

        The junction is placed on a global diagonal lattice so that no
        two junctions share an x or y coordinate (aligned junctions are
        merged by CircuitVerse, shorting nets). `x`,`y` are ignored for
        placement but kept for call-site readability.
        """
        pin_indices = [p for p in pin_indices if p is not None]
        if len(pin_indices) < 2:
            return pin_indices[0] if pin_indices else None
        k = self._jcount
        self._jcount += 1
        w = self._node(2500 + k * 37, 2500 + k * 53, 2, 1)
        self.allNodes[w]["connections"] = list(pin_indices)
        for p in pin_indices:
            self.allNodes[p]["connections"].append(w)
        self.wire_nodes.append(w)
        return w

    def connect(self, a, b, x=0, y=0):
        return self.wire([a, b], x, y)

    def elem(self, etype, x, y, direction, params, nodes,
             delay=100, label=""):
        self.elements.setdefault(etype, []).append({
            "x": x, "y": y, "objectType": etype, "label": label,
            "direction": direction, "labelDirection": direction,
            "propagationDelay": delay,
            "customData": {"constructorParamaters": params,
                           "nodes": nodes},
        })

    # -- primitive elements ------------------------------------------------
    def input(self, x, y, label, bw=1):
        p = self.pin(10 * bw, 0, 1, bw)
        self.elem("Input", x, y, "RIGHT",
                  ["RIGHT", bw, {"x": 0, "y": 20, "id": _rid()}],
                  {"output1": p}, delay=0, label=label)
        return p

    def output(self, x, y, label, bw=1):
        p = self.pin(10 * bw, 0, 0, bw)
        self.elem("Output", x, y, "LEFT",
                  ["LEFT", bw, {"x": 0, "y": 20, "id": _rid()}],
                  {"inp1": p}, delay=0, label=label)
        return p

    def constant(self, x, y, value: str):
        bw = len(value)
        p = self.pin(10 * bw, 0, 1, bw)
        self.elem("ConstantVal", x, y, "RIGHT", ["RIGHT", bw, value],
                  {"output1": p}, delay=0)
        return p

    def text(self, x, y, label, size=14):
        self.elem("Text", x, y, "RIGHT", [label, size], {}, delay=0)

    # -- gate factory --------------------------------------------------------
    def gate(self, gtype, x, y, in_pins, bw=1):
        n_in = len(in_pins)
        offs = self._gate_offsets(gtype, n_in, bw)
        pin_nodes = {}
        for name, dx, dy, ptype, pbw in offs:
            pin_nodes[name] = self.pin(dx, dy, ptype, pbw)
        in_names = self._gate_input_names(gtype, n_in)
        if gtype in ("NotGate", "TwoComplement"):
            nodes_map = {"inp1": pin_nodes["inp1"],
                         "output1": pin_nodes["output1"]}
        else:
            # cv-frontend saves multi-input gates as nodes.inp = [ids]
            nodes_map = {"inp": [pin_nodes[f"inp{i}"]
                                 for i in range(n_in)],
                         "output1": pin_nodes["output1"]}
        self.elem(gtype, x, y, "RIGHT",
                  self._gate_params(gtype, n_in, bw), nodes_map)
        for i, pname in enumerate(in_names):
            if i < len(in_pins) and in_pins[i] is not None:
                self.connect(in_pins[i], pin_nodes[pname],
                             x - 30, y + (i - n_in / 2) * 20)
        return pin_nodes["output1"]

    @staticmethod
    def _gate_offsets(gtype, n_in, bw):
        offs = []
        if gtype in ("AndGate", "OrGate", "NandGate", "NorGate"):
            xin, xout = -10, 20
            ys = _spread(n_in, 10)
            for i in range(n_in):
                offs.append((f"inp{i}", xin, ys[i], 0, 1))
            offs.append(("output1", xout, 0, 1, 1))
        elif gtype in ("XorGate", "XnorGate"):
            xin = -20
            xout = 30 if gtype == "XnorGate" else 20
            ys = _spread(n_in, 10)
            for i in range(n_in):
                offs.append((f"inp{i}", xin, ys[i], 0, 1))
            offs.append(("output1", xout, 0, 1, 1))
        elif gtype == "NotGate":
            offs = [("inp1", -10, 0, 0, bw), ("output1", 20, 0, 1, bw)]
        elif gtype == "TwoComplement":
            offs = [("inp1", -10, 0, 0, bw), ("output1", 20, 0, 1, bw)]
        else:
            raise ValueError(gtype)
        return offs

    @staticmethod
    def _gate_input_names(gtype, n_in):
        if gtype in ("NotGate", "TwoComplement"):
            return ["inp1"]
        return [f"inp{i}" for i in range(n_in)]

    @staticmethod
    def _gate_params(gtype, n_in, bw):
        if gtype in ("NotGate", "TwoComplement"):
            return ["RIGHT", bw]
        return ["RIGHT", n_in, bw]

    # -- composite elements ---------------------------------------------------
    def adder(self, x, y, bw, a, b, cin=None):
        pins = {
            "inpA": self.pin(-20, -10, 0, bw),
            "inpB": self.pin(-20, 0, 0, bw),
            "carryIn": self.pin(-20, 10, 0, 1),
            "sum": self.pin(20, 0, 1, bw),
            "carryOut": self.pin(20, 10, 1, 1),
        }
        self.elem("Adder", x, y, "RIGHT", ["RIGHT", bw], pins)
        self.connect(a, pins["inpA"], x - 40, y - 10)
        self.connect(b, pins["inpB"], x - 40, y)
        if cin is not None:
            self.connect(cin, pins["carryIn"], x - 40, y + 10)
        return pins["sum"], pins["carryOut"]

    def clock(self, x, y):
        p = self.pin(10, 0, 1, 1)
        self.elem("Clock", x, y, "RIGHT", ["RIGHT"], {"output1": p},
                  delay=0)
        return p

    def dff(self, x, y, bw):
        pins = {
            "clockInp": self.pin(-20, 10, 0, 1),
            "dInp": self.pin(-20, -10, 0, bw),
            "qOutput": self.pin(20, -10, 1, bw),
            "qInvOutput": self.pin(20, 10, 1, bw),
            "reset": self.pin(10, 20, 0, 1),
            "preset": self.pin(0, 20, 0, bw),
            "en": self.pin(-10, 20, 0, 1),
        }
        self.elem("DflipFlop", x, y, "RIGHT", ["RIGHT", bw], pins)
        return pins

    def sop(self, x, y, cubes, inputs: dict[str, int]):
        """OR of AND-terms. cubes: list of dicts {input_name: phase_bool};
        unlisted inputs are don't-care."""
        not_cache: dict[str, int] = {}
        and_outs = []
        for k, cube in enumerate(cubes):
            lits = []
            for name, phase in cube.items():
                if phase:
                    lits.append(inputs[name])
                else:
                    if name not in not_cache:
                        not_cache[name] = self.gate(
                            "NotGate", x - 160, y - 120 +
                            40 * len(not_cache), [inputs[name]])
                    lits.append(not_cache[name])
            if not lits:
                continue
            if len(lits) == 1:
                and_outs.append(lits[0])
            else:
                and_outs.append(self.gate(
                    "AndGate", x - 60, y - 80 + 40 * k, lits))
        if not and_outs:
            return self.constant(x - 60, y + 40, "0")
        if len(and_outs) == 1:
            return and_outs[0]
        return self.gate("OrGate", x, y, and_outs)

    def to_project(self, title, desc=""):
        scope = {
            "layout": {"width": 100, "height": 50, "title_x": 50,
                       "title_y": 13, "titleEnabled": True},
            "verilogMetadata": {},
            "allNodes": self.allNodes,
            "id": random.randint(10**10, 10**11 - 1),
            "name": self.name,
            "restrictedCircuitElementsUsed": [],
            "nodes": self.wire_nodes,
        }
        for k, v in self.elements.items():
            scope[k] = v
        # Import validator requires these top-level keys in this order:
        # name,timePeriod,clockEnabled,projectId,focussedCircuit,
        # orderedTabs,scopes  (cv-frontend src/file/Open.js)
        return {
            "name": title,
            "timePeriod": 500,
            "clockEnabled": True,
            "projectId": _rid(20),
            "focussedCircuit": scope["id"],
            "orderedTabs": [scope["id"]],
            "scopes": [scope],
        }


def _spread(n, step):
    """Evenly spaced pin y-offsets centred on 0."""
    if n == 1:
        return [0]
    return [int(round((i - (n - 1) / 2) * step)) for i in range(n)]


# ============================================================== circuit 1
def build_tag_comparator() -> dict:
    """HIT = AND4(XNOR(req[i],tag[i])) AND VALID ; MISS = NOT HIT."""
    s = Scope("Tag Comparator")
    s.text(40, -60, "CACHE TAG COMPARATOR -- 4-bit tag + VALID", 16)

    req = [s.input(60, 40 + i * 50, f"REQ{i}") for i in range(4)]
    tag = [s.input(60, 320 + i * 50, f"TAG{i}") for i in range(4)]
    valid = s.input(60, 560, "VALID")

    eq = []
    for i in range(4):
        y = (40 + i * 50 + 320 + i * 50) // 2
        eq.append(s.gate("XnorGate", 240, y, [req[i], tag[i]]))

    eqall = s.gate("AndGate", 420, 300, eq)
    hit = s.gate("AndGate", 580, 300, [eqall, valid])
    miss = s.gate("NotGate", 720, 300, [hit])

    hit_o = s.output(880, 270, "HIT")
    miss_o = s.output(880, 350, "MISS")
    s.connect(hit, hit_o, 800, 280)
    s.connect(miss, miss_o, 800, 340)
    return s.to_project("COA-PBL Cache Tag Comparator")


# ============================================================== circuit 2
def build_fp_adder() -> dict:
    """Educational IEEE-754-style adder.

    REAL: exponent subtractor (NOT8 + ADD8 + Cin=1), significand ADD8,
    sign XOR. CONCEPTUAL (Text-labelled): alignment shifter,
    normalization, rounding.
    """
    s = Scope("FP Adder (educational)")
    s.text(40, -60, "FP ADDER -- educational 8-bit exp / 8-bit frac "
           "model (NOT full IEEE-754)", 14)

    a_s = s.input(60, 60, "A_SIGN", 1)
    a_e = s.input(60, 140, "A_EXP[7:0]", 8)
    a_f = s.input(60, 240, "A_FRAC[7:0]", 8)
    b_s = s.input(60, 380, "B_SIGN", 1)
    b_e = s.input(60, 460, "B_EXP[7:0]", 8)
    b_f = s.input(60, 560, "B_FRAC[7:0]", 8)

    s.text(300, 60, "STAGE 1: compare exponents", 13)
    s.text(560, 60, "STAGE 2: align significands "
           "(barrel shifter -- conceptual)", 13)
    s.text(880, 60, "STAGE 3-5: add / normalize / round "
           "(conceptual)", 13)

    # ~B_EXP (8-bit NOT)
    pins = {"inp1": s.pin(-10, 0, 0, 8), "output1": s.pin(20, 0, 1, 8)}
    s.elem("NotGate", 320, 430, "RIGHT", ["RIGHT", 8], pins)
    s.connect(b_e, pins["inp1"], 280, 430)
    b_e_neg = pins["output1"]

    one = s.constant(260, 500, "1")
    exp_diff, _ = s.adder(500, 430, 8, a_e, b_e_neg, cin=one)

    zero = s.constant(600, 500, "0")
    frac_sum, frac_cout = s.adder(760, 430, 8, a_f, b_f, cin=zero)

    sign = s.gate("XorGate", 760, 330, [a_s, b_s])

    o1 = s.output(1020, 380, "EXP_DIFF", 8)
    o2 = s.output(1020, 450, "FRAC_SUM", 8)
    o3 = s.output(1020, 520, "SIGN")
    o4 = s.output(1020, 590, "CARRY")
    for sig, outp in ((exp_diff, o1), (frac_sum, o2), (sign, o3),
                      (frac_cout, o4)):
        s.connect(sig, outp, 950, 450)

    s.text(300, 660, "Stages 2/4/5 (alignment shifter, normalization, "
           "round-to-nearest-even) are CONCEPTUAL only. Real binary32 "
           "arithmetic is in coa_sim/fee.py.", 12)
    return s.to_project("COA-PBL FP Adder (block-level)")


# ============================================================== circuit 3
def build_dma_controller() -> dict:
    """2-bit FSM: 00 IDLE, 01 REQUEST, 10 TRANSFER, 11 DONE.

    Inputs : START, READY, TDONE, RESET, BURST (mode, informational)
    Outputs: BUS_REQUEST, TRANSFER_ACTIVE, DONE, BUSY
    """
    s = Scope("DMA Controller FSM")
    s.text(40, -60, "DMA CONTROLLER -- simplified FSM "
           "(burst / cycle-steal via MODE_BURST)", 14)

    ck = s.clock(60, 720)

    ins = {n: s.input(60, 60 + i * 50, n)
           for i, n in enumerate(["START", "READY", "TDONE", "RESET",
                                  "BURST"])}

    ff1 = s.dff(760, 260, 1)   # S1
    ff0 = s.dff(760, 400, 1)   # S0
    s1, s0 = ff1["qOutput"], ff0["qOutput"]

    # tie DFF controls: preset=0, en=1, reset=RESET (async, active-high)
    zero = s.constant(660, 700, "0")
    one = s.constant(660, 740, "1")
    for ff in (ff1, ff0):
        s.connect(zero, ff["preset"], 700, 690)
        s.connect(one, ff["en"], 700, 730)
        s.connect(ins["RESET"], ff["reset"], 200, 660)
        s.connect(ck, ff["clockInp"], 400, 640)

    state_ins = {"START": ins["START"], "READY": ins["READY"],
                 "TDONE": ins["TDONE"], "RESET": ins["RESET"],
                 "S1": s1, "S0": s0}

    # Next-state logic (partial-cube SOP; unlisted inputs = don't care).
    # States: 00 IDLE, 01 REQ, 10 XFER, 11 DONE ; RESET -> IDLE async.
    #   IDLE : START&READY -> REQ(01), else hold 00
    #   REQ  : READY       -> XFER(10), else hold 01
    #   XFER : TDONE       -> DONE(11), else hold 10
    #   DONE :             -> IDLE(00)
    d1_cubes = [
        {"RESET": 0, "S1": 0, "S0": 1, "READY": 1},   # REQ->XFER
        {"RESET": 0, "S1": 1, "S0": 0, "TDONE": 1},   # XFER->DONE
        {"RESET": 0, "S1": 1, "S0": 0, "TDONE": 0},   # XFER hold
    ]
    d0_cubes = [
        {"RESET": 0, "S1": 0, "S0": 0, "START": 1, "READY": 1},  # ->REQ
        {"RESET": 0, "S1": 0, "S0": 1, "READY": 0},              # REQ hold
        {"RESET": 0, "S1": 1, "S0": 0, "TDONE": 1},              # ->DONE
    ]
    d1 = s.sop(1050, 240, d1_cubes, state_ins)
    d0 = s.sop(1050, 430, d0_cubes, state_ins)

    s.connect(d1, ff1["dInp"], 950, 260)
    s.connect(d0, ff0["dInp"], 950, 400)

    # ---- output decode ---------------------------------------------------
    # BUS_REQUEST = ~S1&S0 (REQ) ; TRANSFER_ACTIVE = S1&~S0 (XFER)
    # DONE = S1&S0 ; BUSY = S1|S0
    dec_ins = {"S1": s1, "S0": s0}
    bus_req = s.sop(1250, 100, [{"S1": 0, "S0": 1}], dec_ins)
    xfer    = s.sop(1250, 190, [{"S1": 1, "S0": 0}], dec_ins)
    done    = s.sop(1250, 280, [{"S1": 1, "S0": 1}], dec_ins)
    busy    = s.gate("OrGate", 1250, 370, [s1, s0])

    outs = [(bus_req, "BUS_REQUEST", 80), (xfer, "TRANSFER_ACTIVE", 160),
            (done, "DONE", 240), (busy, "BUSY", 320)]
    for sig, label, y in outs:
        o = s.output(1420, y, label)
        s.connect(sig, o, 1330, y)

    s.text(60, 780, "MODE_BURST is informational here; MEM_READ/"
           "MEM_WRITE/DEVICE_* and CPU_INTERRUPT are implied by the "
           "TRANSFER_ACTIVE / DONE states.", 12)
    return s.to_project("COA-PBL DMA Controller FSM")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    projects = {
        "tag_comparator.csproj": build_tag_comparator(),
        "fp_adder_block.csproj": build_fp_adder(),
        "dma_controller.csproj": build_dma_controller(),
    }
    for name, proj in projects.items():
        p = OUT_DIR / name
        p.write_text(json.dumps(proj, indent=1))
        sc = proj["scopes"][0]
        n_el = sum(len(v) for k, v in sc.items()
                   if isinstance(v, list) and v
                   and isinstance(v[0], dict) and "objectType" in v[0])
        print(f"wrote {p} ({len(sc['allNodes'])} nodes, "
              f"{n_el} elements)")


if __name__ == "__main__":
    main()
