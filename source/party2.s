; Bard's Tale BBC Master port - the party, the city-only part: Guild character creation / removal and their helpers.
; Ports of create_char.asm, remove_char.asm, find_hero_by_name.asm, clean_hero_memory.asm, pack/unpack_hero_attrs.asm.
; Lives in the city overlay (segment OVL, $6000): the shared party helpers (RND, ROSTER, TEXTIN, ...) stay in party.s.
.segment "OVL"

; ---- clean_hero_memory: slot at pH -> empty ----
CLEANHERO:
        ldy #0
        tya
        sta (pH),y              ; first byte 0 = no hero
        lda #' '
        iny
@n:     sta (pH),y              ; name spaces (+1..+14)
        iny
        cpy #CH_NAMETERM
        bne @n
        lda #$FF
        sta (pH),y              ; name terminator at +$0F
        lda #0
        iny
@a:     sta (pH),y              ; attributes +$10..+$63 zero (+$64, the party position, is left alone)
        iny
        cpy #$64
        bne @a
        rts

; ---- pack_hero_attrs / unpack_hero_attrs: ATTR <-> the two 16-bit words at +$10, +$12 (St:5 IQ:5 spare:1 Dx:5, Cn:5 Lk:5 spare:1 x:5) ----
PACKATTR:
        ldx #0
        ldy #CH_PARAMS
@w:     lda ATTR,x              ; St
        asl
        asl
        asl
        sta tmp3
        lda ATTR+1,x            ; IQ
        lsr
        lsr
        ora tmp3
        sta (pH),y              ; high byte = St << 3 | IQ >> 2
        iny
        lda ATTR+1,x
        and #3
        lsr                     ; (IQ & 3) << 6
        ror
        ror
        ora ATTR+2,x            ; | Dx
        sta (pH),y
        iny
        inx
        inx
        inx
        cpx #6
        bne @w
        rts
UNPACKATTR:
        ldx #0
        ldy #CH_PARAMS
@w:     lda (pH),y
        lsr
        lsr
        lsr
        sta ATTR,x              ; top 5 bits
        lda (pH),y
        and #7
        asl
        asl
        sta tmp3
        iny
        lda (pH),y
        asl
        rol
        rol
        and #3
        ora tmp3
        sta ATTR+1,x            ; next 5 bits
        lda (pH),y
        and #$1F
        sta ATTR+2,x            ; low 5 bits
        iny
        inx
        inx
        inx
        cpx #6
        bne @w
        rts


; ---- find_hero_by_name: slots 6..1 against TEXTBUF -> carry set + hb if found ----
FINDNAME:
        ldx #6
@h:     stx hb
        jsr HEROPTR
        ldy #0
@c:     lda (pH),y
        cmp TEXTBUF,y
        bne @no
        iny
        cpy #15
        bne @c
        ldx hb
        sec
        rts
@no:    ldx hb
        dex
        bne @h
        clc
        rts

; ---- remove a hero: later records move up one place, the last slot is emptied (post_combat_cleanup's party compaction) ----
REMOVEHERO:                     ; hb = slot 1..6
@mv:    lda hb
        cmp #6
        beq @last
        tax
        jsr HEROPTR             ; pH = slot
        lda pH
        sta pH2
        lda pH+1
        sta pH2+1
        ldx hb
        inx
        jsr HEROPTR             ; pH = slot above
        ldy #0
@cp:    lda (pH),y
        sta (pH2),y
        iny
        cpy #$64                ; the party-position byte (+$64) stays with the slot
        bne @cp
        inc hb
        jmp @mv
@last:  ldx #6
        jsr HEROPTR
        jmp CLEANHERO

; ---- number of heroes in the party ----
COUNTHEROES:
        lda #0
        sta tmp3
        ldx #1
@c:     jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @e
        inc tmp3
@e:     inx
        cpx #7
        bne @c
        lda tmp3
        rts

; ---- add to the 12-digit decimal field at pH+CH_GOLD (most significant digit first): value in tn (0..255) ----
ADDGOLD:
        lda tn                  ; split into hundreds, tens, units
        ldx #0
@h:     cmp #100
        bcc @t
        sbc #100
        inx
        bne @h
@t:     stx tmp3
        ldx #0
@tt:    cmp #10
        bcc @u
        sbc #10
        inx
        bne @tt
@u:     sta tmp4                ; units
        stx t2                  ; tens
        ldy #CH_GOLD+11
        lda (pH),y
        clc
        adc tmp4
        sta (pH),y
        dey
        lda (pH),y
        clc
        adc t2
        sta (pH),y
        dey
        lda (pH),y
        clc
        adc tmp3
        sta (pH),y
        ldy #CH_GOLD+11         ; convert_12_digits: carry digits >= 10 up
        ldx #12
        lda #0
        sta tmp3
@cv:    lda (pH),y
        clc
        adc tmp3
        ldx #0
        stx tmp3
@sb:    cmp #10
        bcc @ok
        sbc #10
        inc tmp3
        bne @sb
@ok:    sta (pH),y
        dey
        cpy #CH_GOLD-1
        bne @cv
        rts

; ============================ create_char ============================
CREATE: jsr CLRP
        ldx #1                  ; is_roster_full: the first empty slot among 1..6
@f:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @found
        ldx hb
        inx
        cpx #7
        bne @f
        lda #$2E                ; "The roster's full."
        jsr PCITY
        jmp ANYKEY
@found: jsr CLEANHERO
@race:  lda #$2C                ; "Select a race for your character:"
        jsr PCITY
        ldx #0
@rl:    stx tmp4                ; "(n) Race"
        lda #'('
        jsr OSWRCH
        lda tmp4
        clc
        adc #'1'
        jsr OSWRCH
        lda #')'
        jsr OSWRCH
        lda #' '
        jsr OSWRCH
        ldx #<B4_T_RACE
        ldy #>B4_T_RACE
        lda tmp4
        jsr GETSTR
        ldy #0
@rn:    lda (pS),y
        beq @re
        jsr OSWRCH
        iny
        bne @rn
@re:    jsr NEWLINE
        ldx tmp4
        inx
        cpx #7
        bne @rl
        ldx #<ESCABORT
        ldy #>ESCABORT
        jsr PS6
@selr:  jsr GETKEY
        cmp #27
        bne @r1
        jmp CREATE_ABORT
@r1:    cmp #'8'
        bcs @selr
        sec
        sbc #'1'
        bcc @selr
        sta ra
        ldy #CH_RACE
        sta (pH),y
        ; roll the five attributes: race base + 0..7, at most 18
        asl
        asl
        clc
        adc ra                  ; 5 * race
        tax
        ldy #0
@st:    lda B4_RACEBASE,x
        sta tmp3
        jsr RND
        and #7
        clc
        adc tmp3
        cmp #19
        bcc @sv
        lda #18
@sv:    sta ATTR,y
        inx
        iny
        cpy #5
        bne @st
        jsr RND                 ; hit points 4 + 0..15
        and #15
        clc
        adc #4
        ldy #CH_HITS_LO
        sta (pH),y
        ldy #CH_COND_LO
        sta (pH),y
        sta ATTR+5              ; the Z80 also drops it into the scratch byte that becomes the packed spare field
        jsr CLRP
        lda #$2D                ; "Character X"
        jsr PCITY
        ldx #0                  ; show the rolls: "St: nn" ...
@sh:    stx tmp4
        txa
        asl
        tay
        lda ATTRN,y
        jsr OSWRCH
        lda ATTRN+1,y
        jsr OSWRCH
        lda #':'
        jsr OSWRCH
        lda #' '
        jsr OSWRCH
        ldx tmp4
        lda ATTR,x
        sta tn
        lda #0
        sta t2
        lda #2
        sta wid
        jsr PNUMW
        jsr NEWLINE
        ldx tmp4
        inx
        cpx #5
        bne @sh
        jsr NEWLINE
        ; class menu: only the classes open to this race
        lda ra
        asl
        asl
        clc
        adc ra
        asl                     ; 10 * race
        sta tmp3                ; index of the race's row in B4_ELIG
        ldx #0
@cl:    stx tmp4
        txa
        clc
        adc tmp3
        tax
        lda B4_ELIG,x
        beq @skip
        lda #'('
        jsr OSWRCH
        lda tmp4
        clc
        adc #'0'
        jsr OSWRCH
        lda #')'
        jsr OSWRCH
        lda #' '
        jsr OSWRCH
        ldx #<B4_T_CLASS
        ldy #>B4_T_CLASS
        lda tmp4
        jsr GETSTR
        ldy #0
@cn:    lda (pS),y
        beq @ce
        jsr OSWRCH
        iny
        bne @cn
@ce:    jsr NEWLINE
@skip:  ldx tmp4
        inx
        cpx #10
        bne @cl
        ldx #<ESCABORT
        ldy #>ESCABORT
        jsr PS6
@selc:  jsr GETKEY
        cmp #27
        bne @c1
        jsr CLEANHERO
        jmp CREATE
@c1:    sec
        sbc #'0'
        bcc @selc
        cmp #10
        bcs @selc
        sta cl
        clc
        adc tmp3
        tax
        lda B4_ELIG,x
        beq @selc
        lda cl
        ldy #CH_CLASS
        sta (pH),y
        lda #1
        ldy #CH_LVL
        sta (pH),y
        ldy #CH_MAXLVL
        sta (pH),y
        lda cl                  ; class extras
        cmp #3
        bne @n4
        ldy #CH_CONJ
        lda #1
        sta (pH),y
@n4:    lda cl
        cmp #4
        bne @n5
        ldy #CH_MAGI
        lda #1
        sta (pH),y
@n5:    lda cl
        cmp #5
        bne @n6
        lda #20
        ldy #CH_DISARM
        sta (pH),y
        ldy #CH_DETECT
        sta (pH),y
        ldy #CH_HIDE
        sta (pH),y
@n6:    lda cl
        cmp #6
        bne @n8
        ldy #CH_BARD
        lda #1
        sta (pH),y
@n8:    lda cl
        cmp #8
        bne @pk
        ldy #CH_HUNTER
        lda #5
        sta (pH),y
@pk:    jsr PACKATTR
        jsr RND                 ; starting gold 70 + 0..127
        and #$7F
        clc
        adc #70
        sta tn
        jsr ADDGOLD
        lda cl                  ; spell points for Conjurers and Magicians: 8 + 0..15
        cmp #3
        bcc @name
        cmp #5
        bcs @name
        jsr RND
        and #15
        clc
        adc #8
        ldy #CH_SP_LO
        sta (pH),y
        ldy #CH_SPMAX_LO
        sta (pH),y
@name:  jsr CLRP
        lda #$30                ; "Enter the name of the character:"
        jsr PCITY
        jsr TEXTIN
        bcc @named
        jmp CREATE_ABORT        ; (free_hero_slot: the rolled hero is discarded)
@named: ldx hb
        stx tmp4
        jsr FINDNAME            ; a hero of that name already?
        php
        ldx tmp4
        stx hb
        jsr HEROPTR
        plp
        bcc @copy
        lda #$2F                ; "There's already a character of that name in the roster."
        jsr PCITY
        jsr ANYKEY
        jmp @name
@copy:  ldy #0
@cpn:   lda TEXTBUF,y
        sta (pH),y
        iny
        cpy #15
        bne @cpn
        lda #$FF
        sta (pH),y
        jmp ROSTER
CREATE_ABORT:
        jsr CLEANHERO
        rts

; ============================ remove_char ============================
REMOVE: jsr CLRP
        lda #$30                ; "Enter the name of the character:"
        jsr PCITY
        jsr TEXTIN
        bcs @out
        jsr FINDNAME
        bcs @found
        jsr CLRP
        lda #$31                ; "There's no character of that name in the party."
        jsr PCITY
        jmp ANYKEY
@found: jsr REMOVEHERO
        jmp ROSTER
@out:   rts

