import socket, os, sys, time
D=os.path.dirname(os.path.abspath(__file__))+'/'
SOCK=D+'vm.sock'
if os.path.exists(SOCK): os.remove(SOCK)
v=socket.create_connection(('127.0.0.1',6510)); v.settimeout(2)
def rd(t=2.0):
    out=b''; v.settimeout(t)
    try:
        while True:
            d=v.recv(65536)
            if not d: break
            out+=d
            if b'(C:' in out[-40:] and out.rstrip().endswith(b')'): break
    except socket.timeout: pass
    return out
rd(3)
srv=socket.socket(socket.AF_UNIX); srv.bind(SOCK); srv.listen(1)
while True:
    c,_=srv.accept(); data=c.recv(65536).decode().strip()
    if data=='QUIT': c.close(); break
    t=5.0
    if data.startswith('WAIT '):
        time.sleep(float(data[5:])); c.sendall(b'ok'); c.close(); continue
    v.sendall((data+'\n').encode()); c.sendall(rd(t)); c.close()
