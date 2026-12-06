; =====================================================================
; dma_control.s -- CPUlator demo (LC-3 ISA) for the COA PBL
;
; Demonstrates the *programming sequence* a CPU follows to drive a DMA
; controller, and the polling loop it uses to detect completion.
; Three transfer modes are shown as comments; the active code performs
; a programmed register setup + status poll (the "programmed I/O"
; baseline). Swap the commented blocks to demo interrupt-driven or
; DMA burst behaviour in your own MMIO model.
;
; Memory-mapped I/O layout assumed (adjust to your CPUlator setup):
;   xF000  DMA_SRC     source address register
;   xF001  DMA_DST     destination address register
;   xF002  DMA_COUNT   word count
;   xF003  DMA_CTRL    bit0 = GO, bit1 = BURST mode, bit2 = STEAL mode
;   xF004  DMA_STATUS  bit0 = DONE (cleared by writing 1)
;
; Data to "transfer": 4 words at DATAbuf -> DATAdst.
; Expected final output: "D" (done) after the poll loop exits.
;
; NOTE: LC-3 cannot access xF000+ directly with ST unless your
; simulator maps device memory there. If yours differs, change the
; five device addresses below.
; =====================================================================

        .ORIG x3000

DMA_SRC    .FILL xF000
DMA_DST    .FILL xF001
DMA_COUNT  .FILL xF002
DMA_CTRL   .FILL xF003
DMA_STATUS .FILL xF004

        AND  R0, R0, #0        ; R0 = 0

        ; ---- program the DMA controller -------------------------------
        LEA  R1, SRCREG
        LDR  R1, R1             ; R1 = address of source buffer
        LEA  R2, DMA_SRC
        STR  R1, R2             ; DMA_SRC <- &DATAbuf

        LEA  R1, DSTREG
        LDR  R1, R1             ; R1 = address of dest buffer
        LEA  R2, DMA_DST
        STR  R1, R2             ; DMA_DST <- &DATAdst

        LEA  R1, COUNT
        LDR  R1, R1             ; R1 = 4 words
        LEA  R2, DMA_COUNT
        STR  R1, R2             ; DMA_COUNT <- 4

        ; ---- choose mode ----------------------------------------------
        ; PIO / interrupt baseline:   ctrl = 0x1 (GO only)
        ; DMA burst:                   ctrl = 0x3 (GO | BURST)
        ; DMA cycle-stealing:          ctrl = 0x5 (GO | STEAL)
        LEA  R1, CTRLVAL
        LDR  R1, R1             ; R1 = mode word (set below)
        LEA  R2, DMA_CTRL
        STR  R1, R2             ; kick the controller

        ; ---- poll DMA_STATUS until DONE -------------------------------
POLL    LEA  R2, DMA_STATUS
        LDR  R3, R2             ; R3 = status
        AND  R4, R3, #1         ; test bit0 (DONE)
        BRz  POLL               ; not done -> keep polling

        ; clear DONE for the next transfer
        AND  R3, R3, #0
        ADD  R3, R3, #1
        STR  R3, R2             ; write 1 -> clear

        ; ---- report ----------------------------------------------------
        LEA  R0, DCHAR
        LDR  R0, R0
        TRAP x22                ; print 'D'
        TRAP x23                ; halt

; ---------------- data --------------------------------------------------
        .ALIGN 2
SRCREG    .FILL #DATAbuf
DSTREG    .FILL #DATAdst
COUNT     .FILL #4
CTRLVAL   .FILL #3           ; 1=GO 2=BURST 4=STEAL  -> burst demo
DCHAR     .FILL #68          ; 'D'

DATAbuf   .FILL #1111, #2222, #3333, #4444
DATAdst   .BLKW 0, 0, 0, 0

        .END
