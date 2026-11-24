import vc,os,time,sys
D=vc.D
def snap(name='x', run_after=True):
    """stop, dump RAM + I/O to files, optionally resume; returns (ram bytes 64K, io 4K)"""
    vc.cmd('r')
    for f in ('ram.bin','io.bin'):
        if os.path.exists(D+f): os.remove(D+f)
    vc.cmd('bank ram'); vc.cmd('save "%sram.bin" 0 0000 ffff'%D)
    vc.cmd('bank io'); vc.cmd('save "%sio.bin" 0 d000 dfff'%D)
    vc.cmd('bank default')
    pc=vc.cmd('r')
    if run_after: vc.cmd('x')
    ram=open(D+'ram.bin','rb').read()[2:]; io=open(D+'io.bin','rb').read()[2:]
    open(D+name+'.ram','wb').write(ram); open(D+name+'.io','wb').write(io)
    return ram,io,pc
def render(ram,io,vicbank_base=0x0000):
    import numpy as np
    from PIL import Image
    C=[(0,0,0),(255,255,255),(136,0,0),(170,255,238),(204,68,204),(0,204,85),(0,0,170),(238,238,119),(221,136,85),(102,68,0),(255,119,119),(51,51,51),(119,119,119),(170,255,102),(0,136,255),(187,187,187)]
    d018=io[0x18]; bm=(0x2000 if d018&8 else 0)+vicbank_base; sc=((d018>>4)&15)*0x400+vicbank_base
    bg=io[0x21]&15
    img=np.zeros((200,160,3),np.uint8)
    for cy in range(25):
        for cx in range(40):
            s=ram[sc+cy*40+cx]; k=io[0x800+cy*40+cx]&15
            cols=[C[bg],C[s>>4],C[s&15],C[k]]
            for l in range(8):
                b=ram[bm+(cy*40+cx)*8+l]
                for p in range(4): img[cy*8+l,cx*4+p]=cols[(b>>(6-2*p))&3]
    return Image.fromarray(img).resize((480,400),0)

def press(ch, wait=3):
    vc.cmd('r'); vc.cmd('> 2a %02x'%ord(ch)); vc.cmd('x'); vc.cmd('WAIT %s'%wait)
def show(name):
    ram,io,pc=snap('s_'+name); render(ram,io).save(D+name+'.png'); return ram,io,pc

def keys(s, wait=0.8):
    """feed a string as game key codes (letters -> high-bit ASCII upper, \\n -> $8D)"""
    for ch in s:
        code=0x8D if ch=='\n' else (ord(ch.upper())|0x80)
        vc.cmd('r'); vc.cmd('> 2a %02x'%code); vc.cmd('x'); vc.cmd('WAIT %s'%wait)

import numpy as np
def panel_empty(ram,io):
    im=np.array(render(ram,io))   # 480x400 (3x,2x)
    reg=im[100:480//2+0, 0:1] if False else im[40:240, 250:470]
    return int((reg.sum(axis=2)<600).sum())<1500
def key(c,w=3):
    vc.cmd('r'); vc.cmd('> 2a %02x'%c); vc.cmd('x'); vc.cmd('WAIT %s'%w)
def clear_enc(maxn=12):
    for i in range(maxn):
        ram,io,pc=snap('tmp'); 
        if panel_empty(ram,io): return True
        keys('R',4)
    return False
