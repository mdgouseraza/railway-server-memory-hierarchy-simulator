; =====================================================================
; dma_control.s -- LC-3 demo for the COA PBL (verified with lc3tools)
;
; Demonstrates the *programming sequence* a CPU follows to drive a DMA
; controller, and the polling loop it uses to detect completion.
; Three transfer modes are shown as comments; the active code performs
; a programmed register setup + status poll (the "programmed I/O"
; baseline). Swap the commented blocks to demo interrupt-driven or
; DMA burst behaviour in your own MMIO model.
;
; Memory-mapped I/O layout assumed (adjust to your simulator setup):
;   xF000  DMA_SRC     source address register
;   xF001  DMA_DST     destination address register
;   xF002  DMA_COUNT   word count
;   xF003  DMA_CTRL    bit0 = GO, bit1 = BURST mode, bit2 = STEAL mode
;   xF004  DMA_STATUS  bit0 = DONE (cleared by writing 1)
;
; Data to "transfer": 4 words at DATAbuf -> DATAdst.
; Expected final output: "D" (done) after the poll loop exits.
;
; NOTE: LC-3 device registers live at xFE00-xFFFF; xF000-xF004 are
; ordinary RAM in stock simulators, so the "controller" below is a
; memory-mapped model. A small stub emulates the engine setting DONE.
; This demonstrates the CPU-side sequence, not real DMA hardware.
; =====================================================================

        .ORIG x3000

        AND  R0, R0, #0        ; R0 = 0

        ; ---- program the DMA controller -------------------------------
        LEA  R1, SRCREG
        LDR  R1, R1, #0        ; R1 = address of source buffer
        LEA  R2, DMA_SRC
        LDR  R2, R2, #0        ; R2 = device address xF000
        STR  R1, R2, #0        ; [xF000] <- &DATAbuf

        LEA  R1, DSTREG
        LDR  R1, R1, #0        ; R1 = address of dest buffer
        LEA  R2, DMA_DST
        LDR  R2, R2, #0        ; R2 = device address xF001
        STR  R1, R2, #0        ; [xF001] <- &DATAdst

        LEA  R1, COUNT
        LDR  R1, R1, #0        ; R1 = 4 words
        LEA  R2, DMA_COUNT
        LDR  R2, R2, #0        ; R2 = device address xF002
        STR  R1, R2, #0        ; [xF002] <- 4

        ; ---- choose mode ----------------------------------------------
        ; PIO / interrupt baseline:   ctrl = 0x1 (GO only)
        ; DMA burst:                   ctrl = 0x3 (GO | BURST)
        ; DMA cycle-stealing:          ctrl = 0x5 (GO | STEAL)
        LEA  R1, CTRLVAL
        LDR  R1, R1, #0        ; R1 = mode word (set below)
        LEA  R2, DMA_CTRL
        LDR  R2, R2, #0        ; R2 = device address xF003
        STR  R1, R2, #0        ; kick the controller

        ; ---- device model ---------------------------------------------
        ; No stock LC-3 simulator implements a DMA engine, so emulate
        ; its completion: real hardware would set STATUS.DONE
        ; asynchronously after the burst; here we store 1 to the status
        ; register (plain RAM at xF004 in lc3sim).
        AND  R3, R3, #0
        ADD  R3, R3, #1
        LEA  R2, DMA_STATUS
        LDR  R2, R2, #0        ; R2 = device address xF004
        STR  R3, R2, #0        ; device model: DONE <- 1

        ; ---- poll DMA_STATUS until DONE -------------------------------
POLL    LDR  R3, R2, #0        ; R3 = status
        AND  R4, R3, #1         ; test bit0 (DONE)
        BRz  POLL               ; not done -> keep polling

        ; clear DONE for the next transfer
        AND  R3, R3, #0
        ADD  R3, R3, #1
        STR  R3, R2, #0         ; write 1 -> clear

        ; ---- report ----------------------------------------------------
        LEA  R0, DCHAR
        LDR  R0, R0, #0
        TRAP x21                ; OUT: print 'D'
        TRAP x25                ; HALT

; ---------------- data --------------------------------------------------
DMA_SRC    .FILL xF000
DMA_DST    .FILL xF001
DMA_COUNT  .FILL xF002
DMA_CTRL   .FILL xF003
DMA_STATUS .FILL xF004

SRCREG    .FILL DATAbuf
DSTREG    .FILL DATAdst
COUNT     .FILL #4
CTRLVAL   .FILL #3           ; 1=GO 2=BURST 4=STEAL  -> burst demo
DCHAR     .FILL #68          ; 'D'

DATAbuf   .FILL #1111
          .FILL #2222
          .FILL #3333
          .FILL #4444
DATAdst   .BLKW 4

        .END
