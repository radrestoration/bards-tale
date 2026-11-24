; The fight overlay (stored packed in bank 6; only its own length is swapped).  fight.s, the encounter generator (combat.s), the spells (spells.s) and the chests (chest.s) are assembled for &6000 (segment FOV) and live in bank 6 (FOV_SRC,
; appended to the bank by tools/join_bank6.py).  A fight (or a spell outside one) copies the level head / city overlay that occupies &6000..&7FFF away to bank 7 (SAVEAREA: above the
; largest sprite pool), copies the overlay in, runs it, and puts the head back.  What the rest of the game reads afterwards (encon, fdl/fdh, fh, GCNT, farea, fplan ...) and the
; routines it shares (line builder, CANACT / CANHIT / HURTHERO, bank paging) are resident (CODE2 parts of those files).
.import __FOV_SIZE__, __OVL_SIZE__, __BSSF_RUN__, __BSSF_SIZE__
SAVEAREA = $9900                ; bank 7: after the largest sprite pool (6336 bytes at &8000): room for 10 KB up to &C000
FOV_PAGES = >(.max(__FOV_SIZE__ + __BSSF_SIZE__, __OVL_SIZE__) + 255)   ; (the swap covers whichever is longer: the fight overlay with its variables (BSSF) after it, or the city overlay - it comes in underground for the hero sheet)

.segment "CODE2"
UMS     = strip                 ; (zero page: rr follows it)
SRC     = pS
DST     = pQ
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
UBITS: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
UEND: .res 2 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
ULEN: .res 2 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
UGV: .res 2 
.popseg
.include "unpack.s"
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
ovin: .res 1 ; nesting depth: > 0 while the overlay is in
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
ovsv: .res 4 ; pS / pQ of the caller
.popseg
FIGHT:  jsr OVLIN
        jsr FIGHT_O
        jmp FIGHTEND
WANDER: jsr OVLIN
        jsr WANDER_O
FIGHTEND:php                    ; (song.s: a travel song a fight stopped goes on)
        jsr TSAFTER
        plp
        jsr OVLOUT
        bcs :+
        rts
:       jmp WIPEOUT                     ; the party was lost (fight.s DEFEAT): the caller is not returned to (walk.s)

; entry: swap the overlay in unless it is (a, x, y and pS / pQ are kept)
OVLIN:  pha
        txa
        pha
        tya
        pha
        lda ovin
        bne @nest
        lda pS
        sta ovsv
        lda pS+1
        sta ovsv+1
        lda pQ
        sta ovsv+2
        lda pQ+1
        sta ovsv+3
        jsr HEADSAVE            ; the head / city overlay -> bank 7
        lda #6                  ; the overlay: unpacked from bank 6 to &6000
        sta ROMSEL_SH
        sta ROMSEL
        lda #<FOV_SRC
        sta pS
        lda #>FOV_SRC
        sta pS+1
        lda #0
        sta pQ
        lda #$60
        sta pQ+1
        lda UMS                 ; (the unpacker's match pointer is the drawing code's temporary pair)
        pha
        lda UMS+1
        pha
        jsr unpack
        .assert __BSSF_SIZE__ > 0 && __BSSF_SIZE__ < 256, error, "BSSF: one page at most"
        ldx #<__BSSF_SIZE__             ; its variables (segment BSSF, right after it) start at zero, as they did inside it
        lda #0
:       sta __BSSF_RUN__-1,x
        dex
        bne :-
        pla
        sta UMS+1
        pla
        sta UMS
        jsr OVLP4
@nest:  inc ovin
        pla
        tay
        pla
        tax
        pla
        rts
OVLP4:  lda #DATABANK
        sta ROMSEL_SH
        sta ROMSEL
        cli
        rts
; &6000.. (the level head or the city overlay, FOV_PAGES pages) <-> bank 7's SAVEAREA; returns with bank 7 paged in and interrupts off (OVLP4 ends that)
HEADSAVE:
        lda #$60
        ldy #>SAVEAREA
        bne HDCOPY
HEADREST:
        lda #>SAVEAREA
        ldy #$60
HDCOPY:  sta pS+1
        sty pQ+1
        sei
        lda #7
        sta ROMSEL_SH
        sta ROMSEL
        lda #0
        sta pS
        sta pQ
        ldx #FOV_PAGES
; x pages from (pS) to (pQ)
OVLCOPY:ldy #0
@b:     lda (pS),y
        sta (pQ),y
        iny
        bne @b
        inc pS+1
        inc pQ+1
        dex
        bne OVLCOPY
        rts

; exit: the head back unless this was a nested call (a and the flags are kept)
OVLOUT: php
        pha
        txa
        pha
        tya
        pha
        dec ovin
        bne @done
        jsr HEADREST
        jsr OVLP4
        lda ovsv
        sta pS
        lda ovsv+1
        sta pS+1
        lda ovsv+2
        sta pQ
        lda ovsv+3
        sta pQ+1
@done:  pla
        tay
        pla
        tax
        pla
        plp
        rts
.assert SAVEAREA + FOV_PAGES * 256 <= $B800, error, "the fight's save area runs into the music (bank 7, $B800)"
.assert __OVL_SIZE__ <= FOV_PAGES * 256, error, "the city overlay is longer than the save area holds: underground the hero sheet (walk.s OVCALL) loads it over the level head"
