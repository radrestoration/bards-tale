; Bard's Tale BBC Master port - the text engine: every OSWRCH of the game lands in WRCH.  Printable characters are drawn in the port's own font (tools/btfont.py, in bank 6),
; either on the 8-pixel character grid (lists, roster, input: "fixed") or proportionally with kerning (message text, while propf = 1).  The game uses only a handful of VDU
; codes: 10 12 13 26 28 31 are handled here (text windows are tracked here, in character cells, with a 1-pixel inset on the left once a window is set); 7 and the mode / palette /
; cursor codes (19 22 23, with their parameters) are passed to the real OS.  The screen is written by BLIT / WCLS / WSCROLL in low.s.
; Registers A, X, Y are preserved (as the OS does).
.ifdef LEGACY
; the test build: the simulator replaces the text engine by its VDU text model (WRCH / NEWL are trapped) and the old text paths of mid.s / party.s / dungeon.s are used
WRCH:   rts
NEWL:   rts
SAVECUR: rts
RESTCUR: rts
HEADER: jmp HEADERO
.else
.segment "CODE"

.pushseg
.segment "ZPV": zeropage               ; (zero page &00-&3D: bt.cfg, cleared by INIT)
propf:   .res 1                ; 1 while FLUSHW prints a word: proportional text
cxl:     .res 1                ; the text cursor: pixel column (16 bit), character row
cxh:     .res 1
cyr:     .res 1
wpad:    .res 1                ; pixels between the window's left edge and its text (1 inside a window, 0 on the full screen)
prevch:  .res 1                ; the character drawn just before (for kerning), 0 = none
wneed:   .res 1                ; parameter bytes still to come for the control code being collected
wcode:   .res 1
wfwd:    .res 1                ; 1 = the code and its parameters go to the OS
wi:      .res 1
wpb:     .res 9
wch:     .res 1
widx:    .res 1
blo:     .res 1                ; first ink column of the glyph, ink width
bwid:    .res 1
wadv:    .res 1                ; advance of the glyph just placed
ydn:     .res 1                ; 1: text one pixel lower in its row (a one-row window); 3: ... and descenders spill into the row below (the roster)
spill:   .res 1
hdrf:    .res 1                ; 1: draw each glyph with a red shadow (the header)
bsav:    .res 8
wkern:   .res 1                ; 1 = kerned pair (one pixel closer), 2 = two solid stems side by side (one pixel further apart)
bfl:     .res 1                ; the glyph's edge flags (FONT_W bit 6 = solid left edge, bit 7 = solid right edge)
prevfl:  .res 1                ; ... of the previous glyph
wfl:     .res 1
wrs:     .res 1
wln:     .res 1                ; WORDW: characters, running width
wwid:    .res 1
rlimlo:  .res 1
rlimhi:  .res 1
sv_cxl:  .res 1
sv_cxh:  .res 1
sv_cyr:  .res 1
.popseg

; parameter bytes of the control codes 0..31: bit 7 = forwarded to the OS, the rest = how many follow
CTLN:   .byte 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0
        .byte 0,0,0,$85,0,0,$81,$89, 0,0,0,0,4,0,0,2
; 19 = palette (5), 22 = mode (1), 23 = define character / cursor (9), 28 = text window (4: left, bottom, right, top), 31 = tab (2: x, y relative to the window)

WRCH:   sta wch
        pha
        txa
        pha
        tya
        pha
        lda wneed
        bne @param
        lda wch
        cmp #32
        bcc @ctl
        cmp #127
        beq @del
        bcs @out                ; above 127: nothing
        jsr WDRAW
@out:   pla
        tay
        pla
        tax
        pla
        rts
@del:   jsr WDEL
        jmp @out
@param: ldx wi
        lda wch
        sta wpb,x
        inc wi
        ldx wfwd
        beq @np
        jsr MOSWRCH
@np:    dec wneed
        bne @out
        jsr WEXEC
        jmp @out
@ctl:   sta wcode
        tax
        lda CTLN,x
        beq @now
        pha
        and #$7F
        sta wneed
        lda #0
        sta wi
        pla
        asl                     ; carry = forwarded
        lda #0
        rol
        sta wfwd
        beq @out
        lda wch
        jsr MOSWRCH             ; the code itself
        jmp @out
@now:   jsr WEXEC
        jmp @out

; pixel column of character column a (+ the window inset) -> cxl/cxh
WCOL:   sta cxl
        lda #0
        sta cxh
        asl cxl
        rol cxh
        asl cxl
        rol cxh
        asl cxl
        rol cxh
        lda cxl
        clc
        adc wpad
        sta cxl
        bcc :+
        inc cxh
:       lda #0
        sta prevch
        rts
WHOME:  lda wt
        sta cyr
WCR:    lda wl
        jmp WCOL
WLF:    lda #0
        sta prevch
        lda cyr
        cmp wb
        bcs @scroll
        inc cyr
        rts
@scroll: jmp WSCROLL
WRESET: lda #0                  ; the default window: the whole screen, no inset
        sta ydn
        sta wl
        sta wt
        sta wpad
        sta cyr
        sta propf
        lda #31
        sta wb
        lda #39
        sta wr
        jmp WCR

; a complete control code (wcode, parameters wpb)
WEXEC:  lda wcode
        cmp #13
        bne :+
        jmp WCR
:       cmp #10
        bne :+
        jmp WLF
:       cmp #31
        bne :+
        lda wl                  ; tab: column and row relative to the window
        clc
        adc wpb
        jsr WCOL
        lda wt
        clc
        adc wpb+1
        sta cyr
        rts
:       cmp #12
        bne :+
        jsr WCLS
        lda ydn
        cmp #3
        bne @h12
        jsr WCLRL0              ; (the roster: also line 0 of the row below)
@h12:   jmp WHOME
:       cmp #28
        bne :+
        lda wpb
        sta wl
        lda wpb+1
        sta wb
        lda wpb+2
        sta wr
        lda wpb+3
        sta wt
        lda #1
        sta wpad
        lda wt                  ; every window's text is one pixel lower in its rows: a one-row window (the status line) just so, a roster row (26..31) lets descenders spill into the
        cmp wb                  ; row below (clearing line 0 there: ydn 3); the message panel (several rows, ydn 2) spills too but only draws the ink (the last row's spill lands on the frame)
        beq @one
        lda #2
        bne @lo
@one:   lda #1
        ldx wt
        cpx #26
        bcc @lo
        lda #3
@lo:    sta ydn
        jmp WHOME
:       cmp #26
        bne :+
        jmp WRESET
:       cmp #22
        bne :+
        jmp WRESET
:       cmp #7
        bne @r
        txa                     ; the bell: the C64's beep on the SN instead of the OS bell (which would fight the music for the chip; snd.s)
        pha
        tya
        pha
        ldx #0
        jsr BEEP
        pla
        tay
        pla
        tax
        rts
@r:     rts

; the glyph of widx (and the kerning flag against prevch) from bank 6: bgl, blo, bwid, wkern.  The bank in force is restored.
WGLYPH: php
        sei
        lda ROMSEL_SH
        pha
        lda #6
        sta ROMSEL_SH
        sta ROMSEL
        lda widx
        sta gp
        lda #0
        sta gp+1
        asl gp
        rol gp+1
        asl gp
        rol gp+1
        asl gp
        rol gp+1
        lda gp
        clc
        adc #<FONT_G
        sta gp
        lda gp+1
        adc #>FONT_G
        sta gp+1
        ldy #7
@c:     lda (gp),y
        sta bgl,y
        dey
        bpl @c
        ldx widx
        lda FONT_LO,x
        sta blo
        lda FONT_W,x
        pha
        and #$3F
        sta bwid
        pla
        and #$C0
        sta bfl
        lda #0
        sta wkern
        lda propf
        beq @nk
        lda prevch
        beq @nk
        sta t0
        lda wch
        sta t1
        jsr KERNQ
        bcc @st
        inc wkern
        bne @nk
@st:    lda prevfl              ; right stem of the previous glyph against a left stem of this one
        bpl @nk
        lda bfl
        and #$40
        beq @nk
        lda #2
        sta wkern
@nk:    pla
        sta ROMSEL_SH
        sta ROMSEL
        plp
        rts
; bank 6 paged in: carry set if the pair t0, t1 is kerned
KERNQ:  lda #<FONT_K
        sta gp
        lda #>FONT_K
        sta gp+1
        ldx FONT_KN
@l:     ldy #0
        lda (gp),y
        cmp t0
        bne @n
        iny
        lda (gp),y
        cmp t1
        beq @y
@n:     lda gp
        clc
        adc #2
        sta gp
        bcc :+
        inc gp+1
:       dex
        bne @l
        clc
        rts
@y:     sec
        rts

; draw the printable character in wch at the cursor
WDRAW:  lda wch
        sec
        sbc #32
        sta widx
        jsr WGLYPH
        lda propf
        bne @prop
        lda #8                  ; fixed: an 8-pixel cell, the glyph as drawn
        sta wadv
        lda #0
        sta wkern
        beq @place
@prop:  lda wkern
        beq @nk
        cmp #2
        beq @gap
        lda cxl                 ; kerned: one pixel closer to the previous glyph
        bne :+
        dec cxh
:       dec cxl
        jmp @nk
@gap:   inc cxl                 ; two stems: one pixel further apart
        bne :+
        inc cxh
:       ldy #7                  ; ... and clear the column between them (neither glyph's advance covers it)
:       lda bgl,y
        sta bsav,y
        lda #0
        sta bgl,y
        dey
        bpl :-
        lda cxl
        sec
        sbc #1
        sta bxl
        lda cxh
        sbc #0
        sta bxh
        lda #1
        sta bw
        lda #0
        sta bds
        lda cyr
        sta brow
        jsr BLIT
        ldy #7
:       lda bsav,y
        sta bgl,y
        dey
        bpl :-
@nk:    ldx blo                 ; trim the glyph's blank left columns
        beq @tr
        ldy #7
@sh:    lda bgl,y
        ldx blo
@sl:    asl
        dex
        bne @sl
        sta bgl,y
        dey
        bpl @sh
@tr:    lda bwid
        clc
        adc #1
        sta wadv
@place: lda wr                  ; right limit: (wr + 1) * 8 + inset
        clc
        adc #1
        sta rlimlo
        lda #0
        sta rlimhi
        asl rlimlo
        rol rlimhi
        asl rlimlo
        rol rlimhi
        asl rlimlo
        rol rlimhi
        lda propf               ; fixed cells carry the inset on the right as well; proportional text stops at the window's edge
        bne :+
        lda rlimlo
        clc
        adc wpad
        sta rlimlo
        bcc :+
        inc rlimhi
:       lda cxl                 ; cx + advance > limit: wrap (a proportional space at the edge is dropped instead)
        clc
        adc wadv
        sta t0
        lda cxh
        adc #0
        sta t1
        lda rlimlo              ; limit < end: the glyph does not fit
        cmp t0
        lda rlimhi
        sbc t1
        bcs @fits
@over:  lda propf
        beq @wrap
        lda wch
        cmp #' '
        bne @wrap
        rts                     ; a proportional space at the edge is dropped
@wrap:  jsr WCR
        jsr WLF
        lda cxl
        sta bxl
        jmp @draw
@fits:  lda cxl
        sta bxl
@draw:  lda cxh
        sta bxh
        lda wadv
        sta bw
        lda #0
        sta bds
        lda propf
        bne @pb
        lda wpad                ; fixed: clear exactly the cell (the cursor is inset), draw the glyph inset
        sta bds
        lda bxl
        sec
        sbc wpad
        sta bxl
        lda bxh
        sbc #0
        sta bxh
@pb:    lda cyr
        sta brow
        lda hdrf
        bne @hdr
        jsr BLITY
        jmp @after
@hdr:   ldy #7                  ; header: a red shadow one pixel down and right, then the white glyph over it
:       lda bgl,y
        sta bsav,y
        dey
        bpl :-
        ldy #7
:       lda bgl-1,y
        sta bgl,y
        dey
        bne :-
        sty bgl                 ; (y = 0)
        lda #$0F
        sta bplane
        lda #1
        sta bds
        jsr BLIT
        ldy #7
:       lda bsav,y
        sta bgl,y
        dey
        bpl :-
        lda #$FF
        sta bplane
        lda #0
        sta bds
        lda #1
        sta bink
        jsr BLIT
        lda #0
        sta bink
@after:
        lda cxl
        clc
        adc wadv
        sta cxl
        bcc :+
        inc cxh
:       lda propf
        beq @fx
        lda wch
        sta prevch
        lda bfl
        sta prevfl
        rts
@fx:    lda #0
        sta prevch
@drop:  rts

; delete: back one 8-pixel cell and clear it (text input)
WDEL:   lda cxl
        sec
        sbc #8
        sta t0
        lda cxh
        sbc #0
        sta t1
        bcc @no
        lda wl                  ; not before the window's first cell
        sta rlimlo
        lda #0
        sta rlimhi
        asl rlimlo
        rol rlimhi
        asl rlimlo
        rol rlimhi
        asl rlimlo
        rol rlimhi
        lda t0
        cmp rlimlo
        lda t1
        sbc rlimhi
        bcc @no
        lda t0
        sta cxl
        sec
        sbc wpad
        sta bxl
        lda t1
        sta cxh
        sbc #0
        sta bxh
        ldy #7
        lda #0
:       sta bgl,y
        dey
        bpl :-
        lda #8
        sta bw
        lda #0
        sta bds
        lda cyr
        sta brow
        jsr BLIT
        lda #0
        sta prevch
@no:    rts

; width in pixels of the n characters of WBUF (a = n), proportional with kerning, without the gap after the last one -> a
WORDW:  sta wln
        php
        sei
        lda ROMSEL_SH
        pha
        lda #6
        sta ROMSEL_SH
        sta ROMSEL
        lda #0
        sta wwid
        sta wrs
        tay
@l:     cpy wln
        beq @end
        lda WBUF,y
        sec
        sbc #32
        tax
        lda FONT_W,x
        sta wfl
        and #$3F
        sec                     ; + 1 for the gap
        adc wwid
        sta wwid
        cpy #0
        beq @nx                 ; no pair for the first character
        lda WBUF-1,y
        sta t0
        lda WBUF,y
        sta t1
        sty t3
        jsr KERNQ
        ldy t3
        bcc @st
        dec wwid
        jmp @nx
@st:    lda wrs                 ; right stem against left stem: one pixel more
        bpl @nx
        lda wfl
        and #$40
        beq @nx
        inc wwid
@nx:    lda wfl
        sta wrs
        iny
        jmp @l
@end:   lda wwid
        beq @z
        sec
        sbc #1
@z:     sta wwid
        pla
        sta ROMSEL_SH
        sta ROMSEL
        plp
        lda wwid
        rts

; (the OS NEWL: line feed, carriage return)
NEWL:   pha
        lda #10
        jsr WRCH
        lda #13
        jsr WRCH
        pla
        rts

; the roster is redrawn at a safe moment while the foreground is in the middle of a line: keep the cursor
SAVECUR: lda cxl
        sta sv_cxl
        lda cxh
        sta sv_cxh
        lda cyr
        sta sv_cyr
        rts
RESTCUR: lda sv_cxl
        sta cxl
        lda sv_cxh
        sta cxh
        lda sv_cyr
        sta cyr
        lda #0
        sta prevch
        rts

; a header rule chunk: rw pixels (1..8) of a white line (line 3) and a red line (line 5) at the cursor on its character row; the cursor moves on
rw:     .byte 8
RMASK:  .byte 0,$80,$C0,$E0,$F0,$F8,$FC,$FE,$FF
RULECHUNK:
        ldy #7
        lda #0
:       sta bgl,y
        dey
        bpl :-
        ldx rw
        lda RMASK,x             ; the line covers exactly rw pixels
        sta bgl+3
        lda #$FF
        sta bplane
        lda rw
        sta bw
        lda #0
        sta bds
        sta bink
        lda cxl
        sta bxl
        lda cxh
        sta bxh
        lda cyr
        sta brow
        jsr BLIT
        lda #0
        sta bgl+3
        ldx rw
        lda RMASK,x
        sta bgl+5
        lda #$0F
        sta bplane
        lda #1
        sta bink
        jsr BLIT
        lda #0
        sta bink
        lda #$FF
        sta bplane
        lda cxl
        clc
        adc rw
        sta cxl
        bcc :+
        inc cxh
:       rts
; rules from the cursor to hend (16 bit): the header draws them on either side of the name, so no pixel is drawn and then cleared again
.pushseg
.segment "ZPV": zeropage               ; (zero page &00-&3D: bt.cfg, cleared by INIT)
hend:   .res 1
hendh:  .res 1
.popseg
HRULES: lda cxl
        sec
        sbc hend
        lda cxh
        sbc hendh
        bcs @e                  ; cursor >= end
        lda hend
        sec
        sbc cxl
        sta t0
        lda hendh
        sbc cxh
        bne @8
        lda t0
        cmp #8
        bcc @w
@8:     lda #8
@w:     sta rw
        jsr RULECHUNK
        jmp HRULES
@e:     rts

; the header band (character row 0): the name at pS (zero or CR terminated, at most 22 characters) centred on the screen in proportional shadow text, rules to the left and right of it
.pushseg
.segment "ZPV": zeropage               ; (zero page &00-&3D: bt.cfg, cleared by INIT)
hn:     .res 1
hw:     .res 1
hx0:    .res 1
hwid:   .res 1
hrow:   .res 1
hrules: .res 1
.popseg
HEADER:
@new:   lda #' '                ; two spaces each side: a gap between the rules and the letters
        sta WBUF
        sta WBUF+1
        ldx #2
        jsr HCOPY
        lda #' '
        sta WBUF,x
        inx
        sta WBUF,x
        inx
        stx hn
        lda #0
        sta hrow
        lda #1
        sta hrules
        jmp HDRGO
; the key legend (pS = the text): the same shadow style on character row 25, centred, no rules
LEGEND: ldx #0
        jsr HCOPY
        stx hn
        lda #25
        sta hrow
        lda #0
        sta hrules
        jmp HDRGO
HCOPY:  ldy #0                  ; the string at pS -> WBUF from x (at most 40 characters)
@c:     lda (pS),y
        beq @e
        cmp #13
        beq @e
        sta WBUF,x
        inx
        iny
        cpx #46
        bcc @c
@e:     rts
HDRGO:  jsr WRESET
        lda hrow
        sta cyr
        lda hn
        jsr WORDW
        sta hwid
        lsr
        sta hw
        lda #160
        sec
        sbc hw
        sta hx0
        lda hrules
        beq @txt
        lda #8                  ; left rules: x 8 .. the text
        sta cxl
        lda #0
        sta cxh
        lda hx0
        sta hend
        lda #0
        sta hendh
        jsr HRULES
        lda hx0                 ; right rules: after the text (its width + the last glyph's gap) .. x 311
        clc
        adc hwid
        sta cxl
        lda #0
        adc #0
        sta cxh
        inc cxl
        bne :+
        inc cxh
:       lda #<312
        sta hend
        lda #>312
        sta hendh
        jsr HRULES
@txt:   lda hx0
        sta cxl
        lda #0
        sta cxh
        sta prevch
        lda #1
        sta propf
        sta hdrf
        ldx #0
@p:     lda hrules              ; the header is all shadow text; the legend only shadows its keys (a lone capital letter between spaces)
        bne @sh
        lda WBUF,x
        cmp #'A'
        bcc @pl
        cmp #'Z'+1
        bcs @pl
        lda WBUF+1,x
        cmp #' '
        bne @pl
        cpx #0
        beq @sh
        lda WBUF-1,x
        cmp #' '
        bne @pl
@sh:    lda #1
        bne @set
@pl:    lda #0
@set:   sta hdrf
        lda WBUF,x
        jsr WRCH
        inx
        cpx hn
        bne @p
        lda #0
        sta propf
        sta hdrf
        rts

; draw the play-area frame (a = 0: panel layout, 1: wide layout) over character rows 1..24 (the screen's contents there are replaced)
DRAWCHROME:
        pha
        php
        sei
        lda ROMSEL_SH
        pha
        lda #6
        sta ROMSEL_SH
        sta ROMSEL
        lda #<($3000 + 640)
        sta tsl
        lda #>($3000 + 640)
        sta tsh
        lda #<($3000 + 640 + 15360)
        sta tel
        lda #>($3000 + 640 + 15360)
        sta teh
        tsx
        lda $0103,x             ; the a pushed first
        beq @pan
        lda #<CHR_WIDE
        sta pS
        lda #>CHR_WIDE
        jmp @go
@pan:   lda #<CHR_PANEL
        sta pS
        lda #>CHR_PANEL
@go:    sta pS+1
        jsr TITLE_DRAW
        lda #<($3000 + 3 * 640)   ; (the title's range is the default)
        sta tsl
        lda #>($3000 + 3 * 640)
        sta tsh
        lda #<($3000 + 3 * 640 + 16000)
        sta tel
        lda #>($3000 + 3 * 640 + 16000)
        sta teh
        pla
        sta ROMSEL_SH
        sta ROMSEL
        plp
        lda #1                  ; (the icons' strip was drawn over: all of them again at the next clock tick - clock.s ICONTICK)
        sta idirty
        pla
        rts

; a bar (HP / SP): outline in white, fill in the plane barp.  barxl/barxh = left pixel, barrow = character row, barw = width (outline included), barf = fill pixels (inside the outline)
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
barxl:  .res 1
barxh:  .res 1
barrow: .res 1
barw:   .res 1
barf:   .res 1
barp:   .res 1
barc:   .res 1
bcw:    .res 1
bp:     .res 1
bm:     .res 1
bo:     .res 1
bf:     .res 1
orow:   .res 8
frow:   .res 8
.popseg
MASKBIT:.byte $80,$40,$20,$10,$08,$04,$02,$01
BAR:    lda #0
        sta barc
@chunk: lda barw
        sec
        sbc barc
        cmp #8
        bcc :+
        lda #8
:       sta bcw
        ldy #0
@line:  lda #0
        sta bo
        sta bf
        cpy #0
        beq @done
        cpy #7
        beq @done
        ldx #0
@px:    txa
        clc
        adc barc
        sta bp
        lda MASKBIT,x
        sta bm
        cpy #1
        beq @ol
        cpy #6
        beq @ol
        lda bp
        beq @ol
        clc
        adc #1
        cmp barw
        beq @ol
        lda barf                ; inside: fill pixels 1..f
        cmp bp
        bcc @nx
        lda bf
        ora bm
        sta bf
        jmp @nx
@ol:    lda bo
        ora bm
        sta bo
@nx:    inx
        cpx bcw
        bne @px
@done:  lda bo
        sta orow,y
        lda bf
        sta frow,y
        iny
        cpy #8
        bne @line
        lda barxl               ; this chunk's first pixel column
        clc
        adc barc
        sta bxl
        lda barxh
        adc #0
        sta bxh
        lda bcw
        sta bw
        lda barrow
        sta brow
        lda #0
        sta bds
        sta bink
        ldy #7
:       lda orow,y
        sta bgl,y
        dey
        bpl :-
        lda #$FF
        sta bplane
        jsr BLIT
        ldy #7
:       lda frow,y
        sta bgl,y
        dey
        bpl :-
        lda barp
        sta bplane
        lda #1
        sta bink
        jsr BLIT
        lda #0
        sta bink
        lda #$FF
        sta bplane
        lda barc
        clc
        adc #8
        sta barc
        cmp barw
        bcs @fin
        jmp @chunk
@fin:   rts

; barf = min(width - 2, cur * (width - 2) / max): curl/curh and maxl/maxh in, barw = the bar's width
.pushseg
.segment "ZPV": zeropage               ; (zero page &00-&3D: bt.cfg, cleared by INIT)
curl:   .res 1
curh:   .res 1
maxl:   .res 1
maxh:   .res 1
.popseg
FRAC:   lda #0
        sta barf
        lda maxl
        ora maxh
        beq @r
        lda barw
        sec
        sbc #2
        sta t3                  ; the inside width
        tax
        lda #0
        sta t0
        sta t1
@m:     lda t0
        clc
        adc curl
        sta t0
        lda t1
        adc curh
        sta t1
        bcs @full
        dex
        bne @m
        ldx #0
@d:     lda t0
        sec
        sbc maxl
        sta t2b
        lda t1
        sbc maxh
        bcc @dn
        sta t1
        lda t2b
        sta t0
        inx
        cpx t3
        bcc @d
@dn:    stx barf
@r:     rts
@full:  lda t3
        sta barf
        rts

; BLIT with the one-pixel drop of a one-row window: the glyph's rows move down a line (its last row, a descender, spills into line 0 of the row below: ydn = 3)
BLITY:  lda ydn
        bne @y
        jmp BLIT
@y:     lda bgl+7
        sta spill
        ldy #7
:       lda bgl-1,y
        sta bgl,y
        dey
        bne :-
        sty bgl
        jsr BLIT
        lda ydn
        cmp #2
        bcc @e
        lda brow
        cmp #31
        bcs @e
        ldy #7                  ; the spill: (ydn 3: clear) line 0 of the next row under the glyph and draw the descender in it
        lda #0
:       sta bgl,y
        dey
        bne :-
        lda spill
        sta bgl
        lda ydn
        eor #1                  ; ydn 3 -> bink 2 (clear + ink), ydn 2 -> bink 3 (ink only)
        sta bink
        inc brow
        jsr BLIT
        dec brow
        lda #0
        sta bink
@e:     rts

.endif
