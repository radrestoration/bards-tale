import socket,sys,os
D=os.path.dirname(os.path.abspath(__file__))+'/'
def cmd(s):
    c=socket.socket(socket.AF_UNIX); c.connect(D+'vm.sock'); c.settimeout(120); c.sendall(s.encode())
    out=b''
    while True:
        d=c.recv(65536)
        if not d: break
        out+=d
    return out.decode('latin1')
if __name__=='__main__': print(cmd(' '.join(sys.argv[1:])))

def typ(s, wait=0.3):
    """type into the KERNAL keyboard buffer (10 chars at a time); machine must be running: stop, poke, resume"""
    import time
    for i in range(0,len(s),9):
        ch=s[i:i+9].replace('\n','\r')
        cmd('r'); cmd('> 0277 '+' '.join('%02x'%ord(c) for c in ch)); cmd('> c6 %02x'%len(ch)); cmd('x'); time.sleep(wait)
