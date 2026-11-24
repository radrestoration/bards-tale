; Bard's Tale BBC Master port - the hero sheet: 1-6 while walking (city and dungeon) and in the Guild.  The C64's (EA3 L124F..L15C4, texts EA4 $A2AE.. / $A606..) as the spec;
; the Z80's print_hero_stats / equip_item / trade_gold / drop_item agree except where noted.  The BBC panel is 16 characters wide (the C64's 18), so the pairs are laid out
; two to a line.  City overlay (segment OVL): underground walk.s OVCALL loads it.
.segment "OVL"
SHPIC:  .byte $10, $11, $1D, $11, $1D, $17, $10, $1F, $17, $1E   ; the class's picture (C64 EA3 L15C4, C64 picture ids: in the MON files)
SHLAB:  .byte "St  IQ  Dx  Cn  Lk  HP  SorcConjMagiWizd"         ; (C64 $A218, $A606; HP = the starting hit points, the packed record's sixth field)
SHMARK: .byte " |^?"                                              ; an item's mark: normal, equipped, not usable, not identified (C64 $A2F3, Z80 ITEM_STATE_MARKERS)
SHTYPE: .byte "Item",0,"Weapon",0,"Shield",0,"Armor",0,"Helm",0,"Gloves",0,"Instrument",0,"Figurine",0,"Ring",0,"Wand",0,"Misc. Item",0   ; (C64 $A577: an unidentified item shows its type)
SH_EQ:   .byte "Equip #(1-8) or 0",0
SH_TR:   .byte "Trade #(1-8),Gold",0
SH_DR:   .byte "Drop Item #(1-8)",0
SH_WHO:  .byte "To Who?  #(1-6)",0
SH_CANT: .byte "Can't use that!",0
SHV:    .res 10                         ; the values beside SHLAB
shi:    .byte 0
shn:    .byte 0
shfl:   .byte 0
shj:    .byte 0                         ; SHPAGE's own: the slot it lists, the state (the menu keeps ik / shfl across a redraw)
shst:   .byte 0

; hb = the hero (1-6); an empty slot: nothing.  (pH is kept by the text and picture routines; only ROSTER, POOLGOLD and the receivers move it)
SHEET:  jsr SETHERO
        ldy #0
        lda (pH),y
        bne :+
        rts
:       ldy #CH_CLASS
        lda (pH),y
        tax
        lda SHPIC,x
        jsr MONPIC2
        jsr CLRP
        jsr PHNAME
        jsr NEWLINE
        lda #$2E                        ; "Race:  "
        jsr PMAIN
        ldy #CH_RACE
        lda (pH),y
        ldx #<B4_T_RACE
        ldy #>B4_T_RACE
        jsr PMSG
        jsr NEWLINE
        lda #$2F                        ; "Class: "
        jsr PMAIN
        ldy #CH_CLASS
        lda (pH),y
        ldx #<B4_T_CLASS
        ldy #>B4_T_CLASS
        jsr PMSG
        jsr NEWLINE
        jsr NEWLINE
        jsr UNPACKATTR                  ; St IQ Dx Cn Lk HP -> ATTR
        ldx #5
@a:     lda ATTR,x
        sta SHV,x
        dex
        bpl @a
        inx
        lda #6
        jsr SHPAIRS
        jsr NEWLINE
        lda #$30                        ; "Lvl:"
        ldx #CH_LVL-1
        jsr @n16
        lda #$13                        ; "SpPt:"
        ldx #CH_SPMAX_LO-1
        jsr @n16
        lda #$31                        ; "Exper:"
        ldx #CH_EXP
        jsr @n12
        lda #$32                        ; "Gold :"
        ldx #CH_GOLD
        jsr @n12
        jsr ANYKEY                      ; "Press Any Key...": ESCAPE leaves, any other key shows the items
        cmp #27
        bne SHITEMS
        rts
@n16:   stx shi                         ; label a, then the 16-bit field at x (high byte first)
        jsr PMAIN
        ldy shi
        lda (pH),y
        sta t2
        iny
        lda (pH),y
        sta tn
        jsr PRNUM
        jmp NEWLINE
@n12:   stx shi                         ; label a, then the 12-digit field at x
        jsr PMAIN
        ldy shi
        ldx #0
@c12:   lda (pH),y
        sta BCDBUF,x
        iny
        inx
        cpx #12
        bne @c12
        lda #1
        sta wid
        jsr PRBCD
        jmp NEWLINE

; the items page and its menu (C64 L1325): (E)quip (T)rade (D)rop (P)ool gold, SPACE leaves
SHITEMS:
@page:  jsr SHPAGE
@menu:  lda #$14                        ; "Choose: [E,T,D,P]"
        jsr PMAIN
@key:   jsr GETKEY
        cmp #' '
        bne :+
        rts
:       and #$DF
        cmp #'E'
        bne :+
        jmp @e
:       cmp #'T'
        beq @t
        cmp #'D'
        beq @d
        cmp #'P'
        bne @key
        jsr POOLGOLD                    ; (C64 L44C6: every other hero's gold to this one)
        jmp @page
; (D)rop: not an equipped item (C64 L136D)
@d:     ldx #<SH_DR
        ldy #>SH_DR
        jsr SHSLOT
        bcs @rp
        beq @eqd
        jsr DELITEM
        jmp @page
; (T)rade: an item (not equipped) to another hero, or G = gold (C64 L13AC)
@t:     ldx #<SH_TR
        ldy #>SH_TR
        jsr SHSLOT
        bcc :+
        lda shn
        and #$DF
        cmp #'G'
        bne @rp
        jmp @gold
:       beq @eqd
        lda (pH),y
        and #$F0                        ; (the unidentified flag goes with it)
        sta shfl
        iny
        lda (pH),y
        beq @rp
        sta iid
        jsr SHWHO
        bcs @rp
        jsr ADDITEM                     ; first free slot, state 0 / 2 by the receiver's class (C64 L43D6)
        bcc :+
        lda #$1A                        ; "All full!"
        bne @msgm
:       lda (pH),y
        ora shfl
        sta (pH),y
        jsr SETHERO
        jsr DELITEM
        jmp @page
@eqd:   lda #$18                        ; "That's equipped!"
@msgm:  pha                             ; a message of the main pool, a pause, the menu again (on the stack: SHPAGE uses shi / shn)
        jsr SHPAGE
        pla
        jsr PMAIN
        jmp @dly
@msg:   jsr SHSAY                       ; x/y = the message
@dly:   jsr DELAY
@rp:    jsr SHPAGE                      ; (C64 L133B: the menu again)
        jmp @menu
; (E)quip: n = that item, the others of its type taken off; 0 = everything taken off (C64 L141D: the same rule - a state 2 item is never touched)
@e:     ldx #<SH_EQ
        ldy #>SH_EQ
        jsr SHASK
        sec
        sbc #'0'
        cmp #9
        bcs @rp
        asl
        sta shi                         ; 2n
        beq @all
        adc #CH_INV-1                   ; the item id
        tay
        lda (pH),y
        beq @rp
        tax
        lda B4_SPEC,x
        and #$0F
        beq @rp                         ; (type 0, a plain item: nothing to equip)
        sta shn
        dey
        lda (pH),y
        and #$0F
        cmp #2
        bne @all
        ldx #<SH_CANT
        ldy #>SH_CANT
        bne @msg
@all:   ldy #CH_INV
@o:     tya
        sec
        sbc #CH_INV-2
        cmp shi
        beq @on                         ; (the chosen one)
        lda shi
        beq @x
        iny
        lda (pH),y
        dey
        tax
        lda B4_SPEC,x
        and #$0F
        cmp shn
        bne @on
@x:     lda (pH),y
        and #$0F
        cmp #2
        beq @on
        lda (pH),y
        and #$F0
        sta (pH),y
@on:    iny
        iny
        cpy #CH_INV+16
        bcc @o
        lda shi
        beq @fin
        adc #CH_INV-3                   ; (carry set) the chosen item's state: equipped
        tay
        lda (pH),y
        and #$F0
        ora #1
        sta (pH),y
@fin:   jsr CALCAC                      ; (C64 L1456: the armour class; the singer's song stops)
        lda hb
        cmp tsing
        bne :+
        jsr TSSTOP
:       jsr ROSTER
        jmp @page
@gold:  jsr SHPAGE                      ; the amount (C64 L0F59: at most 12 digits counted from the right; anything not a digit = nothing happens)
        jsr TEXTIN
        bcs @rp2
        ldx #11
        lda #0
@z:     sta BCDBUF,x
        dex
        bpl @z
        ldy nlen
        ldx #11
@dg:    dey
        bmi @dd
        lda TEXTBUF,y
        sec
        sbc #'0'
        cmp #10
        bcs @rp2
        sta BCDBUF,x
        dex
        bpl @dg
@dd:    jsr SETHERO
        jsr POOR                        ; (C64 L0E01: only compared here)
        beq :+
        ldx #<CANTAFF                   ; "Not enough gold."
        ldy #>CANTAFF
        bne @msg2
:       jsr SHWHO
        bcs @rp2
        stx shi
        jsr SETHERO                     ; (C64 L0E1E: taken from the giver only now, then added to the receiver)
        jsr GOLDSUB
        ldx shi
        jsr HEROPTR
        jsr GOLDADD
        ldx #<DONESTR                   ; "Done!"
        ldy #>DONESTR
@msg2:  jmp @msg
@rp2:   jmp @rp

; the prompt x/y, a key 1-8: carry set = not one (shn = the key); else ik = the slot, y = its state, z set = it is equipped
SHSLOT: jsr SHASK
        sta shn
        sec
        sbc #'1'
        cmp #8
        bcs @r
        sta ik
        asl
        adc #CH_INV
        tay
        lda (pH),y
        and #$0F
        cmp #1
        clc
@r:     rts
; "To Who?" -> x = the slot (1-6) and pH (someone there), carry clear; carry set = another key / nobody
SHWHO:  ldx #<SH_WHO
        ldy #>SH_WHO
        jsr SHASK
        sec
        sbc #'1'
        cmp #6
        bcs @r
        tax
        inx
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        clc
        rts
@n:     sec
@r:     rts
; the items page, then the prompt x/y; a = the key
SHASK:  jsr SHSAY
        jmp GETKEY
SHSAY:  txa                             ; (on the stack: SHPAGE uses shi / shn)
        pha
        tya
        pha
        jsr SHPAGE
        pla
        tay
        pla
        tax
        jmp PS
; the hero's name, the eight items ("n)" + mark + name, an unidentified item by its type), the four magic arts (C64 L441E, L157F)
SHPAGE: jsr CLRP
        jsr SETHERO
        jsr PHNAME
        jsr NEWLINE
        ldx #0
@i:     stx shj
        txa
        clc
        adc #'1'
        jsr OSWRCH
        lda #')'
        jsr OSWRCH
        lda shj
        asl
        adc #CH_INV
        tay
        lda (pH),y                      ; the state: bit 7 = not identified (its mark: the low nibble, or '?' when that is 0)
        sta shst
        bpl @k
        and #$0F
        bne @k
        lda #3
@k:     and #3
        tax
        lda SHMARK,x
        jsr OSWRCH
        iny
        lda (pH),y
        beq @nl
        bit shst
        bmi @type
        sec
        sbc #1
        ldx #<B4_T_ITEM
        ldy #>B4_T_ITEM
        jsr PMSG
        jmp @nl
@type:  jsr TYPEPTR
        jsr PS
@nl:    jsr NEWLINE
        ldx shj
        inx
        cpx #8
        bne @i
        ldy #CH_CONJ-1                  ; Sorc Conj Magi Wizd
        ldx #6
@m:     lda (pH),y
        sta SHV,x
        iny
        inx
        cpx #10
        bne @m
        ldx #6
        lda #4
; label:value pairs, two to a line (C64: at most 99): SHV[x..], a = how many
SHPAIRS:sta shn
@l:     stx shi
        txa
        asl
        asl
        tay
        ldx #4
@c:     lda SHLAB,y
        cmp #' '
        beq :+
        jsr OSWRCH
:       iny
        dex
        bne @c
        lda #':'
        jsr OSWRCH
        ldx shi
        lda SHV,x
        cmp #100
        bcc :+
        lda #99
:       sta tn
        lda #0
        sta t2
        lda #2
        sta wid
        jsr PNUMW
        lda shi
        lsr
        bcs @nl
        lda #' '
        jsr OSWRCH
        jmp @nx
@nl:    jsr NEWLINE
@nx:    ldx shi
        inx
        dec shn
        bne @l
        rts

; a = an item id -> x/y = the name of its type (SHTYPE: how an item that is not identified shows - the sheet and the shop's list)
TYPEPTR:tax
        lda B4_SPEC,x
        and #$0F
        tax
        ldy #0
@t:     dex
        bmi @tp
@sk:    iny
        lda SHTYPE-1,y
        bne @sk
        beq @t
@tp:    tya
        clc
        adc #<SHTYPE
        tax
        lda #0
        adc #>SHTYPE
        tay
        rts
