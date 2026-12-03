; Bard's Tale BBC Master port - the scripted dungeon events (type 1 special squares: riddles, quest items, the guardians, level portals, Mangar).
; The original's per-level Z80 scripts (levels/*/code/*event_scripts.asm) are translated by tools/make_events.py into a small bytecode that
; this interpreter runs.  A level's scripts stay in bank 6 (LOADSCR notes where: scrb) and FETCH reads them from there:  word offset per script, then the code.
; (Until 2026-11-19 they were copied into a 256-byte SCRBUF in low RAM.)
; Flags: evzf (zero) and evcf (carry) are set by the opcodes that ask something and tested by the jumps.
.segment "CODE2"

pV      = $40                           ; the interpreter's program counter
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
scrb: .res 2 ; the current level's scripts (bank 6)
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evdone: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evzf: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evcf: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evn: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evitem: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evmsg: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evamt: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
mangar: .res 1 ; VAR_MANGAR_DEFEATED
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
gtmp: .res 12 
.popseg

; ---- the current level's scripts: where they are in bank 6 ----
LOADSCR:lda #0
        sta evonce
        lda dlevel
        sec
        sbc #2
        asl
        tax
        jsr PAGE6
        lda SCR_DIR,x
        sta scrb
        lda SCR_DIR+1,x
        sta scrb+1
        jmp PAGE4
; ---- run script a of the current level ----
EVRUN:  asl                             ; pV = the script's offset word (scrb + 2a), then scrb + that offset
        clc
        adc scrb
        sta pV
        lda scrb+1
        adc #0
        sta pV+1
        jsr FETCH16
        jsr SCRADD
        lda #0
        sta evdone
@op:    jsr FETCH
        tax
        jsr EVDISP
        lda evdone
        beq @op
        jsr CITYSCREEN                  ; (the pictures may have changed the screen)
        jsr CLRP
        jsr DHDR
        jmp DREFRESH
EVDISP: lda EVHI,x
        pha
        lda EVLO,x
        pha
        rts
FETCH:  ldy #0                          ; (X is kept)
        jsr PAGE6
        lda (pV),y
        pha
        jsr PAGE4
        pla
        inc pV
        bne :+
        inc pV+1
:       rts
FETCH16:jsr FETCH                       ; -> pS
        sta pS
        jsr FETCH
        sta pS+1
        rts

.define OPLIST OP_END-1, OP_PIC-1, OP_CLR-1, OP_MSG-1, OP_NL-1, OP_WAIT-1, OP_CAP-1, OP_KEY-1, OP_YN-1, OP_ASK-1, OP_CMP-1, OP_WORDS-1, OP_JMP-1, OP_JZ-1, OP_JNZ-1, OP_JC-1, OP_JNC-1, OP_FIGHT-1, OP_GIVE-1, OP_HAS-1, OP_CLRCELL-1, OP_SETY-1, OP_SETX-1, OP_LEVEL-1, OP_HURT-1, OP_PICK-1, OP_SETWALL-1, OP_SETFEAT-1, OP_ZEROWALLS-1, OP_PAY-1, OP_NAT-1, OP_MANGAR-1, OP_TESTMANGAR-1, OP_NIGHT-1, OP_FACE2-1, OP_BONUS-1, OP_GIVEX-1, OP_PNAME-1, OP_TELEPORT-1
EVLO:   .lobytes OPLIST
EVHI:   .hibytes OPLIST

OP_END: lda #1
        sta evdone
        rts
OP_PIC: jsr FETCH                       ; the C64 module's picture (make_events.P): < $80 = a picture bank 5 holds, by its Spectrum id (SHOW_PIC);
        cmp #$80                        ; $80 + n = C64 picture n, from the MON files like the monsters' (MONPIC2)
        bcs :+
        jmp SHOW_PIC
:       and #$7F
        jmp MONPIC2
OP_CLR: jmp CLRP
OP_MSG: jsr FETCH
        jmp DMSG
OP_NL:  jmp NEWLINE
OP_WAIT:jmp ANYKEY
OP_CAP: jsr FETCH                       ; the caption (print_loc_caption): the text in the header
        jsr DMSGP
        jsr NAMETXT
        jmp CLRP
; KEY n, (key, target16) * n: wait for one of the keys, jump
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
kp: .res 2 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evkey: .res 1 
.popseg
OP_KEY: jsr FETCH
        sta evn
        lda pV
        sta kp
        lda pV+1
        sta kp+1
@k:     jsr GETKEY
        and #$DF
        sta evkey
        lda kp
        sta pV
        lda kp+1
        sta pV+1
        ldx evn
@t:     jsr FETCH
        cmp evkey
        beq @hit
        jsr FETCH                       ; skip the target
        jsr FETCH
        dex
        bne @t
        jmp @k
@hit:   jmp OP_JMP                      ; the target follows
OP_YN:  jsr GETKEY
        and #$DF
        cmp #'Y'
        beq @y
        cmp #'N'
        bne OP_YN
        lda #0
        .byte $2C
@y:     lda #1
        sta evcf
        rts
OP_ASK: jsr TEXTIN
        lda #0
        adc #0                          ; carry set = cancelled
        sta evcf
        rts
; CMP len, chars: zero = the first len characters of the typed line match
OP_CMP: jsr FETCH
        sta evn
        lda #1
        sta evzf
        ldx #0
@c:     jsr FETCH
        cmp TEXTBUF,x
        beq @e
        lda #0
        sta evzf
@e:     inx
        cpx evn
        bne @c
        rts
; WORDS n, (len, chars) * n: ask each word in turn; zero = all matched (a wrong or cancelled word stops the asking)
OP_WORDS:
        jsr FETCH
        sta evamt
        lda #1
        sta evzf
@w:     lda evzf
        beq @sk
        jsr TEXTIN
        bcs @cancel
        jsr OP_CMP
        jmp @nx
@cancel:lda #0
        sta evzf
@sk:    jsr FETCH                       ; (stopped: skip this word)
        sta evn
@s:     jsr FETCH
        dec evn
        bne @s
@nx:    dec evamt
        bne @w
        rts
OP_JMP: jsr FETCH16
SCRADD: clc                             ; pV = scrb + pS
        lda pS
        adc scrb
        sta pV
        lda pS+1
        adc scrb+1
        sta pV+1
        rts
OP_JZ:  lda evzf
        bne OP_JMP
        jmp FETCH16
OP_JNZ: lda evzf
        beq OP_JMP
        jmp FETCH16
OP_JC:  lda evcf
        bne OP_JMP
        jmp FETCH16
OP_JNC: lda evcf
        beq OP_JMP
        jmp FETCH16

; FIGHT n, (monster, count) * n: a fixed encounter (n = 0: an ordinary random one).  Zero flag = the party won.  Fights are skipped (won) while encounters are switched off (the tests).
.pushseg
.segment "CODE"                         ; (in MID: LOW is full - it draws nothing itself)
OP_FIGHT:
        jsr FETCH
        sta fplann
        sta evn
        ldx #0
@l:     lda evn
        beq @go
        jsr FETCH
        sta fplan,x
        inx
        jsr FETCH
        sta fplan,x
        inx
        dec evn
        jmp @l
@go:    lda #1
        sta evzf
        lda encon
        bne :+
        lda #0
        sta fplann
        rts
:       lda #1                          ; a scripted fight is an area fight: a chest follows a victory
        sta farea
        jsr FIGHT
        lda #0
        sta farea
        jsr ANYFOE
        beq :+
        lda #0
        sta evzf
:       jsr CITYSCREEN
        jsr CLRP
        jsr DHDR
        jmp DREFRESH
.popseg
; GIVE item, msg: the first hero with room "found a" + the level's text
OP_GIVE:lda #0
        sta evx
GIVE1:  jsr FETCH
        sta evitem
        jsr FETCH
        sta evmsg
        ldx #1
@h:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        jsr GIVEHERO
        bcc @ok
@n:     ldx hb
        inx
        cpx #7
        bne @h
        rts
@ok:    jsr BSTART
        jsr APHERO
        lda evx
        bne :+
        ldx #<S_FOUND
        ldy #>S_FOUND
        jsr APS6
:       lda evmsg
        jsr DMSGP
        jsr APSTR
        jmp BSHOW
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evx: .res 1 
.popseg
; GIVEX item, msg: as GIVE, but the panel is cleared and only "<hero>" + the text is said (" got a key.")
OP_GIVEX:
        lda #1
        sta evx
        jsr CLRP
        jsr GIVE1
        lda #0
        sta evx
        rts
; PNAME: the name of hero hb (the one HAS found)
OP_PNAME:
        ldx hb
        jsr HEROPTR
        jsr BSTART
        jsr APHERO
        jmp BSHOW
; TELEPORT: the next level of this level's teleport list (the Tower's magic mouth)
OP_TELEPORT:
        inc dmode
        lda dmode
        cmp #8
        bcs @r
        tax
        lda P_LIST,x
        bmi @r
        clc
        adc #2
        sta dnext
        lda #2
        sta dleave
        lda #1
        sta evdone
@r:     rts
; the hero at pH takes item evitem into the first free slot (state 0); carry set = no room
GIVEHERO:
        ldy #CH_INV+1
        ldx #8
@s:     lda (pH),y
        beq @f
        iny
        iny
        dex
        bne @s
        sec
        rts
@f:     lda evitem
        sta (pH),y
        dey
        lda #0
        sta (pH),y
        clc
        rts
; HAS effect: zero = some hero carries an item with that effect
OP_HAS: jsr FETCH
        jsr HASEFFECT
        sta evzf
        rts
; does any hero carry an item with effect a?  a = 1 if so (check_equipped: found = carry clear)
HASEFFECT:
        sta tmp4
        ldx #1
@h:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        ldy #CH_INV+1
        ldx #8
@i:     lda (pH),y
        beq @in
        stx tmp3
        tax
        lda B4_EFFECT,x
        ldx tmp3
        cmp tmp4
        beq @yes
@in:    iny
        iny
        dex
        bne @i
@n:     ldx hb
        inx
        cpx #7
        bne @h
        lda #0
        rts
@yes:   lda #1
        rts
OP_CLRCELL:
        lda #$FB
        jmp DCLEAR
OP_SETY:jsr FETCH
        sta dy
        rts
OP_SETX:jsr FETCH
        sta dx
        rts
OP_LEVEL:
        jsr FETCH
        sta dnext
        lda #2
        sta dleave
        lda #0
        sta dmode                       ; (VAR_TELEPORT_MODE = 0)
        lda #1
        sta evdone
        rts
; HURT n: n points of damage to every hero who can be hit
OP_HURT:jsr FETCH
        sta evamt
        ldx #1
@h:     stx hb
        jsr CANHIT
        bcs @n
        lda evamt
        sta fdl
        lda #0
        sta fdh
        jsr HURTHERO
@n:     ldx hb
        inx
        cpx #7
        bne @h
        jmp ROSTER
; PICK msg: "Who will <msg>" - a hero key: evcf = 0 and hb = the hero; anything else: evcf = 1
OP_PICK:jsr FETCH
        pha
        jsr CLRP
        ldx #<S_WHOW
        ldy #>S_WHOW
        jsr PRINTZ6
        pla
        jsr DMSG
        jsr ENTERHERO
        lda #0
        adc #0
        sta evcf
        rts
; SETWALL y, x, value / SETFEAT y, x, value: rewrite a square of the maze
OP_SETWALL:
        ldx #0
        .byte $2C
OP_SETFEAT:
        ldx #1
        jsr FETCH
        sta gy
        jsr FETCH
        sta gx
        jsr FETCH
        pha
        jsr CELLBYTE
        pla
        sta (pS),y
        rts
; all four walls of every square gone (remap_all_walls)
OP_ZEROWALLS:
        lda #<MZ0
        sta pS
        lda #>MZ0
        sta pS+1
        ldx #2                          ; 484 = 256 + 228
        ldy #0
        tya
@z:     sta (pS),y
        iny
        bne @z
        inc pS+1
        dex
        bne @z
        ldy #0
@r:     sta (pS),y
        iny
        cpy #228
        bne @r
        rts
; PAY digit, position: hero hb pays digit * 10^position gold (the gold is 12 decimal digits, most significant first); zero = paid, nonzero = too poor
OP_PAY: jsr FETCH
        sta evamt
        jsr FETCH
        sta evn
        ldx hb
        jsr HEROPTR
        ldy #CH_GOLD
        ldx #0
@c:     lda (pH),y
        sta gtmp,x
        iny
        inx
        cpx #12
        bne @c
        lda #11
        sec
        sbc evn
        tax
        lda gtmp,x
        sec
        sbc evamt
@b:     bpl @s
        clc
        adc #10
        sta gtmp,x
        dex
        bmi @poor
        lda gtmp,x
        sec
        sbc #1
        jmp @b
@s:     sta gtmp,x
        ldy #CH_GOLD
        ldx #0
@w:     lda gtmp,x
        sta (pH),y
        iny
        inx
        cpx #12
        bne @w
        lda #1
        sta evzf
        rts
@poor:  lda #0
        sta evzf
        rts
OP_MANGAR:
        lda #1
        sta mangar
        rts
OP_TESTMANGAR:                          ; zero (as GET_GAME_VARIABLE) = Mangar is alive
        lda #0
        ldx mangar
        bne :+
        lda #1
:       sta evzf
        rts
OP_NIGHT:                               ; zero = day (VAR_DAY_PART)
        lda #0
        ldx c_part
        bne :+
        lda #1
:       sta evzf
        rts
OP_FACE2:
        lda dface
        eor #2
        sta dface
        rts
; BONUS: Mangar's reward (C64 nm44 $BBB4..$BC02; Z80 mangar_event): 300,000 gold and 300,000 experience for every named hero who is not dead, stoned or paralysed
; (status < 3 or >= 6: poisoned, old, possessed and mad heroes are paid too, whatever their hit points), and the C64 marks each one paid: +$4C = $80
; (no C64 module reads it back)
OP_BONUS:
        ldx #1
@h:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        bcc :+
        cmp #6
        bcc @n
:       ldy #CH_GOLD+6
        jsr ADD3
        ldy #CH_EXP+6
        jsr ADD3
        ldy #$4C
        lda #$80
        sta (pH),y
@n:     ldx hb
        inx
        cpx #7
        bne @h
        rts
; add 3 to the decimal digit at (pH),y (the 10^5 place) and carry towards the most significant digit
ADD3:   lda (pH),y
        clc
        adc #3
@c:     cmp #10
        bcc @st
        sbc #10
        sta (pH),y
        dey
        lda (pH),y
        adc #0                          ; (carry set by the compare)
        jmp @c
@st:    sta (pH),y
        rts

; NAT n: 4 = ONCE, 0 = the Baron's throne (hero hb: zero = a Bard may sit; carry = dead or stoned), 1 = the barracks (zero = every hero wears the green robes),
; 2 = robes for everybody (item evitem), 3 = 15 points of damage to hero hb
OP_NAT: jsr FETCH
        cmp #0
        beq NAT_THRONE
        cmp #1
        beq NAT_BARRACKS
        cmp #2
        beq NAT_GIVEALL
        cmp #4
        bne :+
        jmp NAT_ONCE
:       ldx hb
        lda #15
        sta fdl
        lda #0
        sta fdh
        jsr HURTHERO
        jmp ROSTER
NAT_THRONE:
        lda #0
        sta evcf
        ldx hb
        jsr CANHIT
        bcc :+
        lda #1
        sta evcf
        rts
:       ldy #CH_CLASS
        lda (pH),y
        ldx #0
        cmp #6
        bne :+
        inx                             ; a Bard: zero
:       stx evzf
        rts
NAT_BARRACKS:
        lda #1
        sta evzf
        ldx #1
@h:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        ldy #CH_INV
        ldx #8
@i:     lda (pH),y
        and #15
        cmp #1
        bne @in
        iny
        lda (pH),y
        dey
        cmp #$10
        beq @n                          ; wears the robes
@in:    iny
        iny
        dex
        bne @i
        lda #0                          ; this hero does not
        sta evzf
        rts
@n:     ldx hb
        inx
        cpx #7
        bne @h
        rts
NAT_GIVEALL:
        lda #$10
        sta evitem
        ldx #1
@h:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        jsr GIVEHERO
@n:     ldx hb
        inx
        cpx #7
        bne @h
        rts
; a script that may only fire once per visit of the level (VAR_SAVE_STATE_LO): zero = this is the first time
NAT_ONCE:
        lda #0
        ldx evonce
        bne :+
        lda #1
:       sta evzf
        lda #1
        sta evonce
        rts
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
evonce: .res 1 
.popseg

.pushseg
.segment "STRK"                         ; (ANDY &8900: printed through COPY6 - moved here 2026-11-21 for room)
S_FOUND:.byte " found a",0
S_WHOW: .byte "Who will ",0
.popseg