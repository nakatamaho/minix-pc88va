"""Build a DOSBox BIOS disk using the MINIX 1.7.5 i86 distribution."""
import argparse
import gzip
import io
import stat
import struct
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path

BLOCK = 1024
INODE = struct.Struct('<HHIIBB9H')
ENTRY = struct.Struct('<H14s')
ROOT = 63
USR = 63 * 81
CYLS = 128


@dataclass(eq=False)
class Node:
    mode: int
    uid: int
    gid: int
    time: int
    data: bytes = b''
    dev: int = 0


def readfs(raw):
    """Read original V1, 14-character names, 1K zones."""
    _, _, im, zm, _, shift, _, magic = struct.unpack_from('<6HIH', raw, BLOCK)
    if magic != 0x137f or shift:
        raise ValueError('expected MINIX V1')
    files, nodes = {}, {}

    def visit(path, ino):
        if ino in nodes:
            files[path] = nodes[ino]
            return
        mode, uid, size, time, gid, _, *z = INODE.unpack_from(
            raw, (2+im+zm)*BLOCK + (ino-1)*32)
        node = files[path] = nodes[ino] = Node(mode, uid, gid, time)
        if stat.S_ISCHR(mode) or stat.S_ISBLK(mode):
            node.dev = z[0]
            return
        if size > 519*BLOCK:
            raise ValueError(path)
        blocks = z[:7]
        if z[7]:
            blocks.extend(struct.unpack_from('<512H', raw, z[7]*BLOCK))
        data = b''.join(raw[b*BLOCK:(b+1)*BLOCK] if b else bytes(BLOCK)
                        for b in blocks[:(size+1023)//1024])[:size]
        if stat.S_ISDIR(mode):
            for num, name in ENTRY.iter_unpack(data):
                name = name.rstrip(b'\0').decode('latin1')
                if num and name not in ('.', '..'):
                    visit((path + '/' + name).lstrip('/'), num)
        else:
            node.data = data

    visit('', 1)
    return files


def unpack(files, archive):
    data = subprocess.check_output(['gzip', '-dc', archive])
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for item in tar:
            path = item.name.strip('/')
            if item.islnk():
                files[path] = files[item.linkname.strip('/')]
            elif item.isdir() or item.isfile():
                mode = stat.S_IFDIR if item.isdir() else stat.S_IFREG
                files[path] = Node(mode | item.mode, item.uid, item.gid,
                                   item.mtime, tar.extractfile(item).read() if item.isfile() else b'')
            else:
                raise ValueError(item.name)


def writefs(files, blocks, ninodes):
    raw = bytearray(blocks*BLOCK)
    im, zm = ninodes//8192+1, blocks//8192+1
    first = 2+im+zm+ninodes//32
    struct.pack_into('<6HIHH', raw, BLOCK, ninodes, blocks, im, zm,
                     first, 0, (7+512+512**2)*BLOCK, 0x137f, 1)
    ids = {n: i for i, n in enumerate(dict.fromkeys(files.values()), 1)}
    if len(ids) > ninodes or ids[files['']] != 1:
        raise ValueError('bad inode count')
    dirs = {}
    links = dict.fromkeys(ids, 0)
    for path, n in files.items():
        parent, _, name = path.rpartition('/')
        if stat.S_ISDIR(n.mode):
            dirs[n] = [('.', n), ('..', files[parent])]
        if path:
            dirs[files[parent]].append((name, n))
    for n, entries in dirs.items():
        data = bytearray()
        for name, child in entries:
            if len(name.encode('latin1')) > 14:
                raise ValueError(name)
            links[child] += 1
            data.extend(ENTRY.pack(ids[child], name.encode('latin1')))
        n.data = bytes(data)

    nextzone = first

    def alloc(data):
        nonlocal nextzone
        b = nextzone
        if b >= blocks or len(data) > BLOCK:
            raise ValueError('filesystem full')
        nextzone += 1
        raw[b*BLOCK:b*BLOCK+len(data)] = data
        return b

    def indirect(zones):
        return alloc(struct.pack('<%dH' % len(zones), *zones)) if zones else 0

    for n, ino in ids.items():
        z = [alloc(n.data[i:i+BLOCK]) for i in range(0, len(n.data), BLOCK)]
        pointers = (z[:7]+[0]*7)[:7]
        pointers += [indirect(z[7:519]), indirect(
            [indirect(z[i:i+512]) for i in range(519, len(z), 512)])]
        if n.dev:
            pointers[0] = n.dev
        INODE.pack_into(raw, (2+im+zm)*BLOCK+(ino-1)*32, n.mode, n.uid,
                        len(n.data), n.time, n.gid, links[n], *pointers)
    for start, count, limit, length in [(2, len(ids)+1, ninodes+1, im),
            (2+im, nextzone-first+1, blocks-first+1, zm)]:
        bits = (1 << count)-1 | (-1 << limit)
        raw[start*BLOCK:(start+length)*BLOCK] = bits.to_bytes(length*BLOCK,'little',signed=True)
    return raw, first


def chs(lba):
    c, rem = divmod(lba, 16*63)
    h, s = divmod(rem, 63)
    return bytes([h, s+1, c])


def build(src, dest):
    def floppy(name):
        return readfs(gzip.decompress((src/'I86'/name).read_bytes()))

    root, usr = floppy('ROOT.gz'), floppy('USR.gz')
    for archive in ['I86/USR.TAZ', 'SYS.TAZ', 'CMD.TAZ']:
        unpack(usr, src/archive)
    root.pop('etc/issue', None)
    root['etc/fstab'].data = b'root=/dev/hd1\nusr=/dev/hd2\n'
    root['etc/hostname.file'] = Node(0o100644, 0, 0, 840000000, b'i86ref\n')
    root['rebuild'] = Node(0o100755, 0, 0, 840000000, Path(__file__).with_name('rebuild.sh').read_bytes())
    disk = bytearray(CYLS*16*63*512)
    master = usr['mdec/masterboot'].data[32:]
    disk[:len(master)] = master
    disk[510:512] = b'\x55\xaa'
    for j, (start, blocks, files, count) in enumerate([
            (ROOT, 2500, root, 1024), (USR, 60000, usr, 6144)]):
        fs, first = writefs(files, blocks, count)
        if j == 0:
            # ROOT contains /boot. Locate its contiguous data in the rebuilt FS.
            boot = root['boot'].data
            pos = fs.index(boot, first*BLOCK)
            block = usr['mdec/bootblock'].data[32:]
            code = block + bytes([(len(boot)+511)//512]) + (pos//512).to_bytes(3,'little') + b'\0'
            fs[:len(code)] = code
            fs[510:512] = b'\x55\xaa'
            fs[512:1024] = b'processor=86;hd=bios;rootdev=hd1;boot\n'.ljust(512,b'\n')
        struct.pack_into('<B3sB3sII',disk,446+16*j,128 if not j else 0,
                         chs(start),129,chs(start+2*blocks-1),start,2*blocks)
        disk[start*512:start*512+len(fs)] = fs
        print(start, blocks, len(files))
    with dest.open('xb') as f:
        f.write(disk)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    build(args.src, args.dest)
