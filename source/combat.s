; Bard's Tale BBC Master port - combat, part 1: encounters (generate_encounter, calc_monster_hp, encounter / list_enemy_groups).
; Monster ids are 1-based (0 = none); name pool index = id - 1 (print_word dec's).  Names come as singular + plural strings in bank 6.
.segment "CODE2"                        ; (resident: the line builder, the bank paging, what the dungeon and the events read after a fight)
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
GCNT: .res 4 ; members per group (COMBAT_ACTIVE_FLAG, 0 = no group)
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
ep: .res 1 ; write index into ENCBUF
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fplann: .res 1 ; a scripted encounter: its groups (monster id, count) in fplan (cleared by GENENC)
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fplan: .res 8 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fforce: .res 1 ; a guardian: the one monster id this fight is against (cleared by GENENC)
fcount: .res 1 ; its number (0 = one; cleared by GENENC)
fran:   .res 1 ; 1 after FIGHT: the party ran (fight.s)
.popseg
.segment "FOV"
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
GMON:    .res 4                         ; monster id per group (ACTIVE_GUARDIAN)
; GHP: 100 bytes of hit points per group, one per member (the FB7D buffer): the free tail of bank 4 (bank4.inc), not part of the image
NGRP:    .res 1                        ; VAR_ENEMY_COUNT: groups - 1
gb:      .res 1
.popseg
; ENCBUF (160 bytes, the line being built) lives in page 4 (defs.s)
G100LO:  .byte <0, <100, <200, <300
G100HI:  .byte >0, >100, >200, >300

.segment "CODE2"
PAGE6:   sei                            ; page the monster names in (interrupts off until PAGE4)
        lda #6
        sta ROMSEL_SH
        sta ROMSEL
        rts
PAGE4:  lda #DATABANK
        sta ROMSEL_SH
        sta ROMSEL
        cli
        rts

APCH:   stx apx                         ; append the character in a (preserves x and y)
        ldx ep
        sta ENCBUF,x
        inc ep
        ldx apx
        rts
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
apx: .res 1 
.popseg
APSTR:  ldy #0                          ; append the zero-terminated string at pS
@l:     lda (pS),y
        beq @d
        jsr APCH
        iny
        bne @l
@d:     rts
.segment "FOV"

; a fresh encounter (generate_encounter): groups by the daypart's monster band, size and hit points by the tier bytes; one group on the surface, 1-4 underground
GENENC: lda #0
        ldx #3
@z:     sta GCNT,x
        sta GMON,x
        dex
        bpl @z
        lda #<GHP                       ; clear the 400 hit point bytes: one page, then 144
        sta pQ
        lda #>GHP
        sta pQ+1
        lda #0
        tay
@zb:    sta (pQ),y
        iny
        bne @zb
        inc pQ+1
        ldy #144
@zc:    dey
        sta (pQ),y
        bne @zc
        ldx pflag                       ; (P)arty attack while walking: no foes (C64 L4EDD: $E1 -> L4F6E)
        beq :+
        rts
:       lda dunder
        beq @one
        jsr RND
        and #3
        jmp @ng
@one:   lda #0
@ng:    ldx fforce
        beq @nf
        lda #0                          ; a guardian: a single group
@nf:    ldx fplann
        beq :+
        txa
        sec
        sbc #1                          ; a scripted encounter: its groups
:       sta NGRP
        lda #0
        sta gb
@g:     ldx c_copy                      ; monster id = (rnd & mask[daypart]) + add[daypart], never 0
        lda B4_DPMASK,x
        sta tmp3
        lda B4_DPADD,x
        sta stk                         ; (RND uses tmp4)
        jsr RND
        and tmp3
        clc
        adc stk
        bne @idok
        lda #1
@idok:  ldx fforce
        beq @nm
        txa
@nm:    ldx fplann
        beq @gm
        lda gb
        asl
        tax
        lda fplan,x
@gm:    ldx gb
        sta GMON,x
        sta iid
        ldy iid
        lda B4_MENC,y                   ; low 3 bits: group size tier
        sta ra
        and #7
        beq @q1
        tax
        lda B4_RNGMASK,x
        jmp @qm
@q1:    lda #0
@qm:    sta tmp3
        jsr RND
        and tmp3
        clc
        adc #1
        cmp #100
        bcc @qs
        lda #99
@qs:    ldx fforce
        beq @nc
        lda fcount                      ; a guardian: one group of fcount (C64 $03B8, Z80 COMBAT_ACTIVE_FLAG; the dungeon record's count), else a single foe
        bne @nc
        lda #1
@nc:    ldx fplann
        beq @gc
        pha
        lda gb
        asl
        tax
        pla
        lda fplan+1,x
@gc:    ldx gb
        sta GCNT,x
        sta cl                          ; members to roll
        lda G100LO,x                    ; this group's hit point row
        clc
        adc #<GHP
        sta pQ
        lda G100HI,x
        adc #>GHP
        sta pQ+1
        ldy iid
        lda B4_MHPAC,y
        lsr
        lsr
        lsr
        lsr
        sta sgn                         ; flat base
        lda ra
        lsr
        lsr
        lsr
        lsr
        tax
        lda B4_RNGMASK,x
        sta stk                         ; spread mask
        ldy #0
@hp:    jsr RND
        and stk
        clc
        adc sgn
        bcc @hs
        lda #$FF
@hs:    sta (pQ),y
        iny
        cpy cl
        bne @hp
        lda gb
        cmp NGRP
        beq @done
        inc gb
        jmp @g
@done:  lda #0
        sta fforce
        sta fcount
        sta fplann
        rts

; ---- text: build "3 kobolds, 1 hobbit and 2 orcs" in ENCBUF, then print it word-wrapped ----
APNUM:  sta tn                          ; append a (0..99) in decimal
        lda #0
        sta t2
        jsr PNUM
        ldx #3
@s:     lda DBUF,x
        cmp #'0'
        bne @p
        inx
        cpx #4
        bne @s
@p:     lda DBUF,x
        jsr APCH
        inx
        cpx #5
        bne @p
        rts
; append the name of monster id iid: singular (plural = 0) or plural (1)
APNAME: lda iid
        sec
        sbc #1
        asl
        asl
        sta pS                          ; 4 bytes per name: two string pointers
        lda #0
        rol
        sta pS+1
        lda pS
        clc
        adc #<$8000
        sta pS
        lda pS+1
        adc #>$8000
        sta pS+1
        jsr PAGE6
        lda tmp4                        ; 0 singular, 1 plural
        beq @s
        ldy #2
        jmp @r
@s:     ldy #0
@r:     lda (pS),y
        sta pQ
        iny
        lda (pS),y
        sta pQ+1
        ldy #0                          ; copy the string out while the bank is paged in
@c:     lda (pQ),y
        beq @e
        sta tmp3
        sty cnt
        jsr APCH
        ldy cnt
        iny
        bne @c
@e:     jmp PAGE4
; the encounter announcement (encounter + list_enemy_groups): "You face death itself, in the form of: 3 kobolds, 2 orcs and ..."
PRINTENC:
        lda #$23
        jsr PMAIN
        lda #$43
        jsr PMAIN
        jmp LISTGROUPS
LISTGROUPS:
        lda #0
        sta ep
        sta gb
@g:     ldx gb
        lda GCNT,x
        beq @out
        jsr APNUM
        lda #' '
        jsr APCH
        ldx gb
        lda GMON,x
        sta iid
        lda GCNT,x
        ldy #0
        cmp #1
        beq @sing                       ; exactly one: singular, otherwise plural
        iny
@sing:  sty tmp4
        jsr APNAME
        ldx gb
        inx
        cpx #4
        beq @out
        lda GCNT,x
        beq @out
        stx gb
        inx
        cpx #4
        beq @and
        lda GCNT,x
        beq @and
        lda #','
        jsr APCH
        lda #' '
        jsr APCH
        jmp @g
@and:   ldx #<AND_STR
        ldy #>AND_STR
        jsr APS6
        jmp @g
@out:   ldx ep
        lda #0
        sta ENCBUF,x
        lda #<ENCBUF
        sta pS
        lda #>ENCBUF
        sta pS+1
        jmp PSTR
.pushseg
.segment "STRA"
AND_STR: .byte " and ",0
.popseg

; ---- monster pictures (C64 art) loaded on demand: a = monster id (1-based) -> the picture is drawn in the view; carry set if the monster has none ----
; B4_MPGRP[picture id] = which MONn disc file holds it; the file (directory + streams) is *SRLOADed into bank 5 at MPBUF, above the location pictures
.segment "CODE2"                        ; (resident: dungeon events draw the level pictures too, with no fight overlay in)
MPCMD:   .byte "*SRLOAD MON0 AA80 5",13,0
mpgrp:   .byte $FF
MONPIC:  tax
         lda B4_MONPIC,x
         cmp #$FF
         beq MPNONE
         jmp MONPIC2
; a = a level's own event picture ($1C..$21): the same loader, by C64 picture id
MONPIC2: pha
         tay
         lda B4_MPGRP,y
         cmp mpgrp
         beq @have
         sta mpgrp
         ora #'0'
         sta MPCMD+11
         ldx #<MPCMD
         ldy #>MPCMD
         jsr OSCLI
@have:   pla
         asl
         tay
         sei
         lda #PICBANK
         sta ROMSEL_SH
         sta ROMSEL
         lda MPBUF,y
         sta pS
         lda MPBUF+1,y
         sta pS+1
         jsr SHOWP
         clc
         rts
MPNONE:  sec
         rts
.segment "FOV"
