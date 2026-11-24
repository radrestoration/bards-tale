; Bard's Tale BBC Master port - Garth's Equipment Shoppe, inventory and armour class.
; Ports of proc_shoppe / shoppe_buy / shoppe_sell / shoppe_identify / shoppe_pool_gold, add_item_to_hero, delete_hero_item,
; store_bcd_and_compare, check_12_digits, decreas/increas_12_digits, shift_price_buffer, calc_ac_worker.
.segment "OVL"

STOCK = B4_STOCK                        ; shop stock per item id: 255 / 254 = unlimited, 0 = not sold (PARTY_FILE) - in bank 4, so a dungeon trip keeps it
.pushseg
.segment "BSSD"                         ; (resident: a level drain in a fight writes it too - FOEFX)
BCDBUF:  .res 12                        ; BCD_ACCUM: a 12-digit decimal amount, one digit per byte, most significant first
.popseg
buypage: .byte 0
nshown:  .byte 0
GREET:   .byte "Greetings, ",0
BUYMENU: .byte "P)urc F)orw B)ack ",0
CANTAFF: .byte "Not enough gold.",0
FULLINV: .byte "All full!",0
DONESTR: .byte "Done!",0
PURCH:   .byte "Purchase (1-9) ",0
SELLP:   .byte "Sell item (1-8) ",0
IDENTP:  .byte "Identify (1-8) ",0
GOLDSTR: .byte "Gold : ",0

SETHERO: ldx hb                         ; pH = the current hero's record
        jmp HEROPTR
PSTRZ:  stx pS                          ; x/y = zero-terminated string -> OSWRCH (no word wrap)
        sty pS+1
        ldy #0
@l:     lda (pS),y
        beq @d
        jsr OSWRCH
        iny
        bne @l
@d:     rts

; ---------------- 12-digit decimal arithmetic ----------------
; price code (bits 0-2 = decimal place, 0 = units; bits 3-7 = amount 0..31) -> BCDBUF  (bcd_index_to_addr / store_bcd_and_compare)
.pushseg
.segment "CODE2"                        ; (resident: XPREQ uses it in a fight too - a level drain)
PRICE12:
        pha
        ldx #11
        lda #0
@z:     sta BCDBUF,x
        dex
        bpl @z
        pla
        pha
        and #7
        sta tmp3
        lda #11
        sec
        sbc tmp3
        tax                     ; digit index of the place
        pla
        lsr
        lsr
        lsr                     ; amount
        ldy #0
@t:     cmp #10
        bcc @u
        sbc #10
        iny
        bne @t
@u:     sta BCDBUF,x            ; units of the amount at the place, tens one place up
        dex
        tya
        sta BCDBUF,x
        rts
.popseg
; hero gold against BCDBUF: a = 1 if the hero cannot pay it, else 0   (check_12_digits)
POOR:   ldy #CH_GOLD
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
@d:     bcs @ok                 ; hero's digit is larger
        lda #1
        rts
@ok:    lda #0
        rts
; hero gold -= BCDBUF (decreas_12_digits)
GOLDSUB:
        lda #0
        sta tmp3                ; borrow
        ldx #11
@l:     lda BCDBUF,x
        clc
        adc tmp3
        sta stk
        txa
        clc
        adc #CH_GOLD
        tay
        lda (pH),y
        sec
        sbc stk
        ldy #0
        sty tmp3
        bcs @ok
        clc
        adc #10
        inc tmp3
@ok:    pha
        txa
        clc
        adc #CH_GOLD
        tay
        pla
        sta (pH),y
        dex
        bpl @l
        rts
; hero gold += BCDBUF, digits carried (increas_12_digits + convert_12_digits)
GOLDADD:
        lda #0
        sta tmp3                ; carry
        ldx #11
@l:     txa
        clc
        adc #CH_GOLD
        tay
        lda (pH),y
        clc
        adc BCDBUF,x
        clc
        adc tmp3
        ldy #0
        sty tmp3
        cmp #10
        bcc @ok
        sbc #10
        inc tmp3
@ok:    pha
        txa
        clc
        adc #CH_GOLD
        tay
        pla
        sta (pH),y
        dex
        bpl @l
        rts
; BCDBUF /= 2, from the top digit down, the remainder carried on as +10 (shift_price_buffer)
HALF12: ldx #0
        lda #0
        sta tmp3
@l:     lda BCDBUF,x
        clc
        adc tmp3
        ldy #0
        sty tmp3
        lsr
        bcc @e
        ldy #10
        sty tmp3
@e:     sta BCDBUF,x
        inx
        cpx #12
        bne @l
        rts
; print BCDBUF right-aligned in `wid` characters without leading zeros (print_large_number)
PRBCD:  ldx #0
@f:     cpx #11
        beq @g
        lda BCDBUF,x
        bne @g
        inx
        bne @f
@g:     stx tmp3                ; first significant digit
        lda #12
        sec
        sbc tmp3
        sta tmp4                ; digits to print
        lda wid
        sec
        sbc tmp4
        bcc @nopad
        beq @nopad
        tax
        jsr SPACES
@nopad: ldx tmp3
@p:     lda BCDBUF,x
        ora #'0'
        jsr OSWRCH
        inx
        cpx #12
        bne @p
        rts
GOLDTOBUF:                              ; hero gold -> BCDBUF
        ldx #0
        ldy #CH_GOLD
@c:     lda (pH),y
        sta BCDBUF,x
        iny
        inx
        cpx #12
        bne @c
        rts
PGOLD:  ldx #<GOLDSTR                   ; "Gold : nnn"
        ldy #>GOLDSTR
        jsr PSTRZ
        jsr SETHERO
        jsr GOLDTOBUF
        lda #1
        sta wid
        jmp PRBCD

; ---------------- inventory ----------------
; item iid usable by the hero's class? z clear if so (CLASS_EQUIP_MASK & ITEM_EQUIP)
USABLE: ldy #CH_CLASS
        lda (pH),y
        tax
        lda B4_CLASSMASK,x
        ldx iid
        and B4_EQUIP,x
        rts
; add_item_to_hero: carry set if all 8 slots are used; otherwise the item goes into the first free slot, state 0 if the class can use it, else 2
ADDITEM:
        ldy #CH_INV+1
        ldx #8
@s:     lda (pH),y
        beq @free
        iny
        iny
        dex
        bne @s
        sec
        rts
@free:  tya
        pha
        jsr USABLE
        beq @no
        lda #0
        beq @put
@no:    lda #2
@put:   sta tmp3
        pla
        tay
        lda iid
        sta (pH),y
        dey
        lda tmp3
        sta (pH),y
        clc
        rts
; delete_hero_item: slot ik (0..7); the later records move up one place, the last is zeroed
DELITEM:
        lda ik
        asl
        clc
        adc #CH_INV
        tay
@m:     cpy #CH_INV+14
        bcs @z
        iny
        iny
        lda (pH),y
        dey
        dey
        sta (pH),y
        iny
        iny
        iny
        lda (pH),y
        dey
        dey
        dey
        iny
        sta (pH),y
        dey
        iny
        iny
        jmp @m
@z:     lda #0
        sta (pH),y
        iny
        sta (pH),y
        rts

; ---------------- inventory listing / selection ----------------
; item name (a = item id, pool index id - 1) padded to 14 characters
PNAME:  sec
        sbc #1
        ldx #<B4_T_ITEM
        ldy #>B4_T_ITEM
        jsr GETSTR
PNAMEP: ldy #0                          ; (pS = a name: printed, padded to 14)
@c:     lda (pS),y
        beq @p
        jsr OSWRCH
        iny
        bne @c
@p:     cpy #14
        bcs @d
        lda #' '
        jsr OSWRCH
        iny
        bne @p
@d:     rts
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
ist:    .res 1
.popseg
; list the hero's inventory: "n.Name       price" (price = half, the sale / identify value); empty slots skipped (display_inventory_list)
INVLIST:
        jsr CLRP
        ldx #0
@k:     stx ik
        txa
        asl
        clc
        adc #CH_INV+1
        tay
        lda (pH),y
        beq @next
        sta iid
        dey
        lda (pH),y
        sta ist
        lda ik
        clc
        adc #'1'
        jsr OSWRCH
        lda #'.'
        jsr OSWRCH
        lda iid
        bit ist                         ; not identified: its type's name (C64 nm0d $BA45, as the hero sheet)
        bpl @nm
        jsr TYPEPTR
        stx pS
        sty pS+1
        jsr PNAMEP
        jmp @pr
@nm:    jsr PNAME
@pr:
        ldx iid
        lda B4_PRICE,x
        jsr PRICE12
        jsr HALF12
        lda #8
        sta wid
        jsr PRBCD
        jsr NEWLINE
@next:  jsr SETHERO                     ; (PRICE12 / names clobber the pointer)
        ldx ik
        inx
        cpx #8
        bne @k
        rts
; choose an inventory slot 1-8: carry set = cancelled / empty slot; otherwise ik = slot, iid = item, BCDBUF = half its price (get_inventory_selection)
CHOOSE: jsr GETKEY
        sec
        sbc #'1'
        bcc @no
        cmp #8
        bcs @no
        sta ik
        asl
        clc
        adc #CH_INV+1
        tay
        jsr SETHERO
        lda (pH),y
        beq @no
        sta iid
        tax
        lda B4_PRICE,x
        jsr PRICE12
        jsr HALF12
        clc
        rts
@no:    sec
        rts

; ---------------- the shop ----------------
; hb = the hero who is shopping.  Returns when he chooses (D)one.
SHOPMENU:
@menu:  lda #1
        sta widemode
.ifndef LEGACY
        lda #1
        jsr DRAWCHROME          ; the wide frame: no divider
.endif
        jsr CLEAR_VIEW
        jsr RESTOREWIN
        jsr CLRP
        ldx #<GREET
        ldy #>GREET
        jsr PSTRZ
        jsr SETHERO
        ldy #14                         ; his name without the trailing spaces
@t:     lda (pH),y
        cmp #' '
        bne @f
        dey
        bpl @t
@f:     sty tmp4
        ldy #0
@np:    lda (pH),y
        jsr OSWRCH
        cpy tmp4
        beq @pad
        iny
        bne @np
@pad:   lda #$59
        jsr PCITY                       ; ". Would you like to:"
        jsr NEWLINE
        jsr NEWLINE
        lda #$5A
        jsr PCITY                       ; "(B)uy an item (S)ell an item (I)dentify item (P)ool gold (D)one"
        jsr NEWLINE
        jsr NEWLINE
        jsr PGOLD
@key:   jsr GETKEY
        and #$DF
        cmp #'D'
        bne @1
        lda #0
        sta widemode
.ifndef LEGACY
        lda #0
        jsr DRAWCHROME          ; back to the panel frame (the caller redraws the location)
.endif
        rts
@1:     cmp #'I'
        bne @2
        jsr IDENTIFY
        jmp @menu
@2:     cmp #'S'
        bne @3
        jsr SELL
        jmp @menu
@3:     cmp #'B'
        bne @4
        jsr BUY
        jmp @menu
@4:     cmp #'P'
        bne @key
        jsr POOLGOLD
        jmp @menu

; (S)ell: half the price is credited, the item leaves the hero, the shop stock rises (unless unlimited), armour class recomputed
SELL:   jsr SETHERO
        jsr INVLIST
        jsr NEWLINE
        ldx #<SELLP
        ldy #>SELLP
        jsr PSTRZ
        jsr CHOOSE
        bcs @out
        jsr SETHERO
        jsr GOLDADD                     ; BCDBUF = half price
        ldx iid
        lda STOCK,x
        cmp #$FE
        bcs @nostock
        inc STOCK,x
@nostock:
        jsr DELITEM
        jsr CALCAC
        jsr ROSTER
        jmp SELL
@out:   rts

; (I)dentify: costs half the price, clears the unidentified flag (the state byte's high nibble)
IDENTIFY:
        jsr SETHERO
        jsr INVLIST
        jsr NEWLINE
        ldx #<IDENTP
        ldy #>IDENTP
        jsr PSTRZ
        jsr CHOOSE
        bcs @out
        jsr SETHERO
        jsr POOR
        beq @pay
        jsr NEWLINE
        ldx #<CANTAFF
        ldy #>CANTAFF
        jsr PSTRZ
        jsr DELAY
        jmp IDENTIFY
@pay:   jsr GOLDSUB
        lda ik
        asl
        clc
        adc #CH_INV
        tay
        lda (pH),y
        and #$0F
        sta (pH),y
        jmp IDENTIFY
@out:   rts

; (P)ool gold: every other hero's gold is added to this hero's purse and zeroed (shoppe_pool_gold)
POOLGOLD:
        lda #1
        sta ik
@h:     lda ik
        cmp hb
        beq @next
        tax
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @next                       ; no hero
        jsr GOLDTOBUF
        ldy #CH_GOLD                    ; the donor's purse is emptied
        lda #0
@z:     sta (pH),y
        iny
        cpy #CH_GOLD+12
        bne @z
        jsr SETHERO
        jsr GOLDADD
@next:  inc ik
        lda ik
        cmp #7
        bne @h
        jmp ROSTER

; (B)uy: pages through the stock nine at a time; P)urc F)orw B)ack (shoppe_buy).  'F' / 'B' move the window by one stocked item.
BUY:    lda #1
        sta buypage
@list:  jsr CLRP
        ldx buypage
        lda #0
        sta nshown
        sta tmp4                        ; scanned entries (guards against fewer than 9 items in stock)
@l:     lda STOCK,x
        beq @skip
        stx iid
        lda nshown
        clc
        adc #'1'
        jsr OSWRCH
        jsr SETHERO
        jsr USABLE
        beq @cant
        lda #'.'
        bne @mk
@cant:  lda #'^'
@mk:    jsr OSWRCH
        lda iid
        jsr PNAME
        ldx iid
        lda B4_PRICE,x
        jsr PRICE12
        lda #8
        sta wid
        jsr PRBCD
        jsr NEWLINE
        inc nshown
        ldx iid
@skip:  inx
        txa
        and #$7F
        tax
        inc tmp4
        bmi @done
        lda nshown
        cmp #9
        bcs @done
        jmp @l
@done:  jsr NEWLINE
        jsr PGOLD
        jsr NEWLINE
@menu:  ldx #<BUYMENU
        ldy #>BUYMENU
        jsr PSTRZ
        jsr GETKEY
        and #$DF
        cmp #'P'
        beq @purchase
        cmp #'F'
        beq @fwd
        cmp #'B'
        beq @back
        rts
@fwd:   ldx buypage
@f:     inx
        txa
        and #$7F
        tax
        lda STOCK,x
        beq @f
        stx buypage
        jmp @list
@back:  ldx buypage
@b:     dex
        txa
        and #$7F
        tax
        lda STOCK,x
        beq @b
        stx buypage
        jmp @list
@purchase:
        jsr NEWLINE
        ldx #<PURCH
        ldy #>PURCH
        jsr PSTRZ
        jsr GETKEY
        sec
        sbc #'1'
        bcc @again
        cmp #9
        bcs @again
        sta ik                          ; the n-th listed item
        ldx buypage
@seek:  lda STOCK,x
        beq @sk
        lda ik
        beq @got
        dec ik
@sk:    inx
        txa
        and #$7F
        tax
        jmp @seek
@got:   stx iid
        jsr SETHERO
        ldx iid
        lda B4_PRICE,x
        jsr PRICE12
        jsr POOR
        beq @afford
        jsr NEWLINE
        ldx #<CANTAFF
        ldy #>CANTAFF
        jsr PSTRZ
        jsr DELAY
        jmp @list
@afford:jsr ADDITEM
        bcc @bought
        jsr NEWLINE
        ldx #<FULLINV
        ldy #>FULLINV
        jsr PSTRZ
        jsr DELAY
        jmp @list
@bought:jsr GOLDSUB
        jsr NEWLINE
        ldx #<DONESTR
        ldy #>DONESTR
        jsr PSTRZ
        jsr DELAY
        ldx iid
        lda STOCK,x
        cmp #$FE
        bcs @again
        dec STOCK,x
@again: jmp @list

.pushseg
.segment "CODE2"                        ; (resident since 2026-11-20: room in the city overlay for the hero sheet)
; ---------------- armour class (calc_ac_worker) ----------------
; Dex bonus (Dx - 15 if >= 15) + a Monk's level + the armour bonus (WEAPON_BONUS low nibble) of every EQUIPPED item (state 1) - the global
; modifier; the spell AC variables (+$55..$57) are 0 until spells exist; result clamped to 21.
CALCAC: lda #0
        sta stk
        ldy #CH_PARAMS+1
        lda (pH),y
        and #$1F
        sec
        sbc #15
        bcc @cls
        sta stk
@cls:   ldy #CH_CLASS
        lda (pH),y
        cmp #9
        bne @inv
        ldy #CH_MAXLVL-1        ; Monk: his level counts as armour
        lda (pH),y
        bne @max
        ldy #CH_MAXLVL
        lda (pH),y
        clc
        adc stk
        bcs @max
        cmp #21
        bcs @max
        sta stk
@inv:   ldy #CH_INV
        ldx #8
@i:     lda (pH),y
        cmp #1
        bne @nx
        iny
        lda (pH),y
        dey
        sty tmp3
        tay
        lda B4_WBONUS,y
        and #$0F
        clc
        adc stk
        sta stk
        ldy tmp3
@nx:    iny
        iny
        dex
        bne @i
        lda stk
        cmp #21
        bcc @st
@max:   lda #21
@st:    ldy #CH_AC
        sta (pH),y
        rts

.popseg
