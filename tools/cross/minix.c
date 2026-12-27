/* Linux adapter for trusted MINIX 1.7.5 i86 compiler programs.
 * See include/minix/{callnr,type}.h and src/lib/posix in the imported tree.
 * Paths are rooted in the private build directory. This is not a sandbox. */
#define _GNU_SOURCE
#include "i86.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <utime.h>

#define D cpu.data
static char root[PATH_MAX], cwd[PATH_MAX];
char program[PATH_MAX];
static int trace;
static u8 handlers[32][8];

static void fail(const char *s)
{
    fprintf(stderr, "%s: %s\n", program, s);
    exit(125);
}

static u8 *buffer(unsigned addr, unsigned size)
{
    if (addr > sizeof D || size > sizeof D - addr) fail("bad buffer");
    return D + addr;
}

static char *str(unsigned addr)
{
    if (!memchr(buffer(addr,1),0,sizeof D - addr)) fail("bad string");
    return (char *)D + addr;
}

static char *translate(char *out, const char *name)
{
    if (!strcmp(name,"/dev/null")) return strcpy(out,name);
    size_t base = strlen(root);
    strcpy(out,root);
    if (*name != '/') strcat(out,cwd);
    while (*name) {
        if (*name == '/') { name++; continue; }
        size_t n = strcspn(name,"/");
        if (n == 2 && !strncmp(name,"..",2)) {
            if (strlen(out) > base) *strrchr(out,'/') = 0;
        } else if (n != 1 || *name != '.') {
            size_t pos = strlen(out);
            if (pos+n+2 > PATH_MAX) fail("path too long");
            out[pos++] = '/';
            memcpy(out+pos,name,n);
            out[pos+n] = 0;
        }
        name += n;
    }
    if (trace > 1) fprintf(stderr," %s",out+base);
    return out;
}

/* Stack offsets in MINIX EXEC are relative to the argument vector. */
static int load_image(const char *name, const u8 *stack, unsigned size)
{
    char path[PATH_MAX];
    u8 h[32];
    FILE *in = fopen(translate(path,name),"rb");
    if (!in) return -1;
    if (fread(h,1,32,in) != 32 || get16(h)!=0x0301 || h[3]!=4 || h[4]<32) {
        fclose(in);
        errno = ENOEXEC;
        return -1;
    }
    unsigned t = get32(h+8), d = get32(h+12), bss = get32(h+16);
    unsigned total = (get32(h+24)+255)&~255u;
    if (t > 65536 || d > 65536 || bss > 65536 || total > 65536) fail("bad sizes");
    if (!(h[2]&32)) { d += t; t = 0; }
    if (d+bss+size > total) fail("insufficient stack");
    snprintf(program,sizeof program,"%s",name);
    if (trace) fprintf(stderr,"\n[%d] exec %s",getpid(),program);
    memset(&cpu,0,sizeof cpu);
    memset(handlers,0,sizeof handlers);
    if (fseek(in,h[4],SEEK_SET) || fread(cpu.text,1,t,in)!=t || fread(D,1,d,in)!=d)
        fail("truncated executable");
    fclose(in);
    cpu.seg[CS] = t ? 0x1000 : 0;
    cpu.ip = get32(h+20);
    cpu.flags = 0x202;
    unsigned sp = total-size;
    cpu.r[SP] = sp;
    memcpy(D+sp,stack,size);
    for (unsigned i=2, zeros=0; zeros<2; i+=2) {
        if (i+2>size) fail("bad argument vector");
        unsigned offset = get16(stack+i);
        if (!offset) { ++zeros; continue; }
        if (offset >= size) fail("bad argument pointer");
        put16(D+sp+i,sp+offset);
        if (trace && !zeros) fprintf(stderr," %s",str(sp+offset));
    }
    if (trace) fputc('\n',stderr);
    return 0;
}

static int minix_stat(int ret, struct stat *s, unsigned addr)
{
    if (ret < 0) return -1;
    u8 *p = buffer(addr,30);
    put16(p,s->st_dev); put16(p+2,s->st_ino);
    put16(p+4,s->st_mode); put16(p+6,s->st_nlink);
    put16(p+8,2); put16(p+10,0); put16(p+12,s->st_rdev);
    put32(p+14,s->st_size); put32(p+18,s->st_atime);
    put32(p+22,s->st_mtime); put32(p+26,s->st_ctime);
    return 0;
}

/* Keep the compiler's temporary names and child IDs within signed 16 bits. */
static int guest_pid(pid_t pid) { return pid>0 ? (pid-1)%30000+1 : pid; }

static int dispatch(int call, u8 *m)
{
    char path[PATH_MAX], other[PATH_MAX];
    struct stat s;
    int a = (int16_t)get16(m+4), b = (int16_t)get16(m+6), c = get16(m+8);
    unsigned p = get16(m+10), q = get16(m+12);
    int status = 0, fd[2], ret;
    switch (call) {
    case 1: _exit(a);
    case 2: return guest_pid(fork());
    case 3: return read(a,buffer(p,(u16)b),(u16)b);
    case 4: return write(a,buffer(p,(u16)b),(u16)b);
    case 5: return open(translate(path,str(b&O_CREAT ? p : (unsigned)c)),b & 03703,c&0777);
    case 6: return close(a);
    case 7: case 11:
        ret = waitpid(call==7 ? -1 : a,&status,call==7 ? 0 : b&1);
        put16(m+4,status);
        return guest_pid(ret);
    case 8: return creat(translate(path,str(c)),b&0777);
    case 9: return link(translate(path,str(p)),translate(other,str(q)));
    case 10: return unlink(translate(path,str(c)));
    case 13: put32(m+10,time(NULL)); return 0;
    case 15: return chmod(translate(path,str(c)),b&0777);
    case 17:
        /* mm/break.c reserves three 256-byte clicks. The entire gap is
         * already mapped at EXEC, so shrinking and growing retains data. */
        if (((p + 255u) >> 8) + 3 > (unsigned)(cpu.r[SP] >> 8)) { errno = ENOMEM; return -1; }
        put16(m+18,p);
        return 0;
    case 18: return minix_stat(stat(translate(path,str(p)),&s),&s,q);
    case 19: {
        off_t pos = lseek(a,(int32_t)get32(m+10),b);
        if (pos < 0) return -1;
        put32(m+10,pos);
        return 0;
    }
    case 20: put16(m+4,guest_pid(getppid())); return guest_pid(getpid());
    case 24: put16(m+4,2); return 2;
    case 28: return minix_stat(fstat(a,&s),&s,p);
    case 30: {
        struct utimbuf t = { get32(m+10), get32(m+14) };
        return utime(translate(path,str(get16(m+18))),a ? &t : NULL);
    }
    case 33: return access(translate(path,str(c)),b);
    case 38: return rename(translate(path,str(p)),translate(other,str(q)));
    case 42:
        if (pipe(fd)<0) return -1;
        put16(m+4,fd[0]); put16(m+6,fd[1]); return 0;
    case 47: put16(m+4,0); return 0;
    case 48: errno = ENOSYS; return -1; /* obsolete signal, as in mm/table.c */
    case 54: errno = ENOTTY; return -1;
    case 55:
        if (b<0 || b>4) { errno = EINVAL; return -1; }
        return fcntl(a,b,c);
    case 60: return umask(a&0777);
    case 71:
        /* No asynchronous guest signals needed by the ACK tools. */
        if (b<=0 || b>=32) { errno = EINVAL; return -1; }
        if (q) memcpy(buffer(q,8),handlers[b],8);
        if (p) memcpy(handlers[b],buffer(p,8),8);
        return 0;
    case 74: put32(m+10,0); return 0;
    default:
        fprintf(stderr,"%s: unsupported MINIX call %d\n",program,call);
        errno = ENOSYS;
        return -1;
    }
}

void minix_call(void)
{
    if (cpu.r[CX] != 3 || cpu.r[AX] > 1) fail("expected sendrec to MM or FS");
    u8 *m = buffer(cpu.r[BX],24);
    int call = get16(m+2), result;
    if (trace > 1) fprintf(stderr,"[%d] call %d(%d,%d)",getpid(),call,get16(m+4),get16(m+6));
    if (call == 59) {
        unsigned n = get16(m+6);
        u8 *stack = malloc(n);
        if (!stack) fail("no memory");
        memcpy(stack,buffer(get16(m+12),n),n);
        result = load_image(str(get16(m+10)),stack,n);
        free(stack);
        if (!result) return;
    } else result = dispatch(call,m);
    if (result == -1) result = -errno;
    if (trace > 1) fprintf(stderr," -> %d\n",result);
    put16(m,cpu.r[AX]);
    put16(m+2,result);
    cpu.r[AX] = 0;
}

int main(int argc, char **argv)
{
    if (argc < 3) {
        fprintf(stderr,"usage: i86-run SYSROOT /usr/bin/cc ... (run inside SYSROOT)\n");
        return 2;
    }
    if (!realpath(argv[1],root) || !getcwd(cwd,sizeof cwd)) {
        perror("sysroot");
        return 2;
    }
    size_t len = strlen(root);
    if (strncmp(root,cwd,len) || (cwd[len] && cwd[len]!='/') || len <= 1)
        fail("working directory must be inside the sysroot");
    memmove(cwd,cwd+len,strlen(cwd+len)+1);
    if (getenv("I86_TRACE")) trace = atoi(getenv("I86_TRACE"));
    /* nopt allocates a variable length name on the stack, but computes
     * the end of its scan as name+100. Keep a normal login environment
     * above the stack to avoid wrapping that 16-bit address at 64K. */
    char *env[] = {"PATH=/usr/local/bin:/bin:/usr/bin", "HOME=/usr/src",
                   "TMPDIR=/tmp", "SHELL=/bin/sh", "LOGNAME=bin",
                   "USER=bin", "TERM=minix", "TZ=MET-1MET DST,M3.5.0/2,M9.5.0/3", NULL};
    argc -= 2;
    argv += 2;
    u8 stack[8192] = {0};
    put16(stack,argc);
    unsigned pos = 2, end = 2*(argc+3+sizeof env/sizeof *env-1);
    for (int j=0; j<2; j++) {
        for (char **v=j ? env : argv; *v; v++) {
            size_t n = strlen(*v)+1;
            if (end+n>sizeof stack) fail("arguments too long");
            put16(stack+pos,end);
            pos += 2;
            memcpy(stack+end,*v,n);
            end += n;
        }
        pos += 2;
    }
    if (load_image(argv[0],stack,(end+1)&~1u)<0) { perror(argv[0]); return 1; }
    run();
}
