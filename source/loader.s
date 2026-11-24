; Bard's Tale BBC Master port - boot loader (!BOOT, boot option 2).  The file holds the title picture stream (at &1000) followed by this code (at &2C00, free while the
; images load); it is run at &2C00.  The first thing it does is put the title picture on the screen (shadow Mode 1), so the player has something to look at while the
; rest of the game loads (LOW over the stream's place, MID, the city overlay, the sideways banks).  INIT (mid.s) then waits for a key.
OSBYTE  = $FFF4
OSCLI   = $FFF7
OSASCI  = $FFE3
ROMSEL  = $FE30
ROMSEL_SH = $F4
OSWRCH  = $FFEE
ACCCON  = $FE34
PTR     = $70
SRC     = $72
DST     = $74
BARP    = $76                   ; the loading bar: pointer to the next byte column's first line (2 bytes), commands done
STEP    = $78
START   = $3000
SCREEN  = $3000 + 3 * 640           ; the title fills character rows 3..31 of the shadow screen (the picture, the credit line, the bar's outline)
BAR0    = $3000 + 31 * 640 + 10 * 8 + 2 ; the bar's interior: byte columns 10..69 of character row 31, lines 2..5

.segment "TITLE"
stream: .incbin "title.bin"
.segment "CODE"

        lda #0                  ; OSBYTE 0, X=1: Master 128 = 3, Master Compact = 5
        ldx #1
        jsr OSBYTE
        cpx #3
        beq ok
        cpx #5
        beq ok
        ldx #0
:       lda nomaster,x
        beq :+
        jsr OSASCI
        inx
        bne :-
:       rts
ok:     ldx #0
:       lda vdu,x               ; MODE 129 (shadow Mode 1: loading over &3000-&7FFF cannot scramble it), the game's palette, text cursor off
        jsr OSWRCH
        inx
        cpx #vduend-vdu
        bne :-
        jsr drawtitle
        jsr music               ; (before anything is loaded over &3000)
        lda #<BAR0
        sta BARP
        lda #>BAR0
        sta BARP+1
        lda #0
        sta STEP
        lda #<cmds
        sta PTR
        lda #>cmds
        sta PTR+1
next:   ldy #0
        lda (PTR),y
        beq done
        cmp #1                  ; the marker: the intro (C64 EA2's animation and jingle), between the banks and the rest of the game
        bne @cmd
        jsr intro
        lda PTR
        clc
        adc #2
        sta PTR
        bcc next
        inc PTR+1
        bne next
@cmd:   ldx PTR
        ldy PTR+1
        jsr OSCLI
        jsr unpackstep
        jsr extrastep
        jsr progress
        ldy #0
:       lda (PTR),y
        iny
        cmp #13
        bne :-
        tya
        clc
        adc PTR
        sta PTR
        bcc next
        inc PTR+1
        bne next
done:   jmp START

UBITS   = $79
UEND    = $7A                   ; 2 bytes
ULEN    = $7C                   ; 2 bytes
UMS     = $7E                   ; 2 bytes
UGV     = $80                   ; 2 bytes
.include "unpack.s"

; after a *LOAD of a packed file (UNPACKS row: where it was loaded and where it goes; bank $FF = main memory, stage 0 = not packed): unpack it
unpackstep:
        ldx STEP
        lda UNPACKS,x
        beq @none
        sta SRC+1
        lda UNPACKS+6,x
        sta DST+1
        lda #0
        sta SRC
        sta DST
        lda UNPACKS+12,x
        bmi @main
        ldy ROMSEL_SH           ; page the bank in (the OS's copy first, as everywhere in the game), unpack, page the old one back
        sty oldrom
        sta ROMSEL_SH
        sta ROMSEL
        jsr unpack
        lda oldrom
        sta ROMSEL_SH
        sta ROMSEL
@none:  rts
@main:  jmp unpack
oldrom: .byte 0
fkn:    .byte 0

; after *LOAD BANK4 (step 0): the intro's tiles (tiles.z, parked behind bank4.z in the staged file) -> sideways bank 7 at &8000 (tools/introlayout.py)
extrastep:
        lda STEP
        bne @r
        lda #<$8000
        sta DST
        lda #>$8000
        sta DST+1
        lda #<TILESZ
        sta SRC
        lda #>TILESZ
        sta SRC+1
        ldy ROMSEL_SH
        sty oldrom
        lda #7
        sta ROMSEL_SH
        sta ROMSEL
        jsr unpack
        lda oldrom
        sta ROMSEL_SH
        sta ROMSEL
@r:     rts

; the intro: its code -> &0E00, its data -> &3000 (both parked in the staged BANK6 file), run it (returns when a key is pressed)
intro:  lda #<CODEZ
        sta SRC
        lda #>CODEZ
        sta SRC+1
        lda #0
        sta DST
        lda #$0E
        sta DST+1
        jsr unpack
        lda #<DATAZ
        sta SRC
        lda #>DATAZ
        sta SRC+1
        lda #0
        sta DST
        lda #$30
        sta DST+1
        jsr unpack
        jmp $0E00

; the music (snd.s, bank 7 at &B800) came in with this file at &3000: 8 pages to bank 7
music:  sei
        lda ROMSEL_SH
        pha
        lda #7
        sta ROMSEL_SH
        sta ROMSEL
        lda #0
        sta SRC
        sta DST
        lda #$30
        sta SRC+1
        lda #$B8
        sta DST+1
        ldx #8
        ldy #0
:       lda (SRC),y
        sta (DST),y
        iny
        bne :-
        inc SRC+1
        inc DST+1
        dex
        bne :-
        pla
        sta ROMSEL_SH
        sta ROMSEL
        ldx #0                  ; the code of &0900-&0CFF (bt-p9.bin) came with this file at &3800 (&0B00-&0CFF: the Econet workspace, free when running from DFS)
:       lda $3800,x
        sta $0900,x
        lda $3900,x
        sta $0A00,x
        lda $3A00,x
        sta $0B00,x
        lda $3B00,x
        sta $0C00,x
        lda $3C00,x             ; INIT's one-shot part (bt-init.bin) -> page 4, where the game starts (START = jmp INIT)
        sta $0400,x
        inx
        bne :-
        lda #<HEROZ             ; the initial party -> HEROES (pages 5-7: nothing loads there)
        sta SRC
        lda #>HEROZ
        sta SRC+1
        lda #<$0500
        sta DST
        lda #>$0500
        sta DST+1
        jsr unpack
        ldx #4                  ; the function keys (alone, with SHIFT, CTRL, both) do nothing: the MOS never reads the soft-key buffer (OSBYTE 225-228, X = 0: Master Reference Manual D.2-74)
:       txa
        clc
        adc #224
        ldy #0
        stx fkn
        ldx #0
        jsr OSBYTE
        ldx fkn
        dex
        bne :-
        lda #244                ; and a soft BREAK clears it (inconsistent: D.2-80) - the game's text is about to fill it
        ldx #1
        ldy #0
        jsr OSBYTE
        lda ROMSEL_SH           ; the game's text in ANDY (segment STRA: &8000-&87FF of the private RAM, ROMSEL bit 7: the soft-key buffer, then the VDU's flood-fill workspace)
        pha
        ora #$80
        sta ROMSEL_SH           ; (the OS's copy first, as everywhere)
        sta ROMSEL
        lda #<ANDYZ
        sta SRC
        lda #>ANDYZ
        sta SRC+1
        lda #<$8000
        sta DST
        lda #>$8000
        sta DST+1
        jsr unpack
        lda #<ANDY2Z                    ; and &8900-&8FFF (the soft font: the game draws its own text)
        sta SRC
        lda #>ANDY2Z
        sta SRC+1
        lda #<$8900
        sta DST
        lda #>$8900
        sta DST+1
        jsr unpack
        pla
        sta ROMSEL_SH
        sta ROMSEL
        cli
        rts
.segment "MUSIC"
        .incbin "bt-mus.bin"
.segment "PAGE9"
        .incbin "bt-p9.bin"
.segment "INITC"
        .incbin "bt-init.bin"
.segment "HEROZ"
HEROZ:  .incbin "heroes.z"
.segment "ANDYZ"
ANDYZ:  .incbin "z/andy.z"
.segment "ANDY2Z"
ANDY2Z: .incbin "z/andy2.z"
.segment "CODE"

; the title stream (marker, then literals and (marker, length, value) runs, in screen order) -> the shadow screen from SCREEN, 18560 bytes
drawtitle:
        sei
        lda ACCCON
        ora #%00000100          ; ACCCON.X: the shadow screen at &3000-&7FFF
        sta ACCCON
        lda #<stream
        sta SRC
        lda #>stream
        sta SRC+1
        lda #<SCREEN
        sta DST
        lda #>SCREEN
        sta DST+1
        ldy #0
        lda (SRC),y
        tax                     ; the marker
        stx marker
        jsr incsrc
@next:  lda (SRC),y
        jsr incsrc
        cmp marker
        beq @run
        ldx #1                  ; a literal byte
        bne @put
@run:   lda (SRC),y
        tax                     ; run length
        jsr incsrc
        lda (SRC),y             ; value
        jsr incsrc
@put:   sta (DST),y
        inc DST
        bne :+
        inc DST+1
:       dex
        bne @put
        lda DST+1
        cmp #>(SCREEN + 18560)
        bne @next
        lda DST
        cmp #<(SCREEN + 18560)
        bne @next
        lda ACCCON
        and #%11111011
        sta ACCCON
        cli
        rts
; one more command done: fill the bar up to STEPS[step] byte columns (4 lines of red in each)
progress:
        ldx STEP
        lda STEPS,x
        inc STEP
        sta marker              ; the column to fill up to
        sei
        lda ACCCON
        ora #%00000100
        sta ACCCON
@col:   lda barcol
        cmp marker
        bcs @done
        ldy #3
        lda #$0F                ; four pixels of logical colour 1
:       sta (BARP),y
        dey
        bpl :-
        lda BARP
        clc
        adc #8                  ; the next byte column
        sta BARP
        bcc :+
        inc BARP+1
:       inc barcol
        bne @col
@done:  lda ACCCON
        and #%11111011
        sta ACCCON
        cli
        rts
barcol: .byte 0
incsrc: inc SRC
        bne :+
        inc SRC+1
:       rts
marker: .byte 0

vdu:    .byte 22,129
        .byte 19,1,1,0,0,0      ; logical 1 = red
        .byte 19,2,4,0,0,0      ; 2 = blue
        .byte 19,3,7,0,0,0      ; 3 = white
        .byte 23,1,0,0,0,0,0,0,0,0      ; cursor off
vduend:
STEPS_:
.include "loadsteps.inc"
.include "introlayout.inc"
nomaster: .byte "This version needs a BBC Master",13,10,0
; the load order matters: every packed file is staged at &3000 (the banks, LOW) or, for MID, high enough above its own destination that unpacking in place is safe (loadsteps.inc) - clear of where it goes, and of the loader
cmds:   .byte "*LOAD BANK4 3000",13
        .byte "*LOAD BANK5 3000",13
        .byte "*LOAD BANK6 3000",13
        .byte 1,13                      ; the intro
        .byte "*LOAD LOW 3000",13
        .byte "*LOAD MID ", MIDHEX, 13
        .byte "*LOAD CITY 6000",13
        .byte 0
; rows of three: stage page, destination page, sideways bank ($FF = main memory); six commands each
UNPACKS:
        .byte $30,$30,$30,$30,MIDPAGE,$00      ; stage
        .byte $80,$80,$80,$0E,$30,$00           ; destination
        .byte 4,5,6,$FF,$FF,$00                 ; bank
