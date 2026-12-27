/* 8086 integer instructions used by the i86 ACK suite. No privileged
 * instructions or PC devices. Map MINIX text/data to separate 64K banks. */
#include "i86.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>

struct cpu cpu;
#define R cpu.r
#define S cpu.seg
#define F cpu.flags
#define IP cpu.ip
enum { CF=1, PF=4, AF=16, ZF=64, SF=128, DF=1024, OF=2048 };
static u16 start;
static int override;

static _Noreturn void fault(const char *reason)
{
    fprintf(stderr, "%s: %s at %04x (opcode %02x) AX=%04x BX=%04x CX=%04x DX=%04x SP=%04x\n",
            program, reason, start, S[CS] ? cpu.text[start] : cpu.data[start],
            R[AX], R[BX], R[CX], R[DX], R[SP]);
    exit(125);
}

static inline u8 *bank(int seg)
{
    if (S[seg] == 0) return cpu.data;
    if (S[seg] == 0x1000) return cpu.text;
    fault("unsupported segment");
}

static inline unsigned fetch(void) { return bank(CS)[IP++]; }
static inline unsigned imm(int w)
{
    unsigned v = fetch();
    if (w) v |= fetch() << 8;
    return v;
}

static inline unsigned reg(int n, int w)
{
    return w ? R[n] : (R[n&3] >> ((n&4)*2)) & 255;
}

static inline void setreg(int n, int w, unsigned v)
{
    if (w) R[n] = v;
    else {
        int shift = (n&4)*2;
        R[n&3] = (R[n&3] & ~(255 << shift)) | (v & 255) << shift;
    }
}

static inline unsigned load(int s, u16 a, int w)
{
    u8 *p = bank(s);
    return p[a] | (w ? p[(u16)(a+1)] << 8 : 0);
}

static inline void store(int s, u16 a, int w, unsigned v)
{
    u8 *p = bank(s);
    p[a] = v;
    if (w) p[(u16)(a+1)] = v >> 8;
}

static inline void push(u16 v) { R[SP] -= 2; store(SS,R[SP],1,v); }
static inline u16 pop(void)
{
    u16 v = load(SS,R[SP],1);
    R[SP] += 2;
    return v;
}

/* ModR/M, including the 8086 BP -> SS default and direct addressing. */
typedef struct { int segment; u16 offset; } operand;

static inline int data_seg(void) { return override < 0 ? DS : override; }

static inline operand decode(unsigned m)
{
    int s = DS, n = m & 7;
    unsigned a;
    if (m >= 192) return (operand){-1,n};
    switch (n) {
    case 0: a = R[BX]+R[SI]; break;
    case 1: a = R[BX]+R[DI]; break;
    case 2: a = R[BP]+R[SI]; s = SS; break;
    case 3: a = R[BP]+R[DI]; s = SS; break;
    case 4: a = R[SI]; break;
    case 5: a = R[DI]; break;
    case 6:
        if (m < 64) a = imm(1);
        else { a = R[BP]; s = SS; }
        break;
    default: a = R[BX];
    }
    if (m >= 128) a += imm(1);
    else if (m >= 64) a += (int8_t)fetch();
    return (operand){override < 0 ? s : override, a};
}

static inline unsigned readop(operand op, int w)
{
    return op.segment < 0 ? reg(op.offset,w) : load(op.segment,op.offset,w);
}

static inline void writeop(operand op, int w, unsigned v)
{
    if (op.segment < 0) setreg(op.offset,w,v);
    else store(op.segment,op.offset,w,v);
}

static inline unsigned mask(int w) { return w ? 65535 : 255; }
static inline unsigned signbit86(int w) { return w ? 32768 : 128; }

static inline unsigned szp(unsigned v, int w)
{
    v &= mask(w);
    F = (F & ~(SF|ZF|PF)) | (v & signbit86(w) ? SF : 0) |
        (!v ? ZF : 0) | (__builtin_parity(v & 255) ? 0 : PF);
    return v;
}

static inline unsigned alu(int op, unsigned a, unsigned b, int w)
{
    unsigned r, carry = F & CF, overflow = 0;
    F &= ~(CF|AF|OF);
    switch (op) {
    case 1: return szp(a | b, w);
    case 4: return szp(a & b, w);
    case 6: return szp(a ^ b, w);
    case 0: case 2:
        r = a + b + (op == 2 ? carry : 0);
        overflow = ~(a^b) & (a^r);
        break;
    default:
        r = a - b - (op == 3 ? carry : 0);
        overflow = (a^b) & (a^r);
        break;
    }
    if (r > mask(w)) F |= CF;
    if (overflow & signbit86(w)) F |= OF;
    F |= (a^b^r) & AF;
    return szp(r,w);
}

static inline unsigned step(unsigned v, int dec, int w)
{
    unsigned c = F & CF;
    v = alu(dec ? 5 : 0,v,1,w);
    F = (F & ~CF) | c;
    return v;
}

static inline bool condition(int cc)
{
    bool test;
    switch (cc>>1) {
    case 0: test = F & OF; break;
    case 1: test = F & CF; break;
    case 2: test = F & ZF; break;
    case 3: test = F & (CF|ZF); break;
    case 4: test = F & SF; break;
    case 5: test = F & PF; break;
    default:
        test = !!(F & SF) != !!(F & OF);
        if (cc >= 14 && (F & ZF)) test = true;
    }
    return test != (cc & 1);
}

static unsigned shift(int op, unsigned v, int w, int count)
{
    if (!count) return v;
    unsigned hi = signbit86(w), old = v, c = F & CF;
    while (count--) {
        unsigned prev = v;
        if (op == 0 || op == 2 || op == 4) {
            v = ((v<<1) & mask(w)) | (op == 0 ? !!(v & hi) : op == 2 ? c : 0);
            c = !!(prev & hi);
        } else {
            v = (v>>1) | (op == 1 ? (v&1)*hi : op == 3 ? c*hi : op == 7 ? v&hi : 0);
            c = prev & 1;
        }
    }
    F = (F & ~(CF|OF)) | c | ((old^v)&hi ? OF : 0);
    return op >= 4 ? szp(v,w) : v;
}

static void muldiv(int op, unsigned v, int w)
{
    bool is_signed = op & 1;
    int64_t a = reg(AX,w), b = v, r;
    if (is_signed) {
        a = w ? (int16_t)a : (int8_t)a;
        b = w ? (int16_t)b : (int8_t)b;
    }
    if (op < 6) {
        r = a*b;
        F &= ~(CF|OF);
        if (is_signed ? r != (w ? (int16_t)r : (int8_t)r) : r > mask(w))
            F |= CF|OF;
        R[AX] = r;
        if (w) R[DX] = (u32)r >> 16;
    } else {
        a = w ? ((u32)R[DX]<<16) | R[AX] : R[AX];
        if (is_signed) a = w ? (int32_t)a : (int16_t)a;
        if (!b) fault("division by zero");
        r = a/b;
        if (is_signed ? r != (w ? (int16_t)r : (int8_t)r) : r > mask(w))
            fault("division overflow");
        setreg(AX,w,r);
        setreg(w ? DX : 4,w,a%b);
    }
}

static void strings(int op, int w, int rep)
{
    int d = (F&DF) ? -(1+w) : (1+w);
    while (!rep || R[CX]) {
        int s = data_seg();
        switch (op) {
        case 0xa4: store(ES,R[DI],w,load(s,R[SI],w)); break;
        case 0xa6: alu(7,load(s,R[SI],w),load(ES,R[DI],w),w); break;
        case 0xaa: store(ES,R[DI],w,reg(AX,w)); break;
        case 0xac: setreg(AX,w,load(s,R[SI],w)); break;
        case 0xae: alu(7,reg(AX,w),load(ES,R[DI],w),w); break;
        }
        if (op == 0xa4 || op == 0xa6 || op == 0xac) R[SI] += d;
        if (op != 0xac) R[DI] += d;
        if (!rep) break;
        --R[CX];
        if ((op == 0xa6 || op == 0xae) && !!(F&ZF) != (rep == 0xf3)) break;
    }
}

void run(void)
{
    for (;;) {
        unsigned op, g, m, a, b, v;
        int rep = 0, w;
        operand dst;
        start = IP;
        override = -1;
        for (;;) {
            op = fetch();
            if ((op & 0xe7) == 0x26) override = (op >> 3) & 3;
            else if (op == 0xf2 || op == 0xf3) rep = op;
            else break;
        }
        w = op & 1;
        if (op < 0x40 && (op & 7) < 6) {
            g = op>>3;
            if (op & 4) {
                dst = (operand){-1, AX};
                b = imm(w);
            } else {
                m = fetch();
                dst = decode(m);
                operand src = {-1,(m>>3)&7};
                if (op & 2) { operand t = dst; dst = src; src = t; }
                b = readop(src,w);
            }
            v = alu(g,readop(dst,w),b,w);
            if (g != 7) writeop(dst,w,v);
        } else if (op >= 0x40 && op < 0x50) {
            R[op&7] = step(R[op&7],op&8,1);
        } else if (op >= 0x50 && op < 0x58) {
            push(R[op&7] - (op == 0x54 ? 2 : 0));
        } else if (op >= 0x58 && op < 0x60) {
            R[op&7] = pop();
        } else if (op >= 0x70 && op < 0x80) {
            int8_t d = fetch();
            if (condition(op&15)) IP += d;
        } else if (op >= 0xb0 && op < 0xc0) {
            setreg(op&7,op>=0xb8,imm(op>=0xb8));
        } else if (op >= 0x90 && op < 0x98) {
            v = R[AX]; R[AX] = R[op&7]; R[op&7] = v;
        } else switch (op) {
        case 0x06: case 0x0e: case 0x16: case 0x1e: push(S[op>>3]); break;
        case 0x07: case 0x17: case 0x1f: S[op>>3] = pop(); break;
        case 0x80: case 0x81: case 0x83:
            m = fetch(); g = (m>>3)&7; dst = decode(m);
            b = op == 0x83 ? (u16)(int8_t)fetch() : imm(w);
            v = alu(g,readop(dst,w),b,w);
            if (g != 7) writeop(dst,w,v);
            break;
        case 0x84: case 0x85: case 0x86: case 0x87:
        case 0x88: case 0x89: case 0x8a: case 0x8b:
        case 0x8c: case 0x8d: case 0x8e: case 0x8f:
            m = fetch(); g = (m>>3)&7; dst = decode(m);
            switch (op) {
            case 0x84: case 0x85: alu(4,readop(dst,w),reg(g,w),w); break;
            case 0x86: case 0x87:
                v = readop(dst,w); writeop(dst,w,reg(g,w)); setreg(g,w,v); break;
            case 0x88: case 0x89: writeop(dst,w,reg(g,w)); break;
            case 0x8a: case 0x8b: setreg(g,w,readop(dst,w)); break;
            case 0x8c: writeop(dst,1,S[g&3]); break;
            case 0x8d: R[g] = dst.offset; break;
            case 0x8e: S[g&3] = readop(dst,1); break;
            case 0x8f: writeop(dst,1,pop()); break;
            }
            break;
        case 0x98: R[AX] = (int8_t)R[AX]; break;
        case 0x99: R[DX] = (int16_t)R[AX] < 0 ? 65535 : 0; break;
        case 0x9c: push(F|0xf002); break;
        case 0x9d: F = pop(); break;
        case 0x9e: F = (F & 0xff00) | (R[AX]>>8); break;
        case 0x9f: setreg(4,0,(F & 0xd5)|2); break;
        case 0xa0: case 0xa1: setreg(AX,w,load(data_seg(),imm(1),w)); break;
        case 0xa2: case 0xa3: store(data_seg(),imm(1),w,reg(AX,w)); break;
        case 0xa8: case 0xa9: alu(4,reg(AX,w),imm(w),w); break;
        case 0xa4: case 0xa5: case 0xa6: case 0xa7: case 0xaa: case 0xab:
        case 0xac: case 0xad: case 0xae: case 0xaf: strings(op&0xfe,w,rep); break;
        case 0xc2: a = imm(1); IP = pop(); R[SP] += a; break;
        case 0xc3: IP = pop(); break;
        case 0xc6: case 0xc7: dst = decode(fetch()); writeop(dst,w,imm(w)); break;
        case 0xcd:
            if (fetch() != 32) fault("unknown interrupt");
            minix_call();
            break;
        case 0xd0: case 0xd1: case 0xd2: case 0xd3:
            m = fetch(); dst = decode(m);
            writeop(dst,w,shift((m>>3)&7,readop(dst,w),w,op&2 ? reg(CX,0) : 1));
            break;
        case 0xd7: setreg(AX,0,load(data_seg(),R[BX]+reg(AX,0),0)); break;
        case 0xe0: case 0xe1: case 0xe2: case 0xe3:
            a = fetch();
            if (op == 0xe3 ? !R[CX] :
                --R[CX] && (op == 0xe2 || !!(F&ZF) == (op&1))) IP += (int8_t)a;
            break;
        case 0xe8: case 0xe9:
            a = imm(1); if (op == 0xe8) push(IP); IP += a; break;
        case 0xeb: a = fetch(); IP += (int8_t)a; break;
        case 0xf5: F ^= CF; break;
        case 0xf6: case 0xf7:
            m = fetch(); g = (m>>3)&7; dst = decode(m); a = readop(dst,w);
            if (g == 0) alu(4,a,imm(w),w);
            else if (g == 2) writeop(dst,w,~a);
            else if (g == 3) writeop(dst,w,alu(5,0,a,w));
            else if (g >= 4) muldiv(g,a,w);
            else fault("bad group 3");
            break;
        case 0xf8: F &= ~CF; break;
        case 0xf9: F |= CF; break;
        case 0xfc: F &= ~DF; break;
        case 0xfd: F |= DF; break;
        case 0xfe: case 0xff:
            m = fetch(); g = (m>>3)&7; dst = decode(m); a = readop(dst,w);
            if (g < 2) writeop(dst,w,step(a,g,w));
            else if (g == 2) { push(IP); IP = a; }
            else if (g == 4) IP = a;
            else if (g == 6) push(a);
            else fault("unsupported group 5");
            break;
        default: fault("unsupported opcode");
        }
    }
}
