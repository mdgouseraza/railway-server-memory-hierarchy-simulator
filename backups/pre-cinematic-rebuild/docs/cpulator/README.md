# LC-3 assembly verification — VERIFIED with lc3tools

## Status

**VERIFIED 2026-12-08** using the official **lc3tools** package
(lc3as assembler + lc3sim simulator, Steven S. Lumetta, distributed with
the Patt & Patel *Introduction to Computing Systems* course materials).

CPUlator itself was already ruled out (it supports only Nios II, ARMv7,
MIPS32, RISC-V — no LC-3). Per project rules the ISA was NOT changed;
the programs remain LC-3 and were fixed to run correctly on lc3tools.

## Toolchain used

- Source: official `lc3tools_v12.zip` from
  `highered.mheducation.com/sites/dl/free/0072467509/104652/`
- Built locally on macOS arm64: `./configure && make` → `lc3as`,
  `lc3sim` (built under `/tmp`, nothing installed system-wide).
- `lc3as` requires the `.asm` extension: `cp foo.s foo.asm && lc3as foo.asm`
  produces `foo.obj` + `foo.sym`.

## What each program demonstrates

### `tag_comparator.s` — serial tag-table search

Software model of the cache tag comparator built in CircuitVerse:
scans a 4-entry tag table `{1001, 2002, 3003, 4004}` for `QUERY` and
prints the matching index as an ASCII digit, or `N` if absent.

### `dma_control.s` — DMA controller programming sequence

Programs five memory-mapped "device" registers at `xF000`–`xF004`
(source addr, dest addr, count=4, ctrl=GO|BURST), then polls
`DMA_STATUS` until DONE and prints `D`. This demonstrates the
CPU-side setup + polling sequence only — **not** a real DMA engine,
bus arbitration, or memory-bus hardware. A clearly-commented stub
stores DONE=1 to the status cell because no stock LC-3 simulator
implements DMA hardware (`xF000`–`xF004` are ordinary RAM in lc3sim;
real LC-3 MMIO lives at `xFE00`–`xFFFF`).

## Bugs found and fixed during verification

The original files did not assemble/run on lc3tools. Genuine issues
fixed (minimal changes, semantics preserved):

| # | File | Issue | Fix |
|---|------|-------|-----|
| 1 | both | `LDR`/`STR` written with 2 operands; lc3as requires the 6-bit offset operand | added `, #0` everywhere |
| 2 | dma | device-address cells were used as if they held the device address — `STR` wrote into the pointer cell itself, and `LDR` read the pointer not the device | added `LDR R2, R2, #0` indirection after each `LEA` |
| 3 | dma | `.ORIG x3000` was followed by `.FILL` data, so the CPU executed the data as instructions first | moved all data after the code |
| 4 | both | `.ALIGN` unsupported by lc3as | removed (LC-3 is word-addressed; alignment verified via `.sym`) |
| 5 | dma | `.FILL #DATAbuf` (`#` before a label), multi-value `.FILL`, and `.BLKW 0,0,0,0` are invalid | `.FILL DATAbuf`, split into 4 `.FILL`s, `.BLKW 4` |
| 6 | tag | `ADD R0, R4, #48` — ADD immediate is 5-bit signed (max +15), so 48 is out of range | load `'0'` from new `CHAR0` cell, `ADD R0, R4, R0` |
| 7 | both | trap vectors assumed `x22`=putc, `x23`=halt; under the lc3tools monitor `x22`=PUTS and `x23`=IN (program hung at "Input a character>") | `x21`=OUT (print char), `x25`=HALT |
| 8 | tag | `BRnz` misbehaves in this toolchain: lc3as encodes cond=N\|Z and lc3sim branches when **any** listed flag is set, so it acts as "branch if ≤ 0". A positive diff (4004−3003) falsely matched index 3 and printed `3` instead of `2` | replaced with unambiguous `BRz MATCH` + `BR NEXT` pair (portable to any LC-3 tool) |

## Verification results (actual observed output)

### tag_comparator — all cases pass

| QUERY | Expected | Observed | Evidence |
|-------|----------|----------|----------|
| 3003 (default) | `2` | `2` | log line: `2`, halt regs R4=x0002, R6=x0BBB |
| 4004 (patched via `memory x3024 x0FA4`) | `3` | `3` | R4=x0003, R6=x0FA4 |
| 9999 (patched via `memory x3024 x270F`) | `N` | `N` | R4=x0004 (exhausted), prints 'N' |

Full session transcript: `evidence/tag_comparator_lc3sim.log`
(assemble: 0 errors; run: prints digit, TRAP_HALT register dump).

### dma_control — pass

- Prints `D`, halts cleanly.
- Post-run memory dump confirms the CPU-side sequence executed:
  `xF000=0x302E` (&DATAbuf), `xF001=0x3032` (&DATAdst),
  `xF002=4` (count), `xF003=3` (GO|BURST), `xF004=1` (DONE status).
- `DATAbuf` = {1111, 2222, 3333, 4444}; `DATAdst` remains zero —
  **no data is actually copied** (the stub only models completion).

Full session transcript: `evidence/dma_control_lc3sim.log`.

## Reproduce

```bash
# build lc3tools once (official zip from highered.mheducation.com)
cd lc3tools && ./configure && make

cd docs/cpulator
cp tag_comparator.s tag_comparator.asm && /path/to/lc3as tag_comparator.asm
cp dma_control.s dma_control.asm    && /path/to/lc3as dma_control.asm
/path/to/lc3sim tag_comparator.obj   # type: continue, then quit
/path/to/lc3sim dma_control.obj      # type: continue, then quit
```

## Honest limitations

- lc3sim runs user code under the lc3os monitor; trap vectors are the
  Patt & Patel monitor's (`x21` OUT, `x25` HALT). PennSim uses the same
  convention, but its assembler may differ — re-verify if switching.
- `BRnz` quirk above is specific to this lc3as/lc3sim pair; the
  `BRz`+`BR` replacement is correct under standard LC-3 semantics too.
- The DMA "device" is RAM + a software stub; nothing here is physical
  DMA hardware, matching the CircuitVerse FSM demo's stated scope.
- lc3tools is a command-line simulator — evidence is text transcripts,
  not GUI screenshots.
