; Bard's Tale BBC Master port - the keys the C64 accepts while walking in the city and in the dungeon (EA4 L45AA), and in the Guild (nm1b):
;   1-6  a hero's sheet (EA3 L124F; source/sheet.s, in the city overlay)        N  new order (EA3 L1176, here)        P  (P)arty attack (EA4 $45C7, the fight overlay)
; Resident (CODE9, &0900-&0CFF): the dungeon has its level head where the city overlay lives, so underground the head goes to bank 7 (as for a fight), the city overlay is
; loaded from disc for the sheet (about a second) and the head comes back afterwards.
.segment "CODE9"
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 8: cleared by INIT)
wkg:    .res 1                          ; 1 = called from the Guild (no (P)arty attack; the Guild draws its own screen again)
ovca:   .res 2                          ; OVCALL: the overlay routine
pflag:  .res 1                          ; 1 = the fight is a (P)arty attack while walking (the C64's $E1): no foes, no question, "continue?" after each round, no treasure
nomap:  .res 7                          ; new order: the hero's number (before) of the record now in slot 1..6
nocnt:  .res 1                          ; ... heroes in the party
nok:    .res 1                          ; ... the slot being filled
dlyc:   .res 1                          ; DELAY's counter
dlyu:   .res 1
.popseg

; a = the key.  Carry set = it was one of these (done, the screen drawn again); carry clear = not, a = the key in upper case.
GUILDK: ldx #1
        .byte $2C                       ; (BIT abs: skips the next load)
WALKKEY:ldx #0
        stx wkg
        cmp #'1'
        bcc @up
        cmp #'7'
        bcs @up
        sbc #'0'-1                      ; (carry clear: a - '0')
        sta hb
        ldx #<SHEET
        ldy #>SHEET
        jsr OVCALL
        jmp @done
@up:    and #$DF
        cmp #'N'
        bne @p
        jsr NEWORD
        jmp @done
@p:     ldx wkg
        bne @no
        cmp #'P'
        bne @no
        lda #1                          ; (P)arty attack: a fight with no foes, the party against itself (C64 $E1 = 1, L49B9)
        sta pflag
        lda dunder
        bne @pd
        jsr ENCGO                       ; (the city: a lost fight = back to the start, as any other)
        jmp @pe
@pd:    jsr FIGHT
@pe:    lda #0
        sta pflag
@done:  lda wkg                         ; the screen again: the Guild draws its own, the city the square, the dungeon the frame, header and view
        bne @r
        lda dunder
        bne @dn
        jsr DISPATCH
        jmp @r
@dn:    jsr DAFTER
@r:     sec
        rts
@no:    clc
        rts

; ---- the party is lost (C64 EA4 L6231, reached from $4D08 / $56F5): the roster drawn again (L1040), a pause (L1A7A, $0A), the picture of adventurer heaven
; (C64 picture 47) with "Sorry, bud" in the header, then "Alas, your party has expired, but gone to adventurer heaven." and "(Press a key)" (L1955).  The dead stay
; dead: the Spectrum revived every hero ("Oh dear! Your gang hath ceased to be..."), the C64 does not.  Afterwards FIGHTEND (ovl.s) goes to WIPEOUT (walk.s): the
; Guild's square, out of the dungeon, the city loop - the C64 drops its stack there too ($622B, $6270: jmp $AE00)
DEFEAT: jsr ALLYCLEAR
        jsr ROSTER
        jsr DELAY
        lda #47
        jsr MONPIC2
        jsr NAMECLR
        ldx #<S_BUD
        ldy #>S_BUD
        jsr COPY6
        stx pS
        sty pS+1
        jsr NAMETXT
        jsr CLRP
        ldx #<S_ALAS
        ldy #>S_ALAS
        jsr PS6
        jsr GETKEY
        sec
        rts
.pushseg
.segment "CODE"                         ; (the strings in MID: CODE9 is nearly full)
.pushseg
.segment "STRA"
S_BUD:   .byte "Sorry, bud",0
.popseg                                   ; (C64 $6273)
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_ALAS:  .byte "Alas, your party has expired, but gone to adventurer heaven.",13,13,"(Press a key)",0     ; (C64 $627E)
.popseg
.popseg

; ---- after a lost fight (C64 EA4 L6231 $6251..$6270): the stack dropped, the party on the Guild's square (C64 $28 = $0F, $29 = $18: B4_START; the facing $24
; is kept), out of the dungeon when underground (L19F0 with 0), the city loop (jmp $AE00) ----
WIPEOUT:ldx #$FF
        txs
        lda #0
        sta pflag
        sta farea
        lda B4_START
        sta posx
        lda B4_START+1
        sta posy
        lda dunder
        beq @c
        jsr WALLPAL                     ; (as the dungeon's way out, dungeon.s @out)
        lda #DATABANK
        sta sprbank
        lda #0
        sta dunder
        jsr LOADCITY
@c:     jsr CITYSCREEN
        jsr ROSTER
        jsr DISPATCH
        jmp MAIN

; CHANGE_SPEED: a pause of about half a second (25 vertical syncs) - the shop, the sheet, the chests.  The counter is in memory: OSBYTE 19 returns junk in X and Y
; (found in b-em 2026-11-17: with the counter in X the loop never ended)
DELAY:  lda #25
DELAYF: sta dlyc                        ; (a = frames of 20 ms)
@d:     lda #19
        jsr OSBYTE
        dec dlyc
        bne @d
        rts
; a = the C64's wait units (EA3 $1A7A: $A0 x 256 short loops, about 0.2 s each; keys pressed meanwhile are swallowed, as there): 10 frames each
DELAYU: sta dlyu
@u:     lda #10
        jsr DELAYF
        dec dlyu
        bne @u
        lda #21                         ; (OSBYTE 21,0: the keyboard buffer flushed)
        ldx #0
        jmp OSBYTE

; x/y = a routine of the city overlay: called at once in the city; underground the level head is saved to bank 7, CITY loaded, the routine called, the head put back
OVCALL: stx ovca
        sty ovca+1
        lda dunder
        beq @go
        jsr HEADSAVE
        jsr OVLP4
        jsr LOADCITY
        jsr @go
        jsr HEADREST
        jmp OVLP4
@go:    jmp (ovca)

; ---- (N)ew order (C64 EA3 L1176): a travel song stops; with two heroes or more: "New Order:", then "1> " ... - the hero's number (as before) for each place in turn,
; the name printed after it; the last one takes the last place by itself.  The records are swapped in place (the C64 copies them out and back); +$64 stays with the slot. ----
NEWORD: jsr TSSTOP
        ldx #1                          ; the heroes: slots 1.. up to the first empty one (the C64 counts the same way)
@c:     cpx #7
        beq @e
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @e
        txa
        sta nomap,x
        inx
        bne @c
@e:     dex
        stx nocnt
        cpx #2
        bcs :+
        rts
:       jsr CLRP
        lda #$12                        ; "New Order:" (+ a blank line: the C64's text)
        jsr PMAIN
        jsr NEWLINE
        lda #1
        sta nok
@k:     lda nok                         ; "n> "
        ora #'0'
        jsr OSWRCH
        lda #'>'
        jsr OSWRCH
        lda #' '
        jsr OSWRCH
        lda nok
        cmp nocnt
        bne @key
        ldx nok                         ; the last place: the one left is already in it
        bne @put
@key:   jsr GETKEY
        sec
        sbc #'0'
        beq @key
        cmp nocnt
        beq :+
        bcs @key
:       ldx nok                         ; where is that hero now?  not in a later slot = placed already: ignored
@f:     cmp nomap,x
        beq @got
        inx
        cpx nocnt
        bcc @f
        beq @f
        bne @key
@got:   cpx nok
        beq @put
        lda nomap,x                     ; swap the records of slot x and slot nok
        pha
        ldy nok
        lda nomap,y
        sta nomap,x
        pla
        sta nomap,y
        jsr HEROPTR
        lda pH
        sta pH2
        lda pH+1
        sta pH2+1
        ldx nok
        jsr HEROPTR
        ldy #$63
@s:     lda (pH),y
        tax
        lda (pH2),y
        sta (pH),y
        txa
        sta (pH2),y
        dey
        bpl @s
@put:   ldx nok                         ; its name, trailing spaces off, in the message font ("n> " + 15 characters is wider than the panel's 16)
        jsr HEROPTR
        ldy #0
@n:     lda (pH),y
        sta TEXTBUF,y
        iny
        cpy #15
        bne @n
@tr:    dey
        lda TEXTBUF,y
        cmp #' '
        beq @tr
        lda #0
        sta TEXTBUF+1,y
        ldx #<TEXTBUF
        ldy #>TEXTBUF
        jsr PS
        jsr NEWLINE
        inc nok
        lda nocnt
        cmp nok
        bcc :+
        jmp @k
:       jsr CLRP                        ; (C64 L1249: the text window cleared, the roster drawn again)
.ifndef LEGACY
        jsr RINVAL
.endif
        jmp ROSTER
