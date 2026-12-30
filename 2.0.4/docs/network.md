# TCP/IP over the VAEG PC-88VA serial port

The opt-in net build boots two regular 896 KiB SASI systems. It enables
one raw serial TTY, major 4 minor 16. The stock MINIX inet server owns
major 7. Its default psip0 interface uses /dev/psip, /dev/ip, /dev/tcp
and /dev/udp. The stock slip command exchanges IP datagrams between
/dev/psip and /dev/tty00. Each endpoint has a different /etc/vaip and
a /24 netmask. No host TCP stack or external routing is involved.

The VA driver targets VAEG commit 11ec288dce072125b1959f3aac6c6d4d8ec6c380.
See io/serial.c for the 8251 at 20h/21h and RX IRQ4, io/sysportva.c
for the PPI bit control at 1CFh, and io/pit.c for channel 2 at
1A4h/1A6h. The receiver uses a 2048-byte ring. The transmitter checks
TXRDY with a bounded poll. The fixed mode is 8N1 with a nominal 9600
baud clock. VAEG accepts transmitted bytes immediately and delays reads
until the receiver is ready. Timing and overrun behavior on real hardware
are unverified. Do not use these experimental images on physical hardware.

The VAEG patch enables reading newly appended serial bytes only when
VAEG_SERIAL_FOLLOW=1. The launcher connects each serial output file to
the other guest's serial input. The files are local and grow with traffic.
Keep the two VAEG instances running together. A new session uses empty
files and fresh disk copies. No privileged interface or host listener is
required. The simple vatcp command uses native TCP ioctls and exchanges
one line of up to 254 bytes with another vatcp process.

## Regression checks

From 2.0.4 with distribution files and VAEG prerequisites installed:

```sh
make test-net
make test-net-vaeg
python3 tools/guest.py --variant net --install
python3 tools/check.py --variant net --installed build/net/self.hdi
```

With current images and executables, use `python3 tools/test_net.py` and
`python3 tools/test_net.py --vaeg` to skip rebuilding. Each test prints
a private output directory. The batch machine uses a virtual serial clock.
The VAEG test uses the actual emulated VA and VA2 ports. Both require
the peer's message at each endpoint and inspect both SLIP streams for
the expected IPv4 addresses, TCP port, SYN or SYN-ACK, and data. The
VAEG test additionally requires receive interrupts and zero panic events.
The automated VAEG captures use disposable disks and exit without saving
a user session. The two virtual clocks run independently. On a heavily
loaded host, check the per-guest events.tsv files for input timing.

## Verified results

On 2026-12-30 the final pair reported 896 KiB total, 178 KiB resident
and 638 KiB free at MM startup. VA at 10.0.0.1 received fromVA2 and
VA2 at 10.0.0.2 received fromVA on TCP port 5678. The two IRQ4 counts
were 313 and 276, equal to the incoming serial byte counts. Neither
guest entered panic. Independent inspection confirmed IPv4 and TCP
checksums and acknowledgments of both messages. One payload was
retransmitted and a late reset followed both acknowledgments. An
earlier VAEG run closed cleanly. These were short line exchanges.

An earlier batch run raced the listener and failed with connection
refused. The harness now starts the second batch guest after the first
reports its listening port. Three consecutive runs passed. A wrong
expected payload failed verification in each direction.

Both network disks passed fsck and boot layout checks. The native
make installkernel run produced a 179 KiB image with checksum 08b8h
and matched the cross-built binaries. After reboot from that slot,
ifconfig reported 10.0.0.1 and cc rebuilt /usr/src/vatcp.c. The
standard SASI batch guest still built and ran hello.c.
