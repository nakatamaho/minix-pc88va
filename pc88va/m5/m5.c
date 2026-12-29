/* Disposable VAEG SASI images only. Destructive before MM starts.
 * 2.TXT 0153h, 0510h and 0518h. Require V3 independent access.
 */
#include "kernel.h"
#include "driver.h"

_PROTOTYPE(void m5fail, (void));
_PROTOTYPE(void m5done, (void));
_PROTOTYPE(unsigned m5exec, (void));
_PROTOTYPE(unsigned m5irq, (void));

PUBLIC volatile unsigned m5state, m5fault, m5ticks, m5block;
PRIVATE unsigned want[256], got[256];

PRIVATE void require(int ok, unsigned fault)
{
  if (!ok) {
	m5fault = fault;
	m5fail();
  }
}

PUBLIC void m5init(void)
{
  require(low_memsize == 640 && in_byte(0x153) == 0x41
	&& !(in_byte(0x518) & 128) && !(in_byte(0x510) & 1), 1);
  out_byte(0x153, 0x44);
  require(in_byte(0x153) == 0x44, 2);
  m5state = 1;
}

/* Cross the old 512K limit, the RAM/GVRAM boundary and all planes.
 * Distinguish all 768 sectors at each offset. Write ALL before reading.
 */
PRIVATE void pattern(int read)
{
  unsigned b, i;
  phys_bytes p;
  for (b = 0, p = 0x80000L; b < 768; ++b, p += 512) {
	m5block = b;
	for (i = 0; i < 256; ++i) want[i] = (b * 0x1235) ^ (i * 0x101);
	if (read) {
		phys_copy(p, vir2phys(got), 512L);
		require(memcmp(want, got, 512) == 0, 4);
	} else {
		phys_copy(vir2phys(want), p, 512L);
	}
  }
}

/* MOV AX,1234h / RETF. Then MOV CX,FFFFh / LOOP $ / MOV AX,5678h /
 * RETF. Run the first with a normal stack and the second with SS in D.
 */
PRIVATE unsigned char code[] = {
  0xb8,0x34,0x12,0xcb, 0,0,0,0,0,0,0,0,0,0,0,0,
  0xb9,0xff,0xff,0xe2,0xfe,0xb8,0x78,0x56,0xcb
};

PUBLIC void m5test(void)
{
  require(m5state == 1 && tmp_phys && tmp_phys <= 0x80000L - DMA_BUF_SIZE
	&& mem[0].base + mem[0].size == k_to_click(640)
	&& mem[0].base <= k_to_click(512), 3);
  pattern(0);
  pattern(1);
  m5state = 2;
  phys_copy(vir2phys(code), 0xa0000L, (phys_bytes)sizeof(code));
  phys_copy(0xa0000L, vir2phys(got), (phys_bytes)sizeof(code));
  require(memcmp(got, code, sizeof(code)) == 0 && m5exec() == 0x1234, 5);
  m5state = 3;
  require(m5irq() == 0x5678 && m5ticks && in_byte(0x153) == 0x44, 6);
  m5state = 4;
#ifdef M5_RELEASE
  /* Still in CLOCK, before MM's first SYS_MEM. All reservations are
   * below 512K. The test data and stack are now dead. */
  mem[0].size += k_to_click(256);
  tot_mem_size += k_to_click(256);
  m5state = 5;
#endif
  m5done();
}
