; Bard's Tale BBC Master port - the C64 intro (EA2), played from the loader after the last bank is in and before the rest of the game loads, until a key is pressed.
; Two images (source/intro.cfg): CODE at $0E00 (everything that runs or is read while ACCCON.X = 1, which sends ALL accesses to $3000-$7FFF - code fetches too -
; to the shadow screen, so it must be below $3000: code, F, row tables, variables) and DATA at $3000 (read only while X = 0).  The loader unpacks both (from where
; BANK6's tail left them) and calls INTRO ($0E00); it returns with RTS.
; The tile pictures (1772 tiles of 8 bytes: 4 C64 pixels x 8 lines, 2 bits per pixel) are in sideways bank 7 at $8000 (build/data/intro/tiles.bin, unpacked there by the
; loader); everything else is in this image.  tools/btanim.py builds the data and a Python model of the ops below (the program of one 59.3 s loop of the real EA2),
; tools/intro_test.py runs this code in the simulator and compares the screen with the model.
; Time base: the OS clock (OSWORD 1, 100 Hz); op times are centiseconds from the loop start.  Interrupts stay on except for ~0.3 ms around each cell.
OSBYTE   = $FFF4
OSWORD   = $FFF1
ROMSEL   = $FE30
ROMSEL_SH = $F4
ACCCON   = $FE34

DP = $82                        ; screen address
TP = $84                        ; tile address (bank 7)
LP = $86                        ; list / map pointer
V0 = $88
V1 = $8A
V2 = $8C
OP = $8E                        ; the op stream

.segment "CODE"
INTRO:  lda #229                ; ESCAPE returns code 27 instead of raising the condition (the game does the same later)
        ldx #1
        ldy #0
        jsr OSBYTE
        lda #15                 ; the keys pressed while loading are not a "start"
        ldx #1
        jsr OSBYTE
        jsr SNQUIET
        jsr CLOCK
        ldx #2
:       lda now,x
        sta due,x
        dex
        bpl :-
@loop:  lda #<OPS
        sta OP
        lda #>OPS
        sta OP+1
@op:    ldy #0                  ; the next op: delta (2 bytes), kind
        lda (OP),y
        clc
        adc due
        sta due
        iny
        lda (OP),y
        adc due+1
        sta due+1
        bcc :+
        inc due+2
:       iny
        lda (OP),y
        sta kind
        lda OP
        clc
        adc #3
        sta OP
        bcc @wait
        inc OP+1
@wait:  jsr CLOCK
        lda now                 ; now >= due ?
        cmp due
        lda now+1
        sbc due+1
        lda now+2
        sbc due+2
        bcs @go
        jsr KEY
        bcc @wait
        jmp @exit
@go:    lda kind
        beq @loop               ; 0 = end of the loop: the next pass starts at this time
        cmp #1
        beq @w
        cmp #2
        beq @l
        cmp #3
        beq @c
        cmp #4
        beq @i
        jsr MUSOP               ; 5
        jmp @op
@w:     jsr WIPE
        jmp @op
@l:     jsr LOGO
        jmp @op
@c:     jsr CLEAR
        jmp @op
@i:     jsr LIST
        jmp @op
@exit:  lda #<EXITP            ; the screen back as the loader left it (the coloured picture, the logo, no text): both passes of a wipe from the coloured picture
        sta OP
        lda #>EXITP
        sta OP+1
        jsr WIPE
        jsr WIPE
        jsr LOGO
        jsr CLEAR
        jsr SNQUIET
        lda #15
        ldx #1
        jsr OSBYTE
        rts

; the clock -> now (3 bytes)
CLOCK:  lda #1
        ldx #<now
        ldy #>now
        jmp OSWORD
; a key pressed? carry set if so (INKEY(0))
KEY:    lda #129
        ldx #0
        ldy #0
        jsr OSBYTE
        cpy #$FF
        bne @y
        clc
        rts
@y:     sec
        rts

; ---- the SN76489 (System VIA port A, latch bit 0 = /WE), as snd.s ----
SNQUIET:php
        sei
        lda #$FF
        sta $FE43
        ldx #3
:       lda SNOFF,x
        jsr SNOUT
        dex
        bpl :-
        ldx #5                  ; the three tone channels parked on period 1: their counters run in lockstep (the jingle's unison must be phase locked)
:       lda SNPARK,x
        jsr SNOUT
        dex
        bpl :-
        lda #$7F
        sta $FE43
        plp
        rts
SNOFF:  .byte $9F,$BF,$DF,$FF
SNPARK: .byte $00,$C1,$00,$A1,$00,$81        ; (read backwards: latch + 1, data 0)
SNOUT:  sta $FE41
        lda #0
        sta $FE40
        nop
        nop
        nop
        nop
        nop
        nop
        lda #8
        sta $FE40
        rts
; kind 5: n, n SN bytes
MUSOP:  ldy #0
        lda (OP),y
        sta cnt
        inc OP
        bne :+
        inc OP+1
:       php
        sei
        lda #$FF
        sta $FE43
@b:     ldy #0
        lda (OP),y
        jsr SNOUT
        inc OP
        bne :+
        inc OP+1
:       dec cnt
        bne @b
        lda #$7F
        sta $FE43
        plp
        rts

; ---- cells ----
; draw the tile at TP (bank 7) into the cell at DP: lines lstart, lstart+lstep, ... of 8 (the second byte column is 8 bytes on)
CELL:   php
        sei
        lda ROMSEL_SH
        pha
        lda #7
        sta ROMSEL_SH
        sta ROMSEL
        ldy #7
:       lda (TP),y
        sta tmp,y
        dey
        bpl :-
        pla
        sta ROMSEL_SH
        sta ROMSEL
        lda ACCCON
        ora #4
        sta ACCCON
        ldy lstart
@d:     lda tmp,y
        pha
        lsr
        lsr
        lsr
        lsr
        clc
        adc toff
        tax
        lda PIX,x
        sta (DP),y
        pla
        and #15
        clc
        adc toff
        tax
        lda PIX,x
        pha
        tya
        clc
        adc #8
        tay
        pla
        sta (DP),y
        tya
        clc
        adc lstm8
        tay
        cpy #8
        bcc @d
        lda ACCCON
        and #$FB
        sta ACCCON
        plp
        rts
; two C64 pixels -> two BBC pixels each: index = pixel a * 4 + pixel b (Mode 1: high bits in the upper nibble, low bits in the lower)
PIX:    .byte $00,$03,$30,$33,$0C,$0F,$3C,$3F,$C0,$C3,$F0,$F3,$CC,$CF,$FC,$FF
        .byte $00,$11,$22,$33,$44,$55,$66,$77,$88,$99,$AA,$BB,$CC,$DD,$EE,$FF      ; (+16: text tiles, one bit per BBC pixel, white)

; TP = $8000 + (th * 256 + lo) * 8: a = lo, x = th
SETTILE:sta tmp+8
        txa
        asl
        asl
        asl
        sta tmp+9
        lda tmp+8
        lsr
        lsr
        lsr
        lsr
        lsr
        ora tmp+9
        ora #$80
        sta TP+1
        lda tmp+8
        asl
        asl
        asl
        sta TP
        rts

; DP = RB[row] + cx * 16: x = row, a = cx
SETDP:  sta tmp+8
        lda RBL,x
        sta DP
        lda RBH,x
        sta DP+1
        lda tmp+8
        lsr
        lsr
        lsr
        lsr
        sta tmp+9
        lda tmp+8
        asl
        asl
        asl
        asl
        clc
        adc DP
        sta DP
        lda DP+1
        adc tmp+9
        sta DP+1
        rts

; kind 1: src (0 white / 1 colour), parity, x0, x1: the picture cells rows 5..20, columns x0..x1: lines of that parity from the source picture
WIPE:   lda #0
        sta toff
        ldy #0
        lda (OP),y
        sta wsrc
        iny
        lda (OP),y
        sta lstart
        iny
        lda (OP),y
        sta wx0
        iny
        lda (OP),y
        sec
        sbc wx0
        sta wn                  ; columns - 1
        lda OP
        clc
        adc #4
        sta OP
        bcc :+
        inc OP+1
:       lda #$FA                ; step 2: y + 2 = (y + 8) - 8 + 2
        sta lstm8
        lda wsrc                ; V0 / V1 -> the low / high bytes of the source's tile numbers, at row 5, column x0
        bne @c
        lda #<PICW_LO
        sta V0
        lda #>PICW_LO
        sta V0+1
        lda #<PICW_HI
        sta V1
        lda #>PICW_HI
        sta V1+1
        jmp @p
@c:     lda #<PICC_LO
        sta V0
        lda #>PICC_LO
        sta V0+1
        lda #<PICC_HI
        sta V1
        lda #>PICC_HI
        sta V1+1
@p:     lda V0
        clc
        adc wx0
        sta V0
        bcc :+
        inc V0+1
:       lda V1
        clc
        adc wx0
        sta V1
        bcc :+
        inc V1+1
:       lda #5
        sta wrow
@row:   ldx wrow
        lda wx0
        jsr SETDP
        lda #0
        sta wxc
@cell:  ldy wxc
        lda (V1),y
        tax
        lda (V0),y
        jsr SETTILE
        jsr CELL
        lda DP
        clc
        adc #16
        sta DP
        bcc :+
        inc DP+1
:       inc wxc
        lda wxc
        cmp wn
        bcc @cell
        beq @cell
        lda V0                  ; the next picture row: 35 on
        clc
        adc #35
        sta V0
        bcc :+
        inc V0+1
:       lda V1
        clc
        adc #35
        sta V1
        bcc :+
        inc V1+1
:       inc wrow
        lda wrow
        cmp #21
        bcc @row
        rts

; kind 2: map number: the logo (cells 8..27 of rows 0-1, 16 lines) from the logo lines named by the map (255 = blank)
LOGO:   ldy #0
        lda (OP),y
        sta tmp+8
        inc OP
        bne :+
        inc OP+1
:       lda tmp+8               ; LP = LMAPS + map * 16
        asl
        asl
        asl
        asl
        sta LP
        lda tmp+8
        lsr
        lsr
        lsr
        lsr
        sta LP+1
        lda LP
        clc
        adc #<LMAPS
        sta LP
        lda LP+1
        adc #>LMAPS
        sta LP+1
        lda #0
        sta lline
@line:  ldy lline
        lda (LP),y
        cmp #255
        bne :+
        lda #16                 ; (line 16 = 20 blank bytes)
:       asl
        tax
        lda LOGOADR,x
        sta V0
        lda LOGOADR+1,x
        sta V0+1
        ldy #19                 ; (the shadow screen hides $3000-$7FFF while it is on: the source line goes to low RAM first)
:       lda (V0),y
        sta lbuf,y
        dey
        bpl :-
        lda lline               ; DP = row base + cell 8 + the line within the cell
        lsr
        lsr
        lsr
        tax
        lda RBL,x
        clc
        adc #128
        sta DP
        lda RBH,x
        adc #0
        sta DP+1
        lda lline
        and #7
        clc
        adc DP
        sta DP
        bcc :+
        inc DP+1
:       php
        sei
        lda ACCCON
        ora #4
        sta ACCCON
        ldx #0
@k:     lda lbuf,x
        pha
        lsr
        lsr
        lsr
        lsr
        tay
        lda PIX,y
        ldy #0
        sta (DP),y
        pla
        and #15
        tay
        lda PIX,y
        ldy #8
        sta (DP),y
        lda DP
        clc
        adc #16
        sta DP
        bcc :+
        inc DP+1
:       inx
        cpx #20
        bne @k
        lda ACCCON
        and #$FB
        sta ACCCON
        plp
        inc lline
        lda lline
        cmp #16
        beq @ld
        jmp @line
@ld:    rts

; kind 3: rows 22-24 black
CLEAR:  lda #22
        sta wrow
@r:     ldx wrow
        lda #0
        jsr SETDP
        lda DP                  ; (the whole row: back 40 bytes)
        sec
        sbc #40
        sta DP
        lda DP+1
        sbc #0
        sta DP+1
        php
        sei
        lda ACCCON
        ora #4
        sta ACCCON
        lda #0
        ldy #0
:       sta (DP),y
        dey
        bne :-
        inc DP+1
:       sta (DP),y
        dey
        bne :-
        inc DP+1
        ldy #127
:       sta (DP),y
        dey
        bpl :-
        lda ACCCON
        and #$FB
        sta ACCCON
        plp
        inc wrow
        lda wrow
        cmp #25
        bcc @r
        rts

; kind 4: list number: cells (variant ids as deltas, 0 ends, 255 = skip 254)
LIST:   ldy #0
        lda (OP),y
        asl
        tax
        lda LISTPTR,x
        sta LP
        lda LISTPTR+1,x
        sta LP+1
        inc OP
        bne :+
        inc OP+1
:       lda #<(VAR0-1)
        sta V0
        lda #>(VAR0-1)
        sta V0+1
        lda #<(VAR1-1)
        sta V1
        lda #>(VAR1-1)
        sta V1+1
        lda #<(VAR2-1)
        sta V2
        lda #>(VAR2-1)
        sta V2+1
        lda #0
        sta lstart
        lda #$F9                ; step 1
        sta lstm8
@next:  ldy #0
        lda (LP),y
        bne @more
        rts
@more:
        inc LP
        bne :+
        inc LP+1
:       cmp #255
        bne :+
        lda #254
        sta tmp+10
        jsr ADDV
        jmp @next
:       sta tmp+10
        jsr ADDV
        ldy #0
        lda (V1),y              ; b1 = cx | (th & 3) << 6
        sta tmp+11
        lda (V2),y              ; b2 = cy | (th >> 2) << 5
        sta tmp+12
        lda tmp+11
        and #63
        sta tmp+13              ; cx
        lda tmp+12
        and #31
        sta tmp+14              ; cy
        lda tmp+12
        bmi @mono
        lda #0
        sta toff
        lda tmp+11              ; th = b1 >> 6 | (b2 >> 5) << 2
        rol
        rol
        rol
        and #3
        sta tmp+15
        lda tmp+12
        lsr
        lsr
        lsr
        and #4
        ora tmp+15
        tax
        lda (V0),y
        jsr SETTILE
        jmp @cell
@mono:  lda #16                 ; a text tile: MONOTAB + n * 8 (MONOTAB is page aligned), expanded through the second half of PIX
        sta toff
        lda (V0),y
        sta tmp+8
        lsr
        lsr
        lsr
        lsr
        lsr
        clc
        adc #>MONOTAB
        sta TP+1
        lda tmp+8
        asl
        asl
        asl
        sta TP
@cell:  ldx tmp+14
        lda tmp+13
        jsr SETDP
        jsr CELL
        jmp @next
; V0/V1/V2 += tmp+10
ADDV:   lda V0
        clc
        adc tmp+10
        sta V0
        bcc :+
        inc V0+1
:       lda V1
        clc
        adc tmp+10
        sta V1
        bcc :+
        inc V1+1
:       lda V2
        clc
        adc tmp+10
        sta V2
        bcc :+
        inc V2+1
:       rts

EXITP:  .byte 1,0,0,34, 1,1,0,34, IDLMAP
; variables
now:    .res 5
due:    .res 3
kind:   .byte 0
cnt:    .byte 0
tmp:    .res 16
lstart: .byte 0
toff:   .byte 0
lstm8:  .byte 0
wsrc:   .byte 0
wx0:    .byte 0
wn:     .byte 0
wxc:    .byte 0
wrow:   .byte 0
lline:  .byte 0
lbuf:   .res 20

; the tables (RBL / RBH: the row's first byte + 40: the loader's title is centred, its C64 columns start 5 bytes in; the content ends at column 34 so nothing wraps)
RBL:    .repeat 25, r
        .byte <($3000 + (r + 3) * 640 + 40)
        .endrepeat
RBH:    .repeat 25, r
        .byte >($3000 + (r + 3) * 640 + 40)
        .endrepeat
LOGOADR:.repeat 16, l
        .word LOGO0 + l * 20
        .endrepeat
        .word BLANK20
.segment "DATA"
BLANK20:.res 20,0
.include "intro.inc"
.align 256
MONOTAB: .incbin "intro/mtiles.bin"
PICW_LO: .incbin "intro/picw_lo.bin"
PICW_HI: .incbin "intro/picw_hi.bin"
PICC_LO: .incbin "intro/picc_lo.bin"
PICC_HI: .incbin "intro/picc_hi.bin"
VAR0:    .incbin "intro/var0.bin"
VAR1:    .incbin "intro/var1.bin"
VAR2:    .incbin "intro/var2.bin"
LISTS:   .incbin "intro/lists.bin"
LMAPS:   .incbin "intro/lmaps.bin"
LOGO0:   .incbin "intro/logo0.bin"
OPS:     .incbin "intro/ops.bin"
INTRO_END:
