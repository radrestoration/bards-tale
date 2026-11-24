; Bard's Tale BBC Master port - Temple, Roscoe's, the tavern and the Review Board's advancement.
; Ports of proc_temple.asm, proc_roscoe.asm, order_drink.asm, talk_barkeeper.asm, do_advancement.asm, calc_xp_for_level.asm,
; compare_char_attrs.asm, copy_char_params.asm, adjust_stat_floor.asm, add_16bit_carry.asm, check_hero_status.asm.
.segment "OVL"

.pushseg
.segment "CODE"                         ; (resident: a level drain in a fight needs it too - fight.s FOEFX)
CL13:       .repeat 10, i
            .byte i * 13
            .endrepeat
; ---------------- experience (calc_xp_for_level) ----------------
; XP needed to leave level tn/t2 for the hero's class -> BCDBUF.  Levels 1..12 come from the class row; beyond 12 each level adds 200000.
XPREQ:  ldy #CH_CLASS
        lda (pH),y
        tax
        lda CL13,x
        sta tmp3
        lda t2
        bne @hi
        lda tn
        cmp #13
        bcs @hi
        clc
        adc tmp3
        tax
        lda B4_XP,x
        jmp PRICE12
@hi:    lda tmp3
        clc
        adc #12
        tax
        lda B4_XP,x
        jsr PRICE12
        sec
        lda tn
        sbc #12
        sta tn
        lda t2
        sbc #0
        sta t2
@add:   lda tn
        ora t2
        beq @ret
        inc BCDBUF+6                    ; + 2 x 10^5
        inc BCDBUF+6
        ldx #6
@c:     lda BCDBUF,x
        cmp #10
        bcc @nx
        sbc #10
        sta BCDBUF,x
        dex
        inc BCDBUF,x
        jmp @c
@nx:    lda tn
        bne @d
        dec t2
@d:     dec tn
        jmp @add
@ret:   rts
.popseg
patient:    .byte 0                     ; slot of the hero being treated
templetmr:  .byte 0                     ; VAR_TEMPLE_TIMER: 1 = the cure is a level restore

; ---------------- shared helpers ----------------
; print the hero's name without trailing spaces (PRINT_IX_HERO_NAME)
PHNAME: ldy #14
@t:     lda (pH),y
        cmp #' '
        bne @f
        dey
        bpl @t
@f:     sty tmp4
        ldy #0
@p:     lda (pH),y
        jsr OSWRCH
        inc pcol
        cpy tmp4
        beq @d
        iny
        bne @p
@d:     lda #' '
        jsr OSWRCH
        inc pcol
        rts
; tn/t2 (16 bit) -> BCDBUF (12 digits)
N16BUF: jsr PNUM
        ldx #11
        lda #0
@z:     sta BCDBUF,x
        dex
        bpl @z
        ldx #4
@c:     lda DBUF,x
        and #$0F
        sta BCDBUF+7,x
        dex
        bpl @c
        rts
; print tn/t2 without leading spaces
PRNUM:  lda tn                          ; (PNUM consumes the number: keep it for the price buffer)
        pha
        lda t2
        pha
        jsr PNUM
        ldx #0
@s:     cpx #4
        beq @p
        lda DBUF,x
        cmp #'0'
        bne @p
        inx
        bne @s
@p:     lda DBUF,x
        jsr OSWRCH
        inc pcol
        inx
        cpx #5
        bne @p
        pla
        sta t2
        pla
        sta tn
        rts
RECALCALL:
        ldx #1
@h:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        jsr CALCAC
@n:     ldx hb
        inx
        cpx #7
        bne @h
        jmp ROSTER
; payer prompt common tail: "Who will pay? (1-6)", then the gold check; carry set = cancelled or too poor (a = 0 cancelled, 1 poor)
; the price is in BCDBUF; on success the payer's gold has been reduced and hb is the PATIENT again
PAYUP:  lda #$17
        jsr PCITY                       ; "Who will pay?"
        lda #$44
        jsr PMAIN                       ; "(1-6)"
        lda hb
        sta patient
        jsr ENTERHERO
        bcc @who
        lda #0
        sec
        rts
@who:   jsr POOR
        beq @pay
        jsr NEWLINE
        jsr NEWLINE
        lda #$1B
        jsr PMAIN                       ; "Not enough "
        lda #$7B
        jsr PMAIN                       ; "gold."
        jsr DELAY
        lda patient
        sta hb
        lda #1
        sec
        rts
@pay:   jsr GOLDSUB
        lda patient
        sta hb
        jsr SETHERO
        clc
        rts

; hero experience against BCDBUF: a = 1 if the hero has less than the amount
EXPLESS:ldy #CH_EXP
        ldx #0
@c:     lda (pH),y
        cmp BCDBUF,x
        bne @d
        iny
        inx
        cpx #12
        bne @c
        lda #0
        rts
@d:     bcs @ok
        lda #1
        rts
@ok:    lda #0
        rts
; BCDBUF := BCDBUF - hero experience (get_attr_param)
BUFSUBEXP:
        lda #0
        sta tmp3
        ldx #11
@l:     txa
        clc
        adc #CH_EXP
        tay
        lda (pH),y
        clc
        adc tmp3
        sta stk
        lda BCDBUF,x
        sec
        sbc stk
        ldy #0
        sty tmp3
        bcs @ok
        clc
        adc #10
        inc tmp3
@ok:    sta BCDBUF,x
        dex
        bpl @l
        rts
; the hero's level -> tn/t2
GETLEVEL:
        ldy #CH_LVL-1
        lda (pH),y
        sta t2
        iny
        lda (pH),y
        sta tn
        rts

; ============================ the Temple ============================
; entered with hb = the hero to heal (enter_temple)
TEMPLEHERO:
@enter: jsr SETHERO
        lda hb
        sta patient
        jsr CLRP
        jsr PHNAME
        ldy #CH_STATUS
        lda (pH),y
        bne @bad
        ldx #3                          ; compare_char_attrs: parameters equal to the "drained stats" template?
@cmp:   ldy #CH_PARAMS
        txa
        clc
        adc #CH_PARAMS
        tay
        lda (pH),y
        cmp B4_SWAPTPL,x
        bne @health
        dex
        bpl @cmp
        lda #2                          ; status 2 = drained stats (what the stat-swap effect sets)
        ldy #CH_STATUS
        sta (pH),y
@bad:   lda #$5F
        jsr PCITY                       ; "is in bad shape, indeed."
        ldy #CH_STATUS
        lda (pH),y
        jmp @cost
@health:lda #0
        sta templetmr
        ldy #CH_HITS_LO                 ; missing hit points = max - current
        lda (pH),y
        ldy #CH_COND_LO
        sec
        sbc (pH),y
        sta tn
        ldy #CH_HITS_HI
        lda (pH),y
        ldy #CH_COND_HI
        sbc (pH),y
        sta t2
        ora tn
        beq @level
        lda #$61
        jsr PCITY                       ; "has wounds which need tending."
        lda tn                          ; 10 gold per missing hit point
        sta ra
        lda t2
        sta cl
        lda #0
        sta tn
        sta t2
@w:     lda ra
        ora cl
        bne :+
        jmp @priced
:       lda tn
        clc
        adc #10
        sta tn
        bcc @wn
        inc t2
@wn:    lda ra
        bne @wd
        dec cl
@wd:    dec ra
        jmp @w
@level: ldy #CH_MAXLVL-1                ; max level above the current level: drained
        lda (pH),y
        ldy #CH_LVL-1
        cmp (pH),y
        beq @lo
        bcs @drained
        jmp @none
@lo:    ldy #CH_MAXLVL
        lda (pH),y
        ldy #CH_LVL
        cmp (pH),y
        beq @none
        bcc @none
@drained:
        inc templetmr
        lda #$62
        jsr PCITY                       ; "has been drained of life force."
        lda #8
        jmp @cost
@none:  lda #$5E
        jsr PCITY                       ; "does not require any healing."
        jmp DELAY
@cost:  asl                             ; price word for the ailment x the hero's level (at most 13)
        tax
        lda B4_TEMPLE,x
        sta ra
        lda B4_TEMPLE+1,x
        sta cl
        ldy #CH_LVL-1
        lda (pH),y
        bne @m13
        iny
        lda (pH),y
        cmp #14
        bcs @m13
        jmp @mul
@m13:   lda #13
@mul:   sta tmp4
        lda #0
        sta tn
        sta t2
@ml:    lda tmp4
        beq @priced
        lda tn
        clc
        adc ra
        sta tn
        lda t2
        adc cl
        sta t2
        dec tmp4
        jmp @ml
@priced:lda #$5D
        jsr PCITY                       ; "It will cost"
        lda #' '
        jsr OSWRCH
        inc pcol
        jsr PRNUM
        lda #$6F
        jsr PCITY                       ; " in gold."
        jsr N16BUF
        jsr PAYUP
        bcc @pay
        cmp #0
        beq @ret                        ; cancelled
        jmp @enter                      ; too poor: the same patient again
@ret:   rts
@pay:   ldy #CH_STATUS                  ; the cure
        lda (pH),y
        beq @restore
        pha
        lda #0
        sta (pH),y
        ldy #$4E
        sta (pH),y                      ; former health
        pla
        cmp #2
        bne @n2
        ldy #0                          ; copy_char_params: backup (+$60) back over the live parameters (+$10)
@cp:    tya
        clc
        adc #CH_PARAMS
        tax
        tya
        clc
        adc #$60
        sta tmp3
        txa
        pha
        ldy tmp3
        lda (pH),y
        tax
        pla
        tay
        txa
        sta (pH),y
        tya
        sec
        sbc #CH_PARAMS
        tay
        iny
        cpy #4
        bne @cp
        jmp @fixhp
@n2:    cmp #6
        bne @fixhp
        lda #0                          ; possessed: current hit points = 1
        ldy #CH_COND_HI
        sta (pH),y
        lda #1
        ldy #CH_COND_LO
        sta (pH),y
        jmp @healed
@fixhp: ldy #CH_COND_HI                 ; revived with at least 1 hit point
        lda (pH),y
        ldy #CH_COND_LO
        ora (pH),y
        bne @healed
        lda #1
        sta (pH),y
        jmp @healed
@restore:
        lda templetmr
        beq @hp
        dec templetmr                   ; level restore: level = max level, experience = what that level needs
        ldy #CH_MAXLVL-1
        lda (pH),y
        sta t2
        ldy #CH_LVL-1
        sta (pH),y
        ldy #CH_MAXLVL
        lda (pH),y
        sta tn
        ldy #CH_LVL
        sta (pH),y
        lda tn                          ; threshold of the level below
        bne @d1
        dec t2
@d1:    dec tn
        jsr XPREQ
        ldx #0
        ldy #CH_EXP
@cx:    lda BCDBUF,x
        sta (pH),y
        iny
        inx
        cpx #12
        bne @cx
        jmp @healed
@hp:    ldy #CH_HITS_HI                 ; full hit points
        lda (pH),y
        ldy #CH_COND_HI
        sta (pH),y
        ldy #CH_HITS_LO
        lda (pH),y
        ldy #CH_COND_LO
        sta (pH),y
@healed:lda #$0A
        jsr PCITY                       ; "The priests lay hands on him..."
        jsr DELAY
        lda #$60
        jsr PCITY                       ; "...and he is healed!"
        jsr RECALCALL
        jmp DELAY

; ============================ Roscoe's Energy Emporium ============================
ROSCOEHERO:
@enter: jsr SETHERO
        lda hb
        sta patient
        jsr CLRP
        jsr PHNAME
        ldy #CH_SPMAX_LO                ; missing spell points
        lda (pH),y
        ldy #CH_SP_LO
        sec
        sbc (pH),y
        sta ra
        ldy #CH_SPMAX_LO-1
        lda (pH),y
        ldy #CH_SP_HI
        sbc (pH),y
        sta cl
        ora ra
        bne @need
        lda #$7E
        jsr PCITY                       ; "does not require restoration."
        jmp DELAY
@need:  lda #$7F
        jsr PCITY                       ; "has some definite spell point problems."
        lda #$5D
        jsr PCITY                       ; "It will cost"
        lda #' '
        jsr OSWRCH
        inc pcol
        lda #0                          ; 15 gold per missing spell point
        sta tn
        sta t2
@c:     lda ra
        ora cl
        beq @priced
        lda tn
        clc
        adc #15
        sta tn
        bcc @cn
        inc t2
@cn:    lda ra
        bne @cd
        dec cl
@cd:    dec ra
        jmp @c
@priced:jsr PRNUM
        jsr N16BUF
        jsr PAYUP
        bcc @pay
        cmp #0
        beq @ret
        jmp @enter
@ret:   rts
@pay:   ldy #CH_SPMAX_LO-1
        lda (pH),y
        ldy #CH_SP_HI
        sta (pH),y
        ldy #CH_SPMAX_LO
        lda (pH),y
        ldy #CH_SP_LO
        sta (pH),y
        lda #$2A
        jsr PCITY                       ; "Roscoe re-energizes him."
        jsr DELAY
        jmp ROSTER

; ============================ the tavern ============================
; key in a (upper case): O / T; returns carry set if the tavern screen should be redrawn
TAVERNKEY:
        cmp #'O'
        bne :+
        jmp ORDER
:       cmp #'T'
        bne :+
        jmp TALK
:       clc
        rts
DRINKKEYS: .byte "ABMFGW"
ORDER:  jsr CLRP
        lda #$1E
        jsr PMAIN                       ; "Who will "
        lda #$73
        jsr PCITY                       ; "drink?"
        lda #$44
        jsr PMAIN                       ; "(1-6)"
        jsr ENTERHERO
        bcc @who
        sec
        rts
@who:   jsr CLRP
        lda #$1A
        jsr PCITY                       ; "Seat thyself,"
        jsr PHNAME
        lda #$76
        jsr PCITY                       ; ". We've got..."
        ldx #5                          ; number of drinks: 5, six at the Scarlet Bard (y = 5, x = $1C)
        lda posy
        cmp #5
        bne @nowine
        lda posx
        cmp #$1C
        bne @nowine
        lda #$1B
        jsr PCITY                       ; "(W)ine"
        ldx #6
@nowine:stx tn
        lda #$1F
        jsr PCITY                       ; "What'll it be?"
        jsr GETKEY
        and #$DF
        sta tmp
        ldx tn                          ; match from the last drink down: b = the drink's number
@m:     lda DRINKKEYS-1,x
        cmp tmp
        beq @drink
        dex
        bne @m
        sec
        rts
@drink: stx tn
        jsr NEWLINE
        jsr NEWLINE
        lda tn
        cmp #4
        beq @ill
        cmp #5
        beq @girls
        cmp #6
        beq @wine
        lda #$79
        jsr PCITY                       ; "(Burp!) Not too bad."
        jmp @bard
@ill:   lda #$1D
        jsr PCITY                       ; "You don't feel too well."
        jmp @bard
@girls: lda #$1E
        jsr PCITY                       ; "The girls in the tavern are not impressed."
        jsr DELAY
        sec
        rts
@wine:  lda #$1C
        jsr PCITY                       ; "The barkeep says, 'Go down to the cellar and pick out a bottle.'"
        jsr DELAY
        lda #2                          ; down to the Cellars (level 2, teleport mode 0, arrival at (0, 0) facing north)
        ldx #0
        ldy #0
        jsr ENTERLEVEL
        sec
        rts
@bard:  jsr SETHERO                     ; a Bard's songs are refreshed by drinking
        ldy #CH_CLASS
        lda (pH),y
        cmp #6
        bne @nb
        ldy #CH_LVL
        lda (pH),y
        ldy #CH_BARD
        sta (pH),y
@nb:    jsr DELAY
        sec
        rts

TALK:   jsr CLRP
        lda #$1E
        jsr PMAIN                       ; "Who will "
        lda #$74
        jsr PCITY                       ; "talk to the barkeep?"
        lda #$44
        jsr PMAIN
        jsr ENTERHERO
        bcc @who
        sec
        rts
@who:   lda hb
        sta patient
        jsr CLRP
        lda #$77
        jsr PCITY                       ; "'Talk ain't cheap,' the barkeep says. How much will you tip him?"
        jsr TEXTIN                      ; the tip: 1-3 digits
        bcc @got
        sec
        rts
@got:   lda nlen
        cmp #4
        bcc @len
        sec
        rts
@len:   lda #0                          ; ascii_to_num: digits -> BCDBUF (right aligned)
        ldx #11
@z:     sta BCDBUF,x
        dex
        bpl @z
        ldx nlen
        ldy #11
@d:     dex
        bmi @parsed
        lda TEXTBUF,x
        sec
        sbc #'0'
        bcc @bad
        cmp #10
        bcs @bad
        sta BCDBUF,y
        dey
        jmp @d
@bad:   sec
        rts
@parsed:jsr SETHERO
        jsr POOR
        beq @give
        jsr NEWLINE
        jsr NEWLINE
        lda #$1B
        jsr PMAIN
        lda #$7B
        jsr PMAIN
        jsr DELAY
        sec
        rts
@give:  jsr GOLDSUB
        ldx #0                          ; magnitude of the tip: first non-zero digit
@f:     cpx #12
        beq @zero
        lda BCDBUF,x
        bne @nz
        inx
        bne @f
@zero:  lda #$78
        jsr PCITY                       ; "'Money talks, buddy,' he says."
        jsr DELAY
        sec
        rts
@nz:    sta tn
        lda #11
        stx tmp3
        sec
        sbc tmp3                        ; 11 - position = the digit's decimal place
        asl
        asl
        sta tmp3                        ; * 4
        lda tn
        cmp #5
        bcc @small
        inc tmp3
        inc tmp3
@small: jsr CLRP
        jsr RND
        and #3
        clc
        adc tmp3
        tax
        lda B4_RUMOR,x
        jsr PCITY
        lda #$4B
        jsr PCITY                       ; "the barkeep whispers."
        jsr ANYKEY
        sec
        rts

; ============================ Review Board: advancement ============================
; key in a (upper case): A.  Returns carry set when the screen should be redrawn.
REVIEWKEY:
        cmp #'A'
        bne :+
        jmp ADVANCE
:       cmp #'S'
        bne :+
        jmp SPELLACQ
:       cmp #'C'
        bne :+
        jmp CLASSCHG
:       clc
        rts
ADVANCE:
@again: jsr CLRP
        lda #$0B
        jsr PCITY                       ; "The Guild leaders "
        lda #$69
        jsr PCITY                       ; "prepare to weigh thy merits."
        lda #$0F
        jsr PCITY                       ; "Who shall be reviewed?"
        lda #$44
        jsr PMAIN
        jsr ENTERHERO
        bcc @who
        sec
        rts
@who:   ldy #CH_STATUS                  ; dead, stoned or paralysed heroes cannot be reviewed
        lda (pH),y
        cmp #3
        bcc @ok
        cmp #6
        bcs @ok
        sec
        rts
@ok:    jsr CLRP
        lda #$0B
        jsr PCITY
        lda #$68
        jsr PCITY                       ; "deem that "
        jsr PHNAME
        jsr GETLEVEL
        jsr XPREQ                       ; what the next level costs
        jsr EXPLESS
        beq @earned
        lda #$6C
        jsr PCITY                       ; " still needeth "
        jsr BUFSUBEXP
        lda #1
        sta wid
        jsr PRBCD
        lda #$6D
        jsr PCITY                       ; " experience points prior to advancement."
        jmp @done
@earned:lda #$6B
        jsr PCITY                       ; " hath earned a level of advancement..."
        ldy #CH_LVL                     ; level and maximum level go up by one
        lda (pH),y
        clc
        adc #1
        sta (pH),y
        dey
        lda (pH),y
        adc #0
        sta (pH),y
        ldy #CH_MAXLVL
        lda (pH),y
        clc
        adc #1
        sta (pH),y
        dey
        lda (pH),y
        adc #0
        sta (pH),y
        ldx #3                          ; drained stats (params equal the template) are restored first
@cmp:   txa
        clc
        adc #CH_PARAMS
        tay
        lda (pH),y
        cmp B4_SWAPTPL,x
        bne @ncp
        dex
        bpl @cmp
        ldy #0                          ; copy_char_params
@cpy:   tya
        clc
        adc #$60
        tax
        txa
        sta tmp3
        ldx tmp3
        tya
        pha
        txa
        tay
        lda (pH),y
        sta tmp4
        pla
        tay
        tya
        clc
        adc #CH_PARAMS
        tax
        txa
        pha
        lda tmp4
        ldx #0
        pla
        tay
        sta (pH),y
        tya
        sec
        sbc #CH_PARAMS
        tay
        iny
        cpy #4
        bne @cpy
@ncp:   jsr UNPACKATTR
        ldy #CH_CLASS
        lda (pH),y
        sta cl
        tax
        lda B4_HPMASK,x
        sta tmp3
        jsr RND
        and tmp3
        sta tmp3                        ; b = hit point roll
        lda ATTR+1                      ; adjust_stat_floor with IQ: b += max(0, IQ - 14) + 1
        jsr STATFLOOR
        lda tmp3
        jsr ADDHP                       ; current and maximum hit points
        lda cl
        beq @melee
        cmp #5
        beq @rogue
        bcs @after
        jsr RND                         ; spell casters (classes 1-4): spell points + (rnd 0..3) + IQ bonus
        and #3
        sta tmp3
        lda ATTR+1
        jsr STATFLOOR
        lda tmp3
        jsr ADDSP
        jmp @stat
@rogue: ldx #0                          ; Rogue: disarm / detect / hide grow with Dx
@rs:    stx tmp4
        jsr SKILLUP
        ldx tmp4
        inx
        cpx #3
        bne @rs
        jmp @stat
@after: lda cl
        cmp #8
        bne @melee2
        ldx #0                          ; Hunter chance
        jsr SKILLUPH
        jmp @stat
@melee2:lda cl
@melee: lda cl                          ; attacks per round for Warrior(0), Paladin(7), Monk(9)
        beq @att
        cmp #7
        beq @att
        cmp #9
        bne @stat
@att:   ldy #CH_LVL-1
        lda (pH),y
        bne @cap
        iny
        lda (pH),y
        sec
        sbc #1
        lsr
        lsr
        cmp #8
        bcc @store
@cap:   lda #7
@store: ldy #$4F
        sta (pH),y
@stat:  jsr RND                         ; one random stat +1 (not above 17): start at a random index, try each
        and #7
        cmp #5
        bcc @si
        sbc #5
@si:    tax
        ldy #5
@fs:    sty tmp4
        lda ATTR,x
        cmp #18
        bcc @raise
        inx
        cpx #5
        bcc @nxs
        ldx #0
@nxs:   ldy tmp4
        dey
        bne @fs
        jmp @pk
@raise: inc ATTR,x
        txa
        clc
        adc #128
        sta tmp4
        lda #$6E
        jsr PCITY                       ; "+1 to"
        lda tmp4
        jsr PCITY                       ; the stat's name
@pk:    jsr PACKATTR
@done:  jsr SETHERO
        jsr CALCAC
        jsr ROSTER
        jsr ANYKEY
        jmp @again

; adjust_stat_floor: tmp3 += max(0, a - 14) + 1
STATFLOOR:
        sec
        sbc #14
        bcs @a
        lda #0
@a:     clc
        adc tmp3
        adc #1
        sta tmp3
        rts
; add a to the current and maximum hit points (add_16bit_carry on COND then HITS)
ADDHP:  sta tmp4
        ldy #CH_COND_LO
        lda (pH),y
        clc
        adc tmp4
        sta (pH),y
        dey
        lda (pH),y
        adc #0
        sta (pH),y
        ldy #CH_HITS_LO
        lda (pH),y
        clc
        adc tmp4
        sta (pH),y
        dey
        lda (pH),y
        adc #0
        sta (pH),y
        rts
ADDSP:  sta tmp4
        ldy #CH_SP_LO
        lda (pH),y
        clc
        adc tmp4
        sta (pH),y
        dey
        lda (pH),y
        adc #0
        sta (pH),y
        ldy #CH_SPMAX_LO
        lda (pH),y
        clc
        adc tmp4
        sta (pH),y
        dey
        lda (pH),y
        adc #0
        sta (pH),y
        rts
; Rogue skill k (x = 0..2 at +$44..): += max(0, Dx - 14) + rnd(0..7), saturating at 255
SKILLUP:txa
        clc
        adc #CH_DISARM
        tay
        jmp SKILLY
SKILLUPH:
        ldy #CH_HUNTER
SKILLY: sty tmp3
        lda ATTR+2
        sec
        sbc #14
        bcs @b
        lda #0
@b:     sta stk
        jsr RND
        and #7
        clc
        adc stk
        ldy tmp3
        clc
        adc (pH),y
        bcc @s
        lda #$FF
@s:     sta (pH),y
        rts

; ============================ Review Board: spells and class change ============================
CASTFIELD: .byte $43, $40, $41, $42     ; CASTER_LEVEL_FIELD, indexed by class - 1: Wizard, Sorcerer, Conjurer, Magician
YNSTR:     .byte " (Y/N) ",0
; choose a hero who casts spells (is_a_spellcaster): a = 1 and hb/pH set, else a = 0
ISCASTER:
        jsr ENTERHERO
        bcs @no
        ldy #CH_CLASS
        lda (pH),y
        beq @nsp
        cmp #5
        bcc @yes
@nsp:   lda #$14
        jsr PCITY                       ; "Thou art "
        lda #$65
        jsr PCITY                       ; "not a spell caster!"
        jsr ANYKEY
@no:    lda #0
        rts
@yes:   lda #1
        rts
; the hero's level in his own art -> a (and y = its offset in the record)
ARTLEVEL:
        ldy #CH_CLASS
        lda (pH),y
        tax
        dex
        ldy CASTFIELD,x
        lda (pH),y
        rts
SPELLACQ:
        jsr CLRP
        lda #$16
        jsr PCITY                       ; "Who seeks knowledge of the mystic arts (1-6)"
        jsr ISCASTER
        bne @c
        sec
        rts
@c:     jsr ARTLEVEL
        sta ra                          ; e = the current level of his art
        cmp #7
        bcc @elig
        lda #$14
        jsr PCITY                       ; "Thou art "
        lda #$64
        jsr PCITY                       ; "at thy highest level of spell ability."
        jmp @wait
@elig:  ldy #CH_LVL-1                   ; a high character level can always advance; otherwise (level + 1) / 2 must exceed the art level
        lda (pH),y
        bne @offer
        iny
        lda (pH),y
        clc
        adc #1
        lsr
        cmp ra
        beq @no
        bcs @offer
@no:    lda #$13
        jsr PCITY                       ; "Thou cannot "
        lda #$67
        jsr PCITY                       ; "acquire new spells yet."
        jmp @wait
@offer: ldy #CH_CLASS
        lda (pH),y
        sta tmp4
        ldx #<B4_T_CLASS
        ldy #>B4_T_CLASS
        jsr GETSTR
        ldy #0
@nm:    lda (pS),y
        beq @nd
        jsr OSWRCH
        inc pcol
        iny
        bne @nm
@nd:    lda #$71
        jsr PCITY                       ; " spell level "
        lda ra
        clc
        adc #'1'
        jsr OSWRCH
        inc pcol
        lda #$72
        jsr PCITY                       ; " will cost thee "
        ldx ra
        lda B4_SPCOST,x
        jsr PRICE12
        lda #1
        sta wid
        jsr PRBCD
        jsr POOR
        pha
        lda #$6F
        jsr PCITY                       ; " in gold. "
        pla
        beq @ask
        lda #$15
        jsr PCITY                       ; "The Spell Sages "
        lda #$70
        jsr PCITY                       ; "refuse to teach you until you can pay!"
        jmp @wait
@ask:   lda #$18
        jsr PCITY                       ; "Will you pay"
        ldx #<YNSTR
        ldy #>YNSTR
        jsr PSTRZ
        jsr GETKEY
        and #$DF
        cmp #'Y'
        beq @pay
        sec
        rts
@pay:   jsr GOLDSUB
        jsr CLRP
        jsr NEWLINE
        jsr NEWLINE
        lda #$15
        jsr PCITY                       ; "The Spell Sages "
        lda #$63
        jsr PCITY                       ; "have taught you the lore."
        jsr ARTLEVEL
        clc
        adc #1
        sta (pH),y
@wait:  jsr ANYKEY
        sec
        rts

CLASSCHG:
        jsr CLRP
        lda #$10
        jsr PCITY                       ; "Which mage seeks to change his class?"
        lda #$44
        jsr PMAIN
        jsr NEWLINE
        jsr ISCASTER
        bne @c
        sec
        rts
@c:     jsr ARTLEVEL
        cmp #3
        bcs @try
        lda #$11
        jsr PCITY                       ; "Thou must know at least 3 spell levels in your present art first."
        jmp @wait
@try:   jsr CLRP
        jsr PHNAME
        jsr NEWLINE
        ldx #0                          ; the four spell levels: Sorc, Conj, Magi, Wizd (+$40..+$43)
@lv:    stx tmp4
        lda LVLNAMES,x
        jsr OSWRCH
        lda LVLNAMES+4,x
        jsr OSWRCH
        lda LVLNAMES+8,x
        jsr OSWRCH
        lda LVLNAMES+12,x
        jsr OSWRCH
        lda #' '
        jsr OSWRCH
        txa
        clc
        adc #$40
        tay
        lda (pH),y
        clc
        adc #'0'
        jsr OSWRCH
        jsr NEWLINE
        ldx tmp4
        inx
        cpx #4
        bne @lv
        jsr NEWLINE
        ldx #0                          ; known classes
        stx rnd1
        ldy #CH_CLASS-$38+$40
@cnt:   lda (pH),y
        beq @nk
        inc rnd1
@nk:    iny
        cpy #$44
        bne @cnt
        lda rnd1
        cmp #4
        bne @list
        lda #$13
        jsr PCITY                       ; "Thou cannot "
        lda #$66
        jsr PCITY                       ; "change to an old class!"
        jmp @wait
@list:  ldx #0                          ; options: classes not yet known (the Wizard needs two others)
@o:     stx tmp4
        txa
        clc
        adc #$40
        tay
        lda (pH),y
        bne @on
        cpx #3
        bne @show
        lda rnd1
        cmp #2
        bcc @on
@show:  lda tmp4
        clc
        adc #$8E
        jsr PCITY                       ; "(S)orcerer" ...
@on:    ldx tmp4
        inx
        cpx #4
        bne @o
        jsr NEWLINE
        ldx #<ESCABORT
        ldy #>ESCABORT
        jsr PS6
@key:   jsr GETKEY
        cmp #27
        bne @k1
        sec
        rts
@k1:    and #$DF
        ldx #0
@f:     cmp CLASSKEYS,x
        beq @slot
        inx
        cpx #4
        bne @f
        jmp @key
@slot:  stx tmp4
        txa
        clc
        adc #$40
        tay
        lda (pH),y
        bne @key                        ; already known
        lda tmp4
        cmp #3
        bne @apply
        lda rnd1
        cmp #2
        bcc @key
@apply: lda #1
        sta (pH),y
        ldx tmp4                        ; class number: Sorcerer 2, Conjurer 3, Magician 4, Wizard 1
        lda NEWCLASS,x
        ldy #CH_CLASS
        sta (pH),y
        lda #0
        ldy #CH_LVL-1
        sta (pH),y
        ldy #CH_MAXLVL-1
        sta (pH),y
        lda #1
        ldy #CH_LVL
        sta (pH),y
        ldy #CH_MAXLVL
        sta (pH),y
        lda #0                          ; experience cleared
        ldy #CH_EXP
@ce:    sta (pH),y
        iny
        cpy #CH_EXP+12
        bne @ce
        jsr NEWLINE
        lda #$1C
        jsr PMAIN                       ; "Done!"
        jsr ROSTER
@wait:  jsr ANYKEY
        sec
        rts
CLASSKEYS: .byte "SCMW"
NEWCLASS:  .byte 2, 3, 4, 1
LVLNAMES:  .byte "SCMW"                         ; the four names "Sorc", "Conj", "Magi", "Wizd", one character per row of four
           .byte "ooai"
           .byte "rngz"
           .byte "cjid"

; ---------------- the Temple of the Mad God (proc_mad_god) ----------------
; (S)peak to the priest: the secret name TARJAN (exactly 6 letters) admits the party to Catacombs 1 (tape id 8 = level 6, arrival (0, 0) facing north);
; anything else is rebuffed.  An empty line / ESC returns to the temple screen.  Returns 2 = redraw the screen, 0 = not our key.
GODNAME: .byte "TARJAN"
KEYMAD:
        and #$DF
        cmp #'S'
        beq @speak
        cmp #'E'
        bne @none
        lda #1
        rts
@none:  lda #0
        rts
@speak: jsr CLRP
        lda #$26
        jsr PCITY                       ; "Only those who know the name of the Mad one are welcome. What wilt thou say?"
        jsr TEXTIN
        bcs @again
        jsr CLRP
        lda nlen
        cmp #6
        bne @no
        ldx #5
@cmp:   lda TEXTBUF,x
        cmp GODNAME,x
        bne @no
        dex
        bpl @cmp
        jsr NEWLINE
        jsr NEWLINE
        lda #$7D
        jsr PCITY                       ; "'Speak not the name of the High one so loudly ...'"
        jsr DELAY
        lda #6
        ldx #0
        ldy #0
        jsr ENTERLEVEL
        lda #2
        rts
@no:    jsr NEWLINE
        jsr NEWLINE
        lda #$7C
        jsr PCITY                       ; "'Quit thy babbling,' the priest says."
        jsr DELAY
@again: lda #2
        rts

; ============================ dungeon entrances ============================
; flags 8 (tower entrance): T takes the stairs up into the tower, E leaves.  Amber Tower = level 12, Castle = 9, Mangar's Tower = 13 (tape ids 14, 11, 15), arrival (0, 0) facing north.
TOWERLVL: .byte 12, 9, 13
KEYTOWER:
        and #$DF
        cmp #'E'
        bne @t
        lda #1
        rts
@t:     cmp #'T'
        bne @no
        ldy #1
        lda (pdesc),y                   ; the name object: $0A Amber, $0B Castle, $0C Mangar
        sec
        sbc #$0A
        tax
        lda TOWERLVL,x
        ldx #0
        ldy #0
        jsr ENTERLEVEL
        lda #2
        rts
@no:    lda #0
        rts
; the iron gate (feature 13): without a Master Key the party is told whose tower lies beyond, then passes through (GATE_TABLE: y, x, facing)
GATES:  .byte 4, 2, 0,  2, 4, 1,  $1B, $19, 3,  $19, $1B, 2
IRONGATE:
        lda #6+$34
        jsr FINDINN
        jsr SHOWNAME
        lda #$1B
        jsr SHOW_PIC
        jsr CLRP
        lda #$21
        jsr PCITY                       ; "You stand before "
        lda #$53
        jsr PCITY                       ; "an iron gate, beyond which stands "
        lda posy
        cmp #$0E
        bcs @kyl
        ldx #<MANGARSTR
        ldy #>MANGARSTR
        jsr PS6
        jmp @tw
@kyl:   lda #$22
        jsr PCITY                       ; "Kylearan"
@tw:    lda #$7A
        jsr PCITY                       ; "'s tower."
        lda #$51
        jsr PCITY                       ; " Press a key to head back."
        jsr GETKEY
        ldx #0
@g:     lda GATES,x
        cmp posy
        bne @nx
        lda GATES+1,x
        cmp posx
        beq @hit
@nx:    inx
        inx
        inx
        cpx #12
        bne @g
        jmp DISPATCH                    ; (no such gate: nothing happens)
@hit:   lda GATES+2,x
        sta face
        jsr DOWALK                      ; pass_through_gate: one step on, in the gate's direction
        jmp DISPATCH
; the sewer entrance (proc_city_sewers)
SEWERSTR: .byte " (Y/N) ",0
SEWERS: jsr DRAW_VIEW
        jsr CLRP
        lda #8+$34
        jsr FINDINN
        jsr SHOWNAME
        jsr CLRP
        lda #$24
        jsr PCITY                       ; "There is an entrance to the city sewers here. Do you wish to take it?"
        ldx #<SEWERSTR
        ldy #>SEWERSTR
        jsr PSTRZ
        jsr GETKEY
        and #$DF
        cmp #'Y'
        bne @no
        lda #17                         ; arrival (x 17, y 16) with the city facing; teleport mode 3 = the third Sewers level (level 5, tape id 7)
        sta dx
        lda #16
        sta dy
        lda face
        sta dface
        lda #5
        ldx #3
        ldy #1
        jsr ENTERLEVEL
        jmp DISPATCH
@no:    lda #2                          ; declining throws the party to y = 2
        sta posy
        jmp DISPATCH

; ---------------- Guild: (S)ave party / (L)oad party / (Q)uit game ----------------
; The party (the seven hero records) goes to the file BTPARTY on the disc in the drive: *SAVE / *LOAD.  A DOS error (disc full, read only, no such file)
; is caught through BRKV: the message is shown and the call returns with carry set.
PARTYLEN = 7 * CH_SIZE
spsave:     .byte 0
obrk:       .word 0
GCMDBUF:    .res 40
GSAVET:     .byte "*SAVE BTPARTY ",0
GLOADT:     .byte "*LOAD BTPARTY ",0
.pushseg
.segment "STRA"                         ; (ANDY: through COPY6)
GSAVING:    .byte "Saving the party...",13,10,0
GLOADING:   .byte "Loading the party...",13,10,0
.popseg
GBASIC:     .byte "*BASIC",13

; a = byte -> two hex digits into GCMDBUF at x
HEX2:   pha
        lsr
        lsr
        lsr
        lsr
        jsr @d
        pla
@d:     and #$0F
        cmp #10
        bcc @n
        adc #6
@n:     adc #'0'
        sta GCMDBUF,x
        inx
        rts
; the command "<template at pS> <hex address>[ <hex end>]": y = 0 load, 1 save.  Runs it; carry set = a DOS error (already shown)
GFILE:  sty tmp
        ldy #0
        ldx #0
@c:     lda (pS),y
        beq @t
        sta GCMDBUF,x
        inx
        iny
        bne @c
@t:     lda #>HEROES
        jsr HEX2
        lda #<HEROES
        jsr HEX2
        lda tmp
        beq @e
        lda #' '
        sta GCMDBUF,x
        inx
        lda #>(HEROES + PARTYLEN)
        jsr HEX2
        lda #<(HEROES + PARTYLEN)
        jsr HEX2
@e:     lda #13
        sta GCMDBUF,x
        tsx
        stx spsave
        lda $0202                       ; our BRKV only while the command runs
        sta obrk
        lda $0203
        sta obrk+1
        lda #<BRKH
        sta $0202
        lda #>BRKH
        sta $0203
        ldx #<GCMDBUF
        ldy #>GCMDBUF
        jsr OSCLI
        jsr BRKOFF
        clc
        rts
BRKOFF: lda obrk
        sta $0202
        lda obrk+1
        sta $0203
        rts
; BRKV: show the error text, put the sideways bank back, unwind to GFILE's caller with carry set
BRKH:   jsr BRKOFF
        ldy #1
@m:     lda ($FD),y
        beq @d
        jsr OSWRCH
        iny
        bne @m
@d:     lda #DATABANK
        sta ROMSEL_SH
        sta ROMSEL
        ldx spsave
        txs
        sec
        rts
GSAVE:  jsr CLRP
        ldx #<GSAVING
        ldy #>GSAVING
        jsr PRINTZ6
        lda #<GSAVET
        sta pS
        lda #>GSAVET
        sta pS+1
        ldy #1
        jmp GDONEKEY
GLOAD:  jsr CLRP
        ldx #<GLOADING
        ldy #>GLOADING
        jsr PRINTZ6
        lda #<GLOADT
        sta pS
        lda #>GLOADT
        sta pS+1
        ldy #0
GDONEKEY:
        jsr GFILE
        bcs @k
        ldx #<GDONE
        ldy #>GDONE
        jsr PRINTZ6
@k:     jsr GETKEY
        jmp ROSTER
GQUIT:  jsr CLRP
        ldx #<GQUITQ
        ldy #>GQUITQ
        jsr PRINTZ6
        jsr GETKEY
        and #$DF
        cmp #'Y'
        bne @n
        lda #25                         ; the MOS's character shapes back (the game kept text in the soft font: OSBYTE 25,0), the function keys on (225-228 = 1)
        ldx #0
        jsr OSBYTE
        ldy #228
:       tya
        ldx #1
        sty tmp3
        ldy #0
        jsr OSBYTE
        ldy tmp3
        dey
        cpy #224
        bne :-
        ldx #<GBASIC
        ldy #>GBASIC
        jmp OSCLI
@n:     rts

; ---------------- the city '?' (C64 module NM10) ----------------
; "You are on <name> Street." / "You're in an alleyway." / "You're in the Gran Plaz.", then a blank line and "It's now <time of day>."
.include "streets.inc"
CITYQ:  jsr CLRP                        ; (NM10: jsr $0806, the text window cleared)
        lda #0                          ; t0/t1 = posy * 30 + posx
        sta t1
        lda posy
        asl                             ; * 2 (< 60)
        sta t0
        asl
        asl                             ; * 8 (< 256)
        asl
        rol t1
        asl                             ; * 32
        rol t1
        sec
        sbc t0                          ; * 30
        bcs :+
        dec t1
:       clc
        adc posx
        sta t0
        bcc :+
        inc t1
:       ldx #0                          ; walk the runs (one byte each: id * 8 + count - 1): skip whole runs while the index is past them
@run:   lda STRUNS,x
        and #7
        sec                             ; (count - 1 + carry = count)
        adc #0
        sta tmp3
        lda t0
        sec
        sbc tmp3
        tay
        lda t1
        sbc #0
        bcc @hit                        ; index < count: this run
        sta t1
        sty t0
        inx
        bne @run
@hit:   lda STRUNS,x
        lsr
        lsr
        lsr
@id:    beq @alley
        cmp #20
        beq @plaza
        pha
        ldx #<STQON
        ldy #>STQON
        jsr @str
        pla
        tax
        pha
        lda STNHI,x
        tay
        lda STNLO,x
        tax
        jsr @str
        pla
        cmp #12                         ; "a Blue Highway." has no "Street."
        beq @time
        ldx #<STQST
        ldy #>STQST
        bne @msg
@alley: ldx #<STQAL
        ldy #>STQAL
        bne @msg
@plaza: ldx #<STQPL
        ldy #>STQPL
@msg:   jsr @str
@time:  ldx #<STQNOW
        ldy #>STQNOW
        jsr @str
        lda c_outer                     ; ((($EC eor $1F) >> 1) and $0E) / 2
        eor #$1F
        lsr
        lsr
        and #7
        tax
        lda STTHI,x
        tay
        lda STTLO,x
        tax
@str:   stx pS
        sty pS+1
        jmp PSTR

; ---------------- the city's guardians (C64 module NM11; Z80 proc_guardian) ----------------
; Ten statues guard gates.  Arriving with the facing in GDDIR (from the gate's own side) passes and the statue is gone; otherwise its text, the picture
; (by night another one), "(A)ttack it / (L)eave it and head back".  A: a fight against one of it (C64: $03B0 = id, $3A = 0, $03B8 = 1, no chest); won:
; the statue is gone; fled: the screen again; wiped out: back at the Guild.  L: one square back, the facing kept.  The C64 defaults to statue 0
; when the square is in no entry (as the Z80).
.include "guard.inc"
gdi:    .byte 0
GUARDIAN:
        jsr CLRP
        ldx #0
@f:     lda posy
        cmp GDY,x
        bne @nx
        lda posx
        cmp GDX,x
        beq @got
@nx:    inx
        cpx #10
        bcc @f
        ldx #0
@got:   stx gdi
        lda GDDIR,x
        cmp face
        beq @pass
        lda #$21                        ; "You stand before " "a gate, which is guarded by " (the city pool) + the statue (C64 NM11's text)
        jsr PCITY
        lda #$52
        jsr PCITY
        ldx gdi
        lda GDTLO,x
        sta pS
        lda GDTHI,x
        sta pS+1
        jsr PSTR
        lda #<GDMENU                    ; ". You can:" (A)ttack it (L)eave it ...
        sta pS
        lda #>GDMENU
        sta pS+1
        jsr PSTR
        lda c_part                      ; the picture: by night the other one ($EB)
        beq @day
        lda #GDPICN
        jsr MONPIC2
        jmp @hdr
@day:   lda #GDPICS
        jsr SHOW_PIC
@hdr:   jsr NAMECLR
        lda #<GDNAME
        sta pS
        lda #>GDNAME
        sta pS+1
        jsr NAMETXT
@k:     jsr GETKEY
        and #$DF
        cmp #'L'
        beq @leave
        cmp #'A'
        bne @k
        ldx gdi
        lda GDMON,x
        sta fforce
        jsr FIGHT
        jsr CITYSCREEN
        lda fran
        beq @pass
        jmp GUARDIAN                    ; the party ran: the statue again (C64 $4B)
@pass:  jsr CELLHERE                    ; the statue is gone (cell and 7)
        and #7
        sta (pS),y
        jsr CLRP
        jmp DISPATCH
@leave: lda face
        pha
        eor #2
        sta face
        jsr DOWALK
        pla
        sta face
        jsr CLRP
        jmp DISPATCH

.pushseg
.segment "STRK"                         ; (ANDY &8900: printed through COPY6 - moved here 2026-11-21 for room)
MANGARSTR: .byte "Mangar",0
GDONE:      .byte "Done. Press a key.",0
GQUITQ:     .byte "Quit the game? [Y-N]",0
.popseg