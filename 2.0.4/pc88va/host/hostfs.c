/* MINIX 1.7.5 and 2.0.4 FS adapter for VAEG HOSTDRV v1. No host block cache. */
#include "fs.h"
#include <string.h>
#include <fcntl.h>
#include <minix/com.h>
#include <sys/dir.h>
#include "file.h"
#include "fproc.h"
#include "inode.h"
#include "super.h"

_PROTOTYPE(int hostio, (char *packet, char *cmd));

#define QUERY 0
#define STAT 1
#define OPEN 3
#define READFILE 4
#define CLOSE 5
#define FIRST 6
#define NEXT 7
#define FSTAT 8
#define FLUSHFILES 18
#define RELEASE 9
#define ATTACH 10
#define DETACH 11
#define UNREG 12
#define WRITEFILE 16
#define CREATE 19
#define MAXDATA 4096

/* Byte offsets from io/hostdrv_wire.h. ACK i86 is little-endian. */
PRIVATE unsigned short packet[2080];
#define P ((char *)packet)
#define W(n) packet[(n)/2]
#define L(n) (*(unsigned long *)(P+(n)))
#define DATA (P+64)
PRIVATE unsigned long generation, handles[NR_FILPS];
PRIVATE unsigned seq;
PRIVATE char paths[NR_INODES][128], pathbuf[128];
PRIVATE struct direct entry;
#define PATHOF(ip) paths[(ip)-inode]
#define HANDLE(f) handles[(f)-filp]

PRIVATE void begin(int op, char *path)
{
  memset(P, 0, 64);
  memcpy(P, "HDR1", 4);
  P[4] = 1;
  P[5] = op;
  W(6) = ++seq;
  L(8) = generation;
  if (path) {
	W(22) = W(26) = strlen(path);
	memcpy(DATA, path, W(22));
  }
}

PRIVATE int sendhd(void)
{
  int op = P[5];
  if (hostio(P, "hostdrv!1") || memcmp(P, "HDS1", 4) ||
      P[4] != 1 || P[5] != op || W(6) != seq ||
      (op != QUERY && L(8) != generation)) return EIO;
  switch (W(32)) {
  case 0: return OK;
  case 2: case 3: return ENOENT;
  case 4: return ENFILE;
  case 5: return EACCES;
  case 18: return ENOENT;
  case 21: return ENODEV;
  case 32: case 33: return EBUSY;
  case 39: return ENOSPC;
  case 80: return EEXIST;
  }
  return EIO;
}

/* IDs stay stable across closes and directory scans until unmount. */
#define MAXNAMES 256
PRIVATE struct hname { ino_t parent; char leaf[NAME_MAX+1]; } names[MAXNAMES+1];
PRIVATE int used, minix_names;

PRIVATE ino_t number(ino_t parent, char *leaf)
{
  int i;
  for (i=2; i<=used; ++i)
	if (names[i].parent == parent && !strcmp(names[i].leaf, leaf))
		return i;
  if (used == MAXNAMES) {
	err_code = ENFILE;
	return 0;
  }
  names[++used].parent = parent;
  strcpy(names[used].leaf, leaf);
  return used;
}

PRIVATE struct inode *node(struct super_block *sp, char *path, int dir, long size, ino_t id)
{
  struct inode *ip;
  if (!id) return NIL_INODE;
  for (ip = inode; ip < inode+NR_INODES; ++ip) {
	if (ip->i_count && ip->i_dev == HOSTDEV && ip->i_num == id) {
		if (((ip->i_mode & I_TYPE) == I_DIRECTORY) != !!dir) {
			err_code = EBUSY;
			return NIL_INODE;
		}
		dup_inode(ip);
		ip->i_size = size;
		return ip;
	}
  }
  ip = get_inode(NO_DEV, 0);
  if (!ip) return ip;
  memset(ip, 0, sizeof(*ip));
  strcpy(PATHOF(ip), path);
  ip->i_count = ip->i_nlinks = 1;
  ip->i_num = id;
  ip->i_dev = HOSTDEV;
  ip->i_sp = sp;
  ip->i_mode = (dir ? I_DIRECTORY | 0500 : I_REGULAR | 0400);
  if (!sp->s_rd_only) ip->i_mode |= 0200;
  ip->i_size = size;
  return ip;
}

PUBLIC int hmount(struct super_block *sp, struct inode *mp, int ro)
{
  int r;
  struct inode *ip;

  if ((mp->i_mode & I_TYPE) != I_DIRECTORY) return ENOTDIR;
  if (mp->i_count != 1 || mp->i_dev == HOSTDEV) return EBUSY;
  generation = 0;
  begin(QUERY, (char *)0);
  if ((r = sendhd()) != OK) return r;
  if (!ro && !(W(38) & 2)) return EROFS;
  minix_names = W(38) & 8;
  generation = L(8);
  if (!generation) return EIO;
  memset(sp, 0, sizeof(*sp));
  sp->s_rd_only = ro;
  used = names[ROOT_INODE].parent = ROOT_INODE;
  ip = node(sp, "", 1, 0L, ROOT_INODE);
  if (!ip) return err_code;
  begin(ATTACH, (char *)0);
  if (minix_names) W(30) = NAME_MAX;
  if ((r = sendhd()) != OK) {
	put_inode(ip);
	return r;
  }
  sp->s_dev = HOSTDEV;
  sp->s_max_size = LONG_MAX;
  sp->s_isup = ip;
  sp->s_imount = mp;
  mp->i_mount = I_MOUNT;
  return OK;
}

PUBLIC void hsync(void)
{
  begin(FLUSHFILES, (char *)0);
  (void) sendhd();
}

PUBLIC int hdetach(void)
{
  int r;
  begin(DETACH, (char *)0);
  r = sendhd();
  if (r != OK && r != ENODEV) return r;
  begin(UNREG, (char *)0);
  return sendhd();
}

/* Preserve exact MINIX names or fold legacy DOS components. The host
 * service performs the authoritative name and containment checks. */
PRIVATE int join(char *dir, char *leaf)
{
  int i, ext = 0, n = strlen(dir);
  strcpy(pathbuf, dir);
  if (n && n < 127) pathbuf[n++] = '\\';
  for (i=0; i<NAME_MAX && leaf[i]; ++i) {
	int c = leaf[i] & 255;
	if (minix_names) {
		if (n >= 127) return ENAMETOOLONG;
		if (c < 32 || c == 127 || c == '\\' || c == '/' || c == ':')
			return EINVAL;
		pathbuf[n++] = c;
		continue;
	}
	if (c == '.') {
		if (!i || ext || !leaf[i+1]) return EINVAL;
		ext = i+1;
	} else if (ext ? i-ext >= 3 : i >= 8) return ENAMETOOLONG;
	if (n >= 127) return ENAMETOOLONG;
	if (c < 33 || c > 126 || c == '\\' || c == '/' || c == ':')
		return EINVAL;
	pathbuf[n++] = c >= 'a' && c <= 'z' ? c-32 : c;
  }
  pathbuf[n] = 0;
  return OK;
}

PUBLIC struct inode *hlookup(struct inode *dir, char *leaf, int create)
{
  struct super_block *sp = dir->i_sp;
  char *s;
  ino_t id;
  int r;
  err_code = ENOTDIR;
  if ((dir->i_mode & I_TYPE) != I_DIRECTORY) return NIL_INODE;
  r = forbidden(dir, create ? X_BIT|W_BIT : X_BIT);
  if (r != OK) { err_code = r; return NIL_INODE; }
  if (!strcmp(leaf, ".") || !*leaf ||
      (!strcmp(leaf, "..") && dir == fp->fp_rootdir)) {
	dup_inode(dir);
	return dir;
  }
  if (!strcmp(leaf, "..")) {
	if (dir == sp->s_isup) return advance(sp->s_imount, leaf);
	strcpy(pathbuf, PATHOF(dir));
	s = strrchr(pathbuf, '\\');
	if (!s) s = pathbuf;
	*s = 0;
	id = names[dir->i_num].parent;
  } else {
	r = join(PATHOF(dir), leaf);
	if (r != OK) { err_code = r; return NIL_INODE; }
	if (!create) {
		begin(STAT, pathbuf);
		if ((err_code = sendhd()) != OK) return NIL_INODE;
	}
	s = strrchr(pathbuf, '\\');
	id = number(dir->i_num, s ? s+1 : pathbuf);
	if (create) return node(sp, pathbuf, 0, 0L, id);
	return node(sp, pathbuf, W(44)&16, L(40), id);
  }
  return node(sp, pathbuf, 1, 0L, id);
}

PUBLIC int hopen(struct filp *f, int create)
{
  struct inode *ip = f->filp_ino;
  int r, bits = f->filp_mode;
  int trunc = f->filp_flags & O_TRUNC;

  HANDLE(f) = 0;
  if ((r = forbidden(ip, bits)) != OK) return r;
  if ((ip->i_mode & I_TYPE) == I_DIRECTORY)
	return bits & W_BIT ? EISDIR : OK;
  if (trunc && !(bits & W_BIT)) return EACCES;
  if (create || trunc || (bits & W_BIT)) {
	if (ip->i_sp->s_rd_only) return EROFS;
	begin(CREATE, PATHOF(ip));
	DATA[W(22)] = create ? 0x10 : trunc ? 2 : 1;
	++W(26);
	W(28) = 1;
  } else begin(OPEN, PATHOF(ip));
  W(30) = 0x40 | (f->filp_flags & O_ACCMODE);
  if ((r = sendhd()) != OK) return r;
  HANDLE(f) = L(12);
  ip->i_size = L(40);
  return OK;
}

PUBLIC int hclose(struct filp *f)
{
  if (!HANDLE(f)) return OK;
  begin((f->filp_ino->i_mode & I_TYPE) == I_DIRECTORY ? RELEASE : CLOSE, (char *)0);
  L(12) = HANDLE(f);
  HANDLE(f) = 0;
  return sendhd();
}

PRIVATE int dirent(struct filp *f, long idx)
{
  char *path = PATHOF(f->filp_ino);
  ino_t id = f->filp_ino->i_num;
  int i, n, r, pad;

  memset(&entry, 0, sizeof(entry));
  if (idx < 2) {
	strcpy(entry.d_name, idx ? ".." : ".");
	entry.d_ino = idx ? names[id].parent : id;
  } else {
	if (idx > 4097) return ENOENT;
	if (!HANDLE(f) || idx == 2) {
		if ((r = hclose(f)) != OK) return r;
		begin(FIRST, path);
		W(30) = 0x16;
		if (!minix_names) {
			memset(DATA+W(22), '?', 11);
			W(26) += 11;
		}
		W(28) = minix_names ? NAME_MAX : 11;
		if ((r = sendhd()) != OK) return r;
		HANDLE(f) = L(12);
	}
	if (idx > 2) {
		begin(NEXT, (char *)0);
		L(12) = HANDLE(f);
		L(16) = idx-2;
		W(28) = minix_names ? NAME_MAX : 11;
		if ((r = sendhd()) != OK) return r;
	}
	if (minix_names) {
		char leaf[NAME_MAX+1];
		if (W(36) != NAME_MAX) return EIO;
		memcpy(leaf, DATA, NAME_MAX);
		leaf[NAME_MAX] = 0;
		if (!*leaf || !strcmp(leaf, ".") || !strcmp(leaf, "..") ||
		    join(path, leaf) != OK) return OK;
		memcpy(entry.d_name, leaf, NAME_MAX);
		entry.d_ino = number(id, leaf);
		return entry.d_ino ? OK : ENFILE;
	}
	/* Preserve offsets with empty entries for unrepresentable names. */
	n = pad = 0;
	for (i=0; i<11; ++i) {
		if (i == 8) pad = 0;
		if (DATA[i] == ' ') { pad = 1; continue; }
		if (pad || !DATA[i] || DATA[i] == '.') return OK;
		if (i == 8) entry.d_name[n++] = '.';
		entry.d_name[n++] = DATA[i];
	}
	if (!n || join(path, entry.d_name) != OK) return OK;
	entry.d_ino = number(id, entry.d_name);
	if (!entry.d_ino) return ENFILE;
  }
  return OK;
}

PUBLIC int hrw(struct filp *f, int rw, int usr, int seg, char *buf, int len)
{
  struct inode *ip = f->filp_ino;
  int dir = (ip->i_mode & I_TYPE) == I_DIRECTORY;
  int n, r, done = 0, skip, requested;
  char *src;
  off_t pos = f->filp_pos;

  if (rw == WRITING) {
	if (dir) return EISDIR;
	if (ip->i_sp->s_rd_only) return EROFS;
	if (f->filp_flags & O_APPEND) {
		begin(FSTAT, (char *)0);
		L(12) = HANDLE(f);
		if ((r = sendhd()) != OK) return r;
		pos = ip->i_size = L(40);
	}
	if (pos > LONG_MAX-len) return EFBIG;
  }
  if (pos < 0) return EINVAL;
  while (done < len) {
	n = len-done;
	if (n > MAXDATA) n = MAXDATA;
	if (dir) {
		r = dirent(f, pos/sizeof(entry));
		if (r == ENOENT) break;
		if (r != OK) return done ? done : r;
		skip = pos%sizeof(entry);
		if (n > sizeof(entry)-skip) n = sizeof(entry)-skip;
		src = ((char *)&entry)+skip;
	} else {
		begin(rw == READING ? READFILE : WRITEFILE, (char *)0);
		L(12) = HANDLE(f);
		L(16) = pos;
		W(20) = requested = n;
		if (rw == READING) W(28) = n;
		else {
			W(26) = n;
			W(28) = 2;
			r = sys_copy(usr, seg, (phys_bytes)(buf+done),
				FS_PROC_NR, D, (phys_bytes)DATA, (phys_bytes)n);
			if (r != OK) return done ? done : r;
		}
		if ((r = sendhd()) != OK) return done ? done : r;
		if (W(34) > n) return done ? done : EIO;
		if ((n = W(34)) == 0) {
			if (rw == WRITING) return done ? done : EIO;
			break;
		}
		src = DATA;
		if (rw == WRITING) ip->i_size = L(40);
	}
	if (rw == READING) {
		r = sys_copy(FS_PROC_NR, D, (phys_bytes)src,
			usr, seg, (phys_bytes)(buf+done), (phys_bytes)n);
		if (r != OK) return done ? done : r;
	}
	done += n;
	f->filp_pos = pos += n;
	if (rw == WRITING && (n < requested || W(64))) break;
  }
  return done;
}
