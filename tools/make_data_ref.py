"""Expected location screens for the tests: transcribed independently from the handler sources (make_data.py checks its own table against the same files)."""
PIC = dict(BUILDING=0x12, GUILD=0x0D, TAVERN=0x0F, SHOPPE=0x0E, TEMPLE=0x11, REVIEW=0x13, ROSCOE=0x02, TOWER=0x1B)
# idx: (name object, picture or None, city message ids, any-key)
LOC_EXPECT = {
    0: (5, PIC['BUILDING'], [0x20, 8, 0x55], 0), 1: (0x0F, PIC['GUILD'], [0x14, 0x5B, 8, 0], 0), 2: (1, PIC['TAVERN'], [0x19, 8, 0x75], 0),
    3: (3, PIC['SHOPPE'], [1, 0x57, 8, 0x58], 0), 4: (0, PIC['TEMPLE'], [1, 9, 8, 0x5C], 0), 5: (2, PIC['REVIEW'], [0x0D, 8, 0x0E], 0),
    7: (5, PIC['BUILDING'], [0x20, 8, 0x55], 0), 14: (0, PIC['TEMPLE'], [0x25, 8, 0x7B], 0),  # (16: the C64's credits - tools/credits_test.py)
    17: (9, PIC['ROSCOE'], [0x29, 8], 0), 18: (0x0A, PIC['TOWER'], [0x27, 0x4E, 0x28, 8, 0x54], 0), 19: (0x0B, PIC['TOWER'], [0x27, 0x4D, 0x28, 8, 0x56], 0),
    20: (0x0D, None, [0x2B, 0x4C], 1), 21: (0x0E, None, [0x21, 0x50, 0x51], 1),
}
