; Bard's Tale BBC Master port - memory map and hardware definitions (demo build).
; Master 128, shadow Mode 1 (MODE 129): the 20 KB screen is in LYNNE, so main RAM &3000-&7FFF is free
; for code while ACCCON.X = 0.  While X = 1 (interrupts off) the CPU sees the screen there instead, so
; everything the drawing code touches then lives below &3000 or in the permanently paged sideways bank.
; Same scheme as the PETSCII Robots BBC port (verified there on the Master OS guide).
;
; LOW   &0E00-&2BFF  drawing code (runs with X=1) + its tables
; PICBUF &2C00-&2F5B  decoded picture (860 bytes); the loader (&2C00) is dead by then
; MID   &3000-&7FFF  game code (visible when X = 0)
; bank 4 @ &8000     sprites, city map, tables (permanently paged in)
; bank 5 @ &8000     the game's own compressed picture streams (paged in only while decoding)

ROMSEL    = $FE30
ROMSEL_SH = $F4
ACCCON    = $FE34
ACC_X     = %00000100
OSASCI    = $FFE3
MOSWRCH   = $FFEE               ; the real OS print routine (palette, mode, bell and cursor codes only)
OSRDCH  = $FFE0
OSWRCH    = WRCH                ; the game's text goes through its own engine (text.s): custom font, proportional text
OSBYTE    = $FFF4
; (OSCLI: snd.s - the game's *commands go through it: the music is held while the disc is read)

DATABANK  = 4
PICBANK   = 5

SCR       = $3000
PICBUF    = $2C00
CELLROW   = 640                 ; bytes per row of character cells (40 * 16)
VIEW_CX   = 1                   ; view window: cells (1,2), 22 x 22 cells = 176 x 176 px; message panel to its right, roster along the bottom
VIEW_CY   = 2

HEROES    = $0500               ; the 7 hero records (7 * $65 = 707 bytes, $0500-$07C2): page 5-7 is language workspace, free as this program never runs BASIC (like the zero page below);
                                ; the initial party is unpacked there by the loader (!BOOT carries it)

ENCBUF    = $0400               ; 160 bytes: the text line being built (page 4 is language workspace like HEROES' pages 5-7; free as this program never runs BASIC)

; zero page (BBC user area $70-$8F)
pD        = $70                 ; destination pointer
pS        = $72                 ; source pointer
pQ        = $74                 ; output pointer
spr_e     = $76                 ; sprite width in bytes (4 multicolour pixels each); bit 7 = mirrored
spr_h     = $77                 ; height in lines
spr_x0    = $78                 ; first byte column in the view
spr_y0    = $79                 ; first line in the view (0..87)
inkp      = $7A                 ; ink plane pointer (2)
opqp      = $7C                 ; opaque plane pointer (2)
strip     = $7E
rr        = $7F
ti        = $80
to        = $81
tmp       = $82
colo      = $83                 ; column offset (2)
kk        = $85
cnt       = $86                 ; (2)
marker    = $88
val       = $89
OSNEWL    = NEWL
pT        = $8A                 ; table pointer
pcol      = $8C                 ; text column in the message panel
ysave     = $8D
pdesc     = $8E                 ; location descriptor pointer (2)
PANEL_W   = 15                  ; message panel: text cells 24..38 x rows 3..23 right of the view (the Spectrum info panel is 20 narrow columns x 12 rows)

; zero page in the BASIC area ($00-$6F): this program never runs BASIC
tp        = $42                 ; text engine: screen pointer (2), font pointer (2), temporaries
gp        = $44
t0        = $46
t1        = $47
t2b       = $48
t3        = $49
pH        = $50                 ; hero record pointer
pH2       = $52
hb        = $54                 ; hero slot (0 = ally, 1..6 party)
ra        = $55                 ; race
cl        = $56                 ; class
nlen      = $57                 ; typed name length
rnd0      = $58
rnd1      = $59
tn        = $5A                 ; 16-bit number to print
t2        = $5B
cntd      = $5D
tmp3      = $5E
lead      = $5F
wid       = $60
tmp4      = $61

; hero record offsets (upstream game_var_offsets.asm)
CH_NAMETERM = $0F
CH_PARAMS   = $10
CH_EXP      = $14
CH_MAXLVL   = $21
CH_LVL      = $23
CH_GOLD     = $24
CH_HITS_HI  = $30
CH_HITS_LO  = $31
CH_COND_HI  = $32
CH_COND_LO  = $33
CH_SPMAX_LO = $35
CH_SP_HI    = $36
CH_SP_LO    = $37
CH_CLASS    = $38
CH_RACE     = $39
CH_AI       = $11                 ; an ally's record (ally.s): its four AI bytes ($11-$14, the C64's ENEMY_COMBAT_DATA), attack spec, monster id, illusion flag
CH_SPEC     = $15
CH_MID      = $16
CH_ILLUS    = $17
CH_STATUS   = $3E
CH_AC       = $3F
CH_CONJ     = $41
CH_MAGI     = $42
CH_DISARM   = $44
CH_DETECT   = $45
CH_HIDE     = $46
CH_HUNTER   = $48
CH_BARD     = $49
CH_NEG      = $4D                 ; 1 = an impostor in the party (a Doppelganger / Mimic that copied a hero: C64 EA4 $5FB9, Z80 CHAR_NEG_FLAG); not created by this port yet
CH_ATT_ROUND = $4F
CH_SIZE     = $65

pwid      = $62                 ; current text window width (logical wrap column) and width + 1
pwid1     = $63
widemode  = $64                 ; 0 = message panel (right of the view), 1 = wide window (shop lists)
iid       = $65                 ; item id
ik        = $66                 ; inventory slot / item number
sgn       = $67
stk       = $68
CH_INV    = $50                 ; 8 x {state, item id}
sprbank   = $69                 ; sideways bank holding the sprite planes DRAW_SPRITE reads (4 = city, 7 = dungeon)
gx        = $6A                 ; dungeon scratch
gy        = $6B
wn        = $6C                 ; the four 2-bit wall codes of a maze cell
ws        = $6D
we        = $6E
ww        = $6F
