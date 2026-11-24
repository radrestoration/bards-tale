.macro JBCS t              ; long-range branches (the chest menu is longer than 127 bytes)
        bcc :+
        jmp t
:
.endmacro
.macro JBNE t
        beq :+
        jmp t
:
.endmacro
.macro JBEQ t
        bne :+
        jmp t
:
.endmacro
; Treasure chests (the level's handle_chest, Z80 levels/level_NN/code/*handle_chest.asm).  After a fight in an AREA (an ambush square, a guardian, a scripted encounter)
; the level's post-combat hook shows a chest: its trap is rolled by the time of day (chest_attr_table: 4 rolls per daypart); while the trap (chestf) is not 0 the
; fight's gold and items are held back.  (E)xamine: a hero spots the trap if a roll (0..255) is not above his AC - once per hero; (O)pen: springs the trap if there is one;
; (D)isarm: type the trap's name (what has been typed must be the beginning of the name); (T)rap zap: the spell TRZP; (L)eave: forfeits the treasure.
; Not ported: the pause after each message (a fixed half second here).  The trap's target is reconstructed from its intent (needle and blade hit the one who opened it, the others
; the whole party): the Z80 loop indexes the target by the trap number.
.segment "FOV"
CHESTKIND:                                      ; chest_attr_table +$10: trap kind by daypart * 4 + a roll of 0..3
        .byte 0,0,1,1, 1,1,2,3, 3,4,4,5, 3,4,5,5, 5,6,6,7, 5,6,7,7
CHESTDICE:                                      ; chest_attr_table +$08: dice per (daypart + 1) by kind
        .byte 1,1,2,4,3,7,1,1
CHESTTYPE:                                      ; chest_attr_table +$00: the effect by kind (0 = plain damage, 1 = poison, 3 = nuts, 5 = possessed)
        .byte 0,1,0,0,1,0,3,5
BITT:   .byte 0,1,2,4,8,16,32,64
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
chestf: .res 1                                 ; the trap: 0 = none / disarmed / sprung, else its kind; nonzero when CHEST returns = no spoils
cexam:  .res 1                                 ; bit mask of the heroes who have examined this chest
.popseg
.segment "CODE2"
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
farea: .res 1 ; 1 while an area fight runs (set by the dungeon's ambush squares, guardians and scripted fights; read by the fight overlay)
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
chestm: .res 1 ; 1 while the chest's spell prompt is open: only TRZP is accepted (and paid)
.popseg
.segment "FOV"
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
copen:  .res 1                                 ; the hero who opened it
.popseg

; the chest menu; returns with chestf = 0 when the treasure may be taken
CHEST:  jsr RND
        and #3
        sta tmp3
        lda c_copy
        asl
        asl
        clc
        adc tmp3
        tax
        lda CHESTKIND,x
        sta chestf
        lda #0
        sta cexam
        lda #35                         ; the chest's picture: C64 picture 35 (nm1c: ldx #$23 / jsr $0803; the Z80's $18 is the same picture in a dungeon)
        jsr MONPIC2
@menu:  jsr CLRP
        lda #6
        jsr CMSG
@key:   jsr GETKEY
        and #$DF
        cmp #'O'
        beq @open
        cmp #'D'
        beq @disarm
        cmp #'T'
        beq @zap
        cmp #'L'
        beq @leave
        cmp #'E'
        bne @key
        jmp @exam
@leave: inc chestf                              ; leave: the treasure is given up
        rts
@open:  ldx #<S_COPEN
        ldy #>S_COPEN
        jsr CPICK
        bcs @menu
        lda chestf
        bne @spring
        rts
@spring:lda hb
        sta copen
        jmp CSPRING
@zap:   ldx #<S_WHOC
        ldy #>S_WHOC
        jsr PRINTZ
        jsr ENTERHERO
        bcs @menu
        lda hb
        sta fh
        lda #0
        sta incombat
        lda #1
        sta chestm
        jsr SPCAST
        lda #0
        sta chestm
        bcs @menu
        bcc @gone
@disarm:ldx #<S_CDISA
        ldy #>S_CDISA
        jsr CPICK
        bcs @menu
        lda #14
        jsr CMSG
        jsr TEXTIN
        lda nlen
        beq @menu
        lda chestf
        beq @gone
        jsr CMATCH
        bcs @spring                             ; a wrong name sets it off (nm1c $BC2E)
        jsr RND                                 ; the name is right: his disarm skill (+$44) against a roll ($BC34)
        sta tmp3
        ldx hb
        jsr HEROPTR
        ldy #CH_DISARM
        lda (pH),y
        cmp tmp3
        bcs @gone
        jsr RND                                 ; failed: one time in four it goes off, else "Disarm failed!" ($BC51)
        and #3
        beq @spring
        lda #17
        jsr CMSG
        jmp @pause
@gone:  lda #13
        jsr CMSG
        lda #0
        sta chestf
        beq @pause
@exam:  ldx #<S_CEXAM
        ldy #>S_CEXAM
        jsr CPICK
        bcs @menu2
        ldx hb
        lda BITT,x
        and cexam
        bne @already
        lda BITT,x
        ora cexam
        sta cexam
        jsr RND
        sta tmp3
        ldx hb
        jsr HEROPTR
        ldy #CH_DETECT                          ; his skill at finding traps (nm1c $BB9C: +$45; the Z80 used the armour class)
        lda (pH),y
        cmp tmp3
        bcc @nothing                            ; rolled above it
        lda chestf
        beq @nothing
        lda #15
        jsr CMSG
        jsr CNAME
        jmp @pause
@nothing:
        lda #11
        .byte $2C                               ; (bit: skips the next lda)
@already:
        lda #12
        jsr CMSG
@pause: lda #8                                  ; (nm1c: lda #8 / jsr $0857 - 1.6 s)
        jsr DELAYU
@menu2: jmp @menu

; the chest's texts (the level texts 6 and 11..16 of every level, which the overlay can no longer read: the level head is swapped out during a fight)
CMSG:   sec
        sbc #6
        asl
        tax
        lda CMT+1,x
        tay
        lda CMT,x
        tax
        cpx #<CT6
        bne :+
        cpy #>CT6
        bne :+
        jsr PS6                         ; (the menu: two strings, COPY6's buffer holds 96 bytes)
        ldx #<CT6B
        ldy #>CT6B
:       jmp PS6
CMT:    .word CT6, 0, 0, 0, 0, CT11, CT12, CT13, CT14, CT15, CT16, CT17
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
CT6:    .byte "There is a chest here. Will you",13,13,"(E)xamine it",13,"(O)pen chest",13,0
CT6B:   .byte "(D)isarm it",13,"(T)rap zap",13,"(L)eave chest",13,13,0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY: printed through COPY6)
CT11:   .byte "You found nothing.",0
CT12:   .byte "He already checked.",0
CT13:   .byte "You disarmed it!",0
CT14:   .byte 13,"Enter trap name:",13,13,0
CT15:   .byte 13,13,"It looks like a ",0
CT16:   .byte 13,13,"You set off a ",0
CT17:   .byte "Disarm failed!",0
S_CEXAM:.byte "examine it?",0
S_CDISA:.byte "disarm it?",0
S_COPEN:.byte "open it?",0
S_CWHO: .byte 13,"Who will ",0
S_C16:  .byte " [1-6]",0
.popseg

; "Who will <x/y> [1-6]": carry set = cancelled or a hero who cannot act; hb = the hero
CPICK:  stx tmp3
        sty tmp4
        ldx #<S_CWHO
        ldy #>S_CWHO
        jsr PRINTZ6
        ldx tmp3
        ldy tmp4
        jsr PRINTZ6
        ldx #<S_C16
        ldy #>S_C16
        jsr PRINTZ6
        jsr ENTERHERO
        bcs @r
        ldx hb
        jsr CANACT
@r:     rts

; the trap's name -> TEXTBUF (from bank 6) and printed; the typed text (TEXTBUF, nlen) is checked by CMATCH first
CNAME:  jsr CNAMEX
        ldx #<TEXTBUF
        ldy #>TEXTBUF
        jmp PRINTZ
CNAMEX: lda chestf
        jsr CNAMEP
        ldy #13
@c:     lda (pS),y
        sta TEXTBUF,y
        dey
        bpl @c
        jmp PAGE4
CNAMEP: pha                                     ; pS -> the name of kind a in bank 6 (paged in, interrupts off until PAGE4)
        jsr PAGE6
        pla
        tax
        lda #<TRAPNM
        sta pS
        lda #>TRAPNM
        sta pS+1
        cpx #0
@a:     beq @d
        lda pS
        clc
        adc #14
        sta pS
        bcc :+
        inc pS+1
:       dex
        jmp @a
@d:     rts
; the whole name must have been typed (nm1c $BC24: the name's letters against the typed ones up to the name's end; more typed after it does not matter) - carry clear = it was
CMATCH: lda chestf
        jsr CNAMEP
        ldy #0
@m:     lda (pS),y
        beq @ok
        cpy nlen
        bcs @bad
        cmp TEXTBUF,y
        bne @bad
        iny
        bne @m
@ok:    jsr PAGE4
        clc
        rts
@bad:   jsr PAGE4
        sec
        rts


; a sprung trap: "You set off a <name>", the damage by the time of day to the one who opened it (needle, blade) or the whole party, and its effect
CSPRING:lda #16
        jsr CMSG
        jsr CNAME
        ldx chestf
        lda CHESTDICE,x
        ldx c_copy
        inx
        sta tmp3
        lda #0
@m:     clc
        adc tmp3
        dex
        bne @m
        sta dice
        lda #0
        sta fdl
        sta fdh
@d:     lda dice
        beq @dd
        jsr RND
        and #3
        sec                                     ; 1..4 each (nm1c $BCB3)
        adc fdl
        sta fdl
        bcc :+
        inc fdh
:       dec dice
        jmp @d
@dd:    lda chestf
        cmp #3
        bcs @all
        ldx copen
        jsr CHIT
        jmp @end
@all:   ldx #0                                  ; every slot, the ally's too (nm1c $BCCD: $44 = 0..6)
@h:     jsr CHIT
        ldx hb
        inx
        cpx #7
        bne @h
@end:   lda #0
        sta chestf
        lda #8                                  ; (nm1c: lda #8 / jsr $0857 - 1.6 s)
        jsr DELAYU
        jmp ROSTER

; slot x (0 = the ally) against the trap (nm1c $BCD3): a saving throw against "monster" level * 16 + 15 (the trap's strength: fsav full / half / resisted = nothing at all),
; then the damage (fdl/fdh, the same roll for everyone, kept in cdl/cdh) and, unless that killed him, the effect (EA4 L5540: poison / nuts only on a healthy one; possession
; takes the dead too: 100 hit points, status 6, hostile - the trap acts as a monster, L572D).  Stoned: nothing; dead: only possession.
.pushseg
.segment "BSSF"
cdl:    .res 2
.popseg
CHIT:   stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @r
        lda fdl
        sta cdl
        lda fdh
        sta cdl+1
        lda c_copy
        asl
        asl
        asl
        asl
        ora #$0F
        jsr FSAVEA
        lda fsav
        beq @x
        cmp #1
        bne :+
        lsr fdh
        ror fdl
:       ldx hb
        jsr HEROPTR
        ldy #CH_STATUS
        lda (pH),y
        cmp #4
        beq @x
        cmp #3
        beq @dead
        jsr HURTHERO
        ldx hb
        jsr HEROPTR
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        bcs @x                                  ; killed: no effect
        ldx chestf
        lda CHESTTYPE,x
        beq @x
        cmp #5
        beq @poss
        cmp #3
        beq @nuts
        lda (pH),y                              ; poison (1): only a healthy hero
        bne @x
        lda #1
        bne @st
@nuts:  lda (pH),y                              ; "nuts" (status 7), also only a healthy hero
        bne @x
        lda #7
@st:    sta (pH),y
@x:     lda cdl
        sta fdl
        lda cdl+1
        sta fdh
@r:     rts
@dead:  ldx chestf
        lda CHESTTYPE,x
        cmp #5
        bne @x
@poss:  lda #6                                  ; possessed (status 6), 100 hit points, hostile
        ldy #CH_STATUS
        sta (pH),y
        ldy #CH_COND_HI
        lda #0
        sta (pH),y
        iny
        lda #100
        sta (pH),y
        lda #1
        ldy #CH_HOST
        sta (pH),y
        bne @x

; ---- item treasure (the end of enemies_killed): one item for each kill whose roll (0..7) came out 0, at least one late in the day when none did, at most 1 (2 from daypart 4 on);
; each goes to a random hero, or the next one with room, tried backwards through all six.  The item = (rnd & mask) + add by daypart, never 0.
; Not ported: the 1 in 8 "special" items (the original gives them state $F0 and names them by their effect). ----
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
itemn:  .res 1                                 ; kills that rolled a drop
istate: .res 1                                 ; the state of the item being given ($F0: special, not identified)
iwho:   .res 1
ICOUNT: .res 1
.popseg
ITEMDROP:
        lda chestf
        bne @r
        lda itemn
        bne :+
        ldx c_copy
        cpx #4
        bcc :+                                  ; (a = 0)
        lda #1                                  ; late in the day: at least one
:       sta ICOUNT
        lda #1
        ldx c_copy
        cpx #4
        bcc :+
        lda #2
:       cmp ICOUNT
        bcs :+
        sta ICOUNT                              ; (the smaller of the two)
:       lda ICOUNT
        bne IDROP1
@r:     rts
IDROP1: ldx c_copy
        lda B4_DPMASK,x
        sta tmp3
        lda B4_DPADD,x
        sta stk
        jsr RND
        and tmp3
        clc
        adc stk
        bne :+
        lda #1
:       sta evitem
        ldx #0                                  ; one time in eight a "special" item: state $F0, not identified - shown by its type until a shop identifies it
        jsr RND                                 ; (EA4 $5D9C: rnd & 7 = 7)
        and #7
        cmp #7
        bne :+
        ldx #$F0
:       stx istate
@pick:  jsr PICKANY                             ; the first to try: the monsters' "any member" pick (EA4 $5DA8 L5C5E, again while it gives the ally):
        bcs @none                               ; not hidden, dead or stoned
        lda hb
        beq @pick
        sta iwho
        lda #6                                  ; six heroes to try
        sta cnt
@try:   ldx iwho
        stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @next
        jsr CANACT
        bcs @next
        jsr GIVEHERO
        bcc IFOUND
@next:  dec iwho
        bne :+
        lda #6
        sta iwho
:       dec cnt
        bne @try
@none:  rts                                     ; (nobody has room: the rest is lost)
IFOUND: lda istate                              ; (GIVEHERO leaves y at the item's state byte)
        sta (pH),y
        jsr BSTART
        lda #13
        jsr APCH
        jsr APHERO
        ldx #<S_FOUND
        ldy #>S_FOUND
        jsr APS6
        lda #' '
        jsr APCH
        ldx evitem
        lda istate
        bpl @nm
        lda B4_SPEC,x                           ; not identified: its type's name (EA4 $5E02: LA3F7 & $0F -> $A577)
        and #$0F
        tax
        ldy ITYPEH,x
        lda ITYPEL,x
        tax
        jsr APS6
        jmp @sh
@nm:    dex
        txa
        ldx #<B4_T_ITEM
        ldy #>B4_T_ITEM
        jsr GETSTR
        jsr APSTR
@sh:    jsr BSHOW
        dec ICOUNT
        beq @fin
        jmp IDROP1
@fin:   rts

; the item types' names (C64 EA4 $A577; sheet.s SHTYPE has them for the hero sheet) - for a dropped item that is not identified
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
IT0: .byte "Item",0
IT1: .byte "Weapon",0
IT2: .byte "Shield",0
IT3: .byte "Armor",0
IT4: .byte "Helm",0
IT5: .byte "Gloves",0
IT6: .byte "Instrument",0
IT7: .byte "Figurine",0
IT8: .byte "Ring",0
IT9: .byte "Wand",0
IT10: .byte "Misc. Item",0
.popseg
ITYPEL: .byte <IT0, <IT1, <IT2, <IT3, <IT4, <IT5, <IT6, <IT7, <IT8, <IT9, <IT10
ITYPEH: .byte >IT0, >IT1, >IT2, >IT3, >IT4, >IT5, >IT6, >IT7, >IT8, >IT9, >IT10
