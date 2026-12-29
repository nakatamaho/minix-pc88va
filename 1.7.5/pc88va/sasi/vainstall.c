/* Install a native MINIX 1.7.5 i86 tools/image in the preallocated slot.
 * Run under MINIX. Never truncate or reallocate either boot file.
 */
#define _MINIX 1
#define _POSIX_SOURCE 1
#include <sys/types.h>
#include <sys/stat.h>
#include <a.out.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>

#define BASE 0x14000L
#define SIZE (0x70000L - BASE)
#define SLOT "/boot.next"
#define BLOCK 1024

static struct {
  long from, code, data, start, ds, end;
} part[4];
static char *names[4] = { "kernel", "mm", "fs", "init" };
static unsigned sizes[8], init[3], header[9], buf[BLOCK/2];
static int image, slot;
static long length;

static void fail(char *why)
{
  fprintf(stderr, "vainstall: %s\n", why);
  exit(1);
}

static long align(long n, long unit)
{
  return (n + unit - 1) / unit * unit;
}

static void seek(int fd, long offset)
{
  if (lseek(fd, offset, SEEK_SET) != offset) fail("seek failed");
}

static void get(int fd, void *p, int n)
{
  if (read(fd, p, n) != n) fail("short read");
}

static void put(void *p, int n)
{
  if (write(slot, p, n) != n) fail("short write");
}

/* Follow bootimage.c: disk records have 512-byte padding. Memory sections
 * are measured in 256-byte clicks. Validate all four before deactivation.
 */
static void check(void)
{
  struct stat st;
  struct exec a;
  int i;
  long pos = 0, end = 0;
  char name[64];

  for (i = 0; i < 4; i++) {
	seek(image, pos);
	get(image, name, 64);
	get(image, &a, A_MINHDR);
	if (memcmp(name, names[i], strlen(names[i])+1) || BADMAG(a) ||
	    a.a_cpu != A_I8086 || a.a_hdrlen != A_MINHDR || a.a_entry ||
	    (a.a_flags & ~(A_SEP | A_EXEC)) ||
	    a.a_text <= 0 || a.a_text > 65536L ||
	    a.a_total <= 0 || a.a_total > 65536L ||
	    a.a_data < 0 || a.a_data > a.a_total ||
	    a.a_bss < 0 || a.a_bss > a.a_total) fail("bad i86 executable");
	part[i].from = pos + 512;
	part[i].code = (a.a_flags & A_SEP) ? a.a_text : 0;
	part[i].data = a.a_data + a.a_text - part[i].code;
	if (part[i].data + a.a_bss > a.a_total) fail("bad segment size");
	pos = part[i].from + align(part[i].code,512L) + align(part[i].data,512L);
	part[i].start = end;
	part[i].ds = end + align(part[i].code,256L);
	part[i].end = end = part[i].ds + align(a.a_total,256L);
	sizes[2*i] = (part[i].ds - part[i].start) / 256;
	sizes[2*i+1] = (end - part[i].ds) / 256;
  }
  length = align(end, (long)BLOCK);
  if (fstat(image,&st) || pos != st.st_size || length > SIZE ||
      part[0].code < 6 || part[0].data < 16 || part[2].data < 10)
	fail("wrong image size");
  seek(image,part[0].from);
  get(image,buf,6);
  if (buf[1] != 8 || buf[2] != 0x24) fail("unexpected monitor ABI");
  seek(image,part[0].from + align(part[0].code,512L));
  get(image,buf,2);
  if (buf[0] != 0x526f) fail("missing kernel magic");
  init[0] = (BASE + part[3].start) / 256;
  init[1] = sizes[6];
  init[2] = sizes[7];
}

static void copy(long bytes, long space)
{
  int n, used;

  while (space > 0) {
	n = space > BLOCK ? BLOCK : (int)space;
	used = bytes > n ? n : (int)bytes;
	if (used) get(image,buf,used);
	if (used < n) memset((char *)buf+used,0,n-used);
	put(buf,n);
	bytes -= used;
	space -= n;
  }
}

static void activate(void)
{
  int i, j;
  unsigned sum = 0;

  seek(slot, (long)BLOCK);
  for (i = 0; i < 4; i++) {
	seek(image,part[i].from);
	copy(part[i].code,part[i].ds - part[i].start);
	seek(image,part[i].from + align(part[i].code,512L));
	copy(part[i].data,part[i].end - part[i].ds);
  }
  copy(0L,length - part[3].end);
  seek(slot, BLOCK + part[0].ds);
  put(sizes,sizeof sizes);
  seek(slot, BLOCK + part[2].ds + 4);
  put(init,sizeof init);
  sync();
  seek(slot,(long)BLOCK);
  for (i = 0; i < length/BLOCK; i++) {
	get(slot,buf,BLOCK);
	for (j = 0; j < BLOCK/2; j++) sum += buf[j];
  }
  header[4] = 0x88ab;
  header[5] = (BASE + part[0].ds) / 16;
  header[6] = length / BLOCK;
  header[7] = sum;
  header[8] = 0;
  for (i = 0; i < 8; i++) header[8] -= header[i];
  seek(slot,0L);
  put(header,sizeof header);
  sync();
  printf("Installed guest kernel, %u KiB, sum %04x\n", header[6],sum);
}

int main(int argc, char **argv)
{
  struct stat st;
  int restore;

  if (argc != 2) fail("usage: vainstall tools/image | -r");
  restore = !strcmp(argv[1],"-r");
  slot = open(SLOT, O_RDWR);
  if (slot < 0 || fstat(slot,&st) || !S_ISREG(st.st_mode) ||
      st.st_size != BLOCK + SIZE) fail("bad boot slot");
  get(slot,header,sizeof header);
  if (memcmp(header,"VA175HD",8)) fail("wrong slot signature");
  if (!restore) {
	image = open(argv[1],O_RDONLY);
	if (image < 0) fail("cannot open image");
	check();
  }
  /* Disable first. A failed update will leave the original IPL and
   * /boot.va available. Publish the new descriptor only after sync.
   */
  header[4] = 0;
  seek(slot,0L);
  put(header,sizeof header);
  sync();
  if (restore) puts("Selected base kernel");
  else activate();
  if (close(slot)) fail("close failed");
  return 0;
}
