; Bard's Tale BBC Master port - the party: hero records, roster table, text input and the shared helpers (the Guild's creation / removal are in party2.s).
; Ports of print_stats_table.asm, input_text_line and the helpers around it (layout is ours: the roster runs along the bottom of the screen).
.segment "CODE"

; ---- data (RAM) ----
; HEROES ($0500, defs.s): 7 records of $65 bytes: slot 0 = ally slot, 1..6 = the party (initial: BRIAN THE FIST ... OMAR, copied from bank 6 by INIT)
HTAB_LO: .repeat 7, i
         .byte <(HEROES + i * CH_SIZE)
         .endrepeat
HTAB_HI: .repeat 7, i
         .byte >(HEROES + i * CH_SIZE)
         .endrepeat
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
TEXTBUF: .res 17 ; typed name, padded with spaces to 15 + $FF
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
ATTR: .res 6 ; unpacked attributes St IQ Dx Cn Lk + spare (GUARDIAN_TYPE in the Z80)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
DBUF: .res 5 
.popseg
PWLO:    .byte <10000, <1000, <100, <10, <1
PWHI:    .byte >10000, >1000, >100, >10, >1
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
ESCABORT:.byte "[esc] to abort",13,0
.popseg
ATTRN:   .byte "StIQDxCnLk"

; ---- helpers ----
HEROPTR:                                ; x = slot -> pH
        lda HTAB_LO,x
        sta pH
        lda HTAB_HI,x
        sta pH+1
        rts
; random byte (the Z80 stirs the R register; here a 16-bit LFSR stirred with the system VIA timer)
RND:    stx tmp4
        lda $FE44
        eor rnd0
        sta rnd0
        lda rnd0
        ora rnd1
        bne @ok
        lda #1
        sta rnd0
@ok:    ldx #8
@l:     lsr rnd1
        ror rnd0
        bcc @n
        lda rnd1
        eor #$B4
        sta rnd1
@n:     dex
        bne @l
        lda rnd0
        eor rnd1
        ldx tmp4
        rts
ANYKEY: lda #$33                        ; print_and_wait: "Press Any Key..."
        jsr PMAIN
        jmp GETKEY
; print_a x with a (1) space padding: print a string at x/y with PSTR through the panel word wrapper
PS:     stx pS
        sty pS+1
        jmp PSTR

; 16-bit tn/t2 -> DBUF (5 ASCII digits)
PNUM:   ldx #0
@next:  lda #0
        sta cntd
@sub:   lda tn
        sec
        sbc PWLO,x
        sta tmp3
        lda t2
        sbc PWHI,x
        bcc @done
        sta t2
        lda tmp3
        sta tn
        inc cntd
        jmp @sub
@done:  lda cntd
        ora #'0'
        sta DBUF,x
        inx
        cpx #5
        bne @next
        rts
; print the number in tn/t2 right-aligned in `wid` characters (OSWRCH)
PNUMW:  jsr PNUM
        lda #5
        sec
        sbc wid
        tax
        lda #1
        sta lead
@p:     lda DBUF,x
        ldy lead
        beq @pr
        cmp #'0'
        bne @pr
        cpx #4
        beq @pr
        lda #' '
        jmp @out
@pr:    ldy #0
        sty lead
@out:   jsr OSWRCH
        inx
        cpx #5
        bne @p
        rts
SPACES: lda #' '                        ; x spaces
@s:     jsr OSWRCH
        dex
        bne @s
        rts
; two characters from the STATUSES pair table (bank 4) at offset a
PAIR:   tax
        lda B4_STATUSES,x
        jsr OSWRCH
        lda B4_STATUSES+1,x
        jmp OSWRCH

; ---- print_stats_table: the roster along the bottom (text rows 26..31, one hero each; row 25 holds the key legend) ----
; name (proportional, capitals only at the start of a word), class, armour class, hit points (or the condition) with a red bar, spell points with a blue bar
.ifndef LEGACY
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
tcase:  .res 1
rvalid: .res 7                  ; per hero: the hash below is of what is on the screen
rhlo:   .res 7
rhhi:   .res 7
rhl:    .res 1
rhh:    .res 1
.popseg
RHF:    .byte CH_CLASS, CH_AC, CH_STATUS, CH_COND_LO, CH_COND_HI, CH_HITS_LO, CH_HITS_HI, CH_SP_LO, CH_SP_HI, CH_SPMAX_LO, CH_SPMAX_LO-1, $FF
RINVAL: lda #0                  ; the screen was cleared: every row must be drawn again
        ldx #6
:       sta rvalid,x
        dex
        bpl :-
        rts
; a 16-bit hash of the hero's name and every field the roster shows
RHASH:  lda #0
        sta rhl
        sta rhh
        ldy #14
@n:     lda (pH),y
        jsr RHADD
        dey
        bpl @n
        ldx #0
@f:     ldy RHF,x
        cpy #$FF
        beq @d
        lda (pH),y
        jsr RHADD
        inx
        bne @f
@d:     rts
RHADD:  sta t0                  ; hash = rotl(hash) xor a
        asl rhl
        rol rhh
        bcc :+
        inc rhl
:       lda rhl
        eor t0
        sta rhl
        rts
.endif
ROSTER:
.ifdef LEGACY
        jmp ROSTERO
.else
@new:   ldx #0                  ; slot 0 = the ally (row 25: its row, or the key legend when there is none)
@hero:  stx hb
        jsr HEROPTR
        ldy #0                  ; dead if no hit points left and no status
        lda (pH),y
        beq @hash
        ldy #CH_COND_LO
        lda (pH),y
        ldy #CH_COND_HI
        ora (pH),y
        bne @hash
        ldy #CH_STATUS
        lda (pH),y
        bne @hash
        lda #3
        sta (pH),y
@hash:  ldx hb
        bne @hh
        ldy #0
        lda (pH),y
        bne @hh
        lda rvalid              ; no ally: the key legend (rvalid 2 = the legend is on the screen)
        cmp #2
        bne @leg
        jmp @next
@leg:   lda #2
        sta rvalid
        jsr RROWCLR
        lda pS
        pha
        lda pS+1
        pha
        ldx #<LEGENDTXT                 ; (bank 6)
        ldy #>LEGENDTXT
        jsr COPY6
        stx pS
        sty pS+1
        jsr LEGEND
        pla
        sta pS+1
        pla
        sta pS
        jmp @next
@hh:    jsr RHASH               ; redraw a row only when something it shows has changed
        ldx hb
        lda rvalid,x
        cmp #1
        bne @draw
        lda rhl
        cmp rhlo,x
        bne @draw
        lda rhh
        cmp rhhi,x
        bne @draw
        jmp @next
@draw:  lda rhl
        sta rhlo,x
        lda rhh
        sta rhhi,x
        lda #1
        sta rvalid,x
        jsr RROWCLR
        ldy #0
        lda (pH),y
        bne @there
        jmp @next
@there: lda #31                 ; the name
        jsr OSWRCH
        lda #1
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        ldy #14
@t:     lda (pH),y              ; trailing blanks: spaces (heroes) or zero bytes (the ally's name)
        beq @tb
        cmp #' '
        bne @f
@tb:    dey
        bpl @t
@f:     sty tmp3
        lda #1
        sta tcase
        sta propf
        ldy #0
@np:    lda (pH),y
        cmp #$80
        bcc @c
        lda #' '
@c:     cmp #'A'
        bcc @nl
        cmp #'Z'+1
        bcs @nl
        ldx tcase
        bne @up
        ora #$20
@up:    ldx #0
        stx tcase
        jmp @pc
@nl:    ldx #1
        stx tcase
@pc:    jsr OSWRCH
        cpy tmp3
        beq @nd
        iny
        bne @np
@nd:    lda #0
        sta propf
        lda #31                 ; class (column 16)
        jsr OSWRCH
        lda #16
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        ldy #CH_CLASS
        lda (pH),y
        cmp #$0A
        bcc @cls
        lda #$0A
@cls:   asl
        clc
        adc #$2A
        jsr PAIR
        lda #31                 ; armour class (column 19), at most 20
        jsr OSWRCH
        lda #19
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        ldy #CH_AC
        lda (pH),y
        cmp #$15
        bcc @ac
        lda #$14
@ac:    asl
        jsr PAIR
@st:    lda #31                 ; hit points (column 22): the condition's name, or the number
        jsr OSWRCH
        lda #22
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        ldy #CH_STATUS
        lda (pH),y
        beq @hits
        asl
        asl
        clc
        adc #$42
        pha
        jsr PAIR
        pla
        clc
        adc #2
        jsr PAIR
        jmp @bar
@hits:  ldy #CH_COND_LO
        lda (pH),y
        sta tn
        ldy #CH_COND_HI
        lda (pH),y
        sta t2
        lda #4
        sta wid
        jsr PNUMW
@bar:   ldy #CH_COND_LO         ; the red bar: current / maximum hit points
        lda (pH),y
        sta curl
        ldy #CH_COND_HI
        lda (pH),y
        sta curh
        ldy #CH_HITS_LO
        lda (pH),y
        sta maxl
        ldy #CH_HITS_HI
        lda (pH),y
        sta maxh
        lda #40
        sta barw
        jsr FRAC
        lda #212
        sta barxl
        lda #0
        sta barxh
        lda tmp4
        sta barrow
        lda #$0F
        sta barp
        jsr BAR
        ldy #CH_SPMAX_LO-1      ; casters: spell points and the blue bar
        lda (pH),y
        ldy #CH_SPMAX_LO
        ora (pH),y
        beq @next
        lda #31
        jsr OSWRCH
        lda #32
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        ldy #CH_SP_LO
        lda (pH),y
        sta tn
        sta curl
        ldy #CH_SP_HI
        lda (pH),y
        sta t2
        sta curh
        lda #3
        sta wid
        jsr PNUMW
        ldy #CH_SPMAX_LO
        lda (pH),y
        sta maxl
        ldy #CH_SPMAX_LO-1
        lda (pH),y
        sta maxh
        lda #34
        sta barw
        jsr FRAC
        lda #26                 ; x = 282
        sta barxl
        lda #1
        sta barxh
        lda #$F0
        sta barp
        jsr BAR
@next:  ldx hb
        inx
        cpx #7
        beq @fin
        jmp @hero
@fin:   jmp RESTOREWIN
; clear the row of slot hb (character row 25 + hb) with a one-row window; tmp4 = the row
RROWCLR:
        lda #28
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        lda hb
        clc
        adc #25
        sta tmp4
        jsr OSWRCH
        lda #39
        jsr OSWRCH
        lda tmp4
        jsr OSWRCH
        lda #12
        jmp OSWRCH

.endif
.ifdef LEGACY
ROSTERO: ldx #<WIN_FULL
        ldy #>WIN_FULL
        jsr PRINTZ
        ldx #0
@hero:  stx hb
        jsr HEROPTR
        lda #31
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        lda hb
        clc
        adc #25
        jsr OSWRCH
        ldy #0
        lda (pH),y
        bne @there
        ldx #38
        jsr SPACES
        jmp @next
@there: ldy #0
@nm:    lda (pH),y              ; 15-character name
        cmp #$80
        bcc @ch
        lda #' '
@ch:    jsr OSWRCH
        iny
        cpy #15
        bne @nm
        ldx #1
        jsr SPACES
        ldy #CH_AC              ; armour class: clamp to 20, two-character readout
        lda (pH),y
        clc                     ; (The Traveller's Tune on the road: part of the C64's armour class, song.s)
        adc tsac
        cmp #$15
        bcc @ac
        lda #$14
@ac:    asl
        jsr PAIR
        ldx #1
        jsr SPACES
        ldy #CH_COND_LO         ; dead if no hit points left and no status
        lda (pH),y
        ldy #CH_COND_HI
        ora (pH),y
        bne @st
        ldy #CH_STATUS
        lda (pH),y
        bne @st
        lda #3
        sta (pH),y
@st:    ldy #CH_STATUS
        lda (pH),y
        beq @hits
        asl                     ; condition name: 4 characters at $42 + 4 * status
        asl
        clc
        adc #$42
        pha
        jsr PAIR
        pla
        clc
        adc #2
        jsr PAIR
        jmp @cond
@hits:  ldy #CH_HITS_LO
        lda (pH),y
        sta tn
        ldy #CH_HITS_HI
        lda (pH),y
        sta t2
        lda #4
        sta wid
        jsr PNUMW
@cond:  ldx #1
        jsr SPACES
        ldy #CH_COND_LO
        lda (pH),y
        sta tn
        ldy #CH_COND_HI
        lda (pH),y
        sta t2
        lda #4
        sta wid
        jsr PNUMW
        ldx #1
        jsr SPACES
        ldy #CH_SP_LO
        lda (pH),y
        sta tn
        ldy #CH_SP_HI
        lda (pH),y
        sta t2
        lda #3
        sta wid
        jsr PNUMW
        ldx #1
        jsr SPACES
        ldy #CH_CLASS           ; class abbreviation
        lda (pH),y
        cmp #$0A
        bcc @cls
        lda #$0A
@cls:   asl
        clc
        adc #$2A
        jsr PAIR
@next:  ldx hb
        inx
        cpx #7
        beq @fin
        jmp @hero
@fin:    jmp RESTOREWIN
.endif

; ---- enter_text / input_text_line: panel line editor, <= 15 characters, ESC or an empty line aborts (carry set) ----
; result: TEXTBUF padded with spaces + $FF, nlen = typed length
TEXTIN: lda #'>'
        jsr OSWRCH
        inc pcol
        lda #0
        sta nlen
@key:   jsr GETKEY
        cmp #13
        beq @fin
        cmp #27
        bne @nesc
        lda #0
        sta nlen
        beq @fin
@nesc:  cmp #127                ; delete
        bne @chr
        lda nlen
        beq @key
        dec nlen
        dec pcol
        lda #127
        jsr OSWRCH
        jmp @key
@chr:   cmp #32
        bcc @key
        cmp #127
        bcs @key
        cmp #'a'                ; names are upper case
        bcc @st
        cmp #'z'+1
        bcs @st
        and #$DF
@st:    ldx nlen
        sta TEXTBUF,x
        jsr OSWRCH
        inc pcol
        inc nlen
        lda nlen
        cmp #15
        bcc @key
@fin:   jsr NEWLINE
        lda nlen
        pha
        tax
        lda #' '
@pad:   cpx #16
        bcs @pd
        sta TEXTBUF,x
        inx
        bne @pad
@pd:    lda #$FF
        sta TEXTBUF+15
        pla
        beq @abort
        clc
        rts
@abort: sec
        rts


; hero number prompt (enter_hero_num): 1-6 -> hb/pH, carry clear; any other key: carry set, a = key; an empty slot is ignored
ENTERHERO:
@k:     jsr GETKEY
        sta tmp
        sec
        sbc #'1'
        bcc @c
        cmp #6
        bcs @c
        clc
        adc #1
        sta hb
        tax
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @k
        clc
        rts
@c:     lda tmp
        and #$DF
        sec
        rts
