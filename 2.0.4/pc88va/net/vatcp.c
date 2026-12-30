/* Exchange one line in each direction using MINIX native TCP devices. */
#include <sys/types.h>
#include <sys/ioctl.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <net/hton.h>
#include <net/netlib.h>
#include <net/gen/in.h>
#include <net/gen/inet.h>
#include <net/gen/tcp.h>
#include <net/gen/tcp_io.h>

static nwio_tcpconf_t config;
static nwio_tcpcl_t opts;

static void fail(char *what)
{
  perror(what);
  exit(1);
}

int main(int argc, char **argv)
{
  int fd, listen, i, n, len;
  char *end, buf[256];
  long port;
  if (argc != 4 || strlen(argv[3]) > 254) {
	fprintf(stderr, "Usage: vatcp listen|address port message\n");
	return 2;
  }
  port = strtol(argv[2], &end, 10);
  if (*end || port < 1 || port > 65535L) return 2;
  listen = !strcmp(argv[1], "listen");
  if (listen) {
	config.nwtc_flags = NWTC_LP_SET | NWTC_UNSET_RA | NWTC_UNSET_RP;
	config.nwtc_locport = htons((unsigned)port);
  } else {
	config.nwtc_flags = NWTC_LP_SEL | NWTC_SET_RA | NWTC_SET_RP;
	config.nwtc_remport = htons((unsigned)port);
	if (!inet_aton(argv[1], &config.nwtc_remaddr)) return 2;
  }
  fd = open("/dev/tcp", O_RDWR);
  if (fd < 0) fail("/dev/tcp");
  if (ioctl(fd, NWIOSTCPCONF, &config) < 0) fail("configure");
  if (listen) {
	puts("TCP listening");
	fflush(stdout);
	if (ioctl(fd, NWIOTCPLISTEN, &opts) < 0) fail("listen");
  } else if (ioctl(fd, NWIOTCPCONN, &opts) < 0) fail("connect");
  strcpy(buf, argv[3]);
  strcat(buf, "\n");
  len = strlen(buf);
  for (i = 0; i < len; i += n) {
	n = write(fd, buf+i, len-i);
	if (n <= 0) fail("write");
  }
  i = 0;
  while (i < sizeof(buf)-1) {
	n = read(fd, buf+i, sizeof(buf)-1-i);
	if (n < 0) fail("read");
	if (!n) break;
	i += n;
	if (memchr(buf, '\n', i)) break;
  }
  if (!i || buf[i-1] != '\n') {
	fprintf(stderr, "Incomplete reply\n");
	return 1;
  }
  buf[i] = 0;
  printf("TCP received: %s", buf);
  close(fd);
  return 0;
}
