# CircuitVerse demonstrations — build guide

These three circuits are required hardware-level artefacts. Build each
in <https://circuitverse.org> (or the desktop app), screenshot the
working circuit, and keep the `.csproj` files in this folder for the
report appendix.

---

## 1. Tag comparator (cache tag match logic)

**What it does:** decides whether a memory block's stored tag equals
the CPU-requested tag. In a real cache every way has one; all match
outputs feed an OR to produce the hit signal.

**Build (8-bit demo, extend to 16/32):**

- 8 × **XNOR** gates: `match_bit[i] = ~(tag_stored[i] XOR tag_req[i])`
  (use XOR + NOT, or an XNOR if available).
- 8-input **AND** tree (or cascaded 2-input ANDs):
  `MATCH = AND(match_bit[7..0])`
- Optional: a second output `MATCH_ANY` = OR of per-way MATCH lines.

**Test:** stored tag `1010 0110`, request `1010 0110` → MATCH=1;
flip one request bit → MATCH=0.

---

## 2. IEEE-754 single-precision floating-point adder

Implement the classic 5-stage pipeline (each stage = one clock):

| Stage | Operation | CircuitVerse parts |
|---|---|---|
| 1. Compare/exponent | `exp_diff = A.exp - B.exp` (8-bit subtractor); swap operands if negative so larger exponent is A | subtractor, comparator, MUX |
| 2. Align | barrel-shift B's 24-bit mantissa (23 stored + hidden 1) right by `exp_diff` (guard/round/sticky bits) | barrel shifter (build from MUX levels) |
| 3. Add/sub | 25-bit add/sub on aligned mantissas; negate B if signs differ | adder/subtractor |
| 4. Normalize | count leading zeros → barrel shift left; exponent += shift amount | priority encoder + barrel shifter |
| 5. Round | round-to-nearest-even on guard/round/sticky; handle carry-out | small adder + MUX |

Special cases to wire in (MUXes at the output):
`A=0 or B=0 → passthrough`, `exponents all-1 → Inf/NaN`,
`result exponent overflow → Inf`, `underflow → 0/subnormal`.

**Simplification allowed for demo:** implement only the normal-case
path (finite, normalized, no overflow) and document the limitation —
the Python `fee.py` module does the full IEEE-754 behaviour; the
circuit demonstrates the *structure*.

---

## 3. DMA controller

**Registers (memory-mapped):** `SRC`, `DST`, `COUNT`, `CTRL`
(GO / BURST / STEAL bits), `STATUS` (DONE).

**FSM** (one-hot or encoded, clocked):

```
IDLE --GO--> ADDR --read reg--> XFER --count>0--> XFER
XFER: assert mem_read/mem_write + io_req; move one word
      (burst: hold bus until COUNT=0; steal: release bus every word
       so the CPU can interleave — model with an extra WAIT_CPU state)
      COUNT-- ; if COUNT==0 -> DONE else -> XFER
DONE: set STATUS.DONE, deassert io_req -> IDLE
```

**Control signals to generate:** `mem_read`, `mem_write`, `io_req`,
`hrq` (hold request), `hlda` (hold acknowledge — input from CPU),
`done_irq` (interrupt line).

**Burst vs cycle-stealing:** in BURST mode the FSM stays in XFER until
COUNT=0; in STEAL mode it returns to a WAIT state after each word so
the CPU can use the bus — this mirrors `coa_sim/io.py`.

---

## Submission checklist

- [ ] `.csproj` files saved next to this guide (or screenshots)
- [ ] Each circuit tested with at least 2 input vectors (record I/O table)
- [ ] One-paragraph explanation per circuit in the report §7
