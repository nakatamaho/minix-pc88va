"""Replay IRQ1 make, repeat and break codes after make va-memopt."""
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEYBOARD = ROOT/"build/va-memopt/cross/root/usr/src/kernel/keyboard.c"

STUBS = r"""
#include <assert.h>
#define PRIVATE static
#define PUBLIC
#define HZ 60
typedef long clock_t;
static int key, ticks;
static const char *events;
#define putk(c) ((void)(c))
static int locked, digits = 255, enter = 255;
static void lock(void) { assert(!locked); locked = 1; }
static void unlock(void) { assert(locked); locked = 0; }
static int in_byte(int port)
{
  if (port == 0x1c1) return key;
  assert(locked && (port == 6 || port == 14));
  return port == 6 ? digits : enter;
}
#define force_timeout() ((void)0)
static struct {int tty_events;} tty_table[1];
static clock_t get_uptime(void);
"""

CHECK = r"""
static void send(int c)
{
  key = c == 'E' ? 0x1c : c == 'R' ? 0x79 : c - '0';
  keyboard_irq(1);
}

static clock_t get_uptime(void)
{
  assert(!locked);
  ++ticks;
  if (ticks > 1 && *events) {
    if (*events == '-') {
      key |= 0x80;
      keyboard_irq(1);
    } else send(*events);
    ++events;
  }
  return ticks;
}

int main(int argc, char **argv)
{
  if (argc == 5) {              /* initial make consumed by firmware */
    if (*argv[1] == 'E') enter &= ~1;
    else if (*argv[1] == 'R') enter &= ~2;
    else digits &= ~(1 << (*argv[1] - '0'));
  } else if (*argv[1]) send(*argv[1]);
  events = argv[2];
  assert(m5menu() == (*argv[3] == 'H'));
  assert(!locked && !*events);
  assert((ticks == 1 + 5 * HZ) == (*argv[3] == 'T'));
  if (key && key < 128) {
    keyboard_irq(1);             /* repeat after selection or timeout */
    key |= 0x80;
    keyboard_irq(1);
  }
  assert(head == 0);
  key &= 0x7f;
  keyboard_irq(1);               /* fresh press and repeat belong to TTY */
  keyboard_irq(1);
  assert(head == 2 && queue[0] == key && queue[1] == key);
  return 0;
}
"""


def check(path=KEYBOARD):
    source = path.read_text()
    irq = source[source.index("#define KEY_DATA"):source.index("/* Scan rows")]
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp)/"keys"
        subprocess.run(["cc", "-std=c89", "-x", "c", "-", "-o", binary],
                       input=STUBS + irq + CHECK, text=True, check=True)
        # '-' releases the previous key. E and R are the two Enter keys.
        # H = expanded, L = immediate default, T = timeout default.
        cases = [
            ("", "", "T"), ("", "222", "T"), ("", "2-5-6", "T"),
            ("", "2-E", "L"), ("", "2-6-5-E", "L"), ("", "2-5-6-6-E", "L"),
            ("", "1-2-5-6-E", "L"), ("2", "2-5-6-E", "L"),
            ("2", "2-2-5-6-E", "H"),
        ]
        for enter in "ER":
            cases += [("", enter, "L"), (enter, enter, "T"),
                      ("", "2-5-6-" + enter, "H"),
                      ("", "22-55-66-" + enter, "H")]
        for code in "256ER":
            cases += [(code, "2-5-6-" + (code if code in "ER" else "E"),
                       "T" if code in "ER" else "L", "firmware"),
                      (code, code + "-2-5-6-E", "H", "firmware")]
        for case in cases:
            subprocess.run([binary, *case], check=True)


if __name__ == "__main__":
    check()
