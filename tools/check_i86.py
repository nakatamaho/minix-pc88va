"""Offline verification of the installed 1.7.5 reference disk."""
import hashlib
import struct
import sys
from pathlib import Path

from i86_disk import CYLS, ROOT, USR, readfs


def check(condition, message):
    if not condition:
        raise ValueError(message)


def components(data):
    names = []
    offset = 0
    while offset < len(data):
        name = data[offset:offset+64].split(b'\0')[0].decode('ascii')
        magic, flags, cpu, hdrlen, text, init = struct.unpack_from(
            '<2sBBB3xII', data, offset+64)
        check(magic == b'\x01\x03' and cpu == 4, f'{name}: expected A_I8086')
        if flags & 2:  # A_PAL
            text += hdrlen
        if flags & 32:  # A_SEP
            text = (text+511)//512*512
        offset += 512 + (text+init+511)//512*512
        names.append(name)
    check(offset == len(data), 'bad image size')
    return names


def verify(disk):
    check(len(disk) == CYLS*16*63*512 and disk[510:512] == b'\x55\xaa', 'bad HDD')
    check(disk[446] == 128, 'inactive root')
    for i, lba in enumerate([ROOT, USR]):
        check(struct.unpack_from('<I', disk, 454+i*16)[0] == lba, 'bad partition')
    params = disk[ROOT*512+512:ROOT*512+1024].strip()
    check(params == b'processor=86;hd=bios;rootdev=hd1;boot', 'unexpected boot parameters')
    root = readfs(disk[ROOT*512:USR*512])
    usr = readfs(disk[USR*512:])
    for key in ('bin/cc', 'bin/make', 'src/kernel/mpx88.s', 'src/mm/main.c',
                'src/fs/main.c', 'src/commands/simple/uname.c', 'src/tools/Makefile'):
        check(usr[key].data, key)
    images = {k:n for k,n in root.items() if k.startswith('minix/')}
    newest = max(images, key=lambda k: images[k].time)
    check('minix/1.7.5' in images, 'missing original image')
    for name, n in images.items():
        names = components(n.data)
        check(names == ['kernel', 'mm', 'fs', 'init'], f'{name}: {names}')
        print(name, len(n.data), 'bytes', hashlib.sha256(n.data).hexdigest(), 'i86', *names)
    check(newest.startswith('minix/1.7.5r'), 'no newer rebuild installed')
    check(images[newest].data == usr['src/tools/image'].data, 'installed image mismatch')
    if images[newest].data == images['minix/1.7.5'].data:
        print('Byte-identical to the original /minix/1.7.5')
    else:
        print('Rebuild differs from the original /minix/1.7.5')
    print('Newest boot image matches /usr/src/tools/image:', newest)


if __name__ == '__main__':
    verify(Path(sys.argv[1]).read_bytes())
