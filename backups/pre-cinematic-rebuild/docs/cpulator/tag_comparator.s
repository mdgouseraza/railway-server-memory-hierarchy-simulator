; =====================================================================
; tag_comparator.s -- LC-3 demo for the COA PBL (verified with lc3tools)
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
; LC-3 trap codes used (lc3tools/Patt&Patel monitor): x21 = OUT
; (print char in R0), x25 = HALT. Pseudo-ops OUT/HALT emit the same.
; LC-3 has no SUB: diff = a - b  is computed as  a + (~b) + 1.
; =====================================================================

        .ORIG x3000

; ---------------- code -------------------------------------------------
        ; R0 = 0 (AND with #0 is always 0 regardless of old R0)
        AND  R0, R0, #0

        LEA  R1, TAGTABLE     ; R1 = base of tag table
        LEA  R2, TABLELEN     ; R2 -> length cell
        LDR  R2, R2, #0       ; R2 = 4 (num entries)
        LEA  R3, QUERY        ; R3 -> query cell
        LDR  R3, R3, #0       ; R3 = query tag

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
        LDR  R6, R6, #0       ; R6 = tagTable[index]

        ; diff = current - query = R6 + ~R3 + 1
        NOT  R7, R3
        ADD  R7, R7, #1      ; R7 = -query
        ADD  R7, R7, R6      ; R7 = current - query
        ; NOTE: lc3tools' BRnz encodes cond=N|Z which lc3sim evaluates
        ; as "branch if negative-or-zero". Use the unambiguous pair:
        BRz  MATCH           ; diff == 0 -> equal
        BR   NEXT            ; diff != 0 -> advance

MATCH   ; match: print index as ASCII digit ('0' + index)
        ; (ADD immediate is 5-bit signed, max +15, so 48 goes via memory)
        LEA  R0, CHAR0
        LDR  R0, R0, #0      ; R0 = '0' = 48
        ADD  R0, R4, R0      ; R0 = '0' + index
        TRAP x21             ; OUT: print char in R0
        BR   DONE

NEXT    ADD  R4, R4, #1
        BR   LOOP

NOTFOUND
        LEA  R0, NCHAR
        LDR  R0, R0, #0
        TRAP x21             ; OUT: print 'N'

DONE    TRAP x25             ; HALT

; ---------------- data -------------------------------------------------
TAGTABLE  .FILL #1001        ; index 0
          .FILL #2002        ; index 1
          .FILL #3003        ; index 2  <- matches query
          .FILL #4004        ; index 3
TABLELEN  .FILL #4
QUERY     .FILL #3003        ; query tag
NCHAR     .FILL #78          ; 'N'
CHAR0     .FILL #48          ; '0'

        .END
