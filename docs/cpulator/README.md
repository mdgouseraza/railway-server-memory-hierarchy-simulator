# CPUlator verification checklist (LC-3)

Both files in `cpulator/` are **LC-3 assembly** (directives `.ORIG`,
`.FILL`, `.STRING`; registers R0–R7; TRAP x22=putc, x23=halt).
CPUlator supports LC-3 — select the **LC-3** target before assembling.

I cannot execute CPUlator (browser simulator); run these steps yourself
and paste results into the report appendix.

## tag_comparator.s

Expected: prints `2` (index of tag 3003 in the table) then halts.

1. New → LC-3 → paste source → Assemble (expect 0 errors).
2. Run; record registers R0–R7 after halt.
3. Boundary tests: change `QUERY .FILL #4004` → expect `3`;
   change to `#9999` → expect `N`.

## dma_control.s

Models the *programming sequence* for a memory-mapped DMA controller
(registers at xF000–xF004). It is NOT a real DMA engine — the "transfer"
is whatever your MMIO model does; the assembly only shows setup +
poll-for-DONE. Do not claim bus arbitration from it.

1. Check your CPUlator MMIO map supports xF000+; if not, edit the five
   `DMA_*` address cells.
2. Assemble → Run → expect `D` printed after the poll loop exits.
3. Inspect DATAdst (x3000 area) before/after to see what the controller
   "transferred" in your model.

## Evidence to capture

Assemble output, run screenshot, final registers, memory dump of
DATAdst/TAGTABLE, and a one-line expected-vs-observed table per program.
