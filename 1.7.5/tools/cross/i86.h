/* Small 8086 user-mode interpreter for the MINIX 1.7.5 ACK programs. */
#ifndef MINIX_CROSS_I86_H
#define MINIX_CROSS_I86_H
#include <stdint.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
enum { AX, CX, DX, BX, SP, BP, SI, DI };
enum { ES, CS, SS, DS };

struct cpu {
    u16 r[8], seg[4], ip, flags;
    u8 data[65536], text[65536];
};

extern struct cpu cpu;
extern char program[];
#ifdef I86_SYSTEM
/* An optional real-mode bus for booting the VA kernel in tests. */
extern u8 memory[0x110000];
int machine_event(void);
int machine_bios(unsigned vector);
unsigned machine_in(u16 port);
void machine_out(u16 port, u8 value);
void machine_halt(void);
#else
void minix_call(void);
#endif
void run(void);

static inline u16 get16(const u8 *p) { return p[0] | p[1] << 8; }
static inline u32 get32(const u8 *p) { return get16(p) | (u32)get16(p+2) << 16; }
static inline void put16(u8 *p, u16 v) { p[0] = v; p[1] = v >> 8; }
static inline void put32(u8 *p, u32 v) { put16(p, v); put16(p+2, v >> 16); }
#endif
