#!/bin/bash
cd "$(dirname "$0")"
python3 vc.py QUIT >/dev/null 2>&1; pkill x64sc; sleep 1; rm -f vm.sock
(x64sc -console -warp +sound -drive8type 0 -iecdevice8 -virtualdev8 -device8 1 -fs8 $PWD/fs -remotemonitor -remotemonitoraddress 127.0.0.1:6510 > vice.log 2>&1 &)
for i in $(seq 30); do ss -ltn | grep -q 6510 && break; sleep 1; done; sleep 2; (python3 vmd.py > vmd.log 2>&1 &); for i in $(seq 20); do [ -S vm.sock ] && break; sleep 1; done
python3 - <<'P'
import vc,snap
vc.cmd('x')
vc.typ('LOAD"BARD\'S TALE I",8\n'); vc.cmd('WAIT 6'); vc.typ('RUN\n'); vc.cmd('WAIT 14')
vc.cmd('r'); vc.cmd('> 4d95 ff'); vc.cmd('x'); vc.cmd('WAIT 8')
vc.cmd('r'); vc.cmd('> 7b17 a9 00 60'); vc.cmd('> 2a 20'); vc.cmd('x'); vc.cmd('WAIT 5')
snap.press('s',4)
P
