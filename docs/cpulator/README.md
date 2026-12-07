# CPUlator verification — STATUS: BLOCKED (architecture unsupported)

## Finding (verified 2026-12-07)

**CPUlator does not support LC-3.** The simulator at
cpulator.01xz.net supports only Nios II, ARMv7, MIPS32, and RISC-V
RV32 (see https://cpulator.01xz.net/doc/). LC-3 is not among the
instruction sets, so the two assembly programs in this directory
**cannot be executed in CPUlator**.

The `.s` files remain valid **LC-3 assembly** (directives `.ORIG`,
`.FILL`, `.STRING`; registers R0–R7; TRAP x22=putc, x23=halt) and are
kept as the hardware-demo source. Per project rules the architecture
was NOT silently changed.

## Recommended alternatives for LC-3 execution

| Tool | URL / how to get it | Notes |
|---|---|---|
| **lc3tools** (official, used in COA courses) | https://highered.mheducation.com/sites/digital_resources/yale_lily/lc3/ | Download contains `asm` + `sim` binaries for macOS/Linux/Windows |
| **PennSim** (LC-3/LC-3b, Java GUI) | https://github.com/dadler64/PennSim | Actively maintained fork of the UPenn simulator |

Suggested workflow with lc3tools:

```bash
git clone https://github.com/yale-lily/lc3tools   # or download release
cd lc3tools && make                               # builds bin/asm, bin/sim
bin/asm tag_comparator.s                          # → tag_comparator.bin + .obj
bin/sim tag_comparator.bin                        # runs, prints output
```

## Expected behaviour (for whoever runs it)

### tag_comparator.s
Prints `2` (index of tag 3003 in the table), then halts.
Boundary checks: `QUERY .FILL #4004` → `3`; `#9999` → `N`.

### dma_control.s
Models the *programming sequence* for a memory-mapped DMA controller
(registers at xF000–xF004). It is NOT a real DMA engine — the
"transfer" is whatever the MMIO model does; the assembly only shows
setup + poll-for-DONE. Expect `D` printed after the poll loop exits.

## Evidence to capture (when run in an LC-3 tool)

Assemble output, run screenshot/log, final registers R0–R7, memory
dump of DATAdst/TAGTABLE, and an expected-vs-observed table per
program.
