/* Batch test machine for the real-mode MINIX VA SASI kernel.
 * Runs the IPL, kernel, MM, FS, init and all user programs from a copy of
 * an HDI. Only the two firmware calls used here and the required peripherals
 * are simulated. No host implementation of MINIX services or cc is linked.
 */
#define _POSIX_C_SOURCE 200809L
#include "i86.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

enum { HDI = 4096, CAPACITY = 615*8*33*256, SIZE = HDI+CAPACITY };
char program[] = "va-test";
u8 memory[0x110000];
static u8 *disk, ports[65536], keys[2048];
static unsigned nkeys, pos, pending;
static uint64_t ticks, next_key, next_tick, done_at;
static unsigned reads, writes;
static char line[256];
static const char *command;
static int logged_in, started, stopped, timer;
static int guest_status = -1;

static _Noreturn void fail(const char *msg)
{
    fprintf(stderr,"VA test: %s at %04x:%04x\n",msg,cpu.seg[CS],cpu.ip);
    exit(1);
}

static void type(const char *s)
{
    const char *plain = "\0331234567890-^\\\b\tqwertyuiop@[\rasdfghjkl;:]zxcvbnm,./_ ";
    const char *shift = "\033!\"#$%&'()0=~|\b\tQWERTYUIOP`{\rASDFGHJKL+*}ZXCVBNM<>?_ ";
    nkeys = pos = 0;
    next_key = ticks+1800;
    while (*s) {
        const char *p = strchr(plain,*s);
        int toggle = p == NULL;
        if (toggle) p = strchr(shift,*s);
        if (!p || nkeys+4 >= sizeof keys) fail("unsupported input");
        u8 code = p - (toggle ? shift : plain);
        if (toggle) keys[nkeys++] = 0x70;
        keys[nkeys++] = code;
        keys[nkeys++] = code | 0x80;
        if (toggle) keys[nkeys++] = 0xf0;
        s++;
    }
}

static u8 tvram[65536];
static int m5;
u8 *machine_tvram;
unsigned machine_put_cs, machine_put_ip = 0x10000;

void machine_console(u8 ch)
{
    static size_t length;
    if (ch != '\r') putchar(ch);
    if (ch == '\n' || ch == '\r') {
        if (started && !strncmp(line,"VA_STATUS=",10) && line[10]) {
            char *end;
            long status = strtol(line+10,&end,10);
            if (*end || status < 0 || status > 255) fail("bad guest status");
            guest_status = (int)status;
        }
        length = 0;
    } else if (length < sizeof line - 1) line[length++] = ch;
    line[length] = 0;
    if (!logged_in && !strcmp(line,"pc88va login: ")) {
        logged_in = 1;
        type("root\r");
    } else if (logged_in && !started && !strcmp(line,"# ")) {
        started = 1;
        type(command);
    } else if (!strcmp(line,"PC-88VA halted.")) stopped = 1;
}

int machine_bios(unsigned vector)
{
    if (vector == 0x83 && !(cpu.r[AX] >> 8)) {
        if (m5 && cpu.seg[CS] != 0x7000) fail("unexpected BIOS console");
        machine_console(cpu.r[DX]);
        return 1;
    }
    if (vector == 0x81 && (cpu.r[AX] >> 8) == 0x81 && cpu.r[BX] == 0x8000) {
        unsigned lba = ((cpu.r[DX] & 0xff) << 16) | cpu.r[CX];
        unsigned addr = cpu.seg[ES]*16 + cpu.r[BP];
        unsigned bytes = (cpu.r[AX] & 255)*256;
        if (lba >= CAPACITY/256 || lba*256+bytes > CAPACITY || addr+bytes > 0xa0000)
            fail("bad IPL read");
        memcpy(memory+addr,disk+lba*256,bytes);
        cpu.flags &= ~1;
        return 1;
    }
    return 0;
}

/* PC-88VA SASI command, status and message phases. */
static u8 phase, cmd[6], command_pos, dma_done;
static u8 first_cmd[6];
static int test_retry;
static unsigned attempts, resets;

static void transfer(void)
{
    unsigned lba = (cmd[1]<<16) | (cmd[2]<<8) | cmd[3];
    unsigned bytes = 256*cmd[4], addr = get32(ports+0x164) & 0xffffff;
    int write = cmd[0] == 10;
    if ((cmd[0]!=8 && !write) || !bytes || (ports[0x82]&3)!=3 ||
            ports[0x161] != 0 || ports[0x16a] != (write ? 8 : 4) ||
            (ports[0x16f]&1) || (unsigned)get16(ports+0x162)+1 != bytes ||
            addr+bytes > 0xa0000 || (addr & 65535)+bytes > 65536 ||
            lba+cmd[4] > CAPACITY/256) fail("invalid SASI DMA");
    /* The retry test stalls the first DMA, returns an error status on
     * the second, and allows the third identical command to complete. */
    if (test_retry && attempts < 3) {
        if (!attempts) memcpy(first_cmd,cmd,sizeof cmd);
        if (resets != attempts || memcmp(first_cmd,cmd,sizeof cmd))
            fail("expected bus reset and retry of same SASI command");
        if (++attempts == 1) { phase = 0x20; return; }
    }
    if (write) {
        memcpy(disk+lba*256,memory+addr,bytes);
        writes++;
    } else {
        memcpy(memory+addr,disk+lba*256,bytes);
        reads++;
    }
    phase = 0x20;
    done_at = ticks + 6;
}

void machine_out(u16 port, u8 value)
{
    if (m5 && port == 0x153) {
        if (value != 0x41 && value != 0x44) fail("unexpected selector");
        machine_tvram = value == 0x41 ? tvram : NULL;
    }
    ports[port] = value;
    switch (port) {
    case 0x80:
        if (phase == 0 && value == 1) {
            phase = 0xa8;
            command_pos = 0;
        } else if (phase == 0xa8) {
            cmd[command_pos++] = value;
            if (command_pos == 6) transfer();
        } else fail("unexpected SASI phase");
        break;
    case 0x82:
        if (value & 8) { phase = 0; done_at = 0; resets++; }
        break;
    case 0x1a6: timer = value == 0x34; break;
    }
}

unsigned machine_in(u16 port)
{
    u8 b;
    if (m5 && port == 0x142) return 0; /* TSP always ready */
    switch (port) {
    case 0x80:
        if (phase == 0xac) {
            phase = 0xbc;
            if (attempts == 2) return 2;
        }
        else if (phase == 0xbc) phase = 0;
        else fail("unexpected SASI status");
        return 0;
    case 0x82:
        if (!(ports[port]&0x40)) return (6<<3)|7;
        b = phase; phase &= ~1; return b;
    case 0x16b: b = dma_done; dma_done = 0; return b;
    default: return ports[port];
    }
}

/* Called once per 64 instructions. The timer is virtual, not wall time. */
int machine_event(void)
{
    ticks++;
    if (timer && ticks >= next_tick) {
        pending |= 1;
        next_tick = ticks+256;
    }
    if (done_at && ticks >= done_at) {
        done_at = 0;
        dma_done = 1;
        phase = 0xad;
        pending |= 4;
    }
    if (pos < nkeys && ticks >= next_key && !(pending & 2)) {
        ports[0x1c1] = keys[pos++];
        pending |= 2;
        next_key = ticks+160;
    }
    if (!(cpu.flags & 0x200)) return -1;
    unsigned active = pending & ~ports[0x18a];
    if (active & 1) { pending &= ~1; return 8; }
    if (active & 2) { pending &= ~2; return 9; }
    if ((pending & 4) && !(ports[0x18a]&0x80) && !(ports[0x186]&2)) {
        pending &= ~4;
        return 0x11;
    }
    return -1;
}

void machine_halt(void)
{
    if (!stopped || !started) fail("unexpected halt");
    if (msync(disk-HDI,SIZE,MS_SYNC)) { perror("msync"); exit(1); }
    fprintf(stderr,"VA test: %u reads, %u writes, %u resets\n",reads,writes,resets);
    if (test_retry && (attempts != 3 || resets != 2)) fail("retry test failed");
    if (guest_status < 0) fail("missing guest status");
    exit(guest_status);
}

int main(int argc, char **argv)
{
    char cmdline[256];
    test_retry = argc == 5 && !strcmp(argv[4],"--test-retry");
    char extra;
    m5 = argc == 6 && !strcmp(argv[4],"--m5") &&
         sscanf(argv[5],"%4x:%4x%c",&machine_put_cs,&machine_put_ip,&extra) == 2;
    if (m5) machine_out(0x153,0x41);
    if ((argc != 4 && !test_retry && !m5) || strlen(argv[3]) > 190) {
        fprintf(stderr,"Usage: %s source.hdi new.hdi 'command' [--test-retry | --m5 _va_put_CS:IP]\n",argv[0]);
        return 2;
    }
    FILE *in = fopen(argv[1],"rb");
    if (!in) { perror(argv[1]); return 1; }
    u8 header[HDI];
    if (fread(header,1,HDI,in)!=HDI || get32(header+8)!=HDI ||
            get32(header+12)!=CAPACITY || get32(header+16)!=256 ||
            get32(header+20)!=33 || get32(header+24)!=8 || get32(header+28)!=615)
        fail("expected 40 MB VA HDI");
    FILE *out = fopen(argv[2],"w+bx");
    if (!out) { perror(argv[2]); return 1; }
    if (ftruncate(fileno(out),SIZE)) { perror("ftruncate"); return 1; }
    u8 *image = mmap(NULL,SIZE,PROT_READ|PROT_WRITE,MAP_SHARED,fileno(out),0);
    if (image == MAP_FAILED) { perror("mmap"); return 1; }
    memcpy(image,header,HDI);
    disk = image+HDI;
    if (fread(disk,1,CAPACITY,in)!=CAPACITY || fgetc(in)!=EOF) fail("wrong HDI size");
    fclose(in);
    fclose(out);
    snprintf(cmdline,sizeof cmdline,"%s; echo VA_STATUS=$?; sync; halt\r",argv[3]);
    command = cmdline;
    setvbuf(stdout,NULL,_IOLBF,0);
    ports[0x18a]=ports[0x186]=0xff;
    if (m5) ports[6]=ports[0x0e]=0xff; /* No keys held at boot. */
    ports[0x16f]=15;
    memcpy(memory+0x30000,disk,512);
    cpu.seg[CS]=cpu.seg[DS]=cpu.seg[SS]=cpu.seg[ES]=0x3000;
    cpu.r[SP]=0xfffc;
    cpu.flags=0x202;
    run();
}
