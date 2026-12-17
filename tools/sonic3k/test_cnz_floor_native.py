"""Synthetic floor destruction, overlap and respawn test on both planes."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path


def main(probe):
    with tempfile.TemporaryDirectory() as tmp:
        geo=Path(tmp)/'floor.geo'
        w=h=32
        masks=bytearray(2*1024*38)
        for plane in range(2):
            for i in range(16):masks[(plane*1024+1)*38+16+i]=1
        tiles=[0xf001 if row==8 else 65535 for row in range(h) for _ in range(w)]
        layer=struct.pack('<%dH'%(w*h),*tiles)
        geo.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',w,h,96*65536,70*65536)+masks+layer+layer)
        for plane in (0,1):
            with subprocess.Popen([str(probe),str(geo),str(plane),'interactive'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) as proc:
                proc.stdout.readline()
                def read():
                    line=proc.stdout.readline()
                    if not line:raise RuntimeError('Movement probe stopped')
                    return list(map(float,line.strip().split(',')))
                def cmd(s):
                    proc.stdin.write(s+'\n');proc.stdin.flush()
                    return read()
                try:
                    read()
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[1]==128 and state[4]
                    assert cmd('0 524288 5 8 3')==state
                    assert cmd('0 524288 6 8 2')==state
                    dropped=cmd('0 0')
                    assert not dropped[4] and dropped[1]>128
                    reset=cmd('0 4')
                    assert reset[:5]==[96,70,0,0,0]
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[1]==128 and state[4]
                    assert cmd('0 1048576 0.45')==state
                    moved=cmd('0 0')
                    assert moved[4] and abs(moved[2]-.45)<.00001
                    assert abs(moved[0]-state[0]-.45)<.001
                    free=cmd('0 0')
                    assert 0<free[2]<moved[2]
                    assert cmd('0 1048576 0.45')==free
                    jumped=cmd('0 1')
                    assert not jumped[4] and jumped[3]<0
                    assert abs(jumped[2]-(free[2]-.046875))<.00001
                    assert cmd('0 1048576 -0.45')==jumped
                    airborne=cmd('0 0')
                    assert abs(airborne[2]-jumped[2])<.00001
                    reset=cmd('0 4')
                    assert reset[:5]==[96,70,0,0,0]
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[4] and state[1]==128
                    assert cmd('0 2097152 1')==state
                    epoch=state[9]
                    for _ in range(30):state=cmd('0 0')
                    assert state[4] and 6<state[2]<=12 and state[9]==epoch+30
                    speed=state[2]
                    for _ in range(8):state=cmd('-1 0')
                    assert state[4] and 2<=state[2]<speed
                    speed=state[2]
                    state=cmd('0 1')
                    assert not state[4] and state[3]<0 and state[2]>=speed
                    assert cmd('0 2097152 0')==state
                    # Respawn clears the mode even when still enabled.
                    cmd('0 2097152 1')
                    reset=cmd('0 4')
                    assert reset[:5]==[96,70,0,0,0]
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    state=cmd('0 0')
                    assert state[4] and state[2]==0 and state[0]==96
                    # Ice configuration applies only to the selected plane.
                    assert cmd(f'0 4194304 1 0 120 160 140 {1<<(1-plane)}')==state
                    dry=cmd('1 0')
                    assert abs(dry[2]-.046875)<.00001
                    cmd('0 4')
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert cmd(f'0 4194304 1 0 120 160 140 {1<<plane}')==state
                    for _ in range(20):state=cmd('1 0')
                    assert abs(state[2]-.46875)<.00001
                    for _ in range(10):state=cmd('0 0')
                    assert abs(state[2]-.390625)<.00001
                    for _ in range(4):state=cmd('-1 0')
                    assert abs(state[2]-.265625)<.00001
                    # A high-speed landing must not lose momentum when entering
                    # or exiting ice, even while the direction is held.
                    cmd('0 131072 8 0')
                    state=cmd('0 0')
                    assert state[4] and state[2]==8
                    while state[0]<160:
                        state=cmd('1 0')
                        assert state[2]==8
                    dry=cmd('1 0')
                    assert 7.9<dry[2]<8
                    jumped=cmd('1 1')
                    assert not jumped[4] and jumped[2]>7.8
                    # Respawn preserves configured terrain but clears momentum.
                    cmd('0 4')
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    assert state[0]==96 and state[2]==0
                    state=cmd('1 0')
                    assert abs(state[2]-.0234375)<.00001
                    reset=cmd('0 4')
                    frozen=cmd('0 67108864 1')
                    assert frozen[:5]==[96,70,0,0,0]
                    for _ in range(90):
                        state=cmd('1 3')
                        assert state[0]==96 and state[2]==0 and state[5:8]==[0,0,0]
                        if state[4]:break
                    assert state[4] and state[1]==128
                    for _ in range(8):
                        state=cmd('-1 1')
                        assert state[:5]==[96,128,0,0,1]
                    assert cmd('0 67108864 0')==state
                    state=cmd('1 1')
                    assert not state[4] and state[3]<0 and state[2]>0
                    cmd('0 67108864 1')
                    cmd('0 4')
                    for _ in range(90):
                        state=cmd('0 0')
                        if state[4]:break
                    state=cmd('1 0')
                    assert state[2]>0
                    print(f'Plane {plane}: floor lifecycle, ground pull, snowboard, ice friction and freeze physics OK')
                finally:proc.stdin.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path)
    main(p.parse_args().probe.resolve())
