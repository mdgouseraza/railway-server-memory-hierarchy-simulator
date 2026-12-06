; =====================================================================
; tag_comparator.s -- CPUlator demo (LC-3 ISA) for the COA PBL
;
; Demonstrates what a cache "tag comparator" does in hardware: given a
; query tag, compare it against every tag stored in a small table and
; report the matching index (or 'N'). In a real cache this comparison
; is done in parallel by combinational logic; here we do it serially
; in assembly so the behaviour is identical and inspectable.
;
; Tags are 16-bit words (e.g. train numbers). Table has 4 entries:
;   index 0 -> tag 1001      index 2 -> tag 3003  <- our query
;   index 1 -> tag 2002      index 3 -> tag 4004
; Expected output: "2"
;
; LC-3 trap codes used: x22 = putc (print char in R0), x23 = halt.
; LC-3 has no SUB: diff = a - b  is computed as  a + (~b) + 1.
; =====================================================================

        .ORIG x3000

; ---------------- code -------------------------------------------------
        ; R0 = 0 (AND with #0 is always 0 regardless of old R0)
        AND  R0, R0, #0

        LEA  R1, TAGTABLE     ; R1 = base of tag table
        LEA  R2, TABLELEN     ; R2 -> length cell
        LDR  R2, R2           ; R2 = 4 (num entries)
        LEA  R3, QUERY        ; R3 -> query cell
        LDR  R3, R3           ; R3 = query tag

        ; R4 = index = 0
        ADD  R4, R0, #0

LOOP    ; while R4 < R2  <=>  (R2 - R4 - 1) >= 0
        NOT  R5, R4
        ADD  R5, R5, #1      ; R5 = -index
        ADD  R5, R5, R2      ; R5 = len - index
        BRz  NOTFOUND        ; len-index == 0 -> exhausted
        BRp  COMPARE         ; len-index > 0  -> entries remain
        BR   NOTFOUND        ; safety

COMPARE ; addr = R1 + R4 (word-addressed memory: one word per tag)
        ADD  R6, R1, R4
        LDR  R6, R6          ; R6 = tagTable[index]

        ; diff = current - query = R6 + ~R3 + 1
        NOT  R7, R3
        ADD  R7, R7, #1      ; R7 = -query
        ADD  R7, R7, R6      ; R7 = current - query
        BRnz NEXT            ; not equal -> advance

        ; match: print index as ASCII digit ('0' + index)
        ADD  R0, R4, #48     ; '0' = 48
        TRAP x22             ; putc
        BR   DONE

NEXT    ADD  R4, R4, #1
        BR   LOOP

NOTFOUND
        LEA  R0, NCHAR
        LDR  R0, R0
        TRAP x22             ; print 'N'

DONE    TRAP x23             ; halt

; ---------------- data -------------------------------------------------
        .ALIGN 2
TAGTABLE  .FILL #1001        ; index 0
          .FILL #2002        ; index 1
          .FILL #3003        ; index 2  <- matches query
          .FILL #4004        ; index 3
TABLELEN  .FILL #4
QUERY     .FILL #3003        ; query tag
NCHAR     .FILL #78          ; 'N'

        .END
